# Contributing to wallet-audit

Thanks for helping make EVM wallet ops safer for everyone.

## Adding a new drainer destination

The most valuable contribution: PR a new entry to `drainer_destinations.json`.

### Required evidence

1. **At least one on-chain tx hash** showing the drainer received funds within ≤3 blocks of a victim wallet's incoming tx (sweep_timing signature).
2. **At least one independent victim** — the drained wallet must not be your own test wallet. Multi-victim drainers are higher confidence and ranked higher in the registry.
3. Optional but encouraged: a link to an external tag (Etherscan/Basescan/Chainalysis/Scam Sniffer) for additional confirmation.

### PR format

Open a PR that:

- Appends a new object to `destinations` in `drainer_destinations.json`
- Increments the `count` field
- Updates `updated_at` to the current UTC timestamp
- Schema for each entry:

```json
{
  "address": "0x...",
  "chain": "base-mainnet",
  "first_observed_block": 12345678,
  "first_observed_at": "2026-05-22T00:00:00Z",
  "victim_count_known": 1,
  "evidence_tx_hashes": ["0x..."],
  "notes": "what was the sweep pattern, vanity prefix, related addresses..."
}
```

The CI workflow validates schema on every PR. Reviewers verify the evidence on-chain.

### What gets accepted

We are NOT gatekeepers — we are signal-amplification. PRs with valid evidence are accepted by default. We rely on the community to:

- Flag false positives via a separate issue
- Add `victim_count_known` updates when more victims are observed
- Submit related sweeper addresses (drainers often operate in clusters)

### What we WON'T accept

- Addresses with no on-chain sweep_timing evidence
- Addresses with only ONE victim that's your own test wallet
- Allegations without tx hashes
- "Someone told me this was bad" entries without independently verifiable on-chain data

## Improving the detection algorithm

If you find a drainer pattern that escapes current detection, open an issue with:

1. The wallet address that was drained
2. The full tx trace from inbound → outbound
3. Why none of the current signatures fired
4. Proposed new signature (algorithmic description, not necessarily code)

## Code contributions

Standard PR flow. Apache 2.0 contributor license assumed.

```bash
git clone https://github.com/QuantumSwarms/wallet-audit.git
cd wallet-audit
pip install -e .[dev]
ruff check wallet_audit_cli.py
pytest  # (when test suite is added)
```

## Security disclosure

If you find a bug that could be exploited to silently bypass detection (e.g., a way for a drainer to evade sweep_timing), please email `security@epochcoreqcs.com` instead of opening a public issue. See [SECURITY.md](SECURITY.md).
