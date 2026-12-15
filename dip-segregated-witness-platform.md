<pre>
  DIP: XXXX
  Title: Segregated Witness for Platform State Transitions
  Chain: Platform
  Author(s): Łukasz Klimek
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Created: 2026-12-07
  Requires: 11, 17, 18, 30, Full Consensus Parameter Commitment for Platform
  License: MIT License
</pre>

## Table of Contents

1. [Abstract](#abstract)
1. [Motivation](#motivation)
1. [Prior Work](#prior-work)
1. [Specification](#specification)
    * [Relation to the Parameter Commitment DIP](#relation-to-the-parameter-commitment-dip)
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
    * [Out of scope](#out-of-scope)
1. [Rationale](#rationale)
1. [Backwards Compatibility](#backwards-compatibility)
1. [Security Considerations](#security-considerations)
1. [Test Vectors](#test-vectors)
1. [Copyright](#copyright)

## Abstract

A Platform state transition is submitted as two byte strings: a *transaction*, which says what
to do, and a *witness*, which proves that the transaction is authorized. The witness holds the
signatures and the public keys carried with them. The transaction holds what is signed and,
after a two-byte marker that Tenderdash defines, a hash of the witness, which Tenderdash checks. The id of a state transition is the hash of the
transaction, so, as a Dash Core transaction id does, it commits to every byte of the witness.
A witness counts toward the size limit of its state transition.
The witnesses of a block have a limit of their own, do not count against the block size, and
may be deleted by a node once their block is older than a retention window. Archive nodes keep
every witness.

This DIP specifies the two byte strings, the id, the limits, the fee rule, the activation and
what a client has to do. It relies on the witness sidecar that Tenderdash carries beside a
block ([dashpay/tenderdash#1673](https://github.com/dashpay/tenderdash/pull/1673)).

The witness limits are consensus parameters. They are committed in the block header, held in
Drive's parameter record and set at activation as the
[Full Consensus Parameter Commitment for Platform](dip-consensus-parameter-commitment-platform.md)
DIP (the Parameter Commitment DIP) specifies. Both DIPs activate in the same hard fork.

## Motivation

Platform is adding post-quantum signature schemes. Their signatures are 2,420 to 7,856 bytes,
and some forms carry a public key of up to 2,001 bytes with the signature. An ECDSA signature
is 65 bytes. A state transition that moves credits is a few hundred bytes without its
signature, so with a post-quantum signature more than nine tenths of it is authorization data.

Today that data is part of the one byte string a state transition is. As a consequence it:

* counts against the block size, so a block holds an order of magnitude fewer transitions;
* is stored for as long as the block is stored, and sent to every node that syncs the block.

A signature matters while the network decides whether to accept a transition. Once the block is
committed, the commit vouches for it. The id keeps committing to the signatures, as it does
today and as the Core witness DIP keeps it for Core transactions, so moving them out of the
block loses no guarantee that names a transition by its id.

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
* [Full Consensus Parameter Commitment for Platform](dip-consensus-parameter-commitment-platform.md),
  referred to below as the Parameter Commitment DIP: the commitment of all consensus parameters in
  the block header, Drive's parameter record and the activation of Tenderdash consensus version 3,
  the hard fork that activates this DIP together with it. The Tenderdash side of it is specified in
  [dashpay/tenderdash#1593](https://github.com/dashpay/tenderdash/pull/1593)

The post-quantum address types (P2PQKH and P2PQSH) and the key types this DIP names by number
are not specified by a DIP yet. They are defined by Platform protocol version 16; the key type
numbers are listed in the draft DIP for their derivation,
[dashpay/dips#206](https://github.com/dashpay/dips/pull/206).

## Specification

The key words "MUST", "MUST NOT", "SHOULD", "SHOULD NOT" and "MAY" in this document are to be
interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).

### Relation to the Parameter Commitment DIP

* Both DIPs activate in one hard fork, as the Parameter Commitment DIP states in its
  [Relation to the Segregated Witness DIP](dip-consensus-parameter-commitment-platform.md#relation-to-the-segregated-witness-dip),
  and each lists the other in its `Requires` header.
* **Dependency direction.** This DIP uses the parameter record and the commitment of the
  Parameter Commitment DIP for its witness parameters. The Parameter Commitment DIP does not
  depend on the witness format or the sidecar: it commits `Block.MaxWitnessBytes` and
  `Block.WitnessRetention` as two ordinary fields of the block group, and it states the three
  rules about them that its Relation section lists.
* **Owners.** The Parameter Commitment DIP owns `ACTIVATION_VERSION`, block `A` (the activation
  block of a running chain), the activation mechanism, the parameter record, the activation
  parameter file and `InitChain`, including those three rules. This DIP owns the meaning, the
  bounds and the defaults of the two witness parameters, and every other rule about witnesses.

### Terminology

Where a term exists in the Core witness DIP it is used with the same meaning.

| Term | Meaning |
| --- | --- |
| Legacy form | A state transition as one byte string that contains its signatures: the serialization in use before this DIP |
| Split form | A state transition as a pair of a transaction and a witness |
| Transaction | The byte string of the split form that says what to do and commits to its witness. It is what Tenderdash puts in a block. It plays the role of the base form of the Core witness DIP, commitment included |
| Witness hash | Bytes 3 to 34 of a transaction: the SHA-256 hash of its witness, in the witness envelope of the Tenderdash specification |
| Body | What follows the witness hash in a transaction |
| Signed part | A transaction without its witness hash: what every signature covers |
| Witness | The byte string of the split form that authorizes the transaction. Tenderdash carries it in the witness sidecar of the block |
| Kind | The type of a state transition: the first byte of its legacy form |
| Authorization slot | One thing a transaction needs a proof for: the signature of an identity key, the spend of an address input, a proof of possession |
| Declaration | What the transaction says about a slot: its slot kind and everything about it that the fee depends on |
| Witness entry | The proof for one slot |
| Transition id | The 32 bytes that name a state transition |
| Block `A`, parameter record, activation parameter file | As the Parameter Commitment DIP defines them |
| Complete | A pair whose witness is present, matches the witness hash and has exactly one matching entry for every slot and nothing else |
| Stripped | A split-form transaction that is otherwise well formed, without its witness. A split-form transaction beside an empty witness is stripped. A stripped pair is the malformed pair with an empty witness |
| Malformed | A pair that fails the envelope check of the Tenderdash specification: a witness beside a transaction without the envelope marker (a legacy-form transition), an envelope beside an empty witness, an envelope beside a witness of another hash, an envelope shorter than 34 bytes, and an envelope of an unknown `ENVELOPE_VERSION`. Tenderdash drops it before Drive receives it |
| Invalid witness | A witness that passes the envelope check and does not match the transaction: an entry that does not match its declaration, a wrong number of entries, or bytes that are not the one encoding of the entries |

A stripped copy has the transition id of the complete pair and is not that state transition.

### Parameters

| Name | Value | Meaning |
| --- | --- | --- |
| `ENVELOPE_MARKER` | `0xff` | First byte of a transaction in the split form: the envelope marker of the Tenderdash specification |
| `ENVELOPE_VERSION` | `0x01` | Second byte of a transaction in the split form: the envelope version of the Tenderdash specification |
| `SPLIT_FORM_VERSION` | `0x00` | Version of the Platform split form, encoded as one fixed-width `u8` at the start of the body |
| `MAX_STATE_TRANSITION_BYTES` | 65,535 | Largest state transition, Platform's `max_state_transition_size`: in the legacy form its bytes, in the split form the transaction and the witness together |
| `MAX_TRANSITION_WITNESS_BYTES` | optional; if set, below `MAX_STATE_TRANSITION_BYTES` | Largest witness of one transaction, counted inside `MAX_STATE_TRANSITION_BYTES`. Each protocol version (`PlatformVersion`) defines whether the limit applies and its value for every node. Without it a witness is bounded by the total alone |
| `BLOCK_MAX_WITNESS_BYTES` | to be set before activation, at least 65,539 | Default of `Block.MaxWitnessBytes` of the Tenderdash specification: largest witness sidecar of a block |
| `WITNESS_BYTE_FEE` | 0 credits per byte (working value) | Protocol fee per billable witness byte. Set before deployment at a lower rate than the same bytes in the legacy form |
| `WITNESS_RETENTION` | to be set before activation | Default of `Block.WitnessRetention` of the Tenderdash specification: minimum number of the latest blocks whose witness sidecars a node keeps, of those it holds. An operator may keep more with a node-local setting, which is not a consensus value |
| `ACTIVATION_VERSION` | Defined by the Parameter Commitment DIP | The Platform protocol version that activates this DIP together with the Parameter Commitment DIP |

`BLOCK_MAX_WITNESS_BYTES` and `WITNESS_RETENTION` are defaults of the protocol version. Where a
rule of this DIP applies a limit to a block or a node, it means the value in force,
`Block.MaxWitnessBytes` or `Block.WitnessRetention`, which a genesis or an activation parameter
file may set otherwise. The 65,539-byte minimum applies to every positive
`Block.MaxWitnessBytes`. After activation, zero disables witnesses.

`BLOCK_MAX_WITNESS_BYTES` is chosen from measurements of proposal propagation and of signature
verification time at that size. It MUST be at least `MAX_STATE_TRANSITION_BYTES` plus the
4 bytes one witness of that length takes more in the sidecar (a tag byte and a 3-byte length),
so that every valid witness fits in a block by itself. Every other transaction of the block
takes at least 2 more bytes of the sidecar, for its entry, also an empty one. Together with the block size limit it MUST stay within the
bound the Tenderdash specification sets for the two.

`WITNESS_RETENTION` covers the time a validator may be offline and still catch up from its
peers. A node that syncs blocks older than that without a trust anchor obtains their witnesses
from archive nodes: nodes that delete no witness and no block and synced from the initial height
without a trust anchor, as the Tenderdash specification
describes them. Tenderdash keeps every witness by default, and the node tooling of the first
release configures every node to keep every witness and block, and ships no trust anchor: the
anchor is an operator setting only, which the first activation does not need. Keeping every
witness is transitional: the
target is dedicated archive nodes, with every other node deleting witnesses outside the
retention window. A network that activates this DIP MUST run archive nodes; how many is an
operational requirement that no protocol rule enforces. While both stay constant, the
retention window costs a node that deletes up to `WITNESS_RETENTION` times
`BLOCK_MAX_WITNESS_BYTES` of storage; an operator who keeps more than the minimum pays for that
many blocks. A node that keeps every witness grows with the chain.

The values in force come from Drive's parameter record and are committed by the block header:
the parameter record, the activation parameter file and its defaults, the `InitChain` paths, the
update of block `A`, later updates and the handling per network are specified by the
[Parameter Commitment DIP](dip-consensus-parameter-commitment-platform.md#the-parameter-record).
This DIP defines the meaning, the bounds and the defaults of the two witness parameters. It
requires the activation of segregated witness to state both `block.max_witness_bytes` and
`block.witness_retention` explicitly, with positive values, in the activation parameter file of
a running chain, in the file of a chain that starts active from a genesis below consensus
version 3, and in a genesis at consensus version 3 or higher. The consensus parameter mechanism has no
special case for them: an absent or zero value is taken as given, never replaced by a default.
Tenderdash enforces it in the validation of the update that raises the consensus version to 3
(the update of block `A` and an `InitChain` response that raises it) and of a genesis at
consensus version 3 or higher. Drive verifies both witness parameters before using the set.
If either is absent or not positive, Drive refuses to start, or stops at block `A`, with an error that names the file
([The activation parameter file](dip-consensus-parameter-commitment-platform.md#the-activation-parameter-file)).
The node tooling writes the values `BLOCK_MAX_WITNESS_BYTES` and `WITNESS_RETENTION` into the
file unless a network sets others.

If the chain starts at consensus version 3 or higher, both witness parameters MUST remain
positive after Tenderdash merges the genesis parameters with the application's
`ResponseInitChain.consensus_params`. Tenderdash refuses to initialize the chain if either
value is zero or negative. A later block parameter update may disable witnesses by setting
`block.max_witness_bytes` to zero. While zero is in force, a block MUST contain no witness
envelope and MUST omit `WitnessPartSetHeader`. It carries no sidecar. See
[Block validity in the Tenderdash specification](https://github.com/dashpay/tenderdash/blob/c54448f66d36683a83f5bd33aaebc02bb1e9630f/spec/core/segregated-witness.md#block-validity).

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
  the same byte string, the *signed bytes*. The signed bytes start with the same kind byte,
  and contain every field except the signatures, the id of the signing key, the address
  witnesses, the proofs of possession, and the id of a new identity, which is derived. The
  signatures inside a shielded bundle sign a digest of the bundle's own and are not concerned
  by this DIP.

### Forms of a state transition

A state transition is in the legacy form or in the split form. The first byte tells them apart:
a transaction in the split form starts with `ENVELOPE_MARKER`. Every other first byte is read
as the legacy form.

In the split form a state transition is two byte strings: the transaction and the witness. The
witness is not part of the transaction; only its SHA-256 hash is. The declarations of the
authorization slots are in the transaction, as signed bytes, not replaced by a hash, because fees
and execution need them without the witness.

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
transaction  = ENVELOPE_MARKER || ENVELOPE_VERSION || witness hash || body
body         = u8(SPLIT_FORM_VERSION) || content || declarations
witness hash = SHA256(witness)
```

* The first 34 bytes are the witness envelope of the Tenderdash specification. Tenderdash
  checks the witness hash against the witness before Drive receives the pair, and drops a pair
  that fails the check.

* `content` is the signed bytes of the same state transition in the legacy form. It starts with
  the kind.
* `declarations` is `varint(n)`, the number of authorization slots, followed by the declaration
  of each slot in [slot order](#authorization-slots).
* `witness hash` is `hash32` of the SHA-256 hash of the witness bytes.

A split-form transaction has at least one slot. A transaction whose declarations give zero
slots is refused without a fee, before any other rule.

A parser MUST refuse an `ENVELOPE_VERSION` or a `SPLIT_FORM_VERSION` it does not know, a number
of slots that differs from the number the content requires, a declaration of a slot kind the
content does not require at that position, bytes after the last declaration, and a transaction
that is not the one encoding of what it decodes to.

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
| `2` | Proof of possession | None | `bytes(signature)`, made with the key being added (a hashed key type is added without a proof of possession and has no such slot) |
| `3` | Address, P2PKH | None | `bytes(signature)` |
| `4` | Address, P2SH | `u8(checks)` | `bytes(redeem script)`, `varint(m)`, then `m` times `bytes(signature)` |
| `5` | Address, P2PQKH, carried key | `u8(key type)` | `bytes(public key)`, `bytes(signature)` |
| `6` | Address, P2PQKH, stored key | `u8(key type)` | `bytes(signature)` |
| `7` | Address, P2PQKH, key to be stored | `u8(key type)`, `bytes(public key)` | `bytes(signature)` |
| `8` | Address, P2PQSH | `u8(threshold)`, `varint(k)`, then `k` key types as `u8` in address order, followed by one `varint(signer count)` for each distinct type in ascending numeric order | For each key in address order, `bool(signs)` followed by `bytes(public key)` and `bytes(signature)` if true, or `hash32(key hash)` if false |

Every other slot kind is invalid until a later version of this DIP defines it.

**Slot kind 4.** The redeem script is a multi-signature script of `m` signatures out of `n`
keys, as the legacy form accepts it. The entry holds exactly `m` signatures, the signature at
position `i` made by the key at position `p(i)` of the script, with
`p(1) < p(2) < ... < p(m)`. It holds no placeholder and no other entry. `checks` is a signed upper bound. Counting positions from 1, the entry MUST satisfy
`p(m) <= checks <= n`. The verifier need never try a key beyond position `checks`.
The positions are those of that walk: the verifier tries the keys in script order and matches
each signature to the first key, after the previous match, under which it verifies. This
settles `p` for a script that lists a key more than once. If multiple matched positions
contain the same public key, their signature bytes MUST be identical. This rule allows a
redeem script to give one key multiple positions.

**Slot kind 7.** The public key is part of the transaction. Storing it for the address is an
effect of the state transition, applied when the transition executes successfully, as when a
witness asks for it in the legacy form. A transition that fails after it was authorized and
pays a penalty stores no key.

**Slot kind 8.** The declaration MUST include a count for every key type present, including zero
when no key of that type signs. Each count MUST be at most the number of keys of that type,
and the counts MUST sum to `threshold`. For each type, exactly its declared number of keys
MUST have `signs` set in the witness. The key hash of a key is the hash
by which a P2PQSH address commits to that key, as Platform protocol version 16 defines it: the
tagged hash, under the tag `DASH_PLATFORM_P2PQSH_KEY`, of the key type as one byte followed by
the public key.

The address commits to the threshold, the number of keys and, for each key, its key type followed
by its key hash. The declared key type of every key, whether it signs or not, is therefore checked
by rule 5 of [Validity](#validity). The rules of a key set of Platform protocol version 16 apply
unchanged: a threshold from 1 to `k`, the limit on `k`, the key types a set may hold, no key
twice, and a largest witness of the set, as the legacy form encodes it, that fits in a state
transition.

### The witness

```text
witness = entry of slot 1 || ... || entry of slot n
```

A witness has no version byte of its own. `SPLIT_FORM_VERSION`, which every signature in the
witness covers, fixes the format of the witness; a new witness format requires a new
`SPLIT_FORM_VERSION`.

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
| ECDSA on secp256k1, 65-byte compact signature | `s` is in the lower half of the group order. Where the slot names the key, the first byte is `27 + recid`, plus 4 if that key is compressed. Where the slot names a key hash, the key is the compressed key of that hash and the first byte is `31 + recid`. `recid` is the recovery id under which the signature recovers that key. No other first byte is valid, also where the key is known and need not be recovered |
| ECDSA on P-384 | Exactly 96 bytes, `r` then `s`, with `s` in the lower half of the group order |
| BLS12-381 | Exactly 96 bytes, the compressed encoding of a point of the signature group, in the correct subgroup |
| ML-DSA | FIPS 204 `ML-DSA.Verify`, strictly: the hint decoded by `HintBitUnpack` (indices of each polynomial strictly increasing, unused index bytes zero, running counts non-decreasing and at most ω, 80 for ML-DSA-44 and 55 for ML-DSA-65), `‖z‖∞ < γ1 − β`, and exact lengths: a public key of 1,312 bytes and a signature of 2,420 bytes for ML-DSA-44, 1,952 and 3,309 bytes for ML-DSA-65 |
| SLH-DSA | The exact length of the parameter set, verified by FIPS 205 `slh_verify` |
| Composite of ML-DSA and ECDSA P-384 | The two signatures at their exact lengths, each valid under its own rule |

[FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) is normative for ML-DSA. The ML-DSA rule
of the Core witness DIP and its test vectors are informative: only the decoding and the bounds are shared. The message and the context
string follow [Signatures](#signatures), where the Core witness DIP verifies with an empty
context.

The witness of a transition in the legacy form is empty. The witness of a split-form
transaction is never empty: Tenderdash drops an envelope beside an empty witness.

### Signatures

Every signature in a witness is made over the signed part of the transaction:
`ENVELOPE_MARKER`, `ENVELOPE_VERSION` and the body, without the witness hash between them. Each scheme derives its message from those bytes as it derives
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
Tenderdash specification. For the split form it commits to the witness through the witness
hash, as a Core transaction id commits to its witnesses, so it is known only once every
signature is in the witness. A transition signed again keeps its id only if the witness comes
out byte for byte the same. A same-form retry resends the same bytes (C6).

There is no second identifier, for clients or for nodes: the Tenderdash specification
identifies a pair by its `TxID` alone.

### Validity

A state transition in the split form is authorized when its pair is complete and:

1. the witness hash of the transaction is the SHA-256 hash of the witness, which Tenderdash
   checks before Drive receives the pair;
1. every entry matches its declaration: the slot kind, the key type (of a key of slot kind 8
   that does not sign, by rule 5), the bound `p(m) <= checks <= n` for slot kind 4, and
   the number of signing keys of each type for slot kind 8;
1. every signature verifies strictly over the signed part, with the key the slot names: the
   identity key with the declared id, the key of the asset lock, the key being added, the key
   or script the address commits to;
1. for slot kind 4, the redeem script hashes to the address and all signatures matched to
   repeated occurrences of the same key are byte-identical;
1. for slot kinds 5 and 7, the public key hashes to the address, and for slot kind 8 the
   threshold and the keys, each by its public key or its hash, hash to the address;
1. for slot kind 6, a public key is stored for the address and has the declared type.

A node MUST treat a stripped or malformed pair, a pair with an invalid witness, and a pair that is
not authorized, as it treats
a legacy-form transition with an invalid signature:

* it is refused without a fee;
* a proposer MUST NOT include it in a block;
* a block that contains one is invalid. Nodes check this where they check witnesses
  ([Node obligations](#node-obligations)); a node that executes an accepted block without its
  witnesses relies on that check.

No rule may accept such a transition into a block with an error result, whatever the reason the
authorization failed.

Every other rule of a state transition (structure, nonces, balances, state) applies to the
content as it applies in the legacy form. Replay protection is that of [DIP 30](dip-0030.md)
and is unchanged: nonces, and the outpoint of an asset lock, are part of the content.

### Execution and fees

With every other input of the block fixed, the result of executing a block is a function of its
transactions and of the state before it. It MUST NOT depend on any witness, on whether witnesses were supplied, nor on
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
* slot kind 4 is charged `checks` ECDSA verifications even when the last signature matches earlier;
* slot kind 8 is charged the verification fee for each key type times its declared signer
  count, summed over the types. These counts also fix the encoded entry length, including
  one flag per key and a 32-byte hash for each non-signer;
* where the legacy form charges for hashing the signed bytes, the split form charges for
  hashing the transaction, by the length of the transaction;
* a key to be stored (slot kind 7) is charged as it is in the legacy form;
* for each slot other than P2SH (kind 4), multiply `WITNESS_BYTE_FEE` by the encoded length
  of its witness entry, including length prefixes. Compute that length from the declarations
  and the types of the keys they name. Charge a flat byte fee per P2SH entry, independent of
  its script or signatures. This charge is in addition to the verification fee.

A node that holds the witness checks it against the declarations
([Validity](#validity), rule 2). A node that executes a committed block without its witnesses
charges the same fee.

### Size limits

* A state transition MUST NOT be longer than `MAX_STATE_TRANSITION_BYTES`: in the legacy form
  its bytes, in the split form the transaction and the witness together.
* Where `MAX_TRANSITION_WITNESS_BYTES` is set, a witness MUST NOT be longer than it.
* The witnesses of a block, encoded as its sidecar, MUST NOT be longer than
  `BLOCK_MAX_WITNESS_BYTES`. Witness bytes do not count against the block size limit.

A transition that breaks the first or second limit is refused without a fee. Limits that need
the witness are checked where witnesses are checked ([Node obligations](#node-obligations)).

### Activation

This DIP activates in the same hard fork as the
[Parameter Commitment DIP](dip-consensus-parameter-commitment-platform.md), which owns
`ACTIVATION_VERSION`, block `A`, the activation mechanism, the activation update of block `A`
(which sets both witness parameters), the `InitChain` rules of a chain that starts active and
the software requirement of consensus version 3 ([Relation to the Parameter Commitment
DIP](#relation-to-the-parameter-commitment-dip)). Consensus version 3 comprises the witness
sidecar of the Tenderdash specification, so that software requirement covers it. The rules that
concern witnesses:

* A state transition in the split form is valid in a block of height greater than `A` only
  while `block.max_witness_bytes` is positive. At a
  lower height, and at `A`, it MUST be refused without a fee as not active. Block `A` itself has
  no witness sidecar.
* The legacy form stays fully valid after activation, for every kind and every key type,
  post-quantum signatures included. Retiring it, or refusing some signatures in it, is left to
  a later protocol version and is not part of this DIP.
* On a chain that starts with this DIP active
  ([InitChain](dip-consensus-parameter-commitment-platform.md#initchain)) the split form is valid
  from the initial height, both forms are valid from the first block, and the first block may
  carry a witness sidecar.
* How later updates of the block group keep the two witness parameters is in
  [Block A and later updates](dip-consensus-parameter-commitment-platform.md#block-a-and-later-updates).

This DIP MUST NOT activate, and `BLOCK_MAX_WITNESS_BYTES` and the block size limit MUST NOT be
raised, while the ABCI
transport of Drive cannot carry the largest messages the parameters allow in both directions:
`RequestPrepareProposal` and `RequestProcessProposal` for a block of the block size limit with a
witness sidecar of `BLOCK_MAX_WITNESS_BYTES`, and a proposer's `ResponsePrepareProposal`, which
carries every transaction and witness of the block, encoding overhead included. The Tenderdash
specification requires this of both ends of the ABCI connection. Because both DIPs activate in
one hard fork, the Parameter Commitment DIP activates no earlier than this precondition holds.

### Node obligations

* **N1.** A node MUST validate the witness of a split-form transition before it admits the transition
  to its mempool.
* **N2.** When a node checks a transition in its mempool again after a block, it MUST apply the state
  rules again (nonces, balances, keys). Every recheck MUST apply the current Platform rules
  for each authorizing key. An authorizing identity key MUST exist and be enabled. Where limits
  apply, the key must still be valid at the current block time (`expiresAt`) and satisfy the
  budget rules using the remaining credits of its `totalBudget`. This check runs even if the
  identity revision is unchanged. Keys being added are checked under the proof-of-possession
  rules. Key material under an existing identity key id and the stored public key of an address
  are immutable, so the node can reuse signature verification from admission. A protocol
  version that allows such material to change MUST require re-verification of affected witnesses.
* **N3.** A validator MUST validate the witnesses of a block before it votes for the block.
* **N4.** A node MUST verify the signatures of a legacy-form transition whenever it executes the
  transition. They are part of the block and are never omitted.
* **N5.** A node authorizes split-form transitions when it admits them to its mempool, builds a block
  or decides on a block (`CheckTx`, `PrepareProposal` and `ProcessProposal` of the Tenderdash
  specification), never when it executes a block it accepted (`FinalizeBlock`). That
  execution, also when the node repeats it, treats every split-form transition of the block as
  authorized.
* **N6.** A node MAY accept a committed block without its witnesses only in the cases in which the
  Tenderdash specification omits them: for the block of a trust anchor its operator
  configured and that block's proven ancestors; when it replays, at start-up, a block it
  already applied and recorded a witness status for; and when it processes a block it saved
  with the status `omitted` and has not applied yet. It then skips the authorization of
  split-form transitions and MUST apply every other rule that does not read the witness.
* **N7.** A node whose operator turned on sidecar pruning MAY delete the witnesses of blocks it
  has applied and keep the blocks, outside the retention window that the Tenderdash
  specification sets from `Block.WitnessRetention`, a minimum that its node-local setting may
  extend. By default a node deletes none; in the
  target state only archive nodes keep every witness.
* **N8.** A node MUST NOT admit to its mempool or relay a stripped copy as a complete state
  transition. For a committed transition a node MAY answer by its id without the witness, but
  MUST say that it does not hold the witness, as the Tenderdash specification distinguishes an
  empty witness from a sidecar the node does not hold.

### Client obligations

A client is anything that builds, signs or submits a state transition.

* **C1.** Before activation a client MUST use the legacy form. Verified Platform response
  metadata reports the protocol version, including at block `A`. After activation the client
  can request the complete parameters at the latest committed height from `/consensus_params`.
  Under the full commitment it verifies their hash against that header's `ConsensusHash`.
  The header's `NextConsensusHash` authenticates parameters for the next height. If it matches
  the hash of the same set, the client can use the verified limit for the next block too.
  If the hash changed, the client needs a set matching `NextConsensusHash` to authenticate
  the new limit. The client SHOULD use the split form only for a transition that has one and
  a verified positive `block.max_witness_bytes`, and SHOULD use the legacy form if the limit
  is zero or cannot be verified for the next block. A transition built using a stale limit
  may be refused if the limit changes before inclusion. If `block.max_witness_bytes` is zero,
  the node MUST return a distinct refusal for a submitted pair with a witness. Tenderdash RPC
  calls it `WitnessesForbidden` (`-32008`), and a gateway MUST preserve that distinction.
  On that refusal the client MAY sign and submit the same intent once in the legacy form,
  using the same nonce or asset-lock outpoint. The forms have different ids, but at most one
  can execute. See [Tenderdash RPC](https://github.com/dashpay/tenderdash/blob/c54448f66d36683a83f5bd33aaebc02bb1e9630f/spec/core/segregated-witness.md#rpc) and
  [Verifiers and history](dip-consensus-parameter-commitment-platform.md#verifiers-and-history).
* **C2.** A client MUST sign the whole signed part. A signing device MUST be given, and SHOULD show,
  the signed part including the id of the signing key and the declarations.
* **C3.** A client MUST produce only signatures a strict verifier accepts
  ([The witness](#the-witness)). Before assembling the witness, the client normalizes an
  ECDSA signature on secp256k1 or P-384 to low-S. If `s` exceeds half the curve order `n`,
  it replaces `s` with `n - s`. For a 65-byte compact secp256k1 signature it also flips the
  parity bit of the recovery id (`recid ^ 1`) and re-encodes the first byte with the same
  compression flag. For P-384 only `s` changes. Platform already requires low-S on key-recovery
  paths from protocol version 15. See [Platform #5899](https://github.com/dashpay/platform/pull/5899).
* **C4.** A client MUST take the transition id from the bytes it submits, in the form it submits them:
  for the split form, the transaction with its witness hash, once the witness is complete.
* **C5.** A client MUST submit the transaction and the witness together. A gateway MUST carry them as
  two fields and MUST NOT split or join them.
* **C6.** Except for the one legacy submission allowed by C1, a client that retries MUST submit the same bytes again, the transaction and the witness,
  which have the same transition id. A transaction signed again is another state transition
  with another id unless the witness comes out byte for byte the same. A client MAY sign
  deterministically, but MUST NOT rely on signing again to reproduce an id. Of two state transitions of the same intent,
  the nonce, or the outpoint of an asset lock, lets at most one execute. A node may answer that
  the id is cached with no refusal stored (the transition is held, being checked, or was
  dropped after its check), with the stored refusal of
  a transition with that id, or that it was committed at a height. No such answer is evidence: a held transition may still be dropped, and a node's answer
  proves nothing. The client MUST confirm the outcome only by proofs: a proof of state for the
  spent nonce or outpoint and the effect of the transition, and, to learn which of two versions
  of the same intent was committed, a proof that the transaction with its id is included in an
  authenticated block. A result a node returns for an id is likewise a hint unless it is
  proven.
* **C7.** A client that changes anything in the transaction, the nonce and the fee increase included,
  has built another state transition with another id.
* **C8.** A client MUST NOT rely on reading a witness back from the network: a node may have deleted
  it. A witness a node returns is authentic only if its SHA-256 hash is the witness hash of the
  transaction, proven against the block.

### Out of scope

* **Fee amounts and a verification budget per block.** The protocol fee schedule MUST set the
  deployment value of `WITNESS_BYTE_FEE` and the flat P2SH amount before deployment. This DIP
  uses zero as the working byte rate. A per-block signature verification budget is a separate decision.
* **Asset lock proofs of post-quantum spends.** This DIP does not change asset lock proofs, and
  it activates independently of the Core witness DIP. Once the Core witness DIP is active, an
  asset lock transaction that spends a post-quantum output has a base and an extended form.
  Platform needs its outputs and its txid, which is taken from the base form. An instant asset
  lock proof embeds the transaction, so it has to carry the base form or Platform has to read
  the extended one; a chain asset lock proof names an outpoint and carries no transaction. The
  specification of asset lock proofs has to settle which form an instant proof carries.

## Rationale

### Why the id commits to the witness, as the Core txid does

The Core witness DIP keeps one transaction id that commits to every byte of the witness, by
putting a hash of the witness into the `scriptSig`. This DIP does the same with the witness hash
in the envelope of the transaction:

* a `DataHash` proof of a transaction, together with the witness bytes, proves which witness
  was committed with it, also after nodes deleted the sidecar ([What is proven](#what-is-proven));
* a block hash names the witnesses of its valid sidecar. A replacement witness with different
  bytes fails the hash check against the committed transaction;
* the id of a Core transaction and of a Platform state transition mean the same to the tools
  and wallets that handle both.

The cost is 32 bytes per transaction in the block, and an id that is known only after signing
and changes when a transition is signed again with fresh randomness. A client therefore retries a submission in the same form
with the bytes it sent and does not rely on signing again to reproduce an id
([Client obligations](#client-obligations)). Deterministic signing is allowed, not required,
so a signer keeps the hedged signing that FIPS 204 names the default.

| | Core witness DIP | This DIP |
| --- | --- | --- |
| What the id covers | The base form, which holds a hash of each witness | The transaction, which holds a hash of the witness |
| Commitment | One hash per witness input, in its `scriptSig` | One witness hash per transaction, bytes 3 to 34, checked by Tenderdash |
| What is signed | Defined by its signature hashing rules | The transaction without the witness hash |
| Second identifier | None | None |
| Copies | Complete, stripped, malformed | The same terms, and an invalid witness for one that passes the envelope check |
| Witness bytes and block size | A quarter of their size counts, and a cap of their own | Not counted, and a cap of their own |
| Fee | By `max(vsize, 20 × sigops)`, `vsize = ceil(weight / 4)` | By verification and by declared witness size, with a flat byte fee for P2SH |
| Deleting witnesses | With the block only, in this first version | Alone, once the block is older than the retention window |
| ML-DSA verification | Strict, with an empty context | The same decoding and bounds; message and context from [Signatures](#signatures) |

One difference is that witnesses can be deleted alone. The Core witness DIP stores a
block in the extended form and defines no way to keep a block and drop its witnesses, though it
leaves room for one. A Tenderdash block does not contain its witnesses and commits to them
through one field, so the block is stored, served and proven without them from the start.

### Why the witness hash is the only unsigned part

A signature cannot cover a hash of itself, so the witness hash is left out of what is signed. It
cannot be changed alone: Tenderdash drops a pair whose witness hash does not match the
witness. Every other byte is signed. A byte that no
signature covered could be changed by anyone who relays the transaction, and the id would
change with it. Signing everything else also means a witness cannot authorize another
transaction.

The legacy form does not sign the id of the signing key. In the split form the fee depends on
the type of that key, so the id has to be in the transaction, and what is in the signed part is
signed.

### Why Tenderdash checks the witness hash

If only Drive knew where the witness hash is, Tenderdash could not tell a copy with a wrong or
missing witness from the complete pair before calling Drive. Its mempool could then remember
nothing by id: a stripped or altered copy would block the complete pair. It would have to drop
the cache that keeps a second copy out while the first is checked, and the cache of refused
transitions that Platform nodes enable, so every copy of an expensive invalid pair would be
verified again. With the envelope, Tenderdash drops such copies after one hash, every pair
Drive receives is the only pair of its id, and the mempool works as it does today. The cost is
one reserved first byte, `0xff`, which no legacy-form transition uses, and one more byte in
each transaction for the envelope version.

### Why execution does not depend on the witness part-set header

The header is committed in the block, and the transactions commit to their witnesses, so every
node sees the same value and depending on it would not make nodes diverge. It is excluded so
that the state is a function of the transactions alone.

### Why the transaction declares its witnesses

A node that executes an old block without its witnesses has to compute the same fees as the
validators did. The fee of a check depends on the key type and, for an address, on the form of
its witness, so the transaction says which, and a node that has the witness checks that the
two agree. The schemes in use have fixed signature and key lengths, so, except for P2SH, a
declaration together with the type of the key it names fixes the length of its entry.

For a P2SH input the legacy form charges one ECDSA verification for each key the verifier
tries, which depends on which keys signed: two of three keys cost two verifications when the
first two sign and three when the last two do. In the split form the signers can declare
`checks = 2` to pay for two verifications when the first two keys will sign, or `checks = 3`
to allow any two keys to sign and pay for three. For P2PQSH, the counts by key type fix the
verification fee and witness size. Any subset with those counts can sign the same declaration.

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

### Why witness bytes carry a fee

Every node receives witness bytes, and the first release retains them on disk. A per-byte fee
charges for that use even when a large signature is cheap to verify. The lower rate gives
clients a reason to use the split form. A node replaying a pruned block can calculate the
same fee from the signed declarations and key types. The flat P2SH amount lets it do so
without the redeem script.

### Why the witness parameters are committed in the block header

`Block.MaxWitnessBytes` and `Block.WitnessRetention` are fields of the block group. A parameter
outside the hash of the header can differ between nodes without any block showing it, and a node
with another limit would accept or refuse blocks that others do not. The commitment of the
Parameter Commitment DIP covers every field of the block group, so the two witness parameters are
authenticated like the maximum block size. They activate in the same hard fork, so no chain has
to run witnesses on parameters that the header does not commit.

### Why state transitions with a shielded bundle are left in the legacy form

A shielded bundle is authorized by a proof and by signatures over a digest of its own. Whether
that digest can stay as it is when the proof moves to a witness needs its own analysis. Leaving
the bundle in the transaction and moving only the other signatures of such a transition would
be possible, and is left out to keep one rule: this version does not change a state transition
that carries a bundle.

## Backwards Compatibility

* State transitions in the legacy form stay valid, with the id they have today. Identities,
  addresses and keys need no migration.
* A node that does not implement this DIP cannot follow the chain from block `A` on. The same
  holds for the Parameter Commitment DIP, which activates with it; its own compatibility rules
  ([Backwards Compatibility](dip-consensus-parameter-commitment-platform.md#backwards-compatibility))
  apply to the parameters.
* A client that does not implement this DIP keeps working with the legacy form.
* A tool that reads state transitions from blocks finds transactions without signatures after
  activation. To check a signature it needs the witness sidecar of the block, which a node may
  have deleted.
* The same intent sent in both forms is two state transitions with two ids. What makes one of
  them execute is what prevents a replay today: the nonce, or for a transition funded by an
  asset lock the outpoint it consumes.
* This DIP does not change asset lock proofs. Their interaction with the Core witness DIP is
  [out of scope](#out-of-scope).

## Security Considerations

* **Nodes that omit witnesses.** A node that executes without witnesses relies on the commit of
  the block. It reaches another state root, and stops, if any result depends on a witness. The
  rule in [Execution and fees](#execution-and-fees) is what prevents this, and an
  implementation SHOULD test every block with witnesses and without them, comparing the complete
  results, and test that a block with the same header and witnesses that do not match its
  witness hashes is rejected.
* **Unauthorized transitions in a block.** Every node executes the split-form transitions of a
  block it accepted as authorized, and a node that omits witnesses accepts a committed block
  without checking them. A rule that let an unauthorized
  transition into a block with an error result would make such a node apply it.
* **Malleability.** The signatures do not cover the witness hash. A third party that could
  turn a valid witness into another valid one could therefore give the same authorization
  another id. Canonical encoding and strict verification exclude alternate encodings of the
  same entry. For P2SH, byte equality across matched occurrences of a repeated key also
  excludes a witness carrying different signatures for those occurrences. A declaration may
  admit several signer subsets, so these checks do not guarantee a unique witness for an
  intent. The signers can make another valid
  witness, and so can anyone who has seen two witnesses for the same signed part, by combining
  their entries; the nonce lets at most one of those state transitions execute.
* **Refused pairs.** Anyone can submit a known transaction with a broken witness. Tenderdash
  drops a pair whose witness does not match the witness hash before Drive receives it and keeps
  no trace of it, so it cannot block the complete pair. Every pair that passes is the only pair
  of its id, so a node may remember a refusal by the id, as it does for a transition today.
* **Verification that nobody pays for.** A refused pair pays no fee. A witness that does not
  match the witness hash of a known transaction costs a node one hash in Tenderdash, before any
  signature is verified. A broken witness whose hash matches needs a transaction of its own,
  which costs a node the checks up to the one that fails, as a transition with a broken
  signature does today: once while the mempool keeps its id in its cache, Tenderdash's
  `keep-invalid-txs-in-cache`, which Platform nodes enable, and again each time it is sent
  after that. What bounds it is what bounds it today: whatever limits a node
  applies to the peers it accepts transactions from. Peer limits and
  penalties are out of scope of this DIP and of the Tenderdash specification.
* **Filling the witness space.** The cost of filling a sidecar depends on the witness byte rate,
  the flat P2SH amount and the verification fees. At the working byte rate of zero, large
  fixed-length signatures add no byte charge. `BLOCK_MAX_WITNESS_BYTES` bounds the effect to delaying
  other transitions with large witnesses and, while every node keeps every witness, to that
  much disk per block on every node.
* **History.** The network relies on archive nodes to keep every witness. If every copy of a
  witness is lost anyway, the authorization of its transition can no longer be shown
  independently. See [What is proven](#what-is-proven).
* **Witness parameters.** `Block.MaxWitnessBytes` and `Block.WitnessRetention` are authenticated by
  the commitment of the Parameter Commitment DIP, whose security considerations apply to them
  ([Security Considerations](dip-consensus-parameter-commitment-platform.md#security-considerations)).
  A Drive record that differs from the parameters Tenderdash holds is not detected by the header.
* **Consensus signatures.** This DIP changes no signature of the validators. It does not make
  consensus post-quantum.

### What is proven

| ID | Claim | Before this DIP | After this DIP |
| --- | --- | --- | --- |
| E1 | A state transition was included in a block | A `DataHash` proof of the state transition, signatures included | For the split form, a `DataHash` proof of the transaction, which holds the witness hash but no signatures. The legacy form is unchanged |
| E2 | The key holder authorized the state transition | E1, with the proven signatures checked against the keys as they were at that height | For the split form, E1 together with the witness bytes, whose SHA-256 hash is the proven witness hash, proves which witness was committed. A compact proof. Checking its signatures also needs the keys its slots name, as they were at that height: an identity key or a stored address key comes from state |
| E2' | E2 for a block whose witnesses were deleted | Not applicable: signatures are kept as long as the block | The witness hash stays in the transaction. The network relies on archive nodes to keep every witness, so they, or the client, can still prove E2. Without the witness bytes only the validators' acceptance remains |
| E3 | The effect of a state transition | A state proof against the app hash | Unchanged |
| E4 | An RPC answer: a transition held or committed, a witness returned beside a transaction | Never evidence | Never evidence |

E2' rests on archive nodes, which the network relies on for history and for new nodes that
sync. No protocol rule can enforce that they exist. If no copy of a witness is left, nobody can
show from the chain that the key holder authorized the transition, only that the validators
accepted it, so a party that may need that proof also keeps the witness.

## Test Vectors

To be added with the reference implementation. The vectors of the parameter commitment, of the
parameter record, of `InitChain` and of the activation parameter file are in the
[Parameter Commitment DIP](dip-consensus-parameter-commitment-platform.md#test-vectors).

For witnesses:

* a transaction and its witness for each slot kind, with the witness hash and the transition
  id;
* a signed part signed twice with a randomized scheme, with two witnesses, two witness hashes
  and two ids, and, as an informative example, signed twice deterministically, with one id;
* a witness beside a legacy-form transition, a pair whose witness hash does not match its
  witness, an envelope beside an empty witness,
  a transaction shorter than its envelope and one with an unknown `ENVELOPE_VERSION`, each of
  which Tenderdash drops;
* P2SH two-of-three spends with `checks = 2` and `checks = 3`: the first two keys may sign
  either and pay for two or three checks respectively. The last two keys require `checks = 3`.
  Reject a bound greater than three;
* A two-of-two P2SH script with keys `[K, K]` and `checks = 2`. Let `A` and `B` be distinct,
  individually valid signatures by `K` over the same signed part. Reject entries `[A, B]` and
  accept `[A, A]`. The same equality rule applies to matched occurrences of `K` in a weighted
  two-of-four script with keys `[K, K, L, M]`;
* P2PQSH spends with different signer subsets meeting the same counts, yielding the same fee
  and witness length. Reject counts exceeding the available keys of a type, totals unequal to
  the threshold, and witness flags with the right total but the wrong counts by type;
* witnesses that a strict verifier refuses: a high-S signature, a compact signature with each
  of the seven other first bytes, a longer `varint`, bytes after the last entry, a P2SH entry
  with a placeholder or with a signature that matches no key, an entry that does not match its
  declaration;
* a transaction with a longer `varint` in its declarations, one with an unknown
  `SPLIT_FORM_VERSION`, and one whose declarations give zero slots;
* a legacy-form and a split-form transition of the same intent, with their two ids.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
