<pre>
  DIP: XXXX
  Title: Post-Quantum Masternode Keys and the Predefined Withdrawal Address
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Consensus (hard fork)
  Created: 2026-12-06
  License: MIT License
</pre>

## Abstract

A masternode can register an ML-DSA (FIPS 204) owner key, voting key and operator key, and the
operator's BLS24-509 key, in one new special transaction (`ProUpPqTx`, type 19) or in its
`ProRegTx`. Once an owner lattice key is registered, the ECDSA owner key signs nothing for the
masternode. The owner can give the collateral a **predefined withdrawal address**: from `K`
blocks after it is first set, a spend of the collateral must pay that address its full value.
After a deadline, a masternode without its lattice keys is banned. The rules activate with
`DEPLOYMENT_PQAI` (dashpay/dash#8317).

## Motivation

The keys a masternode answers to today are ECDSA (owner, voting, collateral) and BLS12-381
(operator). An attacker who can compute discrete logarithms can take any of them from its
public form. ML-DSA keys can be registered before that happens, and authority can move to them
while the old keys are still safe. The withdrawal address protects the collateral against the
day its ECDSA key falls: whoever then holds that key can send the coins only to the address
the owner chose in advance.

## Activation

- All rules below apply from the first block in which `DEPLOYMENT_PQAI` (EHF, bit 16) is
  active. Its activation height is called `A`. Before it, type 19 is an unknown type, no
  payload is larger than today, and nothing in this document runs: every InstantSend lock is
  develop's, and a lock of a collateral epoch (below) is dropped unscored, as develop drops it.
  Whether a rule applies is decided by `pqai` being active at the tip, not by its being
  scheduled.
- **Deadline `T = A + D`.** `D` is a chain parameter: 1,000 blocks on regtest, 4,000 on devnets,
  and a placeholder of 24,192 blocks (six weeks) on mainnet and testnet. On mainnet `D` is set
  when pqai's dates are set, so that the deadline lands before the v25.1 switch (`pqai2`).
- **Selection height `S_q = T - L`**, where `L` is the life of the chain's longest-lived quorum
  (`Consensus::Params::PqmnQuorumLifeBlocks`: for each quorum type, the DKG interval times the
  number of intervals a selection stays in use plus two; 3,456 on mainnet, testnet and devnets,
  144 on regtest). `D >= L` on every chain; on a devnet `S_q = A + 544`.
- **`mnauth` grace `G`:** 576 blocks on mainnet and testnet, 48 on devnets and regtest.
- **Withdrawal delay `K`:** 576 blocks on mainnet and testnet, 8 on devnets and regtest.

None of these is an option.

## Keys

| Role | Name | Algorithm | Algorithm id | Public key | Proof / signature |
|---|---|---|---|---|---|
| 1 | `owner` | ML-DSA-87 | 4 | 2,592 B | 4,627 B |
| 2 | `voting` | ML-DSA-44 | 3 | 1,312 B | 2,420 B |
| 3 | `operator` | ML-DSA-65 | 1 | 1,952 B | 3,309 B |
| 4 | `operatorBls24` | BLS24-509, G2 | 5 | 256 B | 64 B (G1) |

- ML-DSA signs in the hedged mode, pure (no pre-hash), with the context `DashPQMN/owner/v1`,
  `DashPQMN/voting/v1` or `DashPQMN/operator/v1`. An ML-DSA key is `KeyGen_internal` of a
  32-byte seed.
- A BLS24-509 key is the library's `KeyGen` of a 32-byte seed (the IETF draft with SHA-384).
  In this specification it signs nothing but its proof of possession. A BLS24-509 key never signs
  a provider transaction: it signs quorums, `mnauth`, governance and CoinJoin only (per the
  BLS24-509 quorums DIP). From the switch to BLS24-509 quorums, or from the retirement of ECDSA,
  whichever comes first, provider transactions are signed with the masternode's lattice keys.
- **Key identifier:** `keyId = SHA256d(algorithmId (1) || CompactSize(len) || publicKey)`.
- **Messages:** `m = SHA256d(purpose (CompactSize string) || chainId (32) || role (1) || body)`.
  `chainId` is the hash of the network's genesis block, or on a devnet the hash of its devnet
  genesis block (block 1), so that two devnets do not share signatures.

| Purpose | `body` | Signed by |
|---|---|---|
| `DashPQMN/pop/v1` | `anchorType (1) || anchor (32) || keyId (32)` | the new key (proof of possession) |
| `DashPQMN/protx/v1` | `txType (2) || proTxHash (32) || sigHash (32)` | the owner or operator lattice key |
| `DashPQMN/vote/v1` | `proTxHash (32) || voteSignatureHash (32)` | the voting key (funding), the operator key (other votes) |
| `DashPQMN/gobject/v1` | `proTxHash (32) || objectSignatureHash (32)` | the operator lattice key |
| `DashPQMN/mnauth/v1` | `proTxHash (32) || mnauthSignHash (32)` | the operator lattice key |

- **Anchors:** type 1 is the masternode's `proTxHash` (in `ProUpPqTx`). Type 2 is
  `SHA256d(keyIDOwner (20) || pubKeyOperator (48, basic scheme) || keyIDVoting (20))` of a
  registration (in `ProRegTx`).
- **Proofs of possession.** An ML-DSA key signs `m_pop`. A BLS24-509 key's proof is
  `sk * H_pop(m_pop)` over the 32 bytes of `m_pop` alone (the frozen form), checked with
  `VerifyPossession(pk, proof, m_pop)`. A key that is the point at infinity is refused.
- The operator lattice key and the BLS24-509 key are each one masternode's at a time
  (`bad-protx-dup-key`). Owner and voting keys may be shared, as `keyIDVoting` may today.

## Masternode state

`CDeterministicMNState` gains one field, `pq`:

| Field | Size | Meaning |
|---|---|---|
| `ownerKeyId`, `votingKeyId`, `operatorKeyId` | 32 each | zero: none |
| `withdrawalScript` | CompactSize + n | empty: no address |
| `classicalAuthHeight` | int32 | last block in which an owner or operator key was set or removed with no lattice key of the masternode signing; -1 never |
| `operatorKeyHeight` | int32 | block that set the current `operatorKeyId`; -1 none |
| `quorumExcluded` | bool | from `S_q`: the masternode lacks a key of its full set |
| `bls24OperatorKey` | CompactSize + 0 or 256 | the key itself (no table) |
| `lockSetHeight` | int32 | `S`: block that first set the withdrawal address; -1 none. A replacement keeps it |

A state whose `pq` is null is stored as today. Otherwise bit 18 (`0x40000`) of the stored
`nVersion` is set and `pq` follows the last field; in a state diff `pq` is the field of mask
bit `0x4000000`, written whole. `withdrawalScript` and `lockSetHeight` are both set or both
unset; a state that has one without the other is refused when read. The ML-DSA public keys are
kept in a table by identifier and travel in the snapshot section. The full set is owner, voting
and operator, or operator alone for a shared masternode. Role 4 is not part of it.

## Transactions

**`CPqKeyEntry`:** `role (1) || pubKey (CompactSize + n) || pop (CompactSize + n)`, sizes as in
the table: 7,226 / 3,739 / 5,268 / 325 bytes. Entries are in ascending role order, each role at
most once, and at most four of them.

**`CPqAuth`:** `pubKey || sig`, each `CompactSize + n`, where an empty one is two zero bytes.
The key's identifier must be the one the state names.

**`ProUpPqTx` (type 19), version 1:**

| Field | |
|---|---|
| `proTxHash` (32) | |
| `nAuth` (1) | 1 ECDSA owner key (bootstrap), 2 lattice owner key, 3 operator's BLS12-381 key |
| `keys` | count (0 to 4) and `CPqKeyEntry`s, anchor type 1 |
| `withdrawalOp` (1) | 0 none, 1 set or replace; any other value `bad-protx-pq-withdrawal` |
| `withdrawalScript`, `collateralSig` | only if `withdrawalOp` = 1 |
| `inputsHash` (32) | |
| `vchSig` | 65 B ECDSA for `nAuth` 1; empty for 2; 96 B BLS12-381 basic scheme for 3 |
| `pqAuth` | empty for 1 and 3; the lattice owner key over the `protx` message for 2 |

Any other `nVersion` is `bad-protx-version`. A type 19 with no key entry and `withdrawalOp` 0
does nothing and is `bad-protx-pq-empty`. The limit for its payload is 24,000 bytes; the largest
valid one is 23,945. Who may do what,
judged against the masternode's state before the transaction (the tip's list in the mempool,
the list as the block has built it so far in a block):

| `nAuth` | Allowed when | May | Reject |
|---|---|---|---|
| 1 | no lattice owner key, not shared | must set an owner key; may set any other key and the address. **Clears roles 3 and 4 unless it names them again**; from the second deployment (`pqai2`) it must name the masternode's role 4 key again if it has one | `bad-protx-pq-auth`, `-bootstrap`, `bad-protx-bls24-auth-key-set` |
| 2 | `pqAuth` is the owner key | set, replace any key; set or replace the address | `bad-protx-pq-auth`, `-sig` |
| 3 | **the masternode has neither an operator lattice key nor a BLS24-509 key**, and the transaction has at least one key entry | set role 3, role 4 or both; nothing else | `bad-protx-pq-auth` |

The operator's BLS12-381 key may thus set the post-quantum operator keys only while none is
set. From then on only the owner sets, replaces or clears them, as for the BLS key today. The
wallet's default is to set both roles in one transaction (`protx pq_register_operator`). A
`ProUpRegTx` that appoints another operator, a `ProUpSharedRegTx` that does, and a `ProUpRevTx`
clear both operator keys with the other operator fields.

**`ProRegTx`.** After `vchSig` it may end in a section: `count || CPqKeyEntry... || pqMoveAuth`,
with anchor type 2. A present but empty section is malformed. The section may add 23,784 bytes
to the 10,000-byte limit. The keys are part of `sigHash`. A shared registration may carry roles
3 and 4 only (`bad-protx-pq-shared`). A registration may carry role 4 alone. From `S_q` a
registration must carry its full set (`bad-protx-pq-keys-required`).

**`ProUpRegTx`, `ProUpServTx`, `ProUpRevTx`.** Each may end in a `CPqAuth`. Once the masternode
has an owner lattice key, a `ProUpRegTx` has an empty `vchSig` and is signed by that key
(`bad-protx-pq-ecdsa-retired`). Once it has an operator lattice key, the operator's
transactions carry the BLS signature and that key's signature. A `CPqAuth` for a key the
masternode does not have is `bad-protx-pq-auth`.

## The predefined withdrawal address

- **Set** by `nAuth` 1 or 2 with `withdrawalOp` = 1. The script is P2PKH or P2SH, and is not the
  collateral's own. The collateral is a P2PKH output. The masternode is not shared.
  `collateralSig` is the collateral key's message signature over:

      <address> is the withdrawal address of Dash masternode <proTxHash> (collateral <txid>:<n>, chain <main|test|devnet|regtest>)

  It has one valid encoding: 65 bytes, a header byte `27 + recid + 4·compressed` (27 to 34),
  then `R` and `S` of 32 bytes each, big-endian, with `S` at most half the group order. Any
  other encoding of the same signature, which recovers the same key, is
  `bad-protx-pq-withdrawal-consent`
  (`bad-protx-pq-withdrawal-address`, `-consent`, `-collateral`). An address can be replaced
  the same way. Nothing removes it.
- **`S`** is the height of the block that first gave the collateral an address. It is stored as
  `lockSetHeight` and kept by every replacement. The RPC shows it as
  `withdrawalAddressSetHeight` and shows `S + K` as `withdrawalAddressEffectiveHeight`.
- **From `S`:** a registration that names the collateral in place no longer replaces the
  masternode (`bad-protx-pq-owned`).
- **From `S + K`, for a transaction in a block at height `h >= S + K`** (in the mempool,
  `h` = tip + 1):
  - *Spend rule:* a transaction that spends the collateral pays the address at least the
    collateral's value; collaterals with the same address add up
    (`bad-collateral-withdrawal-address`).
  - *Move rule:* a `ProRegTx` that spends the collateral carries `pqMoveAuth`, the owner lattice
    key's signature over the `protx` message of the new registration (`bad-protx-pq-move-auth`).
    Its collateral output pays the address, so the address's key stays unpublished. The new
    masternode starts without an address. Such a `ProRegTx` also:
    - has its collateral among its own outputs, and is not a shared masternode;
    - carries a role 1 key in its section;
    - spends the collateral of at most one masternode with a lattice owner key
      (`bad-protx-pq-move`);
    - names no operator lattice key that a listed masternode holds, the moved one's included
      (`bad-protx-dup-key`).
- One judgement serves block and mempool: the list of the block's parent, for the height after
  it. At the tip `S + K - 1` the mempool drops spends that the next block may not carry.

## InstantSend lock epochs

This section describes a mechanism that other DIPs may use; this DIP's own use of it follows in
the section "InstantSend". It ships with this DIP's deployment.

**Epochs.** An `ISDLOCK` of version 1 is develop's lock, of epoch 0. Version 2 adds a `uint32`
field `epoch`, little-endian, after `cycleHash`, and keeps the BLS12-381 signature; its epoch is
never 0, and a version 1 lock is never of another epoch. Version 3 (an epoch, then a BLS24-509
signature) is defined by the BLS24-509 quorums DIP (dashpay/dips#201).

The numbers are consensus-visible and partitioned. 0 is develop's. 1 to `0x7fffffff` are fixed
epochs, each defined by one DIP (1: the retirement epoch of the post-quantum outputs DIP,
dashpay/dips#202). An epoch with bit 31 set is a per-event epoch:

- bits 30–29 name the DIP that defines it (0 is reserved; 1 is this DIP's collateral epochs,
  section "InstantSend");
- bit 28 is the era in which the lock was signed;
- bits 27–0 are defined by that DIP.

The era is 0 unless a DIP sets it to 1; the post-quantum outputs DIP does so from its tripwire
proof on. A DIP admits only per-event epochs that carry its own id.

**Request ids.** For epoch 0 they are develop's. For any other epoch `e`, the id of an input is
`SHA256d(ser("inlock") ‖ outpoint ‖ ser32(e))` and the id of the lock is
`SHA256d(ser("islock") ‖ ser(inputs) ‖ ser32(e))`, `ser` as in develop. Votes, recovered signatures,
signing sessions and the stored locks are keyed by these ids, so the artefacts of two epochs never
meet: none is erased to make way for another, and each expires as on develop.

Test vectors, for the input with transaction hash `0x00…01` (the byte `01` first in serialized
order) and index 3, ids shown as in RPC output (byte-reversed):

| Epoch | Input id | Lock id (that input alone) |
| --- | --- | --- |
| 0 | `b9c1baac5a326be96416bfa2221345d4207e501efad9fb4a4527ae82af9a4724` | `15b1a05f1a90e68d3c16960b739e2709e9926d994622de290705a14ff07fb2ee` |
| 1 | `730812752de9bf9db6b3907735370ec376b96c2ee2c08835f765e85ff1d6436a` | `cbc3400f7180d5d7b1af92026f14eec2e98d386d07c3435c1551892e3111ae46` |
| `0x80000005` | `09302e6ed2c23f85ee7890068e4267617f29773b4426774a1445a217a82ca57c` | `389098131b1826b7d8864da258425e2c02bf311e23cf717777b7dcc84a7a6b51` |

The per-event row is the raw number `0x80000005`, of the reserved id 0: ids do not read the
layout.

**Acceptance.** A version 2 lock is accepted only where a DIP that defines its epoch admits it at
the tip, which means that DIP is active there: this DIP's epochs from `A` on, the retirement epoch
once the tripwire proof is in the chain. Anywhere else a version 2 lock is ignored, unscored, as
any unknown version is, so a chain where no DIP admits one behaves as develop does.

**Storage and binding.** A node stores at most one lock per input and per transaction in each
epoch; locks of different epochs on one input are stored side by side, whatever came first. A DIP
says which of its locks bind which block, as a function of the chain; a lock binds a block only if
every such DIP says so. A block that spends what a binding lock names for another transaction is
invalid, as on develop, whatever the epoch of the lock: two locks of two epochs for two
transactions that spend one input keep both out of every block that both bind.

A node stores a verified lock that conflicts with a stored lock of another transaction and
another epoch even while it does not have that lock's transaction. It also stores a lock that
waits for its transaction once a lock it stores conflicts with it, in turn for the locks that this
one conflicts with, unless a stored lock of its own epoch is in its way. So which locks a node
holds does not depend on the order in which locks and transactions reached it. A lock held this
way is also held against the blocks above the best ChainLock that already hold a conflicting
transaction, locked or not, as block validation would hold it; without a ChainLock, against at
most 24 blocks.

**Forgetting.** A DIP may say that a lock is forgotten, as a function of the active chain, the best
ChainLock and the lock alone: one that binds nothing on any chain extending that ChainLock. A
forgotten lock counts as absent everywhere, is dropped on arrival before its signature is checked,
and is deleted. The node decides this anew at every tip change, ChainLock, reorganisation and
start. A node starts with the best ChainLock that the coinbase of its tip carries, so a restart
does not bring back a lock it had forgotten. Nothing about it depends on the order in which locks, blocks and ChainLocks arrived. A lock
is forgotten by its own standing only, never because a lock it builds on was. A lock that a
ChainLocked block overrides is removed with every lock that builds on it, of every epoch, as on
develop: every node that holds that ChainLock removes the same locks. A node
keeps the recovered signature of a lock it received only if it took the lock.

**Signing.** For a transaction and the tip, a DIP may say nothing about it; give the epochs a
masternode may sign it under, each with which quorums may sign it; or say that the transaction is
signed under no epoch now, in which case no masternode signs it. A masternode then considers only
the per-event epochs given, where a DIP gives one; otherwise the fixed epochs given, in the order
of their numbers, then epoch 0; epoch 0 where no DIP gives any. The order in which DIPs are
considered does not matter. A masternode signs under the first epoch whose quorum, selected for
each of its request ids at the tip, may sign it, else waits. A DIP may also say which quorums may
sign a lock of any epoch that it lets bind; every candidate is signed only by a quorum that every
DIP lets sign it. A masternode votes on no input in
one epoch while it holds a vote on that input in another epoch for another transaction, until that
epoch's locks are forgotten; the check and the vote are one step.
The lock is of the first listed epoch in which every input's signature was recovered. A masternode
tries every transaction without a binding lock again when what it may sign changes.

**The ChainLock.** A DIP may let a lock that binds nothing in the next block still settle its
transaction for the ChainLock signer, and for it alone; this DIP's kept locks of mined withdrawals
are one such case. For everything else (the wallet, the RPCs, mining and CoinJoin) a transaction
counts as locked only while one of its locks binds the next block.

Two quorums sign the two epochs' ids of an input, so the vote check holds a masternode to one
transaction per input only where it is a member of both. A double spend timed to the block at
which an input's epoch changes, or one in which a DIP gives a transaction a per-event epoch and
another transaction on the same input a different epoch, can still get a lock in each epoch if
disjoint members sign them; both locks then keep both spends out of the blocks that both bind.

## InstantSend

- No InstantSend lock overrides the block that sets an address. A lock made before `S` on a spend
  of the collateral binds, as any lock does, below `S + K`.
- **A lock binds nothing in a block, for any of its inputs, if one of its inputs is a collateral
  whose address is in force at that block, or whose address a block of the same chain ended
  while it was in force** (by spending the collateral at a height `>= S + K`). The mempool
  applies the same rule at the tip's height plus one. Whether a lock binds a block depends on
  the chain alone: as it connects a block, every node records the height and hash of each
  collateral whose address the block ended in force, and the record counts only where that block
  is an ancestor. A lock whose ending block a reorganisation removed binds again.
- **Collateral epochs.** From `A` on, locks have the epochs of the section "InstantSend lock
  epochs" above; before it masternodes sign every transaction in epoch 0. This DIP defines the first per-event epochs: their low 31 bits
  come from a collateral. A transaction that spends the collateral of a masternode listed
  at the tip is signed under the epoch of that collateral, and under no other. A transaction that
  spends more than one is signed under no epoch (its lock would keep one collateral's epoch on
  inputs that another's address released). This DIP says nothing about any other transaction.
  The epoch of a collateral, in the era of the tip, is

  ```
  CollateralEpoch(outpoint) = 0x80000000 | (1 << 29) | (era << 28) | (LE32(SHA256d(outpoint)[0..4]) & 0x0fffffff)
  ```

  where `outpoint` is serialized as its 32-byte txid followed by its index as a little-endian
  32-bit number, and `LE32` reads the first four bytes of the hash as a little-endian number.
  Two collaterals can share an epoch (one pair in 2^28, or about 2^28 hashes for someone who
  grinds an outpoint to match another): that costs liveness only, since an epoch is forgotten
  only when no collateral of it may still have a lock that binds, so a coin locked together with
  one of them may wait longer for a new lock.
- **Forgetting.** The final block is the best ChainLocked block or, with ChainLocks off, also
  the block as deep as the block of a mined transaction whose lock InstantSend forgets
  (`nInstantSendKeepLock`: 24 blocks on mainnet, 6 elsewhere), whichever is higher. A lock is
  forgotten once it binds nothing in the block after the final block: it then binds nothing on
  any chain a node can still take. The lock of a transaction that a block above the final block
  holds, and that spent a collateral there while its address was in force, is kept until the
  final block covers that block. A forgotten lock counts as absent and is deleted alone: a lock
  that builds on it binds by its own inputs. A lock that arrives forgotten is dropped. **No
  block removes a lock** otherwise, except as in develop, where a ChainLocked block overrides a
  lock that binds it.
- An epoch, of either era, is forgotten once no collateral of it that is listed at any block
  from the final block to the tip, with or without an address, may still have a lock that binds
  after the final block (a collateral spent above the final block was listed at the block
  before). With no final block yet, the blocks from 24 below the tip count. A masternode's votes
  in a forgotten epoch no longer count: it votes on no input in one epoch while it holds a vote
  on that input for another transaction in another epoch that is not forgotten. So a spend of another input of a lock made before `S` is locked in
  epoch 0 once the final block reaches `S + K - 1`, where the address is in force in the block
  after it, and not before.
- Locks of different epochs on the same input are stored side by side. Which one binds a block
  is decided by the rule above, not by the order in which they arrived: nodes that have the same
  ChainLock hold the same locks. A lock that binds nothing in the next block takes nothing out
  of the mempool, and a transaction counts as locked (for the wallet's balances, RPCs, CoinJoin
  and mining) only while its lock binds the next block. A wallet asks again whether a
  transaction it once saw locked is still locked.
- From `A` on, masternodes sign no lock for a transaction an ancestor of which, unconfirmed or in
  a block above the final block, spends the collateral of a masternode listed before it, with
  or without an address: the ancestor's lock may come to bind nothing, while a lock on the
  child, whose own inputs are no collateral, would go on binding. With no ChainLocked block yet,
  the blocks less than `nInstantSendKeepLock` deep count as not final. An ancestor that the
  transaction index has not reached is looked for in the 24 blocks below the tip at most
  (`MAX_UNSETTLED_BLOCKS_READ`), and a transaction with more than 1,000 such ancestors is not
  locked (`MAX_ANCESTORS`). Chains of locks on other coins are locked as before.
- A lock that arrives after blocks that conflict with it invalidates none in which it binds
  nothing, whatever the node saw before; develop's rule applies to the others.
- After a reorganisation the mempool drops every transaction that conflicts with a lock that
  binds the next block again.
- Masternodes sign no lock for a spend of a collateral that has an address in the tip's list.
  Once such a spend is mined they lock it as any mined transaction, under the epoch the other
  rules give it (0 where none does). While its block is above the final block that lock is
  kept. It binds nothing and is not reported as locked; it counts only for the ChainLock of its
  block, which waits for a lock on each recent transaction and is then signed at once. A block
  that holds a collateral spend and a transaction that spends its output gets no lock for the
  second (its ancestor is not final), so its ChainLock waits as develop's waits for a
  transaction without a lock, at most until the transaction is ten minutes old.

**What this gives up.** A lock made before `S` protects a payment from the collateral only until
`S + K`. A payer who holds the collateral key, has a payment locked and then lets the owner set
an address can have the payment refused if it is not mined by `S + K - 1`. Below `S + K` a block
that leaves the payment out and pays the address instead conflicts with the lock, as a double
spend does. A merchant who sees such a lock sees `withdrawalAddressEffectiveHeight` in the
masternode's entry. **Why 576:** one day of blocks. That is longer than any locked transaction
waits to be mined in practice (a lock asks for its transaction at once, and miners take it in
the next block). It is also short enough that an address set before a break is in force soon
after. A node behind the ChainLock that covers `S + K` may hold both the lock made before `S` and
a lock of epoch 0 on another of its inputs, and refuse a block below `S + K` for either; the
ChainLock settles which chain it takes.

## The deadline

- **From `S_q`:** every block sets `quorumExcluded` for each masternode without its full set
  and clears it for each that has it. Quorum member selection (with and without rotation) takes
  masternodes that are valid and not excluded. In the simplified list an excluded masternode
  has `isValid` false, so light clients compute the same members. An excluded masternode stays
  valid, is paid and votes.
- **At `T`**, before the block's transactions apply, every masternode without its full set is
  banned. From `T`, a `ProUpServTx` revives a banned masternode only if the full set is then
  present.
- Because quorums selected at `S_q` or later contain no such masternode, and `L` is their
  longest life, no quorum that still signs at `T` loses a member to the ban.
- **At `pqai2`:** a masternode without a role 4 key has no operator signature from the switch on
  and takes no seat in a BLS24-509 quorum until its owner gives it a key (per the BLS24-509 quorums DIP).

## Use sites

- **Governance.**
  - A masternode with a `votingKeyId` signs funding votes with that key (2,420 B). Its
    ECDSA vote is invalid.
  - With an `operatorKeyId`, operator-signed votes and triggers carry the BLS signature
    followed by the ML-DSA-65 signature (3,405 B), and both must verify.
  - A change of either key removes the votes that key signed, as today.
  - Where `pqai` can activate but is not active yet, a vote or trigger of the new sizes is
    dropped without penalty. Where it cannot activate (mainnet and testnet today), such a message
    is malformed as it is without this specification.
  - Orphan votes with lattice signatures have a cache of 16,384 entries. Each masternode has a
    share of 32 votes per key, and a full share keeps its newest votes.
- **`mnauth`.** A masternode with an operator lattice key appends `CompactSize || sig` over the
  `mnauth` message.
  - For `G` blocks after `operatorKeyHeight`, the BLS signature alone is accepted.
  - From `operatorKeyHeight + G` both are required; a missing lattice signature leaves an
    ordinary peer.
  - A node closes each BLS-only connection of such a masternode at a random time, so that the
    masternodes of one block do not all reconnect at once: when it first sees the connection
    it draws a deadline uniformly within the next `G · nPowTargetSpacing / 2` seconds (12 hours
    on mainnet and testnet, one hour on regtest), and closes the connection at that deadline or
    at `operatorKeyHeight + G`, whichever comes first.
  - A BLS-only connection never takes the place of one with both keys; one with both keys
    replaces an older BLS-only one.
  - A lattice signature that fails scores 10. A second `MNAUTH` on a connection after one that
    was refused without a score (the lattice signature missing) scores 100, as any second
    `MNAUTH` does.
  - The operator node holds its key from `-masternodepqkey=<seed>`.
  - `masternode status` reports `MISSING` or `MISMATCH`.

## Cost of the key checks in a block

Every node checks the lattice signatures and proofs of possession of the provider
transactions of a block. Each counts against the block's budget, whether or not it is checked
(a transaction may fail before it). Its weight is the instructions a check retires, in
thousands, measured with `bench_dash` (x86-64, GCC `-O2`, the median of repeated runs; time on
the same machine in brackets):

| Check | Weight | |
|---|---|---|
| ML-DSA-44 signature or proof (role 2) | 1,180 | (45 µs) |
| ML-DSA-65 signature or proof (role 3) | 1,941 | (71 µs) |
| ML-DSA-87 signature or proof (role 1) | 3,281 | (116 µs) |
| BLS24-509 proof of possession (role 4) | 206,551 | (7.9 ms) |

The checks a transaction asks for follow from its payload alone: each key entry of a `ProRegTx`
or `ProUpPqTx` by its role (an entry of no known role at the role 4 weight), and each non-empty
`CPqAuth` (`pqMoveAuth`, `pqAuth` of a `ProUpRegTx`, `ProUpServTx`, `ProUpRevTx` or `ProUpPqTx`)
by the role whose public key has its key's size (another size at the role 1 weight). A block's
total may be at most **20,655,100**, 100 proofs of role 4: about a second of a node's time,
against about 25 seconds for a 2 MB block of registrations without a budget. A block over it is
`bad-blk-pq-key-checks`, before any of its keys is checked. A miner's template stays within it.

Within a transaction the proofs of possession are checked last: after every check of the list,
the collateral and the inputs hash, and after the authorising signature. A node's mempool checks
them only once the transaction's input scripts verify, so that a peer has to sign real inputs
before a proof is checked for it.

## Compatibility

- **Nodes.** Before activation, nothing changes for nodes or peers. From `A`, nodes without
  this specification reject type 19 and larger payloads. On mainnet and testnet `pqai` is
  `NEVER_ACTIVE` until its dates are set.
- **Stored format.** A data directory of a node with this code differs only in states that
  carry `pq`.
- **Clients.** Platform and light clients see no new field in the simplified list.
  `protx info`, `list` and `diff` show `state.pq`.
- **Wallets and hardware.** Wallets sign the consent text with `signmessage`. A hardware wallet
  that shows only a hash requires the user to compute it on a second machine.
- **Open before mainnet.**
  - The global orphan-vote cache evicts the oldest `nTime` overall. Today anyone with 16,384
    old votes can churn it, which delays votes but loses none.
  - A Dash Ledger app that shows the message text.

## Test vectors

Hashes and identifiers below are printed in their serialized byte order, as they enter the
messages. RPCs print `keyId`, `proTxHash` and transaction ids byte-reversed, as for every hash.

- **BLS24-509, from the library's frozen set** (`src/bls24/vectors/signatures.json`,
  `prove_possession/00`; checked in `pqmn_keys_tests`):
  - secret 2 (52 bytes, big-endian); `chainId` `8081…9f`; anchor type 1, anchor `4041…5f`
  - `keyId` = `909074d94b39d8639c9c127a55ea4812c76c3a3f155be4fd48f8ea2f02c8d9b4`
  - `m_pop` = `c0e1d2f4c85be2832d8d39557485fbb17d690362440327fb9c4ed2e6f210b5c6`
  - proof = `9023e1f380366efbc9b91f08a1d5e344ab4bf38c690d4e1c838e5817e679aa042db83dabba9bcca1b4c94ff6071821116291fb28bbb0f0fead28e7b41e92b062`
  - The same key for anchor type 2, anchor `7f99…5d23`, has `m_pop` `3b83…dccb`.
  - `verify_possession/02` to `/10` are refused: another chain, another anchor, another key,
    the signature tag, the pre-freeze form, the other ordinate, infinity.
- **Key entry, role 4:** `04 fd0001 <256> 40 <64>`, 325 bytes.
- **Sizes:**

  | Item | Bytes |
  |---|------|
  | Largest `ProUpPqTx` payload | 23,945 |
  | Largest `ProRegTx` section | 23,784 |
  | State growth with keys | 111 |

- **Consent signature** (regtest): the collateral key is the secret `01` repeated 32 times
  (compressed, address `yXQsTFfMUkAa7j9TeKQXn8woS8umNDzGPn`); it signs, with the message prefix
  of `signmessage`,

      yhozmHU7FQB5jjRzpHw2erMSpDUmQgQNo6 is the withdrawal address of Dash masternode 1111111111111111111111111111111111111111111111111111111111111111 (collateral 2222222222222222222222222222222222222222222222222222222222222222:0, chain regtest)

  The valid encoding (header `0x20` = 27 + recid 1 + 4) is
  `2001165b1a4c5522886787c9bffa12b16c721444782839f19513125e6d4aff36cb3c15b3daf838071e974b4e94f6ad6fa2a6f8337b75c705c6eaa0d1f349cd6af2`.
- **Collateral epoch:** for the outpoint whose txid bytes, as serialized, are `01` followed by 31
  zero bytes, index 0, SHA256d is `d5a45bffe65ef500…1c78a50c` and the epoch is `0xaf5ba4d5` in era
  0 and `0xbf5ba4d5` in era 1; for the txid bytes `00 01 02 … 1f` (as serialized), index 7, SHA256d
  is `190cbfbfbcddbec7…d54429f4` and the epoch is `0xafbf0c19` in era 0 and `0xbfbf0c19` in era 1.
- **ML-DSA:** the FIPS 204 ACVP vectors for `KeyGen_internal` and the hedged signature pass in
  `pqmn_mldsa_tests`.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
