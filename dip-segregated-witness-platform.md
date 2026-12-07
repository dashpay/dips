<pre>
  DIP: XXXX
  Title: Segregated Witness for Platform State Transitions
  Chain: Platform
  Author(s): Łukasz Klimek
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Created: 2026-12-07
  Requires: 11, 17, 18, 30
  License: MIT License
</pre>

## Table of Contents

1. [Abstract](#abstract)
1. [Motivation](#motivation)
1. [Prior Work](#prior-work)
1. [Specification](#specification)
    * [Terminology](#terminology)
    * [Parameters](#parameters)
    * [Encoding](#encoding)
    * [Forms of a state transition](#forms-of-a-state-transition)
    * [The transaction](#the-transaction)
    * [Authorization slots](#authorization-slots)
    * [The witness](#the-witness)
    * [Signatures](#signatures)
    * [Transition id](#transition-id)
    * [Validity](#validity)
    * [Execution and fees](#execution-and-fees)
    * [Size limits](#size-limits)
    * [Activation](#activation)
    * [Node obligations](#node-obligations)
    * [Client obligations](#client-obligations)
1. [Rationale](#rationale)
1. [Backwards Compatibility](#backwards-compatibility)
1. [Security Considerations](#security-considerations)
1. [Test Vectors](#test-vectors)
1. [Copyright](#copyright)

## Abstract

A Platform state transition is submitted as two byte strings: a *transaction*, which says what
to do, and a *witness*, which proves that the transaction is authorized. The transaction is
exactly what is signed. The witness holds the signatures and the public keys carried with them.
The id of a state transition is the hash of the transaction alone, so it does not change when
the transition is signed again. A witness counts toward the size limit of its state transition.
The witnesses of a block have a limit of their own, do not count against the block size, and
may be deleted by a node once their block is older than a retention window.

This DIP specifies the two byte strings, the id, the limits, the fee rule, the activation and
what a client has to do. It relies on the witness sidecar that Tenderdash carries beside a
block ([dashpay/tenderdash#1673](https://github.com/dashpay/tenderdash/pull/1673)).

## Motivation

Platform is adding post-quantum signature schemes. Their signatures are 2,420 to 7,856 bytes,
and some forms carry a public key of up to 2,001 bytes with the signature. An ECDSA signature
is 65 bytes. A state transition that moves credits is a few hundred bytes without its
signature, so with a post-quantum signature more than nine tenths of it is authorization data.

Today that data is part of the one byte string a state transition is. As a consequence it:

* counts against the block size, so a block holds an order of magnitude fewer transitions;
* is stored for as long as the block is stored, and sent to every node that syncs the block;
* is part of the hash that names the transition, so a transition signed again, or one whose
  signature a relaying node re-encoded, has another id.

A signature matters while the network decides whether to accept a transition. Once the block is
committed, the commit vouches for it.

## Prior Work

* [BIP 141](https://github.com/bitcoin/bips/blob/master/bip-0141.mediawiki): Segregated Witness
  (Consensus layer)
* [ZIP 244](https://zips.z.cash/zip-0244): Transaction Identifier Non-Malleability
* [DIP 11](dip-0011.md): Identities
* [DIP 17](dip-0017.md) and [DIP 18](dip-0018.md): Dash Platform Payment Addresses
* [DIP 30](dip-0030.md): Replay Attack Prevention and State Transition Nonces
* Witnesses for Post-Quantum Spends, the draft DIP for Dash Core in
  [dashpay/dips#203](https://github.com/dashpay/dips/pull/203), referred to below as the Core
  witness DIP
* Segregated witness in Tenderdash, the draft specification and ADR D002 in
  [dashpay/tenderdash#1673](https://github.com/dashpay/tenderdash/pull/1673), referred to below
  as the Tenderdash specification
* Tenderdash consensus version 3, the hard fork that activates the Tenderdash specification
  together with the full consensus parameter commitment
  ([dashpay/tenderdash#1593](https://github.com/dashpay/tenderdash/pull/1593)) and same-block
  randomness ([dashpay/tenderdash#1583](https://github.com/dashpay/tenderdash/pull/1583))

The post-quantum address types (P2PQKH and P2PQSH) and the key types this DIP names by number
are not specified by a DIP yet. They are defined by Platform protocol version 16; the key type
numbers are listed in the draft DIP for their derivation,
[dashpay/dips#206](https://github.com/dashpay/dips/pull/206).

## Specification

The key words "MUST", "MUST NOT", "SHOULD", "SHOULD NOT" and "MAY" in this document are to be
interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).

### Terminology

Where a term exists in the Core witness DIP it is used with the same meaning.

| Term | Meaning |
| --- | --- |
| Legacy form | A state transition as one byte string that contains its signatures: the serialization in use before this DIP |
| Split form | A state transition as a pair of a transaction and a witness |
| Transaction | The byte string of the split form that says what to do. It is what Tenderdash puts in a block. It corresponds to the base form of the Core witness DIP |
| Witness | The byte string of the split form that authorizes the transaction. Tenderdash carries it in the witness sidecar of the block |
| Kind | The type of a state transition: the first byte of its legacy form |
| Authorization slot | One thing a transaction needs a proof for: the signature of an identity key, the spend of an address input, a proof of possession |
| Declaration | What the transaction says about a slot: its slot kind and everything about it that the fee depends on |
| Witness entry | The proof for one slot |
| Transition id | The 32 bytes that name a state transition |
| Complete | A pair whose witness is present and has a matching entry for every slot |
| Stripped | A transaction in the split form without its witness |
| Malformed | A pair whose witness does not match the transaction: an entry that does not match its declaration, a wrong number of entries, bytes that are not the one encoding of the entries, or a witness beside a legacy-form transition |

A stripped copy has the transition id of the complete pair and is not that state transition.

### Parameters

| Name | Value | Meaning |
| --- | --- | --- |
| `SPLIT_FORM_MARKER` | `0xff` | First byte of a transaction in the split form |
| `SPLIT_FORM_VERSION` | `0x00` | Second byte of a transaction in the split form |
| `WITNESS_VERSION` | `0x00` | First byte of a witness |
| `MAX_STATE_TRANSITION_BYTES` | 65,535 | Largest state transition, Platform's `max_state_transition_size`: in the legacy form its bytes, in the split form the transaction and the witness together |
| `MAX_WITNESS_BYTES` | optional; if set, below `MAX_STATE_TRANSITION_BYTES` | Largest witness of one transaction, counted inside `MAX_STATE_TRANSITION_BYTES`. Without it a witness is bounded by the total alone |
| `BLOCK_MAX_WITNESS_BYTES` | to be set before activation, at least 65,539 | `Block.MaxWitnessBytes` of the Tenderdash specification: largest witness sidecar of a block |
| `WITNESS_RETENTION` | to be set before activation | `Block.WitnessRetention` of the Tenderdash specification: number of the latest blocks whose witness sidecars every node keeps |
| `ACTIVATION_VERSION` | to be assigned | The Platform protocol version that activates this DIP |

`BLOCK_MAX_WITNESS_BYTES` is chosen from measurements of proposal propagation and of signature
verification time at that size. It MUST be at least `MAX_STATE_TRANSITION_BYTES` plus the
4 bytes one witness of that length takes more in the sidecar (a tag byte and a 3-byte length),
so that every valid witness fits in a block. Together with the block size limit it MUST stay within the
bound the Tenderdash specification sets for the two.

`WITNESS_RETENTION` covers the time a validator may be offline and still catch up from its
peers. A node needs up to `WITNESS_RETENTION` times `BLOCK_MAX_WITNESS_BYTES` of storage for
the witnesses it keeps.

### Encoding

This DIP uses the encoding of Platform state transitions: bincode 2 with big-endian byte order
and variable-length integers.

| Notation | Encoding |
| --- | --- |
| `u8(n)` | One byte |
| `bool(b)` | `0x00` for false, `0x01` for true |
| `varint(n)` | `n < 251`: the byte `n`. `n < 2^16`: `0xfb`, then `n` in 2 bytes. `n < 2^32`: `0xfc`, then `n` in 4 bytes. Otherwise `0xfd`, then `n` in 8 bytes. Multi-byte values are big-endian. Only the shortest of these encodes `n` |
| `bytes(b)` | `varint(length of b)`, then `b` |
| `hash32(h)` | The 32 bytes of `h`, with no length in front |

A decoder of this encoding accepts a longer `varint` for a small number. A parser of a
transaction or a witness therefore MUST encode what it decoded again and MUST refuse the input
unless the result is byte for byte the input. This is what "the one encoding" means below.

Two facts about the legacy form are relied on:

* the legacy form of each of the 30 kinds starts with the kind as a `varint`, in the shortest
  encoding one byte from `0x00` to `0x1d`, and its decoder refuses a first byte `0xff`;
* every signature of a legacy-form state transition outside a shielded bundle is made over
  the same byte string, the *signed bytes*. The signatures inside a bundle sign a digest of
  the bundle's own and are not concerned by this DIP. They start with the same kind byte, and contain every field except the
  signatures, the id of the signing key, the address witnesses, the proofs of possession, and
  the id of a new identity, which is derived.

### Forms of a state transition

A state transition is in the legacy form or in the split form. The first byte tells them apart:
a transaction in the split form starts with `SPLIT_FORM_MARKER`. Every other first byte is read
as the legacy form.

A state transition that carries a shielded bundle (a zero-knowledge proof with its actions),
in itself or in a token transition of a batch, has the legacy form only. Every other state
transition has both forms. By kind:

| Kind | State transition | Split form | Slots, in order |
| --- | --- | --- | --- |
| 0 | Data contract create | Yes | Identity key |
| 1 | Data contract update | Yes | Identity key |
| 2 | Batch | Yes, unless a token transition in it carries a shielded bundle | Identity key |
| 3 | Identity create | Yes | Asset lock key, proofs of possession |
| 4 | Identity top up | Yes | Asset lock key |
| 5 | Identity credit withdrawal | Yes | Identity key |
| 6 | Identity update | Yes | Identity key, proofs of possession |
| 7 | Identity credit transfer | Yes | Identity key |
| 8 | Masternode vote | Yes | Identity key |
| 9 | Identity credit transfer to addresses | Yes | Identity key |
| 10 | Identity create from addresses | Yes | Proofs of possession, address inputs |
| 11 | Identity top up from addresses | Yes | Address inputs |
| 12 | Address funds transfer | Yes | Address inputs |
| 13 | Address funding from asset lock | Yes | Asset lock key, address inputs |
| 14 | Address credit withdrawal | Yes | Address inputs |
| 15 | Shield | No | |
| 16 | Shielded transfer | No | |
| 17 | Unshield | No | |
| 18 | Shield from asset lock | No | |
| 19 | Shielded withdrawal | No | |
| 20 | Identity create from shielded pool | No | |
| 21 | Shield from identity | No | |
| 22 | Identity top up from shielded pool | No | |
| 23 | Identity key limits update | Yes | Identity key |
| 24 | Contract user moderation | Yes | Identity key |
| 25 | Contract fee claim | Yes | Identity key |
| 26 | Token shielded transfer with shielded fee | No | |
| 27 | Token unshield with shielded fee | No | |
| 28 | Token purchase from shielded pool | No | |
| 29 | Private document create from shielded pool | No | |

A transaction in the split form whose kind, or whose content, has the legacy form only is
refused without a fee, as in [Validity](#validity). A later version of this DIP may define a
split form for those.

### The transaction

```text
transaction = SPLIT_FORM_MARKER || SPLIT_FORM_VERSION || content || declarations
```

* `content` is the signed bytes of the same state transition in the legacy form. It starts with
  the kind.
* `declarations` is `varint(n)`, the number of authorization slots, followed by the declaration
  of each slot in [slot order](#authorization-slots).

A parser MUST refuse a `SPLIT_FORM_VERSION` it does not know, a number of slots that differs
from the number the content requires, a declaration of a slot kind the content does not require
at that position, bytes after the last declaration, and a transaction that is not the one
encoding of what it decodes to.

### Authorization slots

The slots of a transaction are, in this order:

1. the identity key slot, if the state transition is signed by a key of an identity;
1. the asset lock key slot, if it is funded by an asset lock;
1. one proof of possession slot for each key the state transition adds that requires a proof of
   possession, in the order the content lists the keys;
1. one address slot for each address input, in the order the content lists the inputs.

A declaration is `u8(slot kind)` followed by the fields of its slot kind. A key type is the
number Platform gives the type, as `u8`.

| Slot kind | Slot | Fields of the declaration | Witness entry |
| --- | --- | --- | --- |
| `0` | Identity key | `varint(id of the signing key)` | `bytes(signature)`. The byte string is the signature of the legacy form: for a key type whose signature is preceded there by the public key, it is the public key followed by the signature |
| `1` | Asset lock key | None | `bytes(signature)` |
| `2` | Proof of possession | None | `bytes(signature)`, made with the key being added |
| `3` | Address, P2PKH | None | `bytes(signature)` |
| `4` | Address, P2SH | `u8(checks)` | `bytes(redeem script)`, `varint(m)`, then `m` times `bytes(signature)` |
| `5` | Address, P2PQKH, carried key | `u8(key type)` | `bytes(public key)`, `bytes(signature)` |
| `6` | Address, P2PQKH, stored key | `u8(key type)` | `bytes(signature)` |
| `7` | Address, P2PQKH, key to be stored | `u8(key type)`, `bytes(public key)` | `bytes(signature)` |
| `8` | Address, P2PQSH | `u8(threshold)`, `varint(k)`, then for each of the `k` keys of the set, in the order the address commits to them, `u8(key type)` and `bool(signs)` | For each key of the set in the same order: `bytes(public key)` and `bytes(signature)` if it signs, `hash32(key hash)` otherwise |

Every other slot kind is invalid until a later version of this DIP defines it.

**Slot kind 4.** The redeem script is a multi-signature script of `m` signatures out of `n`
keys, as the legacy form accepts it. The entry holds exactly `m` signatures, the signature at
position `i` made by the key at position `p(i)` of the script, with
`p(1) < p(2) < ... < p(m)`. It holds no placeholder and no other entry. `checks` is `p(m)`,
counting positions from 1: the number of keys a verifier walks to match the last signature.
The positions are those of that walk: the verifier tries the keys in script order and matches
each signature to the first key, after the previous match, under which it verifies. This
settles `p` for a script that lists a key twice.

**Slot kind 7.** The public key is part of the transaction. Storing it for the address is an
effect of the state transition, also when the transition fails after it was authorized and
pays a penalty, as it is when a witness asks for it in the legacy form.

**Slot kind 8.** Exactly `threshold` keys have `signs` set. The key hash of a key is the hash
by which a P2PQSH address commits to that key, as Platform protocol version 16 defines it: the
tagged hash, under the tag `DASH_PLATFORM_P2PQSH_KEY`, of the key type as one byte followed by
the public key.

Slot kind 8 names the keys that sign. Slot kind 4 fixes the last of them; the others may be
any `m - 1` of the keys before it. The signers of a multi-signature spend therefore agree
before the first of them signs: on all signers for slot kind 8, on the last one for slot
kind 4.

### The witness

```text
witness = WITNESS_VERSION || entry of slot 1 || ... || entry of slot n
```

A witness is read together with its transaction: the declarations give the number of entries
and the shape of each. A witness has exactly one encoding:

* it is the one encoding of what it decodes to ([Encoding](#encoding));
* a signature and a public key have the exact length of their scheme and key type;
* an entry contains what the table above lists for its slot kind, in that order, and nothing
  else;
* nothing follows the last entry.

A verifier MUST verify each signature strictly, so that no second byte string is a valid
signature of the same message under the same key for a party without the private key:

| Scheme | Rule |
| --- | --- |
| ECDSA on secp256k1, 65-byte compact signature | `s` is in the lower half of the group order. The first byte is `27 + r`, plus 4 if the key is compressed, where `r` is the recovery id under which the signature recovers the key the slot names, or the key whose hash the slot names. No other first byte is valid, also where the key is known and need not be recovered |
| ECDSA on P-384 | Exactly 96 bytes, `r` then `s`, with `s` in the lower half of the group order |
| BLS12-381 | Exactly 96 bytes, the compressed encoding of a point of the signature group, in the correct subgroup |
| ML-DSA | As the Core witness DIP specifies for its ML-DSA key types: the hint decoded strictly, `‖z‖∞ < γ1 − β`, exact lengths |
| SLH-DSA | The exact length of the parameter set, verified by FIPS 205 `slh_verify` |
| Composite of ML-DSA and ECDSA P-384 | The two signatures at their exact lengths, each valid under its own rule |

The witness of a transition in the legacy form is empty.

### Signatures

Every signature in a witness is made over the whole transaction, from `SPLIT_FORM_MARKER` to
the last byte of `declarations`. Each scheme derives its message from those bytes as it derives
it from the signed bytes in the legacy form: the same hash where the legacy form hashes, the
same context string where it uses one.

The id of the signing key and the declarations are therefore signed. In the legacy form the id
of the signing key is not.

### Transition id

```text
transition id = SHA256(transaction)       for the split form
transition id = SHA256(state transition)  for the legacy form, as before this DIP
```

The transition id is a property of the bytes that were submitted. It is the `TxID` of the
Tenderdash specification, and for the split form it does not depend on the witness.

There is no second identifier at the Platform level. The `WTxID` of the Tenderdash
specification names a pair inside a node's mempool and is not exposed to clients.

### Validity

A state transition in the split form is authorized when its pair is complete and:

1. every entry matches its declaration: the slot kind, the key type, `checks`, the keys that
   sign;
1. every signature verifies strictly over the transaction, with the key the slot names: the
   identity key with the declared id, the key of the asset lock, the key being added, the key
   or script the address commits to;
1. for slot kind 4, the redeem script hashes to the address;
1. for slot kinds 5 and 7, the public key hashes to the address, and for slot kind 8 the
   threshold and the keys, each by its public key or its hash, hash to the address;
1. for slot kind 6, a public key is stored for the address and has the declared type.

A node MUST treat a stripped or malformed pair, and a pair that is not authorized, as it treats
a legacy-form transition with an invalid signature:

* it is refused without a fee;
* a proposer MUST NOT include it in a block;
* a block that contains one is invalid.

No rule may accept such a transition into a block with an error result, whatever the reason the
authorization failed.

Every other rule of a state transition (structure, nonces, balances, state) applies to the
content as it applies in the legacy form. Replay protection is that of [DIP 30](dip-0030.md)
and is unchanged: nonces, and the outpoint of an asset lock, are part of the content.

### Execution and fees

The result of executing a block is a function of its transactions and of the state before it.
It MUST NOT depend on any witness, on whether witnesses were supplied, nor on
`witness_part_set_header`, the part-set header of the witness sidecar that the Tenderdash
specification passes with a block. This covers:

* the state root;
* the result, the fee and the events of each transition;
* the validator set updates and the consensus parameter updates;
* the vote extensions, and whatever a node keeps from the execution of a block to answer later
  requests about that block.

The fee of a state transition in the split form MUST be computed from the transaction:

* each slot is charged the verification fee of its declaration: the fee the same check has in
  the legacy form for the same key type and the same form of address witness;
* slot kind 4 is charged `checks` ECDSA verifications;
* where the legacy form charges for hashing the signed bytes, the split form charges for
  hashing the transaction, by the length of the transaction;
* a key to be stored (slot kind 7) is charged as it is in the legacy form;
* there is no fee per byte of witness.

A node that holds the witness checks it against the declarations
([Validity](#validity), rule 1). A node that executes a committed block without its witnesses
charges the same fee.

### Size limits

* A state transition MUST NOT be longer than `MAX_STATE_TRANSITION_BYTES`: in the legacy form
  its bytes, in the split form the transaction and the witness together.
* Where `MAX_WITNESS_BYTES` is set, a witness MUST NOT be longer than it.
* The witnesses of a block, encoded as its sidecar, MUST NOT be longer than
  `BLOCK_MAX_WITNESS_BYTES`. Witness bytes do not count against the block size limit.

A transition that breaks the first or second limit is refused without a fee.

### Activation

This DIP activates with Platform protocol version `ACTIVATION_VERSION`, by the protocol upgrade
mechanism of Platform. It needs no deployment on the Core chain.

Let `A` be the first block of `ACTIVATION_VERSION`.

* Block `A` returns a consensus parameter update that sets the Tenderdash consensus version to
  3, `Block.MaxWitnessBytes` to `BLOCK_MAX_WITNESS_BYTES` and `Block.WitnessRetention` to
  `WITNESS_RETENTION`. It supplies every parameter group, as the full consensus parameter
  commitment requires of the update that activates version 3. Block `A` itself has no witness
  sidecar.
* A state transition in the split form is valid in a block of height greater than `A`. At a
  lower height, and at `A`, it MUST be refused without a fee as not active.
* The legacy form stays valid after activation, for every kind and every key type. A later
  protocol version may retire it.

A chain may start with this DIP active: at `ACTIVATION_VERSION` or a later protocol version,
with Tenderdash consensus version 3 and the parameters above in force from its first block, as
the Tenderdash specification allows. `A` is then the chain's initial height. Block `A` returns
no parameter update for this DIP. Both forms are valid from the first block, which may carry a
witness sidecar, and every other rule stated for the blocks after `A` applies from the second
block.

Every node MUST run software that implements Tenderdash consensus version 3 before block `A`:
block `A` already commits to the new parameters. A validator MUST NOT signal
`ACTIVATION_VERSION` before it does.

This DIP MUST NOT activate, and `BLOCK_MAX_WITNESS_BYTES` MUST NOT be raised, while the ABCI
transport of Drive cannot accept the largest request the parameters allow: a block of the block
size limit with a witness sidecar of `BLOCK_MAX_WITNESS_BYTES`, encoding overhead included. The
Tenderdash specification requires this of both ends of the ABCI connection.

### Node obligations

1. A node MUST validate the witness of a split-form transition before it admits the transition
   to its mempool.
1. When a node checks a transition in its mempool again after a block, it MUST apply the state
   rules again (nonces, balances, keys). It does not verify the witness again, because the
   witness was verified when the transition was admitted, unless the keys of the signing
   identity changed since then, for example because the signing key was disabled or replaced.
   It then MUST verify the witness again.
1. A validator MUST validate the witnesses of a block before it votes for the block.
1. A node MUST verify the signatures of a legacy-form transition whenever it executes the
   transition. They are part of the block and are never omitted.
1. A node authorizes split-form transitions when it admits them to its mempool, builds a block
   or decides on a block (`CheckTx`, `PrepareProposal` and `ProcessProposal` of the Tenderdash
   specification), never when it executes a block it accepted (`FinalizeBlock`). That
   execution, also when the node repeats it, treats every split-form transition of the block as
   authorized.
1. A node MAY accept a committed block without its witnesses only in the cases in which the
   Tenderdash specification omits them: for the block of a trust anchor its operator
   configured and that block's proven ancestors; when it replays, at start-up, a block it
   already applied and recorded a witness status for; and when it processes a block it saved
   with the status `omitted` and has not applied yet. It then skips the authorization of
   split-form transitions and MUST apply every other rule.
1. A node MAY delete the witnesses of blocks it has applied and keep the blocks, outside the
   retention window that the Tenderdash specification sets from `Block.WitnessRetention`.
1. A node MUST NOT admit to its mempool or relay a stripped copy as a complete state
   transition. For a committed transition a node MAY answer by its id without the witness, but
   MUST say that it does not hold the witness, as the Tenderdash specification distinguishes an
   empty witness from a sidecar the node does not hold.

### Client obligations

A client is anything that builds, signs or submits a state transition.

1. Before activation on the network it talks to, a client MUST use the legacy form. After
   activation it SHOULD use the split form for every state transition that has one.
1. A client MUST sign the whole transaction. A signing device MUST be given, and SHOULD show,
   the transaction including the id of the signing key and the declarations.
1. A client MUST produce only signatures a strict verifier accepts
   ([The witness](#the-witness)).
1. A client MUST take the transition id from the bytes it submits, in the form it submits them.
   It MUST NOT hash a serialization that contains signatures to name a split-form transition.
1. A client MUST submit the transaction and the witness together. A gateway MUST carry them as
   two fields and MUST NOT split or join them.
1. A client that signs the same transaction again MAY submit it again. It gets the same
   transition id. A node may answer that a transition with that id is held in its mempool, or
   that it was committed at a height. Neither answer is evidence: a held transition may still
   be dropped, and a node's answer proves nothing. The client MUST confirm the outcome only by a
   proof of state, the spent nonce and the effect of the transition, reading the result of the
   transition by its id.
1. A client that changes anything in the transaction, the nonce and the fee increase included,
   has built another state transition with another id.
1. A client MUST NOT rely on reading a witness back from the network. A node may have deleted
   it, and a witness returned beside a transaction is not proven by any proof of the
   transaction.

## Rationale

### Why the id does not cover the witness, when the Core txid does

The Core witness DIP keeps one transaction id that commits to every byte of the witness, by
putting a hash of the witness into the `scriptSig`. InstantSend locks, ChainLocks and Merkle
proofs name a Core transaction by its id, so on Core the id has to cover what was verified.

On Platform nothing names a state transition by its id to prove something about it. A proof is
a proof of state under a root that the validators signed, and the block commits to its
witnesses as a whole. The id is used to find the result of a transition, and for that it is
better that it stays the same when the transition is signed again. A signer that uses fresh
randomness for every signature, as hedged ML-DSA signing does, gives every retry another id in
the legacy form.

| | Core witness DIP | This DIP |
| --- | --- | --- |
| What the id covers | The base form, which holds a hash of each witness | The transaction; the block commits to the witnesses |
| Second identifier | None | None for clients; the mempool of a node uses one |
| Copies | Complete, stripped, malformed | The same terms |
| Witness bytes and block size | A quarter of their size counts, and a cap of their own | Not counted, and a cap of their own |
| Fee | By virtual size | By check, none by byte |
| Deleting witnesses | With the block only, in this first version | Alone, after the block is applied |
| ML-DSA verification | Strict | The same rule |

Deleting witnesses differs because the stores differ. The Core witness DIP stores a block in
the extended form and defines no way to keep a block and drop its witnesses, though it leaves
room for one. A Tenderdash block does not contain its witnesses and commits to them through
one field, so the block is stored, served and proven without them from the start.

### Why the transaction is exactly what is signed

A byte of the transaction that no signature covered could be changed by anyone who relays it,
and the id would change with it. Signing everything also means a witness cannot authorize
another transaction.

The legacy form does not sign the id of the signing key. In the split form the fee depends on
the type of that key, so the id has to be in the transaction, and what is in the transaction is
signed.

### Why execution does not depend on the witness part-set header

The header is committed in the block, so every node sees the same value, and depending on it
would not make nodes diverge. It is excluded so that the state is a function of the
transactions, not of which valid witnesses the proposer chose.

### Why the transaction declares its witnesses

A node that executes an old block without its witnesses has to compute the same fees as the
validators did. The fee of a check depends on the key type and, for an address, on the form of
its witness, so the transaction says which, and a node that has the witness checks that the
two agree. The schemes in use have fixed signature and key lengths, so a declaration also fixes
the length of its entry.

For a P2SH input the legacy form charges one ECDSA verification for each key the verifier
tries, which depends on which keys signed: two of three keys cost two verifications when the
first two sign and three when the last two do. `checks` declares that number, and the entry is
pinned to exactly the signatures that give it. The cost of this, and of the `signs` flags of a
P2PQSH input, is that the last signer of a P2SH input, and every signer of a P2PQSH input, is
fixed before anyone signs. Charging every spend for all
`n` keys would avoid that and overcharge most spends.

### Why a key to be stored is in the transaction

Storing the public key of an address writes state. State written from witness bytes could not
be reproduced without them.

### Why both forms stay valid

On a running chain block `A` cannot carry witnesses, and the mempool holds legacy-form
transitions when it is proposed. Clients upgrade on their own schedule. Transitions of the two forms never share an
id or a signature, because the marker is part of what is signed and hashed.

### Why the first byte of a compact ECDSA signature is fixed

A 65-byte compact signature starts with a byte that encodes a recovery id and whether the key
is compressed. Where the key is known, a verifier does not need that byte, and one that ignores
it accepts eight encodings of one signature. Fixing the byte leaves one.

### Why there is no fee per witness byte

Platform charges no fee per byte of a state transition today: stored bytes are paid for when
they are stored, and each signature is paid for per check. Witness bytes are not stored in
state. The limit per block bounds what a block can carry. A price per byte can be added by a
later protocol version on the lengths the declarations fix, without changing the forms. See
[Security Considerations](#security-considerations).

### Why state transitions with a shielded bundle are left in the legacy form

A shielded bundle is authorized by a proof and by signatures over a digest of its own. Whether
that digest can stay as it is when the proof moves to a witness needs its own analysis. Leaving
the bundle in the transaction and moving only the other signatures of such a transition would
be possible, and is left out to keep one rule: this version does not change a state transition
that carries a bundle.

## Backwards Compatibility

* State transitions in the legacy form stay valid, with the id they have today. Identities,
  addresses and keys need no migration.
* A node that does not implement this DIP cannot follow the chain past block `A`.
* A client that does not implement this DIP keeps working with the legacy form.
* A tool that reads state transitions from blocks finds transactions without signatures after
  activation. To check a signature it needs the witness sidecar of the block, which a node may
  have deleted.
* The same intent sent in both forms is two state transitions with two ids. What makes one of
  them execute is what prevents a replay today: the nonce, or for a transition funded by an
  asset lock the outpoint it consumes.
* This DIP does not change asset lock proofs, and it activates independently of the Core
  witness DIP. One interaction is outside its scope and has to be settled where asset lock
  proofs are specified: once the Core witness DIP is active, an asset lock transaction that
  spends a post-quantum output has a base and an extended form. Platform needs its outputs and
  its txid, which is taken from the base form, so a proof has to carry the base form or
  Platform has to read the extended one.

## Security Considerations

* **Nodes that omit witnesses.** A node that executes without witnesses relies on the commit of
  the block. It reaches another state root, and stops, if any result depends on a witness. The
  rule in [Execution and fees](#execution-and-fees) is what prevents this, and an
  implementation SHOULD test every block with witnesses, without them, and with other valid
  witnesses for the same transactions.
* **Unauthorized transitions in a block.** Every node executes the split-form transitions of a
  block it accepted as authorized, and a node that omits witnesses accepts a committed block
  without checking them. A rule that let an unauthorized
  transition into a block with an error result would make such a node apply it.
* **Malleability.** A third party that can turn a valid witness into another valid one changes
  the space a transition takes in a block and defeats the mempool's memory of refused pairs.
  The one encoding and the strict verification in [The witness](#the-witness) are what prevent
  it.
* **Refused pairs.** Anyone can submit a known transaction with a broken witness. A node MUST
  NOT let that block the complete pair: what it remembers about a refused pair is remembered
  for that pair, not for the transition id.
* **Verification that nobody pays for.** A refused pair pays no fee, and each distinct broken
  witness for a known transaction is a new pair that costs a node one verification. This is
  true of broken signatures today; with a stable id an attacker no longer has to build
  distinct transactions. What bounds it is what bounds it today: whatever limits a node applies
  to the peers it accepts transactions from, and the memory of refused pairs. Peer limits and
  penalties are out of scope of this DIP and of the Tenderdash specification.
* **Filling the witness space.** There is no fee per witness byte, and the largest signature
  is not the dearest to check, so the witness space of a block can be filled at a lower cost
  per byte than its transaction space. `BLOCK_MAX_WITNESS_BYTES` bounds the effect to delaying
  other transitions with large witnesses. Whether witness bytes need a price is open and is to
  be decided with that parameter.
* **History.** Once witnesses are deleted, the authorization of an old transition can no
  longer be shown independently. See [What is proven](#what-is-proven).
* **Consensus signatures.** This DIP changes no signature of the validators. It does not make
  consensus post-quantum.

### What is proven

| ID | Claim | Before this DIP | After this DIP |
| --- | --- | --- | --- |
| E1 | A state transition was included in a block | A `DataHash` proof of the state transition, signatures included | For the split form, a `DataHash` proof of the transaction, without signatures. The legacy form is unchanged |
| E2 | The key holder authorized the state transition | Implied by E1: the signatures are in the proven bytes | For the split form, needs the witness: the witness sidecar, checked against `Block.WitnessPartSetHeader` with the bytes of the block, whose part-set header the signed block id covers. There is no compact proof |
| E2' | E2 for a block whose witnesses were deleted | Not applicable: signatures are kept as long as the block | Cannot be shown independently. What remains is that the validators checked the witnesses before they voted, or an archive that kept the sidecar |
| E3 | The effect of a state transition | A state proof against the app hash | Unchanged |
| E4 | An RPC answer: a transition held or committed, a witness returned beside a transaction | Never evidence | Never evidence |

E2' is a loss of non-repudiation. After its witness is deleted, nobody can show from the chain
that the key holder authorized an old transition, only that the validators accepted it. A
compact proof of witnesses and the archival of sidecars are left for later.

## Test Vectors

To be added with the reference implementation:

* a transaction and its witness for each slot kind, with the transition id;
* a transaction signed twice with a randomized scheme, with one id and two witnesses;
* P2SH spends of two of three keys signed by the first two keys and by the last two, with their
  `checks`;
* witnesses that a strict verifier refuses: a high-S signature, a compact signature with each
  of the seven other first bytes, a longer `varint`, bytes after the last entry, a P2SH entry
  with a placeholder or with a signature that matches no key, an entry that does not match its
  declaration;
* a transaction with a longer `varint` in its declarations;
* a legacy-form and a split-form transition of the same intent, with their two ids.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
