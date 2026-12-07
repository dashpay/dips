<pre>
  DIP: XXXX
  Title: Segregated Witness for Platform State Transitions
  Chain: Platform
  Author(s): Lukasz Klimek
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Created: 2026-12-07
  Requires: 11, 30
  License: MIT License
</pre>

## Table of Contents

1. [Abstract](#abstract)
1. [Motivation](#motivation)
1. [Prior Work](#prior-work)
1. [Specification](#specification)
    * [Terminology](#terminology)
    * [Parameters](#parameters)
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
the transition is signed again. Witnesses have a size limit of their own, do not count against
the block size, and may be deleted by a node once their block is applied.

This DIP specifies the two byte strings, the id, the limits, the fee rule, the activation and
what a client has to do. It relies on the witness sidecar that Tenderdash carries beside a
block ([dashpay/tenderdash#1673](https://github.com/dashpay/tenderdash/pull/1673)).

## Motivation

Platform is adding post-quantum signature schemes. Their signatures are 2,420 to 7,856 bytes,
and some forms carry a public key of up to 2,001 bytes with the signature. An ECDSA
signature is 65 bytes. A state transition that moves credits is a few hundred bytes without its
signature, so with a post-quantum signature more than nine tenths of it is authorization data.

Today that data is part of the one byte string a state transition is. As a consequence it:

* counts against the block size, so a block holds an order of magnitude fewer transitions;
* is stored for as long as the block is stored, and sent to every node that syncs the block;
* is part of the hash that names the transition, so a transition signed again, or one whose
  signature a relaying node altered, has another id.

A signature matters while the network decides whether to accept a transition. Once the block is
committed, the commit vouches for it.

## Prior Work

* [BIP 141](https://github.com/bitcoin/bips/blob/master/bip-0141.mediawiki): Segregated Witness
  (Consensus layer)
* [ZIP 244](https://zips.z.cash/zip-0244): Transaction Identifier Non-Malleability
* [DIP 11](dip-0011.md): Identities
* [DIP 30](dip-0030.md): Replay Attack Prevention and State Transition Nonces
* Witnesses for Post-Quantum Spends, the draft DIP for Dash Core in
  [dashpay/dips#203](https://github.com/dashpay/dips/pull/203), referred to below as the Core
  witness DIP
* Segregated witness in Tenderdash, the draft specification and ADR D002 in
  [dashpay/tenderdash#1673](https://github.com/dashpay/tenderdash/pull/1673), referred to below
  as the Tenderdash specification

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
| Authorization slot | One thing a transaction needs a proof for: the signature of an identity key, the spend of an address input, a proof of possession |
| Declaration | What the transaction says about a slot: its kind and everything about it that the fee depends on |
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
| `MAX_TRANSACTION_BYTES` | 65,535 | Largest transaction. It is the limit of a state transition in the legacy form at activation |
| `MAX_WITNESS_BYTES` | 65,535 | Largest witness of one transaction |
| `BLOCK_MAX_WITNESS_BYTES` | to be set before activation | `Block.MaxWitnessBytes` of the Tenderdash specification: largest witness sidecar of a block |
| `ACTIVATION_VERSION` | to be assigned | The Platform protocol version that activates this DIP |

`BLOCK_MAX_WITNESS_BYTES` is chosen from measurements of proposal propagation and of signature
verification time at that size. It MUST be positive, and together with the block size limit it
MUST stay within the bound the Tenderdash specification sets for the two.

### Forms of a state transition

A state transition is in the legacy form or in the split form. The first byte tells them apart:
a transaction in the split form starts with `SPLIT_FORM_MARKER`, and no serialization in the
legacy form does. Every other first byte is read as the legacy form.

A state transition kind whose authorization is a signature has both forms. A kind that is
authorized only by a zero-knowledge proof has the legacy form only; a later version of this DIP
may define a split form for it.

### The transaction

```text
transaction = SPLIT_FORM_MARKER || SPLIT_FORM_VERSION || content || declarations
```

* `content` is the byte string that is signed in the legacy form of the same state transition:
  its serialization without the signatures, the id of the signing key, the address witnesses
  and the proofs of possession. It starts with the kind of the state transition.
* `declarations` is the number of authorization slots, followed by the declaration of each slot
  in [slot order](#authorization-slots). Integers and byte strings in it are encoded as
  Platform serializes them elsewhere, in the shortest encoding.

A parser MUST refuse a `SPLIT_FORM_VERSION` it does not know, a number of slots that differs
from the number the content requires, a declaration of a kind the content does not require at
that position, and bytes after the last declaration.

### Authorization slots

The slots of a transaction are, in this order:

1. the identity key slot, if the state transition is signed by a key of an identity;
1. the asset lock key slot, if it is funded by an asset lock;
1. one proof of possession slot for each key the state transition adds that requires a proof of
   possession, in the order the content lists the keys;
1. one address slot for each address input, in the order the content lists the inputs.

| Kind | Slot | Declaration | Witness entry |
| --- | --- | --- | --- |
| `0` | Identity key | The id of the signing key | The signature. For a key type whose signature in the legacy form is preceded by the public key, the public key, then the signature |
| `1` | Asset lock key | Nothing | The signature |
| `2` | Proof of possession | Nothing | The signature made with the key being added |
| `3` | Address, P2PKH | Nothing | The signature |
| `4` | Address, P2SH | The number of signature checks the redeem script performs | The signatures and the redeem script |
| `5` | Address, P2PQKH, carried key | The key type | The public key and the signature |
| `6` | Address, P2PQKH, stored key | The key type | The signature |
| `7` | Address, P2PQKH, key to be stored | The key type and the public key | The signature |
| `8` | Address, P2PQSH | The threshold, and for each key of the set, in the order the address commits to them, its key type and whether it signs | For each key of the set, the public key and the signature if it signs, the hash of the public key otherwise |

Every other kind is invalid until a later version of this DIP defines it.

With kind `7` the public key is part of the transaction. Storing it for the address is an effect
of the state transition, as it is when a witness asks for it in the legacy form.

### The witness

```text
witness = WITNESS_VERSION || entry of slot 1 || ... || entry of slot n
```

Each byte string of an entry is preceded by its length. A witness has exactly one encoding:

* lengths are in the shortest encoding;
* a signature and a public key have the exact length of their scheme and key type;
* an entry contains what the table above lists for its kind, in that order, and nothing else;
* nothing follows the last entry.

A verifier MUST refuse a witness that differs from the encoding of what it decodes to. It MUST
verify each signature strictly, so that no second byte string is a valid signature of the same
message under the same key by a party without the private key:

* an ECDSA signature is valid only in its low-S form;
* an ML-DSA signature is verified as the Core witness DIP specifies for its ML-DSA key types:
  the hint decoded strictly, `‖z‖∞ < γ1 − β`, exact lengths;
* a composite signature is valid only if each half is valid under its own rule.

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
transition id = SHA256(transaction)     for the split form
transition id = SHA256(state transition) for the legacy form, as before this DIP
```

The transition id of the split form is the `TxID` of the Tenderdash specification. It does not
depend on the witness.

There is no second identifier at the Platform level. The `WTxID` of the Tenderdash
specification names a pair inside a node's mempool and is not exposed to clients.

### Validity

A state transition in the split form is authorized when its pair is complete and:

1. every entry matches its declaration: the kind, the key type, the number of signature checks,
   the keys that sign;
1. every signature verifies over the transaction, with the key the slot names: the identity key
   with the declared id, the key of the asset lock, the key being added, the key or script the
   address commits to;
1. for kind `7`, the declared public key hashes to the address;
1. for kind `6`, a public key is stored for the address and has the declared type.

A node MUST treat a stripped or malformed pair, and a pair that is not authorized, as it treats
a legacy-form transition with an invalid signature:

* it is refused without a fee;
* a proposer MUST NOT include it in a block;
* a block that contains one is invalid.

No rule may accept such a transition into a block with an error result, whatever the reason the
authorization failed.

Every other rule of a state transition (structure, nonces, balances, state) applies to the
content as it applies in the legacy form. Replay protection is that of [DIP 30](dip-0030.md)
and is unchanged: nonces are part of the content.

### Execution and fees

The result of executing a block is a function of its transactions and of the state before it.
It MUST NOT depend on any witness, nor on whether witnesses were supplied. This covers the
state root, the result, the fee and the events of each transition, and the validator set
updates.

The fee of a state transition in the split form is computed from the transaction:

* each slot is charged the verification fee of its declared kind: the fee the same check has in
  the legacy form for the same key type and the same form of address witness;
* a key to be stored (kind `7`) is charged as it is in the legacy form;
* there is no fee per byte of witness.

A node that holds the witness checks it against the declarations
([Validity](#validity), rule 1). A node that executes a committed block without its witnesses
charges the same fee.

### Size limits

* A transaction MUST NOT be longer than `MAX_TRANSACTION_BYTES`.
* A witness MUST NOT be longer than `MAX_WITNESS_BYTES`.
* The witnesses of a block, encoded as its sidecar, MUST NOT be longer than
  `BLOCK_MAX_WITNESS_BYTES`. Witness bytes do not count against the block size limit.

A transition that breaks the first or second limit is refused without a fee.

### Activation

This DIP activates with Platform protocol version `ACTIVATION_VERSION`, by the protocol upgrade
mechanism of Platform. It needs no deployment on the Core chain.

Let `A` be the first block of `ACTIVATION_VERSION`.

* Block `A` returns a consensus parameter update that sets the Tenderdash consensus version to
  3 and `Block.MaxWitnessBytes` to `BLOCK_MAX_WITNESS_BYTES`. Block `A` itself has no witness
  sidecar.
* A state transition in the split form is valid in a block of height greater than `A`. At a
  lower height, and at `A`, it is refused without a fee as not active.
* The legacy form stays valid after activation, for every kind and every key type. A later
  protocol version may retire it.

Every validator MUST run software that implements Tenderdash consensus version 3 before it
signals `ACTIVATION_VERSION`.

### Node obligations

* A node validates the witness of a transition before it admits the transition to its mempool,
  and a validator validates the witnesses of a block before it votes for the block.
* A node MAY execute a committed block without its witnesses only where the Tenderdash
  specification allows omission: below a trust anchor its operator configured, and when it
  replays blocks it already applied. It then skips authorization and applies every other rule.
* A node MAY delete the witnesses of blocks it has applied and keep the blocks. It keeps the
  witnesses of recent blocks for the retention window the Tenderdash specification sets.
* A node MUST NOT answer for a transition id from a stripped copy as if it were the state
  transition.

### Client obligations

A client is anything that builds, signs or submits a state transition.

1. Before activation on the network it talks to, a client uses the legacy form. After
   activation it SHOULD use the split form for every kind that has one.
1. A client signs the whole transaction. A signing device is shown, and signs, the transaction
   including the id of the signing key and the declarations.
1. A client produces only signatures a strict verifier accepts, ECDSA signatures in the low-S
   form included.
1. A client takes the transition id from the transaction as specified above. It MUST NOT hash a
   serialization that contains signatures to name a split-form transition.
1. A client submits the transaction and the witness together. A gateway carries them as two
   fields and does not split or join them.
1. A client that signs the same transaction again MAY submit it again. It gets the same
   transition id, and MUST treat an answer that the id is already known or already committed
   as the first submission having been accepted.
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
| Deleting witnesses | With the block only | Alone, after the block is applied |
| ML-DSA verification | Strict | The same rule |

### Why the transaction is exactly what is signed

A byte of the transaction that no signature covered could be changed by anyone who relays it,
and the id would change with it. Signing everything also means a witness cannot authorize
another transaction.

The legacy form does not sign the id of the signing key. In the split form the fee depends on
the type of that key, so the id has to be in the transaction, and what is in the transaction is
signed.

### Why the transaction declares its witnesses

A node that executes an old block without its witnesses has to compute the same fees as the
validators did. The fee of a check depends on the key type and, for an address, on the form of
its witness, so the transaction says which, and a node that has the witness checks that the
two agree. The schemes in use have fixed signature and key lengths, so a declaration also fixes
the length of its entry.

### Why a key to be stored is in the transaction

Storing the public key of an address writes state. State written from witness bytes could not
be reproduced without them.

### Why both forms stay valid

Block `A` cannot carry witnesses, and the mempool holds legacy-form transitions when it is
proposed. Clients upgrade on their own schedule. Transitions of the two forms never share an
id or a signature, because the marker is part of what is signed and hashed.

### Why there is no fee per witness byte

Platform charges no fee per byte of a state transition today: stored bytes are paid for when
they are stored, and each signature is paid for per check. Witness bytes are not stored in
state. The limit per block bounds what a block can carry. A price per byte can be added by a
later protocol version on the declared lengths, without changing the forms.

### Why proofs are left in the legacy form

The transitions of the shielded pools are authorized by a proof and signatures that sign a
digest of their own. Whether that digest can stay as it is when the proof moves to a witness
needs its own analysis, and those transitions are not what post-quantum signatures enlarge.

## Backwards Compatibility

* State transitions in the legacy form stay valid, with the id they have today. Identities,
  addresses and keys need no migration.
* A node that does not implement this DIP cannot follow the chain past block `A`.
* A client that does not implement this DIP keeps working with the legacy form.
* A tool that reads state transitions from blocks finds transactions without signatures after
  activation. To check a signature it needs the witness sidecar of the block, which a node may
  have deleted.
* The same intent sent in both forms is two state transitions with two ids. The nonce lets one
  of them execute.
* Dash Core is not affected. Asset lock proofs and the Core transactions they refer to do not
  change. The Core witness DIP and this DIP activate independently.

## Security Considerations

* **Nodes that omit witnesses.** A node that executes without witnesses relies on the commit of
  the block. It reaches another state root, and stops, if any result depends on a witness. The
  rule in [Execution and fees](#execution-and-fees) is what prevents this, and an
  implementation SHOULD test every block with witnesses, without them, and with other valid
  witnesses for the same transactions.
* **Unauthorized transitions in a block.** A node that omits witnesses executes every
  transition of a committed block as authorized. A rule that let an unauthorized transition
  into a block with an error result would make such a node apply it.
* **Malleability.** A third party that can turn a valid witness into another valid one changes
  the space a transition takes in a block and defeats the mempool's memory of refused pairs.
  The single encoding and the strict verification in [The witness](#the-witness) are what
  prevent it.
* **Refused pairs.** Anyone can submit a known transaction with a broken witness. A node MUST
  NOT let that block the complete pair: what it remembers about a refused pair is remembered
  for that pair, not for the transition id.
* **History.** After witnesses are deleted, the evidence that an old transition was authorized
  exists only on nodes that kept them. The chain does not guarantee that such nodes exist.
* **Consensus signatures.** This DIP changes no signature of the validators. It does not make
  consensus post-quantum.

## Test Vectors

To be added with the reference implementation: a transaction and its witness for each slot
kind, with the transition id; a transaction signed twice with a randomized scheme, with one id
and two witnesses; witnesses that a strict verifier refuses (a high-S signature, a longer
length encoding, bytes after the last entry, an entry that does not match its declaration); a
legacy-form and a split-form transition of the same intent, with their two ids.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
