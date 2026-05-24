# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] — 2026-05-22

Initial public release.

### Added
- `wallet_audit_cli.py` — single-file Python CLI that audits any EVM address on Base mainnet for drainer signatures
- Three detection signatures:
  - `sweep_timing` — outbound tx ≤3 blocks after inbound from a different sender (auto-sweeper bot reaction window)
  - `known_destination` — outbound to an address in the community drainer registry
  - `nonce_pattern` — small-history wallet drained empty (corroborating evidence when paired with the above)
- `drainer_destinations.json` — community-maintained drainer registry, seeded with 2 addresses observed in the wild on 2026-05-21
- RAS-anchored `WalletAttestation` output — every audit produces an Ed25519-signed JSON artifact anchored to `RAS_GEN2 = 40668c787c463ca5`
- Bait test scaffolding (dry-run only in MVP; v0.2 will broadcast)
- Apache 2.0 license for code, CC-BY-SA 4.0 license for the registry
- GitHub Actions test workflow that audits a known-drained address and a known-clean address on every PR
- Issue templates + CONTRIBUTING for community drainer registry PRs

### Background
This project exists because on 2026-05-21, $12 USDC was lost to an auto-sweeper attack on a freshly-provisioned hot wallet (`0x0Ccb7002…` on Base mainnet). The drainer moved funds to `0xf111122404…` 1 block (~2s) after the victim's inbound tx. The detection tool was built immediately after to ensure the lesson cost $12 once, not $12 million repeatedly across the industry.

### Known limitations
- Base mainnet only in MVP. v0.2 will add ethereum-mainnet, arbitrum, optimism, polygon.
- Bait test is dry-run only (prints what would happen). v0.2 will broadcast.
- Drainer registry has only 2 entries at launch. Community contributions welcome.
- Sweeper bots that use a delay >3 blocks will evade `sweep_timing`. v0.2 will add adaptive thresholds.

### Roadmap (not commitments)
- v0.2: multi-chain support, active bait broadcast, adaptive sweep_timing threshold
- v0.3: pip-installable from PyPI (`pip install epochcore-wallet-audit`)
- v0.4: Premium SaaS at `wallet-audit.epochcoreqcs.com` with RAS-signed attestations + real-time API
- v1.0: 100+ verified drainers in registry, community-driven release
