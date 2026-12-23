<pre>
  DIP: XXXX
  Title: Adaptive Block Size Limit
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Consensus (hard fork)
  Created: 2026-12-05
  License: MIT License
</pre>

## Abstract

This DIP replaces Dash's fixed 2,000,000-byte block size limit with an adaptive limit that follows sustained block space demand between a 2,000,000-byte floor and an 8,000,000-byte hard ceiling. It ports Bitcoin Cash's Adaptive Blocksize Limit Algorithm (CHIP-2023-04) scaled to Dash's 2.5-minute blocks, commits its 20-byte state as the first new fields in coinbase payload (`cbTx`) version 5, and activates via the `pqai` EHF deployment (`DEPLOYMENT_PQAI`, bit 16, dashpay/dash#8317).

## Motivation

Post-quantum signatures are roughly 5× to 40× larger than ECDSA signatures, reducing a 2 MB block from ~10,000 payments to ~330–520 payments. Raising the limit to a large fixed constant immediately exposes non-pruning masternodes to full worst-case disk growth before demand exists; keeping 2 MB forces an emergency hard fork when demand arrives. An adaptive limit stays at 2 MB while blocks are small, rises slowly (about 0.85%/day with full blocks from the 2 MB floor and less than 2%/day from any state) only when blocks are persistently more than about a third full, and decays back down (at most 0.38%/day) when demand subsides.

## Activation

This DIP activates with the `pqai` Enhanced Hard Fork deployment (`Consensus::DEPLOYMENT_PQAI`, version bit 16, `useEHF = true`, defined in dashpay/dash#8317).

- Until the rules below are in force, all existing consensus rules, block limits (2,000,000 bytes / 40,000 sigops), and `cbTx` version 4 remain unchanged.
- From the first block for which `DEPLOYMENT_PQAI` is active, the rules below are enforced. They extend `cbTx` version 4, which needs v20 and v24, and `DEPLOYMENT_PQAI` cannot be active before either: masternodes signal it only once v20 is active, and v24 is active from a fixed height below any at which `DEPLOYMENT_PQAI` can activate.

## Coinbase Payload (`cbTx`) Version 5

While the rules are in force (see Activation), the coinbase special transaction payload version MUST be `5`; otherwise version 5 is invalid (`bad-cbtx-version` in both cases). Version 5 appends four little-endian fields **immediately after the version 4 fields** (52 bytes total), and the payload ends there: a payload with fewer or more bytes is invalid (`bad-cbtx-payload`). The first three (20 bytes) are the state of this DIP. The fourth belongs to the DIP *Prunable Signatures for Post-Quantum Spends*, which activates with the same deployment. Later features take version 6.

| Field | Type | Size | Description |
|---|---|---|---|
| `blockSizeControl` | `uint64` | 8 B | `control` state the block was mined under (units of 1/256 byte) |
| `blockSizeBuffer` | `uint64` | 8 B | `buffer` state the block was mined under (units of 1/256 byte) |
| `blockSizeCounted` | `uint32` | 4 B | Sum of serialized sizes of all non-coinbase transactions in this block |
| `merkleRootWitnesses` | `uint256` | 32 B | Merkle root over the wtxids of the block's transactions, as the DIP *Prunable Signatures for Post-Quantum Spends* defines and checks it |

The 80-byte block header does not change. Because `blockSizeCounted` excludes the coinbase transaction and the pre-block `(control, buffer)` state is committed, a mining pool can build its own coinbase around the `getblocktemplate` payload without running the algorithm; a pool that changes the template's transactions sets `blockSizeCounted` to the size of the ones it includes.

## Parameters

| Parameter | Value | Meaning |
|---|---|---|
| `control0` | `256,000,000` (1,000,000 B) | Initial and minimum `control` |
| `buffer0` | `256,000,000` (1,000,000 B) | Initial and minimum `buffer` |
| `zeta` | `192 / 128` (`1.5`) | Demand amplification factor |
| `gammaReciprocal` | `151,752` | Control responsiveness (CHIP `37,938 × 4` for 2.5-min blocks) |
| `thetaReciprocal` | `151,752` | Buffer decay half-life (~183 days) |
| `delta` | `10` | Buffer-to-control growth ratio |
| `ceiling` | `2,048,000,000` (8,000,000 B) | Hard cap on `control + buffer` |

*Note on units:* `control` and `buffer` are stored in 1/256-byte fixed point so integer division does not round small updates to zero at Dash's 2 MB floor. Because ABLA is homogeneous, this is identical to CHIP-2023-04 run at 256× scale.

## State Transition Algorithm

Given a parent block's `(control, buffer, counted)` (with `counted` in bytes), the state for the next block is computed in unsigned 64-bit integer arithmetic, rounding down. With `control + buffer <= ceiling`, the largest intermediate value, `((192 * buffer) / 128) * toAdd`, is at most `2.25 × ceiling²`, which is below `2^64` for every ceiling up to 8,000,000 bytes, so no wider type is needed:

```text
x          = min(counted * 256, control + buffer)
amplified  = (192 * x) / 128
decay      = buffer / thetaReciprocal

if amplified > control:
    toAdd    = amplified - control
    bytesMax = (192 * (control + buffer)) / 128 - control
    scaling  = ((192 * buffer) / 128) * toAdd / bytesMax
    control' = control + (toAdd - scaling) / gammaReciprocal
    buffer'  = buffer - decay + (control' - control) * delta
else:
    control' = max(control - (control - amplified) / gammaReciprocal, control0)
    buffer'  = buffer - decay

control' = min(control', ceiling - buffer0)
buffer'  = min(max(buffer', buffer0), ceiling - control')
```

The block size limit in bytes for a block with state `(control, buffer)` is:

```text
limit = (control + buffer) / 256
```

Clipping `control + buffer <= ceiling` inside the state ensures the limit begins decaying immediately when demand drops from the ceiling.

- **Max rise:** about +0.85%/day from the 2 MB floor and less than +2%/day from any state (~1.77%/day near the ceiling with an empty buffer; 2 MB → 4 MB in 123 days; 2 MB → 8 MB in 361 days of full blocks).
- **Max fall:** −0.38%/day (returns to 2 MB in ~1–1.4 years of empty blocks).

## Consensus Rules

For every block at height `h` with parent `P` for which the rules are in force (see Activation):

1. **Expected state:** If the rules were not in force for `P` (its `cbTx` version is below 5), `expected = (control0, buffer0)`. Otherwise `expected = NextState(P.blockSizeControl, P.blockSizeBuffer, P.blockSizeCounted)`.
2. **State match:** `cbTx.blockSizeControl == expected.control` and `cbTx.blockSizeBuffer == expected.buffer` (else `bad-cbtx-blocksize-state`).
3. **Counted size:** `cbTx.blockSizeCounted` equals the sum of serialized byte sizes of transactions `1..n` (excluding the coinbase; else `bad-cbtx-blocksize-counted`).
4. **Block size:** Serialized block size (including coinbase) ≤ `limit(expected)` (else `bad-blk-length`).
5. **Sigops:** Block signature operations ≤ `limit(expected) / 50` (else `bad-blk-sigops`).

Per-transaction limits (100,000 bytes per transaction, a consensus rule since DIP0001, and 10,000 bytes of special transaction payload) are unchanged.

### Early Validation (Before Connection)

While the rules are not in force (when judged from a connected parent), blocks arriving over P2P are bounded by 2,000,000 bytes and 40,000 sigops. Once they are in force, or where a node cannot tell yet because it lacks the masternode signals up to the parent (as for a block that arrives before its parent is connected), arrival validation bounds blocks by `ceiling` and `ceiling / 50` as a DoS cap, and exact rules 1–5 are enforced at connection (`ConnectBlock`).

### With Witnesses

The witness rules of the DIP *Prunable Signatures for Post-Quantum Spends* activate with the same deployment, so every size in this DIP is a virtual size, `vsize = ceil(weight / 16)` as that DIP defines it: rule 4 bounds the block's virtual size by `limit(expected)` (`S` in that DIP), and `blockSizeCounted` (rule 3) is the sum of the virtual sizes of transactions `1..n`. The state transition, the parameters and the ceiling are unchanged and are read in virtual bytes. The virtual size of a transaction without a witness, and of a block without witnesses, equals its serialized size. A block is sent and stored without its witnesses, so its serialized size stays within `limit(expected)` under the witness rules as well.

## Compatibility

- **Hard fork:** nodes without this DIP reject the first block mined under it (`cbTx` version 5) and every block above 2,000,000 bytes.
- **P2P message limit:** a block at the ceiling has to fit one P2P message. Dash Core raises `MAX_PROTOCOL_MESSAGE_LENGTH` from `3 MiB` to `9 MiB` (the 8 MB ceiling plus framing margin, as `3 MiB` was for 2 MB) on every network, independently of this deployment.
- **Compact blocks (BIP 152):** Blocks with >65,535 transactions are announced by header and served as full blocks rather than compact blocks.
- **Partial Merkle trees (`CPartialMerkleTree`):** Max transaction bound scales to `ceiling / 60`.
- **Block files (`blk*.dat`):** The bound on a record read back from disk scales from 2 MB to `ceiling`.
- **Mining & RPC:** Default `-blockmaxsize` tracks `limit - 1000` (explicit operator `-blockmaxsize` stays respected, clamped to `limit - 1000`). `getblocktemplate` reports `sizelimit` and `sigoplimit` for the next block.
- **Ecosystem parsers:** `rust-dashcore`/Platform, `dashj`, DashSync, `dashcore-lib`, and explorers must parse `cbTx` v5 and raise any hardcoded `2 MB / 60` Merkle proof bounds to `ceiling / 60`.

## Security & Fee Dependency

- **Spam resistance:** Because an adaptive limit removes hard congestion fees during slow growth, mainnet activation **assumes a relay fee floor** (e.g., dashpay/dash#8303's 100 duffs/byte) so filling blocks is economically costly (~212k DASH to push to 4 MB, ~1.03M DASH to push to 8 MB).
- **Miner manipulation:** While other blocks are nearly empty, a miner with <20% hash rate cannot move the limit; 50% hash rate plateaus around ~3.5 MB.

### What the 8 MB ceiling implies

**InstantSend.** At the rate of payments that fills an 8 MB block (35,200 one-input payments per 2.5 minutes, about 235 a second), InstantSend falls behind today: on a 16-masternode devnet with mainnet's `SPORK_21_QUORUM_ALL_CONNECTED` setting, 80% to 93% of the payments were locked within 7.5 minutes, the same with and without this DIP, while every payment was locked at the rate of a 6 MB block. The limit cannot reach the ceiling before about 361 days of full blocks at the parameters above, and batched verification of recovered signatures and InstantSend locks has to close that gap before it does.

**The witness discount.** Under the DIP *Prunable Signatures for Post-Quantum Spends* a block is sent and stored without the witnesses of its transactions, so a block stays within `limit` bytes, 8,000,000 at the ceiling, and neither the P2P message limit (`9 MiB`, 9,437,184 bytes) nor `submitblock`'s body limit (32 MiB of hex, 16,777,216 bytes of block) has to rise. The witnesses of a block are fetched apart, in messages of at most 4,000,000 bytes, by the nodes that check them. They come to less than `16 × limit` bytes: 32,000,000 at the 2 MB floor and 128,000,000 at the ceiling. Sizes are then counted in virtual bytes ("With Witnesses" above), so a witness byte counts a sixteenth towards the limit.

## Test Vectors

Reference vectors live in `src/test/data/blocksize_vectors.json`, one step per line: six cases with ceilings of 8,000,000 bytes, 610 single steps and more than two million steps in chained runs. The algorithm matched Bitcoin Cash Node v28.0.1's `abla.cpp`, with sizes scaled by 256, over 1,172,960 steps (every sequence below the ceiling), and an independent model written from v28.0.1 matched this implementation over 1,000,097 random steps.

Sample single steps from `(256000000, 256000000)`:

| `counted` (bytes) | `control'` | `buffer'` | `limit'` (bytes) |
|---:|---:|---:|---:|
| `0` | `256000000` | `256000000` | `2,000,000` |
| `1,000,000` | `256000210` | `256000414` | `2,000,002` |
| `2,000,000` | `256000843` | `256006744` | `2,000,029` |

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
