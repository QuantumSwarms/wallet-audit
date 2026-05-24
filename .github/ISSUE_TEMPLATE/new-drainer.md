---
name: New drainer destination
about: Report a wallet you've observed sweeping victim funds
title: '[DRAINER] 0x...'
labels: drainer-submission
assignees: ''
---

## Drainer destination address

`0x...`

## Chain

- [ ] base-mainnet
- [ ] ethereum-mainnet
- [ ] arbitrum
- [ ] optimism
- [ ] polygon
- [ ] other (specify): ___

## Evidence

**At least ONE on-chain tx hash where this address received funds via a sweep_timing signature (outbound ≤3 blocks after victim's inbound):**

- Tx hash 1: 0x...
- Block: ___
- Victim wallet: 0x...
- Victim's inbound block: ___
- Drainer's outbound block (this tx): ___
- Blocks delta: ___ (must be ≤ 3 to count as sweep_timing)
- Amount swept: ___ USDC / ETH / token

**Optional additional evidence (strengthens submission):**

- Additional victim 1 (different wallet): 0x...
- Additional victim 2: 0x...
- External tag (Etherscan / Basescan / Chainalysis / Scam Sniffer): ___

## How you discovered this

- [ ] My own wallet was drained
- [ ] I was monitoring mempool / block events
- [ ] I was running `wallet_audit_cli.py` and saw a sweep_timing signature with a previously-unknown destination
- [ ] Third-party tagged this address (link below)
- [ ] Other: ___

## Notes (any pattern, vanity prefix, related addresses, modus operandi)

___

## Acceptance criteria

PRs/issues with valid evidence are accepted by default. Reviewers will:
1. Verify the listed tx hash actually shows the sweep_timing pattern on-chain
2. Confirm the victim wallet is independent (not your own test wallet)
3. Append the entry to `drainer_destinations.json` with `victim_count_known += 1`

False positives can be removed via a separate issue with counter-evidence.
