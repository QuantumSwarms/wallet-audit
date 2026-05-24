# wallet-audit

> **Pre-flight drainer detection for any EVM wallet. Born from a real $12 attack.**

Send funds to a fresh address. The address has an automated sweeper bot watching it. Within 1 block (~2 seconds), your funds are gone. You see the balance go from "transfer confirmed" to "0" before you finish reading the confirmation modal.

This tool would have caught it.

```
$ wallet-audit --address 0x0Ccb7002456B6B73Df6b635466d66024456356e8

  wallet_audit_cli — RAS=40668c787c463ca5  target=0x0Ccb7002…
  scanning last 50000 blocks on Base mainnet…

  verdict       : drainer_detected
  risk_score    : 100/100
  nonce         : 2
  USDC balance  : 0.0000
  ETH balance   : 0.00009965
  inbound USDC  : 1 txs in window
  outbound USDC : 2 txs in window
  ⚠ drainer signatures: 4
     - [critical] sweep_timing: outbound block 1 after inbound, value 12.00 USDC, to 0xf111122404…
     - [critical] known_destination: 0xf111122404b8c2fc01dff89c65d3104fbb608008
     - [critical] known_destination: 0xf111aa7a825029f4785117449e558ca3da148008
     - [high]     nonce_pattern: small-history wallet that has been drained empty

  🚨 DO NOT FUND THIS WALLET. Generate a fresh key and re-audit.
```

## What it detects

| Signature | What it catches | How |
|---|---|---|
| **sweep_timing** | Automated sweeper bots | Any outbound tx ≤3 blocks after an inbound from a different sender — the bot's reaction window |
| **known_destination** | Repeat drainer aggregators | Outbound to a [community-maintained registry](drainer_destinations.json) of known sweeper destinations |
| **nonce_pattern** | Throwaway wallets drained empty | Small total tx count + zero balance + corroborating drainer evidence |

Each detection scores 50/25/10. ≥50 total = `drainer_detected`.

## Install

```bash
# From source (today)
git clone https://github.com/QuantumSwarms/wallet-audit.git
cd wallet-audit
pip install -r requirements.txt    # only needs `cryptography` for Ed25519
python wallet_audit_cli.py --address 0x...

# From PyPI (coming soon)
pip install epochcore-wallet-audit
wallet-audit --address 0x...
```

Pure Python stdlib + optional `cryptography` library. No API keys needed. Reads public Base RPC.

## Use cases

- **Before sending funds to ANY hot wallet** — fresh key, exchange withdrawal address, smart contract deployer, anything
- **CI/CD pipeline guardrails** — fail the build if your deploy wallet shows drainer signatures
- **Pre-trade compliance** — audit counterparty wallets before sending OTC
- **Wallet forensics** — investigate a wallet's history before recovering funds from it

## Signed audit attestations

Every audit produces a JSON `WalletAttestation`:

```json
{
  "kind": "WalletAttestation",
  "ras_anchor": "40668c787c463ca5",
  "audit": { "address": "0x...", "verdict": "drainer_detected", "risk_score": 100, ... },
  "attestation_hash": "7872ff8b...",
  "ed25519_signature_hex": "...",
  "ed25519_public_key_hex": "...",
  "sealed_at": "2026-05-22T01:31:42Z"
}
```

These are written to `wallet_audit_attestations/<addr>-<utc_ms>.json` and form a verifiable audit trail. The signing key is deterministically derived from the RAS provenance anchor + the target address, so anyone with the public key can verify a past attestation without trusting the auditor.

For RAS-signed attestations issued by EpochCore (the canonical "EpochCore-audited" stamp), see the premium SaaS at [`wallet-audit.epochcoreqcs.com`](https://wallet-audit.epochcoreqcs.com) (coming soon).

## Contributing

We need your help to grow the drainer registry. If you spot a sweeper bot in the wild, [open an issue](https://github.com/QuantumSwarms/wallet-audit/issues/new?template=new-drainer.md) or submit a PR against `drainer_destinations.json`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the evidence requirements.

## Why this exists

On 2026-05-21, the founder of [EpochCore](https://epochcoreqcs.com) sent $12 USDC to a freshly provisioned hot wallet. The wallet had been compromised before he ever received the key — either generated insecurely or leaked through a public repo. An automated bot drained the funds 1 block (~2 seconds) after they landed.

The loss was small. But the same attack vector hits operators with $1k, $10k, $100k+ wallets every day. This tool exists so the lesson costs $12 once, not $12 million repeatedly.

## License

- **Code** (`wallet_audit_cli.py`, future modules): [Apache 2.0](LICENSE)
- **Drainer registry** (`drainer_destinations.json`): [CC-BY-SA 4.0](LICENSE-REGISTRY)

Different licenses by design — see [LICENSE-REGISTRY](LICENSE-REGISTRY) for the reasoning.

---

Built by [EpochCore Technologies](https://epochcoreqcs.com). RAS provenance chain patent pending.
