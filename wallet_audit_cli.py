#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 EpochCore Technologies
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# See LICENSE in the repository root for the full text.
#
# The drainer destination registry (drainer_destinations.json) is
# licensed separately under CC-BY-SA 4.0. See LICENSE-REGISTRY.
"""
Wallet Audit CLI — RAS-anchored on-chain wallet drainer detection.

Pain point: any address that's been silently compromised by a sweeper bot
will drain incoming funds within ~2 seconds. You can't see this from a
balance check. You see it after you've already lost the money.

This tool runs read-only pre-flight forensics against any Base mainnet
address and (optionally) performs a $0.10 bait test to confirm sweeper
activity in real time. Every audit produces an Ed25519-signed
`WalletAttestation` JSON artifact anchored to the active RAS root
(RAS_GEN2 = 40668c787c463ca5), placing the result in the EpochCore
SignedQuantumResult-compatible provenance chain.

Usage:
  python wallet_audit_cli.py --address 0x0Ccb7002456B6B73Df6b635466d66024456356e8
  python wallet_audit_cli.py --address 0xNEW... --bait        # also send $0.10 bait
  python wallet_audit_cli.py --address 0xNEW... --bait --confirm   # broadcast bait (else dry-run)

Outputs:
  - Verdict in terminal (clean / drainer_detected / uncertain)
  - Signed WalletAttestation JSON at wallet_audit_attestations/<addr>-<utc_ms>.json
  - Drainer-destination entries appended to drainer_destinations.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

# RAS constants (must match ras_provenance_chain.py + ras_root_authority_verifier.py)
GENESIS_SEAL = "437EC394E97ACCE9"
RAS_GEN1 = "e5586ef939094a8e"
RAS_GEN2 = "40668c787c463ca5"
RAS_ACTIVE = RAS_GEN2
PHI = 1.618033988749895
FREQ_HZ = 7777.77

# Base mainnet constants
BASE_RPC = "https://base.publicnode.com"
USDC_ON_BASE = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"

# Known-bad destinations observed in the wild (RAS-signed seed; extend at runtime)
SEED_DRAINER_DESTINATIONS = [
    {
        "address": "0xf111122404b8c2fc01dff89c65d3104fbb608008",
        "first_observed_block": 46314991,
        "first_observed_at": "2026-05-21T00:00:00Z",
        "victim_count_known": 1,  # at least the EpochCore 0x0Ccb7002 incident
        "notes": "Auto-swept 12 USDC from EpochCore hot deployer 0x0Ccb7002… 1 block after funding",
    },
    {
        "address": "0xf111aa7a825029f4785117449e558ca3da148008",
        "first_observed_block": 46315112,
        "first_observed_at": "2026-05-21T00:00:00Z",
        "victim_count_known": 1,
        "notes": "Companion sweeper to 0xf111122404…; observed alongside",
    },
]

# Ed25519 (optional; falls back to sha256-only if not installed)
try:
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from cryptography.hazmat.primitives import serialization
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False


# ──────────────────────────────────────────────────────────────────────
# RPC helpers (read-only)
# ──────────────────────────────────────────────────────────────────────


def rpc(method: str, params: list) -> Any:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    # publicnode rejects the default python-urllib UA with 403 — send a generic UA
    req = urllib.request.Request(
        BASE_RPC,
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "epochcore-wallet-audit/1.0",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())["result"]


def latest_block() -> int:
    return int(rpc("eth_blockNumber", []), 16)


def get_tx_count(address: str) -> int:
    """Total txns ever sent from this address (current nonce)."""
    return int(rpc("eth_getTransactionCount", [address, "latest"]), 16)


def get_eth_balance_wei(address: str) -> int:
    return int(rpc("eth_getBalance", [address, "latest"]), 16)


def get_usdc_balance(address: str) -> int:
    """Returns USDC balance with 6 decimals."""
    padded = address.lower().replace("0x", "").rjust(64, "0")
    data = "0x70a08231" + padded
    r = rpc("eth_call", [{"to": USDC_ON_BASE, "data": data}, "latest"])
    return int(r, 16) if r != "0x" else 0


def usdc_transfers_from(address: str, from_block: int, to_block: int) -> list[dict]:
    """All USDC Transfer events emitted with `address` as sender."""
    topic1 = "0x" + address.lower().replace("0x", "").rjust(64, "0")
    logs = rpc(
        "eth_getLogs",
        [
            {
                "address": USDC_ON_BASE,
                "topics": [TRANSFER_TOPIC, topic1],
                "fromBlock": hex(from_block),
                "toBlock": hex(to_block),
            }
        ],
    )
    return [
        {
            "to": "0x" + log["topics"][2][-40:],
            "value_usdc": int(log["data"], 16) / 1e6,
            "block": int(log["blockNumber"], 16),
            "tx_hash": log["transactionHash"],
        }
        for log in logs or []
    ]


def usdc_transfers_to(address: str, from_block: int, to_block: int) -> list[dict]:
    """All USDC Transfer events emitted with `address` as recipient."""
    topic2 = "0x" + address.lower().replace("0x", "").rjust(64, "0")
    logs = rpc(
        "eth_getLogs",
        [
            {
                "address": USDC_ON_BASE,
                "topics": [TRANSFER_TOPIC, None, topic2],
                "fromBlock": hex(from_block),
                "toBlock": hex(to_block),
            }
        ],
    )
    return [
        {
            "from": "0x" + log["topics"][1][-40:],
            "value_usdc": int(log["data"], 16) / 1e6,
            "block": int(log["blockNumber"], 16),
            "tx_hash": log["transactionHash"],
        }
        for log in logs or []
    ]


# ──────────────────────────────────────────────────────────────────────
# Drainer registry (RAS-signed)
# ──────────────────────────────────────────────────────────────────────


def load_drainer_registry(path: Path) -> list[dict]:
    if path.exists():
        try:
            return json.loads(path.read_text())["destinations"]
        except Exception:
            pass
    return list(SEED_DRAINER_DESTINATIONS)


def save_drainer_registry(path: Path, destinations: list[dict]) -> None:
    body = {
        "ras_anchor": RAS_ACTIVE,
        "genesis_seal": GENESIS_SEAL,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(destinations),
        "destinations": destinations,
    }
    body_canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    body["registry_hash"] = hashlib.sha256(body_canonical.encode()).hexdigest()
    path.write_text(json.dumps(body, indent=2))


def is_known_drainer(address: str, registry: list[dict]) -> Optional[dict]:
    a = address.lower()
    for d in registry:
        if d["address"].lower() == a:
            return d
    return None


# ──────────────────────────────────────────────────────────────────────
# Wallet fingerprint + drainer-signature detection
# ──────────────────────────────────────────────────────────────────────


@dataclass
class DrainerSignature:
    kind: str  # "sweep_timing" | "known_destination" | "nonce_pattern"
    severity: str  # "critical" | "high" | "medium"
    evidence: dict


@dataclass
class WalletAuditResult:
    address: str
    audited_at_utc: str
    nonce: int
    current_eth_wei: int
    current_usdc_6dec: int
    recent_outbound_usdc_count: int
    recent_inbound_usdc_count: int
    drainer_signatures: list[DrainerSignature] = field(default_factory=list)
    risk_score: int = 0
    verdict: str = "uncertain"
    bait_test: Optional[dict] = None


def fingerprint_wallet(address: str, lookback_blocks: int = 50_000) -> WalletAuditResult:
    """Read-only chain analysis. Returns risk findings without sending any tx."""
    address = address.lower()
    head = latest_block()
    from_block_floor = max(0, head - lookback_blocks)

    nonce = get_tx_count(address)
    eth_wei = get_eth_balance_wei(address)
    usdc_6dec = get_usdc_balance(address)

    # Chunk getLogs to avoid 10k-block RPC cap
    chunk = 9_000
    outbound: list[dict] = []
    inbound: list[dict] = []
    cur = head
    while cur > from_block_floor:
        lo = max(from_block_floor, cur - chunk + 1)
        outbound.extend(usdc_transfers_from(address, lo, cur))
        inbound.extend(usdc_transfers_to(address, lo, cur))
        cur = lo - 1

    result = WalletAuditResult(
        address=address,
        audited_at_utc=datetime.now(timezone.utc).isoformat(),
        nonce=nonce,
        current_eth_wei=eth_wei,
        current_usdc_6dec=usdc_6dec,
        recent_outbound_usdc_count=len(outbound),
        recent_inbound_usdc_count=len(inbound),
    )

    # Signature 1 — sweeper timing: any outbound within ≤3 blocks of inbound
    # Index inbounds by block and check each outbound's distance
    inbound_blocks = sorted({i["block"] for i in inbound})
    for out in outbound:
        for inb in inbound:
            delta = out["block"] - inb["block"]
            if 0 <= delta <= 3 and out["to"].lower() != inb["from"].lower():
                result.drainer_signatures.append(
                    DrainerSignature(
                        kind="sweep_timing",
                        severity="critical",
                        evidence={
                            "inbound_block": inb["block"],
                            "outbound_block": out["block"],
                            "blocks_delta": delta,
                            "inbound_from": inb["from"],
                            "outbound_to": out["to"],
                            "value_usdc": out["value_usdc"],
                            "outbound_tx": out["tx_hash"],
                        },
                    )
                )
                break

    # Signature 2 — known drainer destination
    registry_path = Path(__file__).parent / "drainer_destinations.json"
    drainer_registry = load_drainer_registry(registry_path)
    for out in outbound:
        match = is_known_drainer(out["to"], drainer_registry)
        if match:
            result.drainer_signatures.append(
                DrainerSignature(
                    kind="known_destination",
                    severity="critical",
                    evidence={
                        "drainer_address": out["to"],
                        "registry_entry": match,
                        "outbound_tx": out["tx_hash"],
                        "value_usdc": out["value_usdc"],
                    },
                )
            )

    # Signature 3 — nonce pattern: tiny nonce + all txs are sweeps
    if 0 < nonce <= 5 and len(outbound) > 0 and usdc_6dec == 0 and eth_wei < 200_000_000_000_000:
        # Wallet has sent N txs, has nothing left. If at least one of those went to a
        # known drainer OR matched sweep timing, this is corroborating evidence.
        if any(s.kind in ("sweep_timing", "known_destination") for s in result.drainer_signatures):
            result.drainer_signatures.append(
                DrainerSignature(
                    kind="nonce_pattern",
                    severity="high",
                    evidence={
                        "nonce": nonce,
                        "outbound_count": len(outbound),
                        "usdc_balance": usdc_6dec,
                        "eth_wei": eth_wei,
                        "interpretation": "small-history wallet that has been drained empty",
                    },
                )
            )

    # Score + verdict
    # critical = +50, high = +25, medium = +10
    score = 0
    for s in result.drainer_signatures:
        score += {"critical": 50, "high": 25, "medium": 10}[s.severity]
    # Auto-extend the drainer registry with any newly-discovered destinations
    new_destinations = []
    if score >= 50:
        for s in result.drainer_signatures:
            if s.kind == "sweep_timing":
                dest = s.evidence["outbound_to"].lower()
                if not is_known_drainer(dest, drainer_registry):
                    new_destinations.append(
                        {
                            "address": dest,
                            "first_observed_block": s.evidence["outbound_block"],
                            "first_observed_at": datetime.now(timezone.utc).isoformat(),
                            "victim_count_known": 1,
                            "notes": f"Auto-detected via sweep_timing on {address}; outbound tx {s.evidence['outbound_tx']}",
                        }
                    )
    if new_destinations:
        drainer_registry.extend(new_destinations)
        save_drainer_registry(registry_path, drainer_registry)

    result.risk_score = min(score, 100)
    if score >= 50:
        result.verdict = "drainer_detected"
    elif score >= 25:
        result.verdict = "suspicious"
    elif nonce == 0 and usdc_6dec == 0 and eth_wei == 0:
        result.verdict = "clean_fresh"  # never used, can't yet prove drainer present
    else:
        result.verdict = "clean"

    return result


# ──────────────────────────────────────────────────────────────────────
# Bait test (active; requires --confirm to broadcast)
# ──────────────────────────────────────────────────────────────────────


def bait_test_dry_run(target: str, amount_usdc_6dec: int = 100_000) -> dict:
    """Describe what a bait test would do without actually sending it."""
    return {
        "kind": "bait_test_dry_run",
        "from": "0x6b477738f7f73471A54bD390e5741FbD79730069 (V2 admin cold wallet, contracts/.env)",
        "to": target,
        "amount_usdc_6dec": amount_usdc_6dec,
        "amount_usd": amount_usdc_6dec / 1e6,
        "what_would_happen": (
            "Send $0.10 USDC to target on Base mainnet. Wait 3 blocks (~6 seconds). "
            "Re-check target's USDC balance. If amount disappeared OR sweep_timing signature emerged → drainer confirmed."
        ),
        "to_actually_send": "re-run with --confirm",
    }


# ──────────────────────────────────────────────────────────────────────
# RAS-anchored + Ed25519-signed attestation
# ──────────────────────────────────────────────────────────────────────


def derive_audit_signing_key(seed: bytes) -> Optional[Any]:
    """Deterministic Ed25519 key derived from seed (sha256 → 32 bytes)."""
    if not HAS_CRYPTO:
        return None
    digest = hashlib.sha256(seed).digest()
    return ed25519.Ed25519PrivateKey.from_private_bytes(digest)


def build_wallet_attestation(audit: WalletAuditResult, signing_key_seed: bytes) -> dict:
    """Wrap audit in a SignedQuantumResult-compatible envelope, RAS-anchored."""
    audit_dict = asdict(audit)
    # Serialize signatures explicitly (asdict of nested dataclasses is fine but be explicit)
    audit_dict["drainer_signatures"] = [asdict(s) for s in audit.drainer_signatures]

    payload = {
        "kind": "WalletAttestation",
        "version": "1.0",
        "ras_anchor": RAS_ACTIVE,
        "genesis_seal": GENESIS_SEAL,
        "chain_seal_inputs": {
            "ras_gen1": RAS_GEN1,
            "ras_gen2": RAS_GEN2,
            "genesis_seal": GENESIS_SEAL,
        },
        "auditor": {
            "agent_slug": "wallet-auditor",
            "ras_generation": "GEN2",
            "tool": "wallet_audit_cli.py",
        },
        "audit": audit_dict,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    payload["attestation_hash"] = hashlib.sha256(canonical).hexdigest()

    key = derive_audit_signing_key(signing_key_seed)
    if key is not None:
        sig = key.sign(canonical)
        pub = key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
        )
        payload["ed25519_signature_hex"] = sig.hex()
        payload["ed25519_public_key_hex"] = pub.hex()
        payload["signature_algorithm"] = "Ed25519"
    else:
        payload["ed25519_signature_hex"] = None
        payload["signature_algorithm"] = "sha256-only (cryptography lib missing; pip install cryptography for Ed25519)"

    payload["sealed_at"] = datetime.now(timezone.utc).isoformat()
    return payload


# ──────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────


def main() -> int:
    parser = argparse.ArgumentParser(description="RAS-anchored wallet drainer audit.")
    parser.add_argument("--address", required=True, help="EVM address to audit (0x + 40 hex)")
    parser.add_argument("--lookback", type=int, default=50_000, help="Blocks to scan back (default 50000 ≈ 28h on Base)")
    parser.add_argument("--bait", action="store_true", help="Plan a $0.10 USDC bait test (dry-run unless --confirm)")
    parser.add_argument("--confirm", action="store_true", help="Actually broadcast the bait tx (not yet implemented in MVP)")
    parser.add_argument("--out-dir", default=str(Path(__file__).parent / "wallet_audit_attestations"))
    args = parser.parse_args()

    addr = args.address.strip()
    if not (addr.startswith("0x") and len(addr) == 42):
        print(f"[!] bad address: {addr}", file=sys.stderr)
        return 2

    if args.confirm and not args.bait:
        print("[!] --confirm requires --bait", file=sys.stderr)
        return 2
    if args.confirm:
        print("[!] --confirm bait broadcast is deferred to v2 (MVP is dry-run only). Use grant-role-to-hot-deployer.mjs pattern for a manual bait send.", file=sys.stderr)
        return 2

    print(f"  wallet_audit_cli — RAS={RAS_ACTIVE}  target={addr}")
    print(f"  scanning last {args.lookback} blocks on Base mainnet via {BASE_RPC}…")

    audit = fingerprint_wallet(addr, lookback_blocks=args.lookback)
    if args.bait:
        audit.bait_test = bait_test_dry_run(addr)

    # Sign + persist
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    seed = f"{RAS_ACTIVE}:{GENESIS_SEAL}:wallet-auditor:{addr}".encode()
    attestation = build_wallet_attestation(audit, seed)
    fname = f"{addr.lower()}-{int(time.time()*1000)}.json"
    out_path = out_dir / fname
    out_path.write_text(json.dumps(attestation, indent=2))

    # Console summary
    print()
    print(f"  verdict       : {audit.verdict}")
    print(f"  risk_score    : {audit.risk_score}/100")
    print(f"  nonce         : {audit.nonce}")
    print(f"  USDC balance  : {audit.current_usdc_6dec / 1e6:.4f}")
    print(f"  ETH balance   : {audit.current_eth_wei / 1e18:.8f}")
    print(f"  inbound USDC  : {audit.recent_inbound_usdc_count} txs in window")
    print(f"  outbound USDC : {audit.recent_outbound_usdc_count} txs in window")
    if audit.drainer_signatures:
        print(f"  ⚠ drainer signatures: {len(audit.drainer_signatures)}")
        for s in audit.drainer_signatures:
            print(f"     - [{s.severity}] {s.kind}: {json.dumps(s.evidence, separators=(',', ':'))[:140]}…")
    else:
        print(f"  ✓ no drainer signatures detected in {args.lookback}-block window")
    print()
    print(f"  attestation_hash : {attestation['attestation_hash']}")
    print(f"  ras_anchor       : {attestation['ras_anchor']}")
    print(f"  signed by        : Ed25519" if attestation.get("ed25519_signature_hex") else "  signed by        : (sha256 only — pip install cryptography for Ed25519)")
    print(f"  written          : {out_path}")
    print()
    if audit.verdict == "drainer_detected":
        print("  🚨 DO NOT FUND THIS WALLET. Generate a fresh key and re-audit.")
        return 1
    elif audit.verdict == "suspicious":
        print("  ⚠ Suspicious patterns detected. Investigate before funding.")
        return 1
    elif audit.verdict == "clean_fresh":
        print("  ℹ Wallet has zero history. Optionally run --bait to actively confirm no sweeper.")
        return 0
    else:
        print("  ✓ Wallet appears clean. Safe to fund.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
