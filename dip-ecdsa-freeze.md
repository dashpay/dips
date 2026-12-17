<pre>
  DIP: XXXX
  Title: Freeze of Large ECDSA-Only Coins
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Consensus (soft fork)
  Created: 2026-12-17
  License: MIT License
</pre>


## Abstract

This DIP, which is in planning, adds a deployment that freezes large coins that only ECDSA
protects. Once the deployment `ecdsa_freeze` is active, an input that spends an output of more
than 100 DASH is invalid if its scripts checked an ECDSA signature and no post-quantum one.
Nothing happens to existing coins before that deployment activates, and the release that defines
it does not activate it. This DIP depends on "Post-Quantum Outputs" (dashpay/dips#202): the
output type of that DIP is the place such coins can move to, and its leaf signature opcodes are
the post-quantum signature checks of this DIP.

## Motivation

Every Dash coin is controlled by a secp256k1 key. If discrete logarithms on secp256k1 become
computable, coins whose public key is on chain can be taken at any time, and other coins while
their spend waits in the mempool. Nobody can tell from outside how close that is. "Post-Quantum
Outputs" (dashpay/dips#202) gives such coins a place to move to, available from activation and
optional. This DIP is a separate decision: a freeze of large coins that rest on ECDSA alone,
defined now and left unscheduled, so that a later release can schedule it on nodes that follow a
signal before any release has masternodes signal it. A freeze limited to coins above 100 DASH keeps
small payments working with every existing wallet while making a large theft impossible.

## Deployment of the freeze

The freeze is the deployment `ecdsa_freeze` (`Consensus::DEPLOYMENT_ECDSA_FREEZE`), EHF
(DIP-0023), version bit 18, no timeout:

| Network | Start | Window | Threshold start / minimum | Falloff |
|---|---|---|---|---|
| Mainnet | not scheduled; set by a later release | 4032 | 3226 / 2420 | 5 |
| Testnet | not scheduled; set by a later release | 100 | 80 / 60 | 5 |
| Devnets | 0 | 120 | 96 / 72 | 5 |
| Regtest | 0 | 250 | 200 / 150 | 5 |

**Follow-only.** The release that defines the deployment does not schedule it on mainnet or
testnet, and its masternodes sign no EHF signal for it: a node of that release never activates the
freeze, whatever is signalled. A later release that gives the deployment a start time follows the
signal without originating it: its masternodes sign no EHF signal either, but its nodes count a
signal that a still later release mines, and that release activates the freeze on every node of
both. Tests and devnets activate it by miner signalling instead (`-vbparams` with EHF off).

**After `pqai2`.** `pqai2` is the deployment with which post-quantum outputs activate
("Post-Quantum Outputs", dashpay/dips#202); where this DIP says that `pqai2` is active for a
block, it means, as that DIP does, that `pqai2` is in force for it.
The deployment counts signals whatever the state of `pqai2`, but the freeze
applies to a block only where `pqai2` is active for that block as well: without post-quantum
outputs a frozen coin would have nowhere to go. In the same way **the freeze is locked in** for a
block where `ecdsa_freeze` and `pqai2` are each locked in or active for it; this DIP calls that the
lock-in of the freeze, as distinct from the lock-in of `ecdsa_freeze` alone. A chain on which
`ecdsa_freeze` became active first is locked in from the lock-in of `pqai2` and frozen from its
activation, so in either order the lock-in of the freeze comes at least one window before the
freeze.

**Timing.** Each deployment is locked in for at least one window before it is active: about seven
days on mainnet, 100 blocks on testnet. The lock-in of the freeze already changes what masternodes
and wallets do (below); consensus changes at activation. Post-quantum outputs are standard only
from the block for which `pqai2` is active, which can come after the lock-in of the freeze.

The freeze, taken alone, is a soft fork.

## The freeze

From the first block in which `ecdsa_freeze` is active, an input is invalid if both hold:

- the output it spends is worth **more than 100 DASH** (`value > 100 × 10^8` duffs);
- its scripts **verified at least one ECDSA signature and no post-quantum signature**.

The rule is per input: the other inputs of the transaction do not help an input that is frozen,
and the values of several inputs are not added up. It holds for every output type, whatever its
creation height. Which checks count, across the whole evaluation of the input (redeem script and
leaf script included), a successful check only:

| Script | Counts as |
|---|---|
| P2PK, P2PKH | ECDSA, one per successful `CHECKSIG`/`CHECKSIGVERIFY` |
| bare and P2SH multisig | ECDSA, one per signature that matches a key in `CHECKMULTISIG(VERIFY)` |
| `CHECKDATASIG(VERIFY)` | ECDSA |
| leaf `OP_CHECKSIG(VERIFY)` | ECDSA |
| leaf `OP_CHECKMLDSA65SIG(VERIFY)`, `OP_CHECKSLHDSA128SSIG(VERIFY)` | post-quantum |

So an input that checks no signature (a hash lock, a time lock alone, a leaf that succeeds by an
`OP_SUCCESSx`) is not frozen: ECDSA never protected it. Neither is a hybrid leaf that checks an ECDSA and a post-quantum signature. A check
with an empty signature that pushes false does not count. A signature that matches its key in
`CHECKMULTISIG` counts, also where the opcode then pushes false because another signature does not.

From the freeze, the ECDSA leaf of an output with a leaf for each key ("Hybrids" in
dashpay/dips#202) no longer spends more than 100 DASH.

Dash Core reports a frozen input as
`mandatory-script-verify-flag-failed (Input of more than 100 DASH rests on ECDSA alone)`.

**Exemption of masternode collaterals.** Where the masternode keys DIP ("Post-Quantum Masternode
Keys and the Predefined Withdrawal Address", dashpay/dips#200) is active, an input that spends a
collateral whose predefined withdrawal address is in force at the block is not frozen. That DIP
already makes such a spend pay the whole collateral to the withdrawal address, so whoever can
forge the collateral key's signature can only return the collateral to its owner. A collateral
without an address in force is frozen like any other coin above 100 DASH. Whether the address is
in force is judged as that DIP judges it, by the masternode list of the block before; a
reorganisation to below the height from which it binds takes the exemption away.

**Mempool.** A node records, for each transaction it accepts, which of its inputs above 100 DASH
rest on ECDSA alone. At the activation, and after a reorganisation, it removes the transactions
with such an input that the freeze does not exempt, and every transaction that spends from one.

## Provider transactions

From the first block in which `ecdsa_freeze` is active, a provider transaction needs a
post-quantum authorising signature. Where the masternode keys DIP is active:

- `ProUpServTx` and `ProUpRevTx` are valid only for a masternode that has registered its operator
  lattice key, and are signed with it; otherwise `bad-protx-bls-retired`. The same holds from the
  switch to BLS24-509 quorums, if that comes first.
- `ProUpRegTx` is valid only for a masternode that has registered its owner lattice key, and is
  signed with it; otherwise `bad-protx-ecdsa-retired`.
- The key-registration transaction is valid only if the owner's lattice key authorises it.
  Authorisation by the ECDSA owner key or the BLS operator key gives `bad-protx-pq-auth-retired`.
- The shared-masternode transactions, a shared registration that brings its collateral among
  them (its share owners join by ECDSA signatures, and only a dissolution they sign so would spend
  it), registrations with external collateral, and every other provider transaction that an ECDSA
  key authorises are invalid (`bad-protx-ecdsa-retired`).

BLS24-509 keys never sign provider transactions. Without that DIP no lattice key exists, and every
provider transaction that an ECDSA or BLS key authorises is invalid. The reject reasons keep the
names of an earlier draft.

Asset unlocks, masternode hard-fork signals, quorum commitments and superblocks are not affected.

## InstantSend

**From the lock-in of the freeze, masternodes sign no lock for a transaction in the mempool that
the freeze makes invalid**, nor for one that spends from such a transaction there. This holds for
the lock itself also where its inputs were signed for before the lock-in. Such a transaction is
valid until the activation, so a miner takes it after the usual wait for a lock, and ChainLocks
do not stall. A transaction that is already in a block is locked as before, after the fact. One
that was refused a lock and is still in the mempool after a reorganisation to below the lock-in is
not offered for a lock again; it is locked once it is mined.

A lock signed before the lock-in of the freeze binds as any lock does and is never forgotten. Its
transaction stays valid for at least the whole lock-in window, so a locked payment is normally
mined within blocks. In the remaining case, a locked transaction that no block takes for more
than a window, the lock holds the transaction's other inputs, which belong to its signer; its
frozen input could not move anyway. Every node treats the lock alike, so this costs no consensus.

InstantSend locks keep the format of version 1; this DIP defines no lock epoch.

## Relay policy and wallet

- A spend that the freeze makes invalid does not get the relaying peer punished: it was valid
  one block earlier.
- There is no relay rule against creating an output that the freeze will freeze. Other software
  may create one; it simply freezes.
- **From the lock-in of the freeze**, the wallet makes no output of more than 100 DASH whose spend
  rests on ECDSA alone (P2PKH, P2PK, bare multisig, P2SH), change included. Every RPC that builds
  a transaction, `sendall` included, returns an error instead.
- **Until `pqai2` is active for the next block**, post-quantum outputs are not standard. Change of
  100 DASH or less may then go to an ordinary address. Where no change of that kind is possible, the
  wallet returns an error that says so instead of making a transaction that relay refuses.
- **From the activation**, it does not offer coins that the freeze freezes for a payment and lists
  them as not spendable, and it puts aside the payments it sent that the freeze makes invalid.
- **From the activation**, a masternode collateral that the freeze exempts is offered only where it
  is chosen, and the wallet builds no transaction that does not pay all of it to its withdrawal
  address. From the lock-in of the freeze it prepares no shared registration.
- The two-leaf address of type 4 ("Wallet keys" in dashpay/dips#202) is spent through its
  ML-DSA-65 leaf from the lock-in of the freeze.
- `getpqinfo` (dashpay/dips#202) reports `ecdsa_freeze` with `locked_in` (the lock-in of the
  freeze), `active` and the `threshold` of 100 DASH.

## Masternode payouts

Where the chain parameter `PQMasternodePayoutsWithFreeze` is set, a masternode's payout and
collateral scripts may be post-quantum outputs also from the first block for which the freeze is
locked in and `pqai2` is active, so that owners can move in time. "Post-Quantum Outputs"
(dashpay/dips#202) opens them from `PQMasternodePayoutHeight` alone, which is unset on mainnet
and testnet. `PQMasternodePayoutsWithFreeze` is set on every network. So Dash Platform must parse
post-quantum payout and withdrawal scripts before `ecdsa_freeze` is scheduled there: otherwise
masternodes could be paid, and withdraw their collateral, only to outputs that the freeze freezes.

## Removed from earlier drafts

Earlier drafts of this DIP retired ECDSA-only spending of every amount a grace period after a
"tripwire proof": a spend, in a block, of an output of a secp256k1 key with no known private key.
The tripwire key, the proof and its bounty, the grace period, the retirement epoch and era of
InstantSend locks, and the suspension of asset unlocks, hard-fork signals, quorum commitments and
superblocks are not part of this DIP any more. A freeze that the network signals replaces them.

## Compatibility

- Nodes: soft fork at `ecdsa_freeze`, which the release that defines it never activates and a
  later release that schedules it follows without signalling. Until the freeze activates nothing
  changes for existing outputs.
- Light clients and explorers: from the freeze, should not show a large ECDSA-only coin as
  spendable.
- Dash Platform: masternode payouts to post-quantum outputs open on mainnet and testnet also when
  the freeze is locked in, which is therefore scheduled only after Platform parses them.
- InstantSend: unchanged until the lock-in of the freeze; see above.

## Open issues

- A shared masternode registered before the freeze activates keeps its collateral at the shared
  collateral script, which only a dissolution spends, and the freeze refuses the dissolution: the
  collateral stays where it is. A dissolution that the freeze accepts is in planning.

## Test vectors

The freeze, for an input whose scripts succeed once the freeze is active (the unit tests of
`src/test/pq_script_tests.cpp` and `src/test/pq_chain_tests.cpp` and `test/functional/feature_ecdsa_freeze.py`
check them):

| Spent output | Value | Signatures checked | Frozen |
|---|---|---|---|
| P2PKH | 100.00000000 | ECDSA | no |
| P2PKH | 100.00000001 | ECDSA | yes |
| P2PKH 100.00000001 and P2PKH 100.00000000 in one transaction | | ECDSA, ECDSA | the first input; the transaction is invalid |
| P2PK, bare 1-of-1 multisig, P2SH 1-of-1 multisig | 150 | ECDSA | yes |
| P2SH of `OP_TRUE` | 150 | none | no |
| leaf `<ecdsa key> OP_CHECKSIGVERIFY <ML-DSA-65 key> OP_CHECKMLDSA65SIG` | 150 | ECDSA and post-quantum | no |
| leaf with a secp256k1 key alone | 150 | ECDSA | yes |
| leaf with `OP_CHECKMLDSA65SIG` or `OP_CHECKSLHDSA128SSIG` | 150 | post-quantum | no |
| leaf `<ecdsa key> OP_CHECKSIGVERIFY OP_SUCCESS192` (`0xc0`) | 150 | none (the leaf does not run) | no |
| leaf `<key> OP_CHECKSIG OP_NOT` with an empty signature | 150 | none (a failed check) | no |
| collateral with a withdrawal address in force (dashpay/dips#200) | 1000 | ECDSA | no |

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
