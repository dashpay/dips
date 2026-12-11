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
  develop's. Whether a rule applies is decided by `pqai` being active at the tip, not by its
  being scheduled.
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
| 1 | `owner` | ML-DSA-65 | 1 | 1,952 B | 3,309 B |
| 2 | `voting` | ML-DSA-65 | 1 | 1,952 B | 3,309 B |
| 3 | `operator` | ML-DSA-65 | 1 | 1,952 B | 3,309 B |
| 4 | `operatorBls24` | BLS24-509, G2 | 5 | 256 B | 64 B (G1) |

- The owner, voting and operator keys are of one level, ML-DSA-65; a key identifier names no
  role, and the context and message of every signature do. Algorithm ids 3 and 4 are not used
  (ML-DSA-44 and ML-DSA-87 in earlier drafts).
- ML-DSA signs in the hedged mode, pure (no pre-hash), with the context `DashPQMN/owner/v1`,
  `DashPQMN/voting/v1` or `DashPQMN/operator/v1`. An ML-DSA key is `KeyGen_internal` of a
  32-byte seed.
- A BLS24-509 key is the library's `KeyGen` of a 32-byte seed (the IETF draft with SHA-384).
  In this specification it signs nothing but its proof of possession. A BLS24-509 key never signs
  a provider transaction: it signs quorums, `mnauth`, governance and CoinJoin only (per the
  BLS24-509 quorums DIP). From the switch to BLS24-509 quorums, or from the activation of the
  ECDSA freeze (`ecdsa_freeze`, the post-quantum outputs DIP), whichever comes first, provider
  transactions are signed with the masternode's lattice keys.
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
- A `ProRegTx` section or `ProUpPqTx` that would leave one key id as both the operator lattice
  key and the owner or the voting key is refused (`bad-protx-pq-key-reuse`): the owner and voting
  keys are kept off the server, and the operator key lives on it. Keys distinct across masternodes are recommended too,
  though no rule checks that: a key's proof of possession leaves the choice to its holder.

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

No rule of this specification reads `classicalAuthHeight`. It is recorded because the list does
not keep the history it sums up, for a rule that fixes a set of signers at a height and has to
know which masternodes had an owner or operator key set or removed without a lattice signature
after that height.

## Transactions

**`CPqKeyEntry`:** `role (1) || pubKey (CompactSize + n) || pop (CompactSize + n)`, sizes as in
the table: 5,268 / 5,268 / 5,268 / 325 bytes. Entries are in ascending role order, each role at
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
does nothing and is `bad-protx-pq-empty`. The limit for its payload is 21,600 bytes; the largest
valid one is 21,567. Who may do what,
judged against the masternode's state in the list of the block's parent (in the mempool, the
tip's list), as every provider transaction is. In a block the transaction must also still be
authorised by the state the block has built so far. So a key that a block registers signs from
the next block on, and a key that a block replaces signs nothing behind its replacement in that
block:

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
with anchor type 2. A present but empty section is malformed. The section may add 21,397 bytes
to the 10,000-byte limit. The keys are part of `sigHash`. A shared registration may carry roles
3 and 4 only (`bad-protx-pq-shared`). A registration may carry role 4 alone. From `S_q` a
registration must carry its full set (`bad-protx-pq-keys-required`).

**`ProUpRegTx`, `ProUpServTx`, `ProUpRevTx`.** Each may end in a `CPqAuth`. Once the masternode
has an owner lattice key, a `ProUpRegTx` has an empty `vchSig` and is signed by that key
(`bad-protx-pq-ecdsa-retired`). Once it has an operator lattice key, the operator's
transactions carry the BLS signature and that key's signature. A `CPqAuth` for a key the
masternode does not have is `bad-protx-pq-auth`. In a block, a `ProUpServTx` or `ProUpRevTx` is
also invalid behind a transaction of that block that gave the masternode another operator key:
another BLS key (`bad-protx-sig`) or another lattice key, or none (`bad-protx-pq-auth`). It was
signed with the keys of the parent's list.

## The predefined withdrawal address

- **Set** by `nAuth` 1 or 2 with `withdrawalOp` = 1; from the first block in which the ECDSA
  freeze is active, only by `nAuth` 2, the lattice owner key (`bad-protx-pq-auth-retired`; the
  post-quantum outputs DIP, "Provider transactions"). The script is P2PKH or P2SH, or a
  post-quantum output where masternode payout scripts may be ones (see below), and is not the
  collateral's own. The collateral is a P2PKH output. The masternode is not shared.
  `collateralSig` is the collateral key's message signature over:

      <address> is the withdrawal address of Dash masternode <proTxHash> (collateral <txid>:<n>, chain <main|test|devnet|regtest>)

  `<address>` is the address as a wallet shows it: for a post-quantum output, its Bech32m
  address (`dash1x…`, `tdash1x…`; dashpay/dips#204), rebuilt from the script's bytes.
  `<proTxHash>` and `<txid>` are 64 lower-case hexadecimal digits as RPCs and wallets show a
  transaction id, which is the reverse of the serialized byte order. `<n>` is decimal.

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
  - *Move rule:* a `ProRegTx` that spends the collateral carries `pqMoveAuth`
    (`bad-protx-pq-move-auth`), and the output it names as its collateral pays the address
    (`bad-protx-pq-move`), so the address's key stays unpublished. A payment to the address
    in another output does not stand in for it.
- **`pqMoveAuth`** is the owner lattice key's signature over the `protx` message of the new
  registration, with the `proTxHash` of the masternode whose collateral it spends. A `ProRegTx`
  may carry it from `A` on, with or without an address on that collateral. The masternode then
  leaves the list with the transaction, and the new one starts without an address. Such a
  `ProRegTx`:
  - has its collateral among its own outputs, and is not a shared masternode;
  - carries a role 1 key in its section;
  - spends the collateral of exactly one masternode with a lattice owner key, the one that
    signs (`bad-protx-pq-move`). That holds in the list of the block's parent and in the list
    as the block has built it, and it is the same masternode in both: a block in which an
    earlier transaction replaced it on the collateral, or left another masternode among the
    inputs as the one with a lattice owner key, is invalid (`bad-protx-pq-move`), whatever
    keys those have;
  - names no operator lattice key that a listed masternode holds, the moved one's included
    (`bad-protx-dup-key`).
- One judgement serves block and mempool: the list of the block's parent, for the height after
  it. At the tip `S + K - 1` the mempool drops spends that the next block may not carry.

**Post-quantum outputs (`pqai2`).** Once the ECDSA freeze is active (the post-quantum outputs
DIP), a withdrawal to a P2PKH or P2SH address makes a new output of the collateral's value that
rests on ECDSA alone. That output is no longer a listed collateral, so it is frozen when spent. So:

- A withdrawal address may be a post-quantum output from the block on which masternode payout
  and collateral scripts may be ones: `pqai2` active and the masternode payout height reached,
  or the freeze locked in where the chain allows payouts from then on. Before that block such an
  address is `bad-protx-pq-withdrawal-address`. The move rule's collateral output then pays a
  post-quantum output, which gives the new masternode a post-quantum collateral.
- A registration that brings its collateral may hold it in a post-quantum output from the same
  block. A registration on a collateral that exists still needs a P2PKH collateral, whose key
  signs it (`bad-protx-collateral-dest`), and from the freeze on it is refused altogether.
- A post-quantum collateral gets no withdrawal address (`bad-protx-pq-withdrawal-collateral`):
  no ECDSA key controls it, and no key consents for it. A spend of it checks a post-quantum
  signature, which the freeze does not apply to.
- The RPC shows a post-quantum withdrawal address as `pqWithdrawalAddress`, in place of
  `withdrawalAddress`, as it does for payout and collateral addresses.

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
- **One input.** From `A` on, masternodes sign no lock for a transaction that spends the
  collateral of a masternode listed at the tip together with any other input. A lock made while
  the collateral is listed that may come to bind nothing then holds the collateral alone: every
  lock that conflicts with it spends the collateral too, so develop's vote check settles which is
  made, and no other coin is held by such a lock once it binds nothing. A lock made before the
  collateral `C` is listed is develop's and may hold another input with it: a lock on a spend of
  `C` and a coin `in0` keeps `in0` from any other spend until `S + K - 1`, as on develop, and
  binds nothing from `S + K`. The cost: a payment from a collateral pays its fee from the
  collateral. (A withdrawal pays the address the collateral's whole value and so needs a fee
  input; it is not locked before it is mined in any case, see below.) This DIP's locks are
  develop's: the lock format, request ids, votes and signing are unchanged.
- **Forgetting.** The final block is the best ChainLocked block or, with ChainLocks off, also
  the block as deep as the block of a mined transaction whose lock InstantSend forgets
  (`nInstantSendKeepLock`: 24 blocks on mainnet, 6 elsewhere), whichever is higher. A lock is
  forgotten once it binds nothing in the block after the final block: it then binds nothing on
  any chain a node can still take. The lock of a transaction that a block above the final block
  holds, and that spent a collateral there while its address was in force, is kept until the
  final block covers that block; a node looks for such transactions in the 24 blocks below the
  tip only, so one mined deeper above the final block (ChainLocks stalled that long) has its lock
  forgotten as any other. A forgotten lock counts as absent and is deleted alone: a lock
  that builds on it binds by its own inputs. A lock that arrives forgotten is dropped before its
  signature is checked. A node decides what is forgotten anew at every tip change, ChainLock,
  reorganisation, start and the end of a block import. It starts with the best ChainLock that the
  coinbase of its tip carries, the ChainLock of `H - 1` at most for a tip `H`, so a restart does
  not bring back a lock it had forgotten; what the ChainLock of `H` makes forgotten goes once that
  ChainLock or block `H + 1` arrives. **No block removes a lock** otherwise, except as in develop,
  where a ChainLocked block overrides a lock that binds it and every lock that builds on it.
- Forgetting a lock releases no vote: votes count as on develop, so a coin that a forgotten
  lock held (the collateral alone, for a lock made while the collateral was listed) can only be
  locked again for the transaction it was voted for. Which locks bind a block is decided by the
  rule above, not by the order in which they arrived: nodes that have the same ChainLock hold the same locks. A lock that binds nothing in
  the next block takes nothing out of the mempool, and a transaction counts as locked (for the
  wallet's balances, RPCs, CoinJoin and mining) only while its lock binds the next block. A
  wallet asks again whether a transaction it once saw locked is still locked.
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
  Once such a spend is mined they lock it as any mined transaction. While its block is above the final block that lock is
  kept. It binds nothing and is not reported as locked; it counts only for the ChainLock of its
  block, which waits for a lock on each recent transaction and is then signed at once. Where a
  lock made before `S` on another spend of the collateral exists, the masternodes voted on the
  collateral for that transaction and make no lock for the withdrawal: its block's ChainLock
  waits as develop's waits for a transaction without a lock, at most until the withdrawal is ten
  minutes old. A block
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
the next block). Nothing else keeps such a payment out of blocks: its lock, made while the
collateral is listed, holds the collateral alone, and every other lock on the collateral would be
for the same transaction. A lock made before the collateral is listed may also hold another
input `in0`, which no other transaction can then spend until `S + K - 1`. It is also
short enough that an address set before a break is in force soon after.

## The deadline

- **From `S_q`:** every block sets `quorumExcluded` for each masternode without its full set
  and clears it for each that has it. Quorum member selection (with and without rotation) takes
  masternodes that are valid and not excluded. In the simplified list an excluded masternode
  has `isValid` false, so light clients compute the same members. An excluded masternode stays
  valid, is paid and votes.
- **At `T`**, before the block's transactions apply, every masternode without its full set is
  banned. From `T`, a `ProUpServTx` revives a banned masternode only if the full set is then
  present.
- Quorums selected at `S_q` or later contain no such masternode. A quorum formed before `S_q`
  is retired before `T` when its replacements form: `L` is the longest time a selection stays in
  use while DKGs succeed, with one failed DKG of the longest-lived type allowed for.
- Where replacements do not form, a quorum formed before `S_q` stays in use past `T` and loses
  the members that are banned then. That happens when fewer valid masternodes have their full
  set than a quorum type's minimum size, so that its DKG does not start (80 for Platform's
  100-member quorums on mainnet), or when DKGs of a type fail one after another. Such a quorum
  signs with the members it has left, and not at all below its threshold. The ban is at a fixed
  height all the same: every node derives it from a block's ancestors alone. `protx pq_status`
  shows the counts to watch before `S_q`.
- **At `pqai2`:** a masternode without a role 4 key has no operator signature from the switch on
  and takes no seat in a BLS24-509 quorum until its owner gives it a key (per the BLS24-509 quorums DIP).

## Use sites

- **Governance.**
  - A masternode with a `votingKeyId` signs funding votes with that key (3,309 B). Its
    ECDSA vote is invalid.
  - With an `operatorKeyId`, operator-signed votes and triggers carry the BLS signature
    followed by the ML-DSA-65 signature (3,405 B), and both must verify.
  - A change of either key removes the votes that key signed, as today.
  - **What decides a superblock.** From `A` on, a trigger counts for the block at a superblock
    height only if its masternode is in the list of that block's parent and the operator keys
    named there signed it; a vote counts only if the keys its masternode has in that list signed
    it (the voting key for a funding vote on a proposal, the operator keys otherwise). This
    holds for BLS and ECDSA keys as for lattice keys. The tally depends on the objects a node
    holds and on the parent's list, and not on when an object arrived or on whether the votes
    of a masternode whose keys changed have been removed yet. Two nodes that do not hold the
    same votes can still differ until the votes reach both, as they could before. A masternode
    whose keys changed after it voted for a trigger votes again. If the masternode that made a
    trigger gets other operator keys, another masternode makes the trigger anew and the
    masternodes vote for that one.
  - Where `pqai` can activate but is not active yet, a vote or trigger of the new sizes is
    dropped without penalty. Where it cannot activate (mainnet and testnet today), such a message
    is malformed as it is without this specification. From `A` on, a vote or trigger whose
    signature has the size of a lattice key that its masternode's entry does not name, or of the
    key that a lattice key took the place of, is dropped without penalty: it was signed a block
    before or after the keys were registered. Where the object a vote is for is known, only the
    sizes of the key that vote needs are judged so. A signature of the size the entry asks for
    that its key did not make is penalised as an invalid signature always was, also where a
    lattice key was replaced by another and the vote is of the key before. Only a trigger has
    the longer signature; another governance object with one is malformed.
  - Orphan votes with lattice signatures have a cache of 8,192 entries. Each masternode has a
    share of 32 votes per key, and a full share keeps its newest votes.
- **`mnauth`.** A masternode with an operator lattice key appends `CompactSize || sig` over the
  `mnauth` message.
  - For `G` blocks after `operatorKeyHeight`, the BLS signature alone is accepted.
  - From `operatorKeyHeight + G` both are required; a missing lattice signature leaves an
    ordinary peer.
  - A node keeps each BLS-only connection of such a masternode until the tip reaches
    `operatorKeyHeight + G`, however long that takes, and closes it then.
  - A masternode that holds the key its entry names, on a connection on which it authenticated
    without it (the connection is older than the key), sends a second `MNAUTH` with both
    signatures once its tip reaches `operatorKeyHeight + 1 + (n mod max(G / 4, 1))`, where `n`
    is the first 8 bytes of its `proTxHash` as a little-endian number: at a height of its own,
    in the first quarter of the grace. Its connections outlast the grace, also when many
    masternodes register their keys in one block; at `operatorKeyHeight + G` only masternodes
    still without their key lose theirs.
  - A BLS-only connection never takes the place of one with both keys; one with both keys
    replaces an older BLS-only one. A node closes a connection that authenticated with a lattice
    key other than the one the entry names.
  - A lattice signature that fails where the key is required (from `operatorKeyHeight + G`, or
    in a second `MNAUTH`) scores 10. Within the grace, a first `MNAUTH` whose BLS signature
    verifies and whose lattice signature does not authenticates by the BLS key alone. A second
    `MNAUTH` is read from a peer that is authenticated for the same masternode by its BLS key
    alone, and after one that was refused without a score (the lattice signature missing) if
    its lattice signature verifies. Where the receiver's list names no lattice key for the
    masternode (it is a block behind), the second `MNAUTH` of an authenticated peer is ignored.
    Any other second `MNAUTH` scores 100, and so does every second `MNAUTH` on a network on
    which this specification cannot activate.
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
| ML-DSA-65 signature or proof (roles 1, 2 and 3) | 1,941 | (71 µs) |
| BLS24-509 proof of possession (role 4) | 206,551 | (7.9 ms) |

The checks a transaction asks for follow from its payload alone: each key entry of a `ProRegTx`
or `ProUpPqTx` by its role (an entry of no known role at the role 4 weight), and each non-empty
`CPqAuth` (`pqMoveAuth`, `pqAuth` of a `ProUpRegTx`, `ProUpServTx`, `ProUpRevTx` or `ProUpPqTx`)
by the level its key's size gives (another size at the ML-DSA-65 weight). A block's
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
  `protx info`, `list` and `listdiff` show `state.pq`.
- **Wallets and hardware.** Wallets sign the consent text with `signmessage`. A hardware wallet
  that shows only a hash requires the user to compute it on a second machine.
- **Open before mainnet.**
  - The global orphan-vote cache evicts the entry it has held longest. Today anyone with as
    many old votes as it has entries can churn it, which delays votes but loses none.
  - A Dash Ledger app that shows the message text.

## Planned extension: authorisation by a collateral leaf

Not part of this specification's rules, and not required for its activation. Once post-quantum
outputs are specified (dashpay/dips#202), a masternode whose collateral is such an output may be
authorised by a leaf of the collateral's own tree, beside `CPqAuth`: the leaf script, its control
block and the leaf's initial stack, checked against the collateral's root under the leaf rules of
that DIP, over the message of the use it authorises.
Provider transactions and governance votes would accept it in place of the owner and voting
lattice keys, the collateral's root would take the place of `ownerKeyId` and `votingKeyId`, and the
deadline would not require those two keys of such a masternode.

## Test vectors

Hashes and identifiers below are printed in their serialized byte order, as they enter the
messages. RPCs print `keyId`, `proTxHash` and transaction ids byte-reversed, as for every hash.
The consent text is the exception: it is read by a person, and has both hashes as RPCs print
them.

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
  | Largest `ProUpPqTx` payload | 21,567 |
  | Largest `ProRegTx` section | 21,397 |
  | State growth with keys | 111 |

- **Consent signature** (regtest): the collateral key is the secret `01` repeated 32 times
  (compressed, address `yXQsTFfMUkAa7j9TeKQXn8woS8umNDzGPn`); it signs, with the message prefix
  of `signmessage`,

      yhozmHU7FQB5jjRzpHw2erMSpDUmQgQNo6 is the withdrawal address of Dash masternode 0102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f20 (collateral 2122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f40:1, chain regtest)

  for the masternode whose `proTxHash` is serialized as `201f…0201` and the collateral outpoint
  serialized as `403f…2221 01000000`. The valid encoding (header `0x20` = 27 + recid 1 + 4) is
  `209e0e5ecf9f3d0c950ff0ca382e0dafac2c46fa2d950b4da615436671e9762faa260208b0b093c1d40916a416bd36a126a4ef0e31532a304acc6ba63467d50529`.
- **ML-DSA:** the FIPS 204 ACVP vectors for `KeyGen_internal` and the hedged signature pass in
  `mldsa_tests`.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
