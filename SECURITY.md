# Security Policy

## Responsible disclosure

If you discover a vulnerability that could allow a drainer to silently bypass detection — e.g., a tx pattern that should trigger `sweep_timing` but doesn't, or a way to forge a `WalletAttestation` Ed25519 signature — please:

1. **DO NOT open a public GitHub issue.**
2. Email `security@epochcoreqcs.com` with:
   - A clear description of the issue
   - Reproduction steps (sample addresses / tx hashes)
   - Your suggested mitigation if you have one
3. We aim to acknowledge within 72 hours and patch within 14 days for critical issues.

## What counts as a vulnerability

- Detection bypass: a drainer signature that should fire but doesn't
- False-positive amplification: a way for an attacker to add their victims' addresses to the drainer registry (poisoning the public good)
- Ed25519 signature forgery on `WalletAttestation` output
- Integer overflow / underflow in scoring (cause auto-pass for a wallet that should fail)

## What does NOT count

- "This wallet shouldn't be flagged" without on-chain evidence — open a public issue
- "I want a different threshold" — open a public discussion
- Rate-limit complaints against public Base RPC — use a paid RPC

## Coordinated disclosure with other projects

If you find a drainer that's hit multiple operators, please also:

- Tag the address on Etherscan/Basescan
- Submit to Scam Sniffer / similar registries
- Submit a PR to our `drainer_destinations.json` so it's also captured here

The goal is maximum signal-amplification, not exclusive disclosure to us.

## Bug bounty

We do not currently offer a paid bug bounty. We will publicly credit reporters (with permission) in the changelog. If you operate a wallet that lost funds because of a detection bypass we patched, contact us — we may reimburse on a case-by-case basis.
