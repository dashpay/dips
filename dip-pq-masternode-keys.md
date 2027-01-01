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
operator's BLS24-509 key, with version 4 of the provider transactions. Once an owner lattice key
is registered, the ECDSA owner key signs nothing for the masternode. The owner can give the
collateral a **predefined withdrawal address**: from `K` blocks after it is first set, a spend of
the collateral must pay that address its full value. After a deadline, a masternode without its
lattice keys is banned. The rules activate with `DEPLOYMENT_PQAI` (dashpay/dash#8317).

## Motivation

The keys a masternode answers to today are ECDSA (owner, voting, collateral) and BLS12-381
(operator). An attacker who can compute discrete logarithms can take any of them from its
public form. ML-DSA keys can be registered before that happens, and authority can move to them
while the old keys are still safe. The withdrawal address protects the collateral against the
day its ECDSA key falls: whoever then holds that key can send the coins only to the address
the owner chose in advance.

## Activation

- All rules below apply from the first block in which `DEPLOYMENT_PQAI` (EHF, bit 16) is
  active. Its activation height is called `A`. Before it, version 4 of a provider transaction is
  refused (`bad-protx-version`) and nothing in this document runs: every InstantSend lock is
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

- The owner, voting and operator keys are of one level, ML-DSA-65, and are called lattice keys
  here. A key identifier names no role, and the context and message of every signature do.
  Algorithm ids 3 and 4 are not used (ML-DSA-44 and ML-DSA-87 in earlier drafts).
- ML-DSA signs in the hedged mode, pure (no pre-hash), with the context `DashPQMN/owner/v1`,
  `DashPQMN/voting/v1` or `DashPQMN/operator/v1`. An ML-DSA key is `KeyGen_internal` of a
  32-byte seed.
- A BLS24-509 key is the library's `KeyGen` of a 32-byte seed (draft-irtf-cfrg-bls-signature-07,
  section 2.3, with SHA-512). In this specification it signs nothing but its proof of possession.
  A BLS24-509 key never signs a provider transaction: it signs quorums, `mnauth`, governance and
  CoinJoin only (per the BLS24-509 quorums DIP). From the switch to BLS24-509 quorums, or from the
  activation of the ECDSA freeze (`ecdsa_freeze`, "Freeze of Large ECDSA-Only Coins",
  dashpay/dips#212), whichever comes first, provider transactions are signed with the
  masternode's lattice keys.
- **Key identifier:** `keyId = SHA256d(algorithmId (1) || CompactSize(len) || publicKey)`.
- **Messages:** `m = SHA256d(purpose (CompactSize string) || chainId (32) || role (1) || body)`.
  `chainId` is the hash of the network's genesis block, or on a devnet the hash of its devnet
  genesis block (block 1), so that two devnets do not share signatures.

| Purpose | `body` | Signed by |
|---|---|---|
| `DashPQMN/pop/v1` | `anchorType (1) || anchor (32) || keyId (32)` | the new ML-DSA key (proof of possession) |
| `DashPQMN/protx/v1` | `txType (2) || proTxHash (32) || sigHash (32)` | the owner or operator lattice key |
| `DashPQMN/vote/v1` | `proTxHash (32) || voteSignatureHash (32)` | the voting key (funding), the operator key (other votes) |
| `DashPQMN/gobject/v1` | `proTxHash (32) || objectSignatureHash (32)` | the operator lattice key |
| `DashPQMN/mnauth/v1` | `proTxHash (32) || mnauthSignHash (32)` | the operator lattice key |

- **Anchors:** type 1 is the masternode's `proTxHash` (in `ProUpRegTx` and `ProUpServTx`). Type 2 is
  `SHA256d(keyIDOwner (20) || pubKeyOperator (48, basic scheme) || keyIDVoting (20))` of a
  registration (in `ProRegTx`).
- **Proofs of possession.** An ML-DSA key signs `m_pop`, the message of purpose
  `DashPQMN/pop/v1`. A BLS24-509 key's proof is the one of the BLS signature draft
  (draft-irtf-cfrg-bls-signature-07, sections 3.3.2 and 3.3.3, PopProve and PopVerify):
  `sk * H_pop(pk)` over the 256-byte encoding of the public key and nothing else. A key or a
  proof that is the point at infinity is refused. The proof names no masternode, role or chain,
  so the anchor does not enter it, and one proof serves every transaction that registers the
  key. Whoever sees a key with its proof can therefore register both for another masternode
  while no masternode holds the key. The key's owner loses nothing but the use of that key
  (`bad-protx-dup-key`) and makes another.
- The operator lattice key and the BLS24-509 key are each one masternode's at a time
  (`bad-protx-dup-key`). Owner and voting keys may be shared, as `keyIDVoting` may today.
- A transaction that would leave one key id as both the operator lattice key and the owner or the
  voting key is refused (`bad-protx-pq-key-reuse`): the owner and voting keys are kept off the
  server, and the operator key lives on it. Keys distinct across masternodes are recommended too,
  though no rule checks that: the proof of possession of an ML-DSA key leaves the choice to its
  holder.

## Masternode state

`CDeterministicMNState` gains one field, `pq`:

| Field | Size | Meaning |
|---|---|---|
| `ownerKeyId`, `votingKeyId`, `operatorKeyId` | 32 each | zero: none |
| `withdrawalScript` | CompactSize + n | empty: no address |
| `operatorKeyHeight` | int32 | block that set the current `operatorKeyId`; -1 none |
| `quorumExcluded` | bool | from `S_q`: the masternode lacks a key of its full set |
| `bls24OperatorKey` | CompactSize + 0 or 256 | the key itself (no table) |
| `lockSetHeight` | int32 | `S`: block that first set the withdrawal address; -1 none. A replacement keeps it |

A state whose `pq` is null is stored as today. Otherwise bit 18 (`0x40000`) of the stored
`nVersion` is set and `pq` follows the last field; in a state diff `pq` is the field of mask
bit `0x800000`, written whole. `withdrawalScript` and `lockSetHeight` are both set or both
unset; a state that has one without the other is refused when read. The ML-DSA public keys are
kept in a table by identifier and travel in the snapshot. The full set is owner, voting
and operator, or operator alone for a shared masternode. Role 4 is not part of it.

## Transactions

The keys are carried by version 4 of `ProRegTx`, `ProUpServTx`, `ProUpRegTx` and `ProUpRevTx`
(special transaction types 1 to 4). Version 4 is valid from `A` on and has all fields of
version 3. Its new fields are set in bold below. Versions 1 to 3 keep their fields and bytes.

### Common structures

**`MnKeyEntry`**, a key as it is registered:

| Field | Type | Size | |
|---|---|---|---|
| `role` | uint8 | 1 | 1 to 4 |
| `pubKey` | byte[] | 3 + 1,952, or 3 + 256 for role 4 | CompactSize and the public key |
| `pop` | byte[] | 3 + 3,309, or 1 + 64 for role 4 | CompactSize and the proof of possession |

An entry has 5,268 bytes, or 325 for role 4. `pqKeys` is a CompactSize count and that many
entries, in ascending order of their roles, each role at most once (`bad-protx-pq-key`). More
than four do not parse.

**`MnKeySignature`**, a signature of a registered ML-DSA key:

| Field | Type | Size | |
|---|---|---|---|
| `pubKey` | byte[] | 1, or 3 + 1,952 | the key that signed. Its identifier must be the one the state names |
| `sig` | byte[] | 1, or 3 + 3,309 | signature over the `protx` message |

It has 5,267 bytes, or two zero bytes where nothing is signed with such a key.

The **`sigHash`** of a payload is the double SHA256 of its fields without `vchSig`, `sig`,
`pqSig` and `pqMoveSig`. The ECDSA, BLS and ML-DSA signatures of one payload all sign it, the
last inside the `protx` message. The new keys and the withdrawal address are thus signed.

### ProRegTx, version 4

| Field | Type | Size | Description |
|---|---|---|---|
| `nVersion` | uint16 | 2 | 4 |
| `nType` | uint16 | 2 | 0 regular, 1 EvoNode |
| `nMode` | uint16 | 2 | 0 |
| `collateralOutpoint` | COutPoint | 36 | |
| `netInfo` | extended network information | variable | as in version 3 |
| `keyIDOwner` | uint160 | 20 | hash of the ECDSA owner key |
| `pubKeyOperator` | byte[48] | 48 | BLS12-381 operator key, basic scheme |
| `keyIDVoting` | uint160 | 20 | hash of the ECDSA voting key |
| `nOperatorReward` | uint16 | 2 | |
| `payouts` | uint8 count, entries | variable | each `scriptPayout` (CompactSize + n) and `reward` (uint16) |
| `shares` | uint8 count, entries | variable | shared masternode only, else count 0: each `amount` (int64), `scriptRefund`, `scriptReward`, `keyIDOwner` |
| `joinSigs` | byte[65] each | 65 x shares | signature of each share owner |
| `nEarlyPeriodBlocks` | uint32 | 4 | |
| `nEarlyPenalty` | int64 | 8 | |
| `inputsHash` | uint256 | 32 | |
| `platformNodeID` | uint160 | 0 or 20 | EvoNode only |
| **`pqKeys`** | MnKeyEntry[] | variable | keys to register, anchor type 2 |
| `vchSig` | byte[] | variable | signature of the collateral's key, empty for a collateral of its own |
| **`pqMoveSig`** | MnKeySignature | 2 or 5,267 | see "The predefined withdrawal address" |

A shared masternode has no owner key, and its share owners set its voting key. So its
registration carries roles 3 and 4 only (`bad-protx-pq-shared`), and the consent hash that the
share owners sign ends, in version 4, with `pqKeys`. A registration may carry role 4 alone. From
`S_q` on a registration must carry its full set (`bad-protx-pq-keys-required`).

### ProUpServTx, version 4

| Field | Type | Size | Description |
|---|---|---|---|
| `nVersion` | uint16 | 2 | 4 |
| `nType` | uint16 | 2 | 0 regular, 1 EvoNode |
| `proTxHash` | uint256 | 32 | |
| `netInfo` | extended network information | variable | as in version 3 |
| `scriptOperatorPayout` | script | variable | |
| `inputsHash` | uint256 | 32 | |
| `platformNodeID` | uint160 | 0 or 20 | EvoNode only |
| **`pqKeys`** | MnKeyEntry[] | variable | keys of roles 3 and 4 that the masternode does not have, anchor type 1 |
| `sig` | byte[96] | 96 | BLS12-381 signature of the operator, basic scheme |
| **`pqSig`** | MnKeySignature | 2 or 5,267 | signature of the operator's ML-DSA key |

### ProUpRegTx, version 4

| Field | Type | Size | Description |
|---|---|---|---|
| `nVersion` | uint16 | 2 | 4 |
| `proTxHash` | uint256 | 32 | |
| `nMode` | uint16 | 2 | 0 |
| `pubKeyOperator` | byte[48] | 48 | BLS12-381 operator key, basic scheme |
| `keyIDVoting` | uint160 | 20 | hash of the ECDSA voting key |
| `payouts` | uint8 count, entries | variable | as in `ProRegTx` |
| `inputsHash` | uint256 | 32 | |
| **`pqKeys`** | MnKeyEntry[] | variable | keys to set or replace, anchor type 1 |
| **`withdrawalScript`** | script | variable | withdrawal address to set or replace. Empty: no change |
| **`collateralSig`** | byte[] | 1 or 66 | consent of the collateral's key to `withdrawalScript`. Empty without one |
| `vchSig` | byte[] | 1 or 66 | signature of the ECDSA owner key |
| **`pqSig`** | MnKeySignature | 2 or 5,267 | signature of the ML-DSA owner key |

### ProUpRevTx, version 4

| Field | Type | Size | Description |
|---|---|---|---|
| `nVersion` | uint16 | 2 | 4 |
| `proTxHash` | uint256 | 32 | |
| `nReason` | uint16 | 2 | |
| `inputsHash` | uint256 | 32 | |
| `sig` | byte[96] | 96 | BLS12-381 signature of the operator, basic scheme |
| **`pqSig`** | MnKeySignature | 2 or 5,267 | signature of the operator's ML-DSA key |

### Size

The payload of a provider transaction of version 4 may have 31,498 bytes: the 10,000 of every
other payload and the 21,498 that the new fields of the largest one take, a `ProUpRegTx` with
all four roles, a withdrawal address and a `pqSig`.

### Who signs

Who has to sign follows from the masternode's state in the list of the block's parent (in the
mempool, the tip's list), as for every provider transaction.

| Transaction | The masternode has | Signatures |
|---|---|---|
| `ProUpRegTx` | no ML-DSA owner key | `vchSig`; `pqSig` is empty |
| `ProUpRegTx` | an ML-DSA owner key | `pqSig` of that key; `vchSig` is empty |
| `ProUpServTx`, `ProUpRevTx` | no ML-DSA operator key | `sig`; `pqSig` is empty |
| `ProUpServTx`, `ProUpRevTx` | an ML-DSA operator key | `sig`, and `pqSig` of that key |

A transaction of version 3 or lower cannot carry a `pqSig` and is refused where one is needed.
A `ProUpRegTx` with an ECDSA signature where the ML-DSA key signs is
`bad-protx-pq-ecdsa-retired`. A missing `pqSig`, one of another key, or one where the masternode
has no such key is `bad-protx-pq-auth`, and one that does not verify is `bad-protx-pq-sig`.

The ECDSA and BLS12-381 signatures in the table end with other DIPs. From the switch to BLS24-509
quorums, `sig` is empty (96 zero bytes) and `pqSig` alone authorises the operator's transactions
(dashpay/dips#201). From the activation of the ECDSA freeze, every provider transaction needs a
lattice key's signature (dashpay/dips#212). So neither an owner nor an operator can register a
first lattice key with its old key after these heights.

### Who sets which key

- **The owner** sets and replaces keys of every role, with a `ProUpRegTx`. The keys that the
  ECDSA owner key sets must include the owner key (`bad-protx-pq-bootstrap`), which takes its
  place from the next block on. From the second deployment (`pqai2`) the ECDSA owner key may
  not name another role 4 key than the one the masternode has, if it has one
  (`bad-protx-bls24-auth-key-set`).
- **The operator** adds its own keys, roles 3 and 4, with a `ProUpServTx`, together or one after
  the other. It adds a key only while the masternode has none of that role, and never replaces one
  (`bad-protx-pq-auth`). "Who signs" applies as to its other transactions: once the masternode has
  a role 3 key, that key signs for the role 4 key too. A `ProUpServTx` names no other role
  (`bad-protx-pq-key`). The same transaction may revive the masternode. Until the operator has
  registered its role 3 key, whoever holds its BLS12-381 key can register others. The owner
  replaces those by naming the right ones, or by appointing an operator again.
- **A key that a transaction does not name stays.** So the owner and the operator of an
  existing masternode add their keys in two transactions, in either order, and neither needs the
  other's keys.
- **A change of the BLS12-381 operator key** (`ProUpRegTx`, `ProUpSharedRegTx`) and a
  `ProUpRevTx` remove both operator keys with the operator's other fields. A `ProUpRegTx` that
  names another BLS12-381 key may name the new operator's keys as well. One that repeats the
  BLS12-381 key resets nothing of the operator and does not ban the masternode.
- A shared masternode has no owner key, so nobody replaces a key of its operator. The operator can
  still add the one that is missing, also where the registration carried role 4 alone. To replace
  one, the share owners appoint an operator with another BLS12-381 key.

In a block, a transaction must also be authorised by the state that the block has built so far.
A key that a block registers signs from the next block on, and a key that a block replaces
signs nothing behind its replacement (`bad-protx-pq-auth`). An operator's transaction of version 4
is also invalid behind one that gave the masternode another BLS12-381 key (`bad-protx-sig`).

### Version of the masternode list

The version of a masternode's state is also the version of its entry in the simplified
masternode list. No state has version 4: a transaction of version 4 leads to the version that
version 3 leads to. What the entry says of the new keys is under
[Simplified masternode list](#simplified-masternode-list).

One case differs. The state of an EvoNode is raised to version 3 by a `ProUpServTx` only, because
its Platform addresses have to be spelled out. A `ProUpRegTx` of version 3 is refused before
that while the state has an address. A `ProUpRegTx` of version 4 that has one payout and repeats
the operator key is accepted and leaves the state at its version, with or without an address, so
that the owner's keys do not wait for the operator.

### Mempool

This is a policy of nodes and not a rule for blocks. Two updates of the owner, or two of the
operator, do not wait together if one of them sets keys. An update of the owner and one of the
operator wait together, unless both name the same key. A `ProUpServTx` that sets keys is not
taken while an update waits that changes the operator's keys. The reverse is taken, and a miner
puts the `ProUpServTx` first, which is the one valid order. So a waiting `ProUpServTx` that names
another key does not keep the owner's update out. As for the BLS12-381 key alone, only one change
of the operator's keys waits at a time, and a `ProUpRevTx` counts as one.

## Simplified masternode list

Light clients check votes with the keys of the simplified masternode list (DIP-0004). The entry of
a masternode that has a `votingKeyId` or an `operatorKeyId` therefore has it too. An entry may have
these fields, in this order:

| Bit of `extFlags` | Field | Size | Present |
|---|---|---|---|
| 0 (`0x01`) | `pubKeyOperatorBls24` | 256 | see the BLS24-509 quorums DIP |
| 1 (`0x02`) | `votingKeyId` | 32 | the masternode has a voting lattice key |
| 2 (`0x04`) | `operatorKeyId` | 32 | the masternode has an operator lattice key |

- **In the hash** that goes into `merkleRootMNList`, one byte `extFlags` and then the fields follow
  the last field of DIP-0004's entry. An entry with none of the fields has no such byte: its hash is
  as before, so nothing changes until a masternode has a key.
- **In a message** the same bytes follow the same field, and bit 14 (`0x4000`) of the entry's
  `nVersion` says so. Without that bit, `nVersion` is the version. A reader refuses an entry whose
  `extFlags` is zero or has a bit it does not know.
- They are sent to peers of protocol version 70300 or higher. An older peer gets the entry without
  them. The root it computes is then not the one in the coinbase, so it has to be updated. It has to
  be for the coinbase payload of `pqai` in any case.
- The owner key is not in the entry, as `keyIDOwner` is not. Identifiers and not keys are, because
  two keys of 3,000 masternodes would take 11.7 MB and two identifiers take 0.2 MB.

**Public keys.** A light client asks for the keys of the identifiers with `getmnkeys`, a vector of
1 to 100 identifiers. The answer `mnkeys` is a vector with a byte string
`algorithm id (1) || CompactSize(len) || public key` for each identifier the node knows, in the
order of the request. SHA256d of such a string is the identifier, so the client needs no other proof.
Both messages are for peers of protocol version 70300 or higher. A request for more than 100
or for none scores 100.

## The predefined withdrawal address

- **Set** by a `ProUpRegTx` with a `withdrawalScript`. From the first block in which the ECDSA
  freeze is active, the lattice owner key has to sign it (`bad-protx-ecdsa-retired`; "Provider
  transactions" in "Freeze of Large ECDSA-Only Coins", dashpay/dips#212). The script is P2PKH, P2SH
  or a post-quantum output (dashpay/dips#202), and is not the collateral's own
  (`bad-protx-pq-withdrawal-address`). The collateral is an output of one key, P2PKH or P2PK
  (`bad-protx-pq-withdrawal-collateral`). A `collateralSig` without a `withdrawalScript`, or an
  address for a masternode that has no lattice owner key and gets none in the same transaction, is
  `bad-protx-pq-withdrawal`.
  `collateralSig` is the collateral key's message signature over:

      <address> is the withdrawal address of Dash masternode <proTxHash> (collateral <txid>:<n>)

  `<address>` is the address as a wallet shows it: for a post-quantum output, its Bech32m
  address (`dash1x…`, `tdash1x…`; dashpay/dips#204), rebuilt from the script's bytes.
  `<proTxHash>` and `<txid>` are 64 lower-case hexadecimal digits as RPCs and wallets show a
  transaction id, which is the reverse of the serialized byte order. `<n>` is decimal.

  This consent and the owner's signature on the transaction are all that an address needs,
  whatever its script. The owner key alone cannot name an address, so whoever holds the
  collateral's key is neither robbed nor locked out by it. The address itself signs nothing: a
  P2PKH or P2SH address does not prove either that someone can spend from it, and a
  post-quantum output commits to a tree of scripts, no key of which speaks for all of them. The
  holder of the collateral's key compares the address in the text with the one its wallet shows.

  The signature is one that `signmessage` makes: 65 bytes, a header byte `27 + recid + 4·compressed`,
  then `R` and `S` of 32 bytes each, big-endian. One that recovers another key is
  `bad-protx-pq-withdrawal-consent`. The owner's signature covers the consent, so nobody else can
  change its encoding. The text needs no name of a chain: a `proTxHash` and a collateral are of one
  chain, and the address shows whether that is mainnet.

  An address can be replaced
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
    (`bad-collateral-withdrawal-address`). An output pays the address if its script has the
    same bytes as `withdrawalScript`, whatever the kind of the address.
  - *Move rule:* a `ProRegTx` that spends the collateral carries `pqMoveSig`
    (`bad-protx-pq-move-auth`), and the output it names as its collateral pays the address
    (`bad-protx-pq-move`), so the address's key stays unpublished. A payment to the address
    in another output does not stand in for it. The collateral's key signs an input of that
    `ProRegTx`, so a move needs a signer that signs special transactions with their payload.
    A collateral whose key is held by a device that signs only ordinary transactions and
    messages is withdrawn to the address instead and registered anew from there.
- **`pqMoveSig`** is the owner lattice key's signature over the `protx` message of the new
  registration, with the `proTxHash` of the masternode whose collateral it spends. A `ProRegTx`
  may carry it from `A` on, with or without an address on that collateral. The masternode then
  leaves the list with the transaction, and the new one starts without an address. Such a
  `ProRegTx`:
  - has its collateral among its own outputs, and is not a shared masternode;
  - carries a role 1 key;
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

**Post-quantum outputs.** Once the ECDSA freeze is active ("Freeze of Large ECDSA-Only
Coins", dashpay/dips#212), a withdrawal to a P2PKH or P2SH address makes a new output of the
collateral's value that rests on ECDSA alone. That output is no longer a listed collateral, so it
is frozen when spent. So:

- A withdrawal address may be a post-quantum output from `A` on, as it may be P2PKH or P2SH.
  It needs no height of its own: `pqai` also activates the rules that protect what is paid to
  such an output, so no address can be set before they are in force.
- A registration that brings its collateral may hold it in a post-quantum output from the block
  on which masternode payout and collateral scripts may be ones: `pqai` active and the
  masternode payout height reached, or the freeze locked in where the chain allows payouts from
  then on. Until that block a collateral cannot be moved to a post-quantum withdrawal address,
  because the output that the move rule asks for is refused as a collateral
  (`bad-protx-collateral-dest`): it is withdrawn there, and the masternode registered anew with
  another collateral. From that block on the move gives the new masternode a post-quantum
  collateral. A registration on a collateral that exists still needs a P2PKH collateral, whose key
  signs it (`bad-protx-collateral-dest`), and from the freeze on it is refused altogether.
- A post-quantum collateral gets no withdrawal address (`bad-protx-pq-withdrawal-collateral`):
  no ECDSA key controls it, and no key consents for it. A spend of it checks a post-quantum
  signature, which the freeze does not apply to.
- The RPC shows the withdrawal address as `withdrawalAddress`, whatever its kind.

## InstantSend

A spend of a collateral that does not pay its withdrawal address stops being valid at `S + K`.
An InstantSend lock on such a transaction must therefore not bind when that happens. Three rules
ensure it. They apply from `A`. The lock format, request ids, votes and quorum selection are
unchanged.

- **No lock for a spend of a collateral that has an address.** A masternode votes on no input
  of, and signs no lock for, a transaction one of whose inputs is the collateral of a masternode
  that has a withdrawal address, in force or not. That is judged by the list of the tip and, for
  a transaction that a block of the chain holds, by the list of that block's parent; a block
  that has left the chain does not count. It is judged before the votes and again before the
  masternode's share of the lock, which may follow a recovered input signature that arrives
  later. A masternode that cannot read the list it needs signs nothing. Such a transaction is
  confirmed by a block and its ChainLock, as a provider transaction is: a miner takes it, and a
  ChainLock signer accepts it, once it is ten minutes old.
- **Until the block that sets an address is final, setting it conflicts with a spend of the
  collateral.** A block is final here when it is in the chain that the node judges by and is
  ChainLocked or `nInstantSendKeepLock` blocks deep in it (24 on mainnet, 6 elsewhere), whether
  ChainLocks are enabled or not. For InstantSend, a
  `ProUpRegTx` with a `withdrawalScript` counts as a spend of the collateral of the masternode it
  names, in addition to its own inputs. As for two transactions that spend one coin:
  - a node that holds a lock on a transaction that spends the collateral refuses the
    `ProUpRegTx` (`tx-txlock-conflict`) and a block that carries it (`conflict-tx-lock`), unless
    that block is ChainLocked; a ChainLocked block removes the lock and every lock that builds
    on it. A block that carries the `ProUpRegTx` and a spend of the collateral is judged by that
    spend alone;
  - a lock that arrives for a transaction that spends the collateral, or that spends from an
    unconfirmed transaction that does, while the block at `S` is in the chain and not final, is
    a lock that conflicts with a mined transaction: the block is invalidated. The collateral is
    looked up in the tip's list and in the list before every block of the chain that the node
    knows to hold a spend of it. That is decided before the lock is stored; a node that cannot
    read a list it needs for it does not take the lock;
  - a mempool holds such a `ProUpRegTx` or a spend of that collateral, whichever it saw first
    (`protx-dup`, `txn-mempool-conflict`), a package does not hold both
    (`protx-conflicting-package`), and a lock on the spend removes the `ProUpRegTx`.
- **Once that block is final, a lock on a spend of the collateral does not bind.** A node
  disregards and removes a lock, with every lock that builds on it, if one of the lock's inputs
  is the collateral of a masternode that has a withdrawal address set in a final block. It asks
  this where a lock would otherwise decide: when a lock arrives (the lock is not taken), when a
  transaction or a block conflicts with a lock it holds (the transaction or block is not refused
  for that lock), and when a transaction arrives that a lock was waiting for (it is treated as a
  transaction without a lock). In a block the masternode is looked up in the list of the block's
  parent, otherwise in the tip's. A node that cannot read that list, or does not yet know the
  block to be final, lets a lock it holds bind until it can. A lock that arrives for a
  transaction that spends from an unconfirmed transaction one of whose inputs is such a
  collateral, while none of the lock's own inputs is, is neither taken nor removed: that
  transaction may still be mined below `S + K`, and the lock then binds. The node judges the
  lock again after every block it connects and takes it once that transaction is mined.

So a lock on a spend of the collateral and a chain in which an address was set afterwards
exclude each other while the choice is open, by the rule that decides between a lock and a
double spend; and once the chain has decided for the address, no node keeps the collateral from
its owner because of a lock. Nothing about locks is stored with the chain: a node decides from
its masternode lists, the locks it holds and the ChainLocks it knows.

**What this gives up.** A spend of a collateral that has an address, the withdrawal included, is
not confirmed by InstantSend: its recipient waits for a ChainLock. An owner who has a spend of the
collateral locked cannot set an address; that spend is final. If the block that sets an address
becomes final although a lock on a spend of the collateral exists (a ChainLock made against the
lock, or blocks connected while InstantSend was disabled), the lock is removed and the spend
remains valid, without a lock, below `S + K`.

**What this leaves open.** The rules above judge a lock against the chain and the transactions a
node has at the moment it asks. The following remain, each with the condition it needs:

- A decision that the block at `S` is final by its depth is relative to the tip it was made at.
  A node that removed a lock for it does not take the lock again after a reorganisation of fewer
  blocks than that depth, while a node that still holds the lock judges a replacing block by its
  parent and can refuse it. This needs a lock that a node kept next to the block at `S` (from
  blocks connected without checking them against locks) and no ChainLock on that block.
- A block that a node refused for a lock is not reconsidered when the lock stops binding, until
  a ChainLock on that block or on a later block of its branch. This needs a lock kept next to
  the block at `S` that was not yet final when the refused block arrived.
- A lock that a node still stores although it no longer binds keeps its own transaction treated
  as locked until a conflicting transaction or block removes it or the transaction is mined: it
  is reported as locked, admitted below the mempool's minimum fee, kept in a full mempool, and
  mined and ChainLocked without the ten-minute wait. This needs a lock kept next to a final block
  at `S` (from blocks connected without checking them against locks). The effects on the mempool,
  mining and ChainLocks end at `S + K`, from which the transaction cannot be mined; the report as
  locked lasts until the lock is removed.

With ChainLocks working, a block refused or accepted for any of these is settled by the next
ChainLock on its branch.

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
  use while DKGs succeed, with one more DKG interval of the longest-lived type. Where that type
  has a long interval (mainnet, testnet, devnets) this allows for one failed DKG of it; with
  regtest's 24-block intervals it is a slack of some blocks only.
- Where replacements do not form, a quorum formed before `S_q` stays in use past `T` and loses
  the members that are banned then. That happens when fewer valid masternodes have their full
  set than a quorum type's minimum size, so that its DKG does not start (80 for Platform's
  100-member quorums on mainnet), or when DKGs of a type fail one after another. Such a quorum
  signs with the members it has left, and not at all below its threshold. The ban is at a fixed
  height all the same: every node derives it from a block's ancestors alone. `protx pq_status`
  shows the counts to watch before `S_q`.
- **At `pqai2`:** a masternode without a role 4 key has no operator signature from the switch on
  and takes no seat in a BLS24-509 quorum until its operator, whose role 3 key then signs, or its
  owner gives it a key (per the BLS24-509 quorums DIP).

## Use sites

- **Governance.**
  - A masternode with a `votingKeyId` signs funding votes with that key (3,309 B). Its
    ECDSA vote is invalid.
  - With an `operatorKeyId`, operator-signed votes and triggers carry the BLS signature
    followed by the ML-DSA-65 signature (3,405 B), and both must verify.
  - A change of either key removes the votes that key signed, as today.
  - **What decides a superblock.** A vote counts only if the keys its masternode has in the list
    that the tally is made for signed it (the voting key for a funding vote on a proposal, the
    operator keys otherwise). For a superblock that is the list of the block's parent. A trigger
    counts as it was accepted: its maker's signature is checked when the trigger arrives, and a
    later change of the maker's operator keys, or its leaving the list, does not void it. The
    rule for votes holds for BLS and ECDSA keys as for lattice keys. Two nodes that do not hold
    the same votes can still differ until the votes reach both. A masternode whose operator keys
    changed after it voted for a trigger votes again with the next block.
  - A vote or a trigger with a lattice signature of a masternode that has no lattice key for it, or
    one without of a masternode that has, is dropped without penalty: it was signed before the keys
    were registered, or the receiver is a block behind. Any other signature that does not verify is
    penalised as before.
    Only a trigger has the longer signature; another governance object with one is malformed.
  - A node keeps up to 10,000 votes on objects it does not know, of any kind of signature.
- **`mnauth`.** A masternode with an operator lattice key appends `CompactSize || sig` over the
  `mnauth` message.
  - For `G` blocks after `operatorKeyHeight`, the BLS signature alone is accepted.
  - From `operatorKeyHeight + G` both are required; a missing lattice signature leaves an
    ordinary peer.
  - A node keeps each BLS-only connection of such a masternode until the tip reaches
    `operatorKeyHeight + G`, however long that takes, and closes it then.
  - A masternode that holds the key its entry names, on a connection on which it authenticated
    without it (the connection is older than the key), sends a further `MNAUTH` with both
    signatures once its tip reaches `operatorKeyHeight + 1 + (n mod s)`, where `s = max(G / 4, 1)`
    and `n` is the first 8 bytes of its `proTxHash` as a little-endian number, and again once
    its tip reaches that height plus `s` and plus `2 * s`. A peer that had not connected the block
    with the key when one arrived reads a later one. So its connections outlast the grace, also
    when many masternodes register their keys in one block.
  - A BLS-only connection never takes the place of one with both keys; one with both keys
    replaces an older BLS-only one. A node closes a connection that authenticated with a lattice
    key other than the one the entry names.
  - A node reads at most four `MNAUTH` on a connection; the fifth scores 100. Of a peer that is
    authenticated already, a further one must name the same masternode and carry a lattice
    signature, or it scores 100. It is ignored where the receiver's list names no lattice key for
    the masternode, because the receiver may be a block behind.
  - A lattice signature that fails scores 10 in a further `MNAUTH`, and in a first one from
    `operatorKeyHeight + G`. Before that height, a first `MNAUTH` whose BLS signature verifies
    and whose lattice signature does not authenticates by the BLS key alone.
  - The operator node holds its key from `-masternodepqkey=<seed>`.
  - `masternode status` reports `MISSING` or `MISMATCH`.

## Cost of the key checks in a block

A signature or proof of an ML-DSA-65 key takes 71 µs to check and has 3,309 bytes. That is less
time per byte than an ECDSA signature takes, so the size limit of a block is enough. A BLS24-509
proof of possession takes 7.9 ms and has 325 bytes with its key (both times measured with
`bench_dash` on one x86-64 machine). A 2 MB block of registrations with such keys would take about 25 seconds.

So the `pqKeys` of all provider transactions of a block may have at most **100** entries of role 4:
less than a second of a node's time. A block with more is `bad-blk-bls24-keys`, before any of its
keys is checked. A miner's template stays within the limit.

Within a transaction the proofs of possession are checked last: after every check of the list,
the collateral and the inputs hash, and after the authorising signature. A node's mempool checks
them only once the transaction's input scripts verify, so that a peer has to sign real inputs
before a proof is checked for it.

## Compatibility

- **Nodes.** Before activation, nothing changes for nodes or peers. From `A`, nodes without
  this specification reject version 4 of the provider transactions. On mainnet and testnet `pqai` is
  `NEVER_ACTIVE` until its dates are set.
- **Stored format.** A data directory of a node with this code differs only in states that
  carry `pq`.
- **Clients.** A light client, and any other program that parses or hashes entries of the simplified
  list, has to know the new fields of its entry before the first masternode registers a key.
  `protx diff` shows them, and `protx info`, `list` and `listdiff` show `state.pq`.
- **Wallets and hardware.** Wallets sign the consent text with `signmessage`. A hardware wallet
  that shows only a hash requires the user to compute it on a second machine.
- **Open before mainnet.**
  - The global orphan-vote cache evicts the entry it has held longest. A masternode that signs
    enough votes on objects that do not exist can churn it. That delays votes and loses
    none.
  - A Dash Ledger app that shows the message text.

## Planned extension: authorisation by a collateral leaf

Not part of this specification's rules, and not required for its activation. Once post-quantum
outputs are specified (dashpay/dips#202), a masternode whose collateral is such an output may be
authorised by a leaf of the collateral's own tree, beside `MnKeySignature`: the leaf script, its control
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

[`dip-pq-masternode-keys/gen_vectors.py`](dip-pq-masternode-keys/gen_vectors.py) computes these from
this text with the Python standard library alone, except for the BLS24-509 public key and proof.

- **BLS24-509, from the library's frozen set** (`src/bls24/vectors/signatures.json`,
  `prove_possession/01`):
  - secret 2 (52 bytes, big-endian)
  - `keyId` = `19678b8ffd79d699da2cdbd3897033dc1fbd926ee49f906218c066600723202e`
  - proof = `91ec18d02fd48ee1827aaac80ce9c044d12c9093b48f952a7717afd98c5025e783380cc58c5df1e079abe5b3210479003728ae1adcd3035f0b62c5d498764eb4`
  - `verify_possession/02` to `/12` are refused: another key's proof, the key's encoding signed
    with another secret, the proof offered for the key's negative, the signature tag, a 32-byte
    message in place of the key's encoding, the other ordinate, infinity as key, proof or both,
    a key or a proof outside its group.
- **Key identifier** of an ML-DSA-65 public key of 1,952 bytes `0x11`:
  `5073ba1283d420cdf9050f60a404eac8ff0b284c72981966258f6681e604f9b0`.
- **Messages**, with `chainId` = `80 81 … 9f`:
  - proof of possession of an operator key (role 3) with `keyId` = `c0 c1 … df` for the masternode
    `40 41 … 5f` (anchor type 1):
    `9bc9ec1ebdaf4aa27a9e9107542f03a373c85a44bea5fc8aa0ee3245bd449159`
  - the owner key's signature of a `ProUpRegTx` of the masternode `40 41 … 5f` with `sigHash` =
    `20 21 … 3f`: `9090a1439e48df51c05ac51adcf4b584680a28942afdc30c10b92b5fff92f30e`
  - the registration anchor of 20 bytes `0x11`, 48 bytes `0x22` and 20 bytes `0x33`:
    `475c7cd6b043cebd00d8aaa6f9263250d3f3ebb41e83936ee2af66cd4d9fc26a`
- **Payloads of version 4.** They show the encoding only: they are not valid transactions.
  `proTxHash` is `01` and 31 zero bytes, `inputsHash` is `02` and 31 zero bytes. In a key entry,
  each byte of the key and the proof is `0x01`, `0x02`, `0x03` or `0x44` for role 1, 2, 3 or 4. In a `pqSig`, each byte
  of the key and the signature is `0x07`. Hashes are double SHA256.

  | Payload | Bytes | Hash of the payload | `sigHash` |
  |---|---|---|---|
  | `ProUpRegTx`, `nMode` 0, zero `pubKeyOperator` and `keyIDVoting`, no payouts, four keys, `withdrawalScript` `5220` and 32 bytes `0x55`, `collateralSig` 65 bytes `0x66`, empty `vchSig`, `pqSig` | 21,636 | `8ec6c56523c886fce5e715be71e5ba9877091b8b9ad08ccd3544893e5cab9b6e` | `a68be11452617b2b600c4f3fdbeaff8f7c59c36a0f5267ae99840ef4f793cad9` |
  | the same with every new field empty | 143 | `78e8ae5c5b0c9649f1f27b4e596863973c3024e9d6c38a011d187cecc5a1f670` | `49124f7c0157c26bb46af0851536456f5a8ec88064133c1f1ecf47847e135cfd` |
  | `ProUpRevTx`, `nReason` 0, `sig` of zero bytes, `pqSig` | 5,431 | `d15de84c63b42064a1a8f492526b0effe4b20f3e6d4e0da038cd5a05f4f79c39` | `fabd7fad5e2cbe271883010468ae9c96600fbcc84998884aa7cd7111f063f716` |

- **Sizes:**

  | Item | Bytes |
  |---|---|
  | `MnKeyEntry`, roles 1 to 3 | 5,268 |
  | `MnKeyEntry`, role 4 | 325 |
  | `MnKeySignature` | 5,267 |
  | New fields of the largest `ProUpRegTx` | 21,498 |
  | New fields of the largest `ProRegTx` | 21,397 |
  | New fields of the largest `ProUpServTx` | 5,596 |
  | New field of the largest `ProUpRevTx` | 5,267 |
  | `pq` of a state without an address or a role 4 key | 107 |

- **Entry of the simplified list:** version 2, a regular masternode, with `proRegTxHash` `0102…1f20`,
  `confirmedHash` `2122…3f40`, the address 1.2.3.4:9999, `pubKeyOperator` 48 bytes `44`,
  `keyIDVoting` 20 bytes `33` and `isValid` true. The identifiers are 32 bytes `55` (voting) and 32
  bytes `66` (operator).

  | `extFlags` | Hash |
  |---|---|
  | no such byte | `13d12fb61206e757579aea044638f1b5456202f0abb1634d54d144fcda69c18c` |
  | `02` | `78c90056bdc1619edb14d70537d19de51ad93a7c2fa9b82b8bc4a95e8ab596ee` |
  | `04` | `55f27654f85ebbc3ebae1946ec4888c09e19d8cd4adefa4d8ffe95b8aee6fb5c` |
  | `06` | `4c23383d0a0e4b11f6dcf4983ca764a4c03fe7d7fd8d05123cd55524e401334f` |

- **Consent signature** (regtest): the collateral key is the secret `01` repeated 32 times
  (compressed, address `yXQsTFfMUkAa7j9TeKQXn8woS8umNDzGPn`); it signs, with the message prefix
  of `signmessage`,

      yhozmHU7FQB5jjRzpHw2erMSpDUmQgQNo6 is the withdrawal address of Dash masternode 0102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f20 (collateral 2122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f40:1)

  for the masternode whose `proTxHash` is serialized as `201f…0201` and the collateral outpoint
  serialized as `403f…2221 01000000`. The signature with the nonce of RFC 6979 (header `0x1f` = 27 + recid 0 + 4) is
  `1fc84d6da204ec852aac78997b5b1181e5c875972581b5262e05d9a89e4c19ea451d0cb3446dc22f7f815804ead088406b4d9f7f9cea5a2a0a1cb2d4c92d1d0820`.
- **Consent signature for a post-quantum address** (regtest), with the same collateral key,
  masternode and collateral. `withdrawalScript` is
  `5220404142434445464748494a4b4c4d4e4f505152535455565758595a5b5c5d5e5f`; the text is

      tdash1xpqyzsjrg3z5v36gf99yknzdfe84q52j2d2924jhtpv45k6ut40978e7dgz is the withdrawal address of Dash masternode 0102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f20 (collateral 2122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f40:1)

  and the signature (header `0x1f` = 27 + recid 0 + 4) is
  `1f39ff828c824a84bb7a5544f5815916fc6a6147a50b864de806c3e12516803f7853bf85af1c3b07dc0521472b9a3a27916fce490e20967c1fee303825aba26e62`.
- **ML-DSA:** the FIPS 204 ACVP vectors for `KeyGen_internal` and the hedged signature pass in
  `mldsa_tests`.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
