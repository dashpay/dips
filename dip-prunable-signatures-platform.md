<pre>
  DIP: XXXX
  Title: Prunable Signatures for Platform State Transitions
  Chain: Platform
  Author(s): Łukasz Klimek, Ivan Shumkov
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
    * [Shielded bundles](#shielded-bundles)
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
to do, and a *witness*, which proves that the transaction is authorized. This design is called
*prunable signatures* (similar to Bitcoin's Segregated Witness, BIP 141). The witness holds the
signatures and the public keys carried with them and, for a state transition with a shielded
bundle, the proof and the signatures of the bundle. The transaction holds what is signed and,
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
* Prunable signatures in Tenderdash, the draft specification
  [`spec/core/prunable-signatures.md`](https://github.com/dashpay/tenderdash/blob/34665308f9fa4e70d0fb48819aa7fb863e93bce9/spec/core/prunable-signatures.md)
  and ADR D002 in
  [dashpay/tenderdash#1673](https://github.com/dashpay/tenderdash/pull/1673), referred to below
  as the Tenderdash specification. **Pre-release note:** until that pull request merges, the
  links to the specification pin a commit of it. Before this DIP is final they are to pin the
  Tenderdash release tag that contains it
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
  [Relation to the Prunable Signatures DIP](dip-consensus-parameter-commitment-platform.md#relation-to-the-prunable-signatures-dip),
  and each lists the other in its `Requires` header.
* **Dependency direction.** This DIP uses the parameter record and the commitment of the
  Parameter Commitment DIP for its witness parameters. The Parameter Commitment DIP does not
  depend on the witness format or the sidecar: it commits `Block.MaxWitnessBytes` and
  `Block.WitnessRetention` as two ordinary fields of the block group, and it states the three
  rules about them that its Relation section lists.
* **Owners.** The Parameter Commitment DIP owns `ACTIVATION_VERSION`, block `A` (the activation
  block of a running chain), the activation mechanism, the parameter record, the activation
  set and `InitChain`, including those three rules. This DIP owns the meaning, the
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
| Signed part | A transaction without its witness hash. Every signature outside a shielded bundle is made over the signed part followed by the index of its slot ([Signatures](#signatures)) |
| Witness | The byte string of the split form that authorizes the transaction. Tenderdash carries it in the witness sidecar of the block |
| Kind | The type of a state transition: the first byte of its legacy form |
| Authorization slot | One thing a transaction needs a proof for: the signature of an identity key, the spend of an address input, a proof of possession, a shielded bundle |
| Declaration | What the transaction says about a slot: its slot kind and the fields of that slot kind |
| Witness entry | The proof for one slot |
| Shielded bundle | The actions of an operation on a shielded pool with their anchor, a zero-knowledge proof, a spend authorization signature for each action and one binding signature |
| Transition id | The 32 bytes that name a state transition |
| Block `A`, parameter record, activation set | As the Parameter Commitment DIP defines them |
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
| `MAX_STATE_TRANSITION_BYTES` | 65,535 bytes by default; 112,000 bytes for kinds 0 and 1 (data contract create and update) | Largest state transition: in the legacy form its bytes, in the split form the transaction and the witness together. A later protocol version (`PlatformVersion`) MAY set other values, lower or higher, also one per kind of state transition |
| `MAX_TRANSITION_WITNESS_BYTES` | not set; if a later protocol version sets it, below the `MAX_STATE_TRANSITION_BYTES` in force | Largest witness of one transaction, counted inside `MAX_STATE_TRANSITION_BYTES`. Each protocol version (`PlatformVersion`) defines whether the limit applies and its value for every node. Without it a witness is bounded by the total alone |
| `BLOCK_MAX_WITNESS_BYTES` | 1,048,576 bytes (1 MiB) | Default of `Block.MaxWitnessBytes` of the Tenderdash specification: largest witness sidecar of a block |
| `WITNESS_BYTE_FEE` | 844 credits per byte | Protocol fee per billable witness byte, at a lower rate than the same bytes in the legacy form: about one eighth of the fee per transaction byte, which is 6,750 credits in both forms. A P2SH entry is billed as a flat 1,671 bytes (1,410,324 credits), the length of the largest entry a valid P2SH slot can have: sixteen keys, each pushed with `OP_PUSHDATA4`, and sixteen signatures |
| `WITNESS_RETENTION` | 100,000 blocks | Default of `Block.WitnessRetention` of the Tenderdash specification: minimum number of the latest blocks whose witness sidecars a node keeps, of those it holds. An operator may keep more with a node-local setting, which is not a consensus value |
| `ACTIVATION_VERSION` | 16, defined by the Parameter Commitment DIP | The Platform protocol version that activates this DIP together with the Parameter Commitment DIP |

The size limits, the retention and the fees in this table are the values of
`ACTIVATION_VERSION`. A later protocol version may set others.

`BLOCK_MAX_WITNESS_BYTES` and `WITNESS_RETENTION` are defaults of the protocol version. Where a
rule of this DIP applies a limit to a block or a node, it means the value in force,
`Block.MaxWitnessBytes` or `Block.WitnessRetention`, which a genesis or an activation set
may set otherwise. The minimum below applies to every positive `Block.MaxWitnessBytes`,
with the `MAX_STATE_TRANSITION_BYTES` in force. After activation, zero disables witnesses.

`BLOCK_MAX_WITNESS_BYTES` is chosen from measurements of proposal propagation and of signature
verification time at that size. It MUST be at least the largest `MAX_STATE_TRANSITION_BYTES`
in force plus 4 bytes, so that every valid witness fits in a block by itself: in the sidecar a
witness takes a tag byte and its length as a protobuf varint more, 4 bytes at the limit of 112,000
bytes, so the minimum at `ACTIVATION_VERSION` is 112,004 bytes. Every other transaction of the block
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
the parameter record, the activation set and its defaults, the `InitChain` paths, the
update of block `A`, later updates and the handling per network are specified by the
[Parameter Commitment DIP](dip-consensus-parameter-commitment-platform.md#the-parameter-record).
This DIP defines the meaning, the bounds and the defaults of the two witness parameters. It
requires the activation of prunable signatures to state both `block.max_witness_bytes` and
`block.witness_retention` explicitly, with positive values, in the activation set of
a running chain, in the set of a chain that starts active from a genesis below consensus
version 3, and in a genesis at consensus version 3 or higher. The consensus parameter mechanism has no
special case for them: an absent or zero value is taken as given, never replaced by a default.
Tenderdash enforces it in the validation of the update that raises the consensus version from
below 3 to 3 or higher (the update of block `A` and an `InitChain` response that raises it) and of a genesis at
consensus version 3 or higher. A set that leaves either out or states it as zero is not valid
as an activation set
([The activation set](dip-consensus-parameter-commitment-platform.md#the-activation-set)).
The sets that Drive holds state the values `BLOCK_MAX_WITNESS_BYTES` and `WITNESS_RETENTION`
unless a network sets others.

If the chain starts at consensus version 3 or higher, both witness parameters MUST remain
positive after Tenderdash merges the genesis parameters with the application's
`ResponseInitChain.consensus_params`. Tenderdash refuses to initialize the chain if either
value is zero or negative. A later block parameter update may disable witnesses by setting
`block.max_witness_bytes` to zero. While zero is in force, a block MUST contain no witness
envelope and MUST omit `WitnessPartSetHeader`. It carries no sidecar. See
[Block validity in the Tenderdash specification](https://github.com/dashpay/tenderdash/blob/34665308f9fa4e70d0fb48819aa7fb863e93bce9/spec/core/prunable-signatures.md#block-validity).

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
  signatures inside a shielded bundle sign a digest of the bundle's own. The signed bytes of
  a state transition with a bundle also contain the proof and the signatures of the bundle;
  the content of the split form leaves them out ([Shielded bundles](#shielded-bundles)).

### Forms of a state transition

A state transition is in the legacy form or in the split form. The first byte tells them apart:
a transaction in the split form starts with `ENVELOPE_MARKER`. Every other first byte is read
as the legacy form.

In the split form a state transition is two byte strings: the transaction and the witness. The
witness is not part of the transaction; only its SHA-256 hash is. The declarations of the
authorization slots are in the transaction, as signed bytes, not replaced by a hash, because fees
and execution need them without the witness.

Every kind of state transition has both forms, with the one exception named below the table.
By kind:

| Kind | State transition | Slots, in order |
| --- | --- | --- |
| 0 | Data contract create | Identity key |
| 1 | Data contract update | Identity key |
| 2 | Batch | Identity key, then a shielded bundle for each bundle a sub-transition carries |
| 3 | Identity create | Asset lock key, proofs of possession |
| 4 | Identity top up | Asset lock key |
| 5 | Identity credit withdrawal | Identity key |
| 6 | Identity update | Identity key, proofs of possession |
| 7 | Identity credit transfer | Identity key |
| 8 | Masternode vote | Identity key |
| 9 | Identity credit transfer to addresses | Identity key |
| 10 | Identity create from addresses | Proofs of possession, address inputs |
| 11 | Identity top up from addresses | Address inputs |
| 12 | Address funds transfer | Address inputs |
| 13 | Address funding from asset lock | Asset lock key, address inputs |
| 14 | Address credit withdrawal | Address inputs |
| 15 | Shield | Address inputs, shielded bundle |
| 16 | Shielded transfer | Shielded bundle |
| 17 | Unshield | Shielded bundle |
| 18 | Shield from asset lock | Asset lock key, shielded bundle |
| 19 | Shielded withdrawal | Shielded bundle |
| 20 | Identity create from shielded pool | Proofs of possession, shielded bundle |
| 21 | Shield from identity | Identity key, shielded bundle |
| 22 | Identity top up from shielded pool | Shielded bundle |
| 23 | Identity key limits update | Identity key |
| 24 | Contract user moderation | Identity key |
| 25 | Contract fee claim | Identity key |
| 26 | Token shielded transfer with shielded fee | Shielded bundle (token), shielded bundle (fee) |
| 27 | Token unshield with shielded fee | Shielded bundle (token), shielded bundle (fee) |
| 28 | Token purchase from shielded pool | Shielded bundle (token), shielded bundle (fee) |
| 29 | Private document create from shielded pool | Shielded bundle |

One sub-transition of a batch has the legacy form only: version 0 of the `ClaimToPool` token
transition ([Shielded bundles](#shielded-bundles)). A transaction in the split form whose
content has the legacy form only is refused without a fee, as in [Validity](#validity).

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
  the kind. For a state transition with a shielded bundle it is those bytes without the proof
  and the signatures of each bundle ([Shielded bundles](#shielded-bundles)).
* `declarations` is `varint(n)`, the number of authorization slots, followed by the declaration
  of each slot in [slot order](#authorization-slots).
* `witness hash` is `hash32` of the SHA-256 hash of the witness bytes.

A split-form transaction has at least one slot. A transaction whose declarations give zero
slots is refused without a fee.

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
1. one address slot for each address input, in the order the content lists the inputs;
1. one shielded bundle slot for each shielded bundle, in the order the content lists the
   bundles.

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
| `9` | Shielded bundle | `hash32(SHA256(proof))` | `bytes(proof)`, then for each action of the bundle, in the order of the content, `bytes(spend authorization signature)`, then `bytes(binding signature)` |

Every other slot kind is invalid until a later version of this DIP defines it.

**Slot kind 4.** The redeem script is a multi-signature script of `m` signatures out of `n`
keys, as the legacy form accepts it, that lists no public key more than once. A redeem script
that lists a key more than once is refused in the split form; an address with such a script is
spent in the legacy form only. The entry holds exactly `m` signatures, the signature at
position `i` made by the key at position `p(i)` of the script, with
`p(1) < p(2) < ... < p(m)`. It holds no placeholder and no other entry. `checks` is a signed upper bound. Counting positions from 1, the entry MUST satisfy
`p(m) <= checks <= n`. The verifier need never try a key beyond position `checks`.
The positions are those of that walk: the verifier tries the keys in script order and matches
each signature to the first key, after the previous match, under which it verifies. A key the
walk reaches that is not a valid compressed point of the curve makes the entry invalid, as in
the legacy form.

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
transition. A P2PQSH address therefore holds no key twice: no two of its keys have the same key
type and key hash, so a signature cannot stand in for another signature of the same key at a
second position of the set, also under a randomized scheme such as ML-DSA.

**Slot kind 9.** The declaration puts the hash of the proof into the signed part. Every
signature made over a slot message, which contains the signed part, therefore covers every
proof of the transaction, and so
does every bundle signature made over the split sighash; the bundle signatures of a group
action cover the hash of their own proof only ([Shielded bundles](#shielded-bundles)). The
content states the actions of the bundle, and their number `n` fixes the length of the entry:

```text
entry length = v + (2720 + 2272 * n) + 65 * n + 65
             = 2788 + 2337 * n bytes  for n <= 27
             = 2790 + 2337 * n bytes  for n >= 28
```

* `2720 + 2272 * n` is the length of the proof of a bundle of `n` actions;
* `v` is the length of the `varint` in front of the proof, its length. The proof of one
  action has 4,992 bytes, so that length is above 250, and a `varint` encodes it in 3 bytes
  up to 27 actions (64,064 bytes) and in 5 bytes from 28 actions (66,336 bytes) on;
* 65 is one signature as `bytes`: one byte of length and the 64 bytes of a RedPallas
  signature. There is one spend authorization signature for each action and one binding
  signature for the bundle.

So `2788 = 3 + 2720 + 65`, `2790 = 5 + 2720 + 65` and `2337 = 2272 + 65`. Slot kind 9 is the bundle of Platform's
shielded pools as they are today, an Orchard bundle: its proof system and its signature
scheme are fixed by the exact lengths of [The witness](#the-witness), and so is this
length. A bundle with another proof system or another signature scheme, a post-quantum one
included, needs a slot kind of its own with its own entry length. Slot kind 9 does not
change.

### The witness

```text
witness = entry of slot 1 || ... || entry of slot n
```

A witness has no version byte of its own. `SPLIT_FORM_VERSION`, which every signature in the
witness covers, those of the bundle of a group action excepted
([Shielded bundles](#shielded-bundles)), fixes the format of the witness; a new witness format requires a new
`SPLIT_FORM_VERSION`.

A witness is read together with its transaction: the declarations give the number of entries
and the shape of each. A witness has exactly one encoding:

* it is the one encoding of what it decodes to ([Encoding](#encoding));
* a signature and a public key have the exact length of their scheme and key type, and the
  proof of a shielded bundle the exact length its number of actions gives;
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
| RedPallas, the spend authorization and binding signatures of a shielded bundle | Exactly 64 bytes: `R`, the canonical encoding of a point, then `S`, the canonical encoding of a scalar. A bundle whose binding verification key is the identity point, or that names the same `rk` in two actions, is refused |
| Proof of a shielded bundle | Exactly `2720 + 2272 * n` bytes for a bundle of `n` actions, with the SHA-256 hash that the declaration states. A proof with another hash MUST NOT be verified |

[FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) is normative for ML-DSA. The ML-DSA rule
of the Core witness DIP and its test vectors are informative: only the decoding and the bounds are shared. The message and the context
string follow [Signatures](#signatures), where the Core witness DIP verifies with an empty
context.

The two rows for a shielded bundle apply to the split form. A bundle of a legacy-form state
transition is verified as before this DIP.

The witness of a transition in the legacy form is empty. The witness of a split-form
transaction is never empty: Tenderdash drops an envelope beside an empty witness.

### Signatures

Every signature in a witness, except those of a shielded bundle, is made over the slot
message of its slot:

```text
signed part  = ENVELOPE_MARKER || ENVELOPE_VERSION || body
slot message = signed part || varint(slot index)
```

The signed part is the transaction without the witness hash. `slot index` is the position of
the slot in [slot order](#authorization-slots), counted from 0. Each scheme derives its message
from the slot message as it derives it from the signed bytes in the legacy form: the same hash
where the legacy form hashes, the same context string where it uses one. No valid signed part
is a prefix of another, because a parser refuses bytes after the last declaration, so a slot
message names one transaction and one of its slots.

The id of the signing key, the declarations and the index of each slot are therefore signed. In
the legacy form the id of the signing key is not. A signature made for one slot does not verify
in another slot, also where both slots name the same key.

The signatures of a shielded bundle sign a digest of the signed part and of the index of the
bundle, and for the bundle of a group action a digest of their own
([Shielded bundles](#shielded-bundles)).

### Shielded bundles

In the legacy form a shielded bundle is a list of actions, an anchor, a proof and a binding
signature; each action holds a nullifier, `rk`, `cmx`, an encrypted note, `cv_net` and a spend
authorization signature. Kinds 15 to 22 and 29 carry one bundle, kinds 26 to 28 two: the token
bundle, then the fee bundle. In a batch, a bundle is carried by a token transition with
shielded pool actions (`Shield`, `MintToPool`, `ClaimToPool`, `DirectPurchaseToPool`,
`Unshield`, `ShieldedTransfer`, `BurnFromPool`) and by a document transition whose token
payment is a shielded payment.

**Content.** The content of a state transition with a bundle is its signed bytes in the
legacy form without, for each bundle, the proof, the binding signature and the spend
authorization signature of every action. These fields are absent, not empty. Every other
field keeps its position, its version number and its length prefix. The rest of the bundle
stays in the transaction: the anchor and, for each action, the nullifier, `rk`, `cmx`, the
encrypted note and `cv_net`.

The content of kind 20 does not hold the id of the new identity, as its signed bytes in the
legacy form do not. The id is derived as in the legacy form: the nullifiers of the actions,
32 bytes each, are sorted in ascending byte order and concatenated, and the id is the SHA-256
hash of the SHA-256 hash of the result. A node that joins the transaction and the witness back
into the state transition gives each added key that has no proof of possession slot an empty
proof of possession field, as the legacy form has it.

**What the bundle signatures sign.** The spend authorization signatures and the binding
signature of a bundle sign the split sighash:

```text
split sighash = SHA256("DashPlatformSplitSighashV0" || u8(bundle index) || SHA256(signed part))
```

`bundle index` is the position of the bundle among the shielded bundle slots of the
transaction, counted from 0. Together with the declarations in the signed part it names the
slot of the bundle, so a bundle signature made over the split sighash verifies in one slot
only. A quoted string, here and below, stands for its ASCII bytes.
The two tags of this section end in a version, `V0`: a digest that hashes other inputs takes
another tag. The digest that the legacy form signs, with its fields per kind, is not used. The signed part
contains every input of it but one, and the hash of the proof as well. The exception: in the
legacy form the fee bundle of kinds 26 to 28 also signs the spend authorization signatures of
the token bundle. A bundle signed for one signed part verifies under no other, so under no
other form, kind or content. The bundle of a group action is the exception (below).

**Flags and value balance.** A node builds the bundle it verifies from the actions and the
anchor in the content, with flags and a value balance that are not fields of the bundle:

| Bundle | Flags | Value balance |
| --- | --- | --- |
| Kinds 15 and 21 | Outputs only | Minus the amount |
| Kind 18 | Outputs only | Minus the value balance field |
| Kinds 16 and 29 | Spends and outputs | The value balance field |
| Kinds 17 and 19 | Spends and outputs | The unshielding amount |
| Kind 20 | Spends and outputs | The denomination |
| Kind 22 | Spends and outputs | The top up amount |
| Kind 26, token bundle | Spends and outputs | Zero |
| Kind 27, token bundle | Spends and outputs | The amount |
| Kind 28, token bundle | Outputs only | Minus the token count |
| Kinds 26 to 28, fee bundle | Spends and outputs | The credit amount |
| Batch: `Shield`, `MintToPool`, `ClaimToPool` | Outputs only | Minus the amount |
| Batch: `DirectPurchaseToPool` | Outputs only | Minus the token count |
| Batch: `Unshield`, `BurnFromPool` | Spends and outputs | The amount |
| Batch: `ShieldedTransfer` | Spends and outputs | Zero |
| Batch: document with a shielded payment | Spends and outputs | The amount of the payment |

These are the values of the legacy form, except for `ClaimToPool` (below). The proof is
verified with the circuit and the verifying key of the legacy form.

**Group actions.** A `MintToPool` or `BurnFromPool` token transition that is part of a group
action is sent by every signer of the group with the same bundle, which only its proposer
can sign. For such a sub-transition, whether its sender is the proposer or not:

```text
bundle digest = the bundle commitment (below)
action id     = the action id of the legacy form, with the bundle digest in the place
                of the digest of the actions
group sighash = SHA256("DashPlatformSplitGroupSighashV0" || bundle digest || action id
                       || SHA256(proof))
```

* The bundle commitment is `orchard_digest` of
  [ZIP 244](https://zips.z.cash/zip-0244), section T.4, with its field order, its BLAKE2b-256
  personalizations and the value balance as a signed 64-bit little-endian integer. The
  `encCiphertext` of a Platform action has 104 bytes where ZIP 244 has 580: T.4a takes its
  bytes 0 to 51, T.4b its bytes 52 to 87, and T.4c its bytes 88 to 103 followed by the 80
  bytes of `outCiphertext`. It is the commitment the legacy digest of a bundle contains. It
  covers the actions without their signatures, the flags, the value balance and the anchor,
  so it is computed from the content.
* The proposer states the action id, and a node computes it again, as in the legacy form,
  from the proposer's id and nonce, the token, the amount and the bundle digest. A confirming
  signer states the action id of the proposal; it is not computed from that signer's id and
  nonce.
* The bundle signatures sign the group sighash, not the split sighash. It is the same in the
  transaction of every signer, so the proposer's proof and signatures are the witness entry
  of every signer. The action id is in the content of every signer and commits to the
  proposer, the proposer's nonce, the token, the amount and the bundle. The group sighash
  covers the signed part of no transaction: what binds the entry to a signer's transaction is
  the hash of the proof in the declaration, which that signer's identity key signs.
* A confirmation can carry the entry of the proposal, and need not. A holder of the signing
  keys of the bundle, which is its proposer, can sign the group sighash again over the hash
  of another proof for the same bundle. Such an entry is valid in the transaction of any
  signer whose declaration states that hash. Nobody without those keys can make one: the
  bundle signatures cover the hash of the proof, so another proof has no signatures that
  verify beside it. These checks show who controls the keys of the bundle, not who created
  the bytes of a proof. No state records the hash of a proof, and a node that executes
  without witnesses compares the bundle digest only, so a confirmation has the same result
  with every valid entry.
* The group action stores the bundle digest, and a confirmation is compared with it. No state
  is derived from a signature. An action proposed in the legacy form stores the legacy
  digest: the SHA-256 hash of the actions of the bundle, in order and without length
  prefixes, each as its nullifier, `rk`, `cmx`, encrypted note, `cv_net` and spend
  authorization signature. It covers neither the anchor, the proof nor the binding signature.
* A group action is confirmed in the form it was proposed in. An action proposed in the legacy
  form, every action pending at activation included, is confirmed in the legacy form; an
  action proposed in the split form is confirmed in the split form. A confirmation in the
  other form fails. A split-form confirmation of an action proposed in the legacy form, with
  the bundle signatures of the proposal, is not authorized, because they were made for the
  legacy form, and is refused without a fee. With a bundle signed again for the split form it
  is authorized, and execution then finds that it does not match the stored digest: it fails
  as a confirmation with a changed bundle fails in the legacy form, with a fee, unless an
  earlier check of execution fails it first. A legacy-form confirmation of an action proposed
  in the split form fails in execution by the rules of the legacy form, with a fee: its
  digest does not match the stored one.

**`ClaimToPool`.** The value balance of the bundle of a `ClaimToPool` token transition is
minus the claimed amount, which version 0 of that transition does not state: a node resolves
it from state. Version 1 adds the field `amount`, a `varint`, after `claim_up_to` and before
the actions. Version 1 is a rule of `ACTIVATION_VERSION`: it is valid in the legacy form from
block `A` on and in the split form from the block after it, and is refused without a fee
before block `A`. On a chain that starts with this DIP active it is valid in both forms from
the initial height ([Activation](#activation)). A `ClaimToPool` in a split-form transaction
MUST be version 1.

* An `amount` of zero or above `2^63 - 1` is refused without a fee.
* The bundle is verified with a value balance of minus `amount`.
* Execution compares `amount` with the amount it resolves from state, where it resolves it
  and before anything is written. A difference fails the transition as its other failures
  after authorization do: the nonce is used up, a fee is charged and nothing is claimed.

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
1. every signature of slot kinds 0 to 8 verifies strictly over the slot message of its slot
   ([Signatures](#signatures)), with the key the slot names: the
   identity key with the declared id, the key of the asset lock, the key being added, the key
   or script the address commits to;
1. for slot kind 4, the redeem script hashes to the address and lists no public key more than
   once;
1. for slot kinds 5 and 7, the public key hashes to the address, and for slot kind 8 the
   threshold and the keys, each by its public key or its hash, hash to the address;
1. for slot kind 6, a public key is stored for the address and has the declared type;
1. for slot kind 9, the proof has the declared hash and verifies against the bundle built
   from the content, with the flags and the value balance of
   [Shielded bundles](#shielded-bundles), and every spend authorization signature and the
   binding signature verify strictly over the split sighash, or over the group sighash for
   the bundle of a group action.

A node MUST treat a stripped or malformed pair, a pair with an invalid witness, and a pair that is
not authorized, as it treats
a legacy-form transition with an invalid signature:

* it is refused without a fee;
* a proposer MUST NOT include it in a block;
* a block that contains one is invalid. Nodes check this where they check witnesses
  ([Node obligations](#node-obligations)); a node that executes an accepted block without its
  witnesses relies on that check.

No rule may accept such a transition into a block with an error result, whatever the reason the
authorization failed. A shielded bundle that fails rule 7 is no exception. In the legacy form
a proof or a bundle signature that fails pays a fee for kinds 18 and 21 and for a batch; in
the split form it is refused without a fee.

Whether a pair is authorized depends on the transaction, the witness and the keys its slots
name, and on no other state. Every slot of a transition is authorized before any result of it
that charges a fee is decided.

Every other rule of a state transition (structure, nonces, balances, state) applies to the
content as it applies in the legacy form. A rule of the legacy form that reads or verifies the
proof or a signature of a shielded bundle, at any stage of validation, is not one of them:
rule 7 and the exact lengths of [The witness](#the-witness) take its place, and it is not
applied to a transaction without its witness. Replay protection is that of [DIP 30](dip-0030.md)
and is unchanged: nonces, the outpoint of an asset lock and the nullifiers of a shielded
bundle are part of the content. Where the legacy form names a state transition funded by an
asset lock by the double SHA-256 hash of its signed bytes, to record a use of the lock and to
recognize it again, the split form takes the double SHA-256 hash of the signed part.

The two forms of one intent therefore have two names. Before the attempt limit, a paid
failure records its name with the lock. Further use requires sufficient remaining credit.
The existing rules for the fee source, address input nonces and attempt limit apply.
Address funding can charge its address inputs first. At the attempt limit the remaining
credit is consumed and the recorded names are cleared. For a lock that still holds the
required balance, a recorded name keeps a state transition with the same
signed bytes, or the same signed part, from being charged again. It does not by itself stop
the other form, which can still succeed, or fail with a penalty of its own, where those
rules let it. So of the two signed transactions at most one succeeds, because a success
consumes the lock, and each pays a penalty at most once. A state transition signed again
with another signed part has another name, in either form. With the failures of
`ACTIVATION_VERSION` both forms can pay for kinds 3 and 13; kind 4 has no failure with a
penalty and kind 18 has one in the legacy form only. C1 says when a client may sign the
second form.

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
* a shielded bundle slot (kind 9) has no verification fee of its own. The verification fee
  of a bundle, for its proof and its signatures, is the amount the legacy form charges for
  a bundle of the same number of actions, taken from the content, which states that number.
  A state transition that succeeds is charged it as in the legacy form; a refusal with a
  fee is charged it by the rule below;
* for each slot other than P2SH (kind 4), multiply `WITNESS_BYTE_FEE` by the encoded length
  of its witness entry, including length prefixes. Compute that length from the declarations
  and the types of the keys they name, and for a shielded bundle slot from the number `n` of
  actions in the content, as
  [Authorization slots](#authorization-slots) derives it. Charge a flat byte fee per P2SH
  entry, independent of its script or signatures. This charge is in addition to the
  verification fee.

A refusal with a fee pays for the verification. Every slot of a split-form transition is
authorized before any result of it that charges a fee is decided ([Validity](#validity)),
so the validators have verified every bundle of a transition by the time it pays. A result
that charges a fee therefore charges the verification fee of every bundle of the transition,
once for each bundle, also when the transition is refused: where a refusal is decided before
the step that charges the fee for a success, the refusal charges it. The amount depends on
the form and the content alone, so a node that executes without witnesses charges the same.
A fee increase applies to a bundle charge included in processing fees before the increase.
A fixed charge added afterwards is unchanged. A refusal with a fee MUST NOT charge less for
a bundle than a success of the same transition with the same fee increase does, and no
result charges it twice. A refusal without a fee charges nothing. The legacy form is not
changed: a refusal there that is reached before the step that charges the verification fee
does not charge it. In a batch that step is the building of the action, before the proof is
verified, so a later refusal of a legacy-form batch holds it already. The fee of a refusal
may therefore differ between the two forms.

Where the shielded pool pays the fee (kinds 16, 17, 19, 20, 22 and 26 to 29), no account
outside the pool pays, so the witness byte charge is part of the fee that the value leaving
the pool has to cover. Where the fee schedule charges for the bytes of the transaction, that
charge is part of the fee the bundle provides as well, in both forms. Where the legacy form
requires the fee a bundle provides to be exact, the split form requires it to be exact with
these charges included. The fee of such a transition may therefore differ between the two
forms (C9).

A node that holds the witness checks it against the declarations
([Validity](#validity), rule 2). A node that executes a committed block without its witnesses
charges the same fee.

### Size limits

* A state transition MUST NOT be longer than the `MAX_STATE_TRANSITION_BYTES` in force for
  it: in the legacy form its bytes, in the split form the transaction and the witness together.
* Where `MAX_TRANSITION_WITNESS_BYTES` is set, a witness MUST NOT be longer than it.
* The witnesses of a block, encoded as its sidecar, MUST NOT be longer than
  `BLOCK_MAX_WITNESS_BYTES`. Witness bytes do not count against the block size limit.

A transition that breaks the first or second limit is refused without a fee. Limits that need
the witness are checked where witnesses are checked ([Node obligations](#node-obligations)).
A node MAY apply a lower limit as a local policy of its mempool and relay, never to the
validity of a block.

### Activation

This DIP activates in the same hard fork as the
[Parameter Commitment DIP](dip-consensus-parameter-commitment-platform.md), which owns
`ACTIVATION_VERSION`, block `A`, the activation mechanism, the activation update of block `A`
(which sets both witness parameters), the `InitChain` rules of a chain that starts active and
the software requirement of the consensus version that block `A` requires ([Relation to the
Parameter Commitment DIP](#relation-to-the-parameter-commitment-dip)). Consensus version 3 and
every later version comprise the witness sidecar of the Tenderdash specification, so that software requirement covers it. The rules that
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
  authorized. In `PrepareProposal` and `ProcessProposal` the checks of the keys that N2 lists
  (that an identity key exists and is enabled and, where limits apply, has not expired and
  satisfies its budget, and the public key stored for an address) use the state after every earlier transition of the
  block, the state its execution will see. A transition whose key an earlier transition of
  the block disabled is not authorized: the proposer leaves it out, and a block that contains
  it is invalid. The cryptographic verification of a signature MAY run earlier, in parallel or
  from a cache, because the key material under a key id is immutable (N2).
* **N6.** A node MAY accept a committed block without its witnesses only in the cases in which the
  Tenderdash specification omits them: for the block of a trust anchor its operator
  configured and for the blocks below it; when it replays, at start-up, a block it
  already applied and recorded a witness status for; and when it processes a block it saved
  with the status `omitted` and has not applied yet. It then skips the authorization of
  split-form transitions and MUST apply every other rule that does not read the witness. The
  node confirms the ancestry of the blocks below a trust anchor when it reaches the anchor, and
  relies on their commits until then.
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
  a positive `block.max_witness_bytes`, verified for the next block where the client can verify
  it, and SHOULD use the legacy form if the limit is zero. A client that cannot verify the limit
  MAY assume `BLOCK_MAX_WITNESS_BYTES` for a transition that no asset lock funds, if it handles
  the refusal `-32008` as below. A transition built using a stale limit
  may be refused if the limit changes before inclusion. If `block.max_witness_bytes` is zero,
  the node MUST return a distinct refusal for a submitted pair with a witness. Tenderdash RPC
  calls it `WitnessesForbidden` (`-32008`) and returns it before activation too, for any
  submission with a witness. A gateway MUST preserve that distinction. The other codes a client
  handles are listed after C10.
  On that refusal the client MAY sign and submit the same intent once in the legacy form,
  using the same nonce or asset-lock outpoint or, where neither protects the transition, the
  same notes (C9). The forms have different ids, but at most one can succeed. Where an asset
  lock funds the state transition, each of the two can still pay a penalty
  ([Validity](#validity)), and the refusal of one node is no proof that witnesses are
  forbidden: another node may still include the pair. A client that has signed the split
  form of such a state transition MUST NOT sign the legacy form of the same intent before
  it has also verified, as above, that `block.max_witness_bytes` is zero for the next block.
  A verified zero holds for that block only. The pair the client sent can be included later,
  if witnesses are allowed again and it is still valid, so the client learns the outcome by
  proofs (C6). See [Tenderdash RPC](https://github.com/dashpay/tenderdash/blob/34665308f9fa4e70d0fb48819aa7fb863e93bce9/spec/core/prunable-signatures.md#rpc) and
  [Verifiers and history](dip-consensus-parameter-commitment-platform.md#verifiers-and-history).
* **C2.** Each signature a client makes for the witness of a split-form transaction MUST be
  over the slot message of its slot ([Signatures](#signatures)), or, for a signature of a
  shielded bundle, over the digest that [Shielded bundles](#shielded-bundles) defines. A
  signing device MUST be given, and SHOULD show, the signed part including the declarations
  and, where there is one, the id of the signing key, and MUST be given the index of the slot
  it signs for. A client signs a state transition in the legacy form, the legacy submission
  of C1 and a spend that has the legacy form only included, such as one from a P2SH address
  whose redeem script lists a key more than once, as the legacy form defines it.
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
  the nonce, or a nullifier they share, lets at most one execute. The outpoint of an asset
  lock lets at most one succeed; each of the two can still pay a penalty once
  ([Validity](#validity)). A node may answer that
  the id is cached with no refusal stored (the transition is held, being checked, or was
  dropped after its check), with the stored refusal of
  a transition with that id, or that it was committed at a height. No such answer is evidence: a held transition may still be dropped, and a node's answer
  proves nothing. The client MUST confirm the outcome only by proofs: a proof of state for the
  spent nonce, outpoint or nullifier and the effect of the transition, and, to learn which of two versions
  of the same intent were committed, if any, a proof for each that the transaction with its id is
  included in an authenticated block. A result a node returns for an id is likewise a hint unless it is
  proven.
* **C7.** A client that changes anything in the transaction, the nonce and the fee increase included,
  has built another state transition with another id.
* **C8.** A client MUST NOT rely on reading a witness back from the network: a node may have deleted
  it. A witness a node returns is authentic only if its SHA-256 hash is the witness hash of the
  transaction, proven against the block.
* **C9.** A client that builds a shielded bundle chooses the form of its state transition before it
  creates the proof. For the split form it builds the bundle, creates the proof, assembles the
  body with the hash of the proof, and only then makes the bundle signatures and the other
  signatures. To send the same intent in the other form it makes the bundle signatures again,
  if the value balance of the bundle is still valid and still gives the intended payment
  under the fee of that form, or builds the bundle again. Where the fee the bundle provides
  has to be exact and the fee of the other form differs, it builds the bundle again
  ([Execution and fees](#execution-and-fees)). Where neither a nonce nor an
  asset lock protects the state transition, the second one MUST spend the same notes as the
  first, unless the client has proof that the first cannot execute: only a shared nullifier
  keeps both from executing.
* **C10.** A signer that confirms a group action with a shielded bundle MUST use the form the action
  was proposed in. It learns the form by comparing the stored digest of the action with the
  digest of each form, computed from the bundle it was given, and it verifies that bundle
  before it signs. It needs the proposer's proof and bundle signatures; by C8 the proposer
  SHOULD keep them until the action is closed and give them to the other signers. An action
  proposed in the split form cannot be confirmed while witnesses are forbidden.

**Refusal codes.** The error codes of Tenderdash RPC that concern a pair and its witness. Except
for `-32009` they answer a submission; `broadcast_tx_async` returns before the pair is checked
and reports none of them.

| Code | Name | Meaning |
| --- | --- | --- |
| `-32001` | `TxTooLarge` | The transaction is longer than the node accepts, or the witness, as one entry of a sidecar, is longer than the `Block.MaxWitnessBytes` in force |
| `-32006` | `TxAlreadyCommitted` | A transaction with this id was committed; the error data is the height. It is a hint, not evidence (C6) |
| `-32007` | `TxMalformed` | The pair is malformed ([Terminology](#terminology)), a stripped pair included |
| `-32008` | `WitnessesForbidden` | The pair has a witness, and this DIP is not active yet or `block.max_witness_bytes` is zero (C1) |
| `-32009` | `WitnessNotHeld` | The answer to a request for the witness sidecar of a block: the node does not hold it (C8) |

### Out of scope

* **A verification budget per block.** [Parameters](#parameters) sets the fee amounts of
  `ACTIVATION_VERSION`, `WITNESS_BYTE_FEE` and the flat P2SH amount included. A per-block
  signature verification budget is a separate decision.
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
| What is signed | Defined by its signature hashing rules | The transaction without the witness hash, followed by the index of the slot; by a shielded bundle, a digest ([Shielded bundles](#shielded-bundles)) |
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
transaction. The index of the slot in each slot message, and the bundle index in the split
sighash, mean that a signature cannot authorize another slot of the same transaction; the
group sighash of a group action is bound to its bundle instead
([Shielded bundles](#shielded-bundles)).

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
declaration together with the type of the key it names fixes the length of its entry. For a
shielded bundle the number of actions in the content does.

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
id or a signature, because the marker is part of what is signed and hashed. The signatures of
a shielded bundle are kept apart by the tags of their digests.

### Why the first byte of a compact ECDSA signature is fixed

A 65-byte compact signature starts with a byte that encodes a recovery id and whether the key
is compressed. Where the key is known, a verifier does not need that byte, and one that ignores
it accepts eight encodings of one signature. Fixing the byte leaves one.

### Why witness bytes carry a fee

Every node receives witness bytes, and the first release retains them on disk. A per-byte fee
charges for that use even when a large signature is cheap to verify. The lower rate gives
clients a reason to use the split form. A node replaying a pruned block can calculate the
same fee from the signed declarations and key types. The flat P2SH amount lets it do so
without the redeem script. For a shielded bundle it takes the
length from the number of actions in the content. A state transition paid from a shielded pool
has no other payer, so its bundle provides the charge with the rest of its fee.

### Why the witness parameters are committed in the block header

`Block.MaxWitnessBytes` and `Block.WitnessRetention` are fields of the block group. A parameter
outside the hash of the header can differ between nodes without any block showing it, and a node
with another limit would accept or refuse blocks that others do not. The commitment of the
Parameter Commitment DIP covers every field of the block group, so the two witness parameters are
authenticated like the maximum block size. They activate in the same hard fork, so no chain has
to run witnesses on parameters that the header does not commit.

### Why the proof of a shielded bundle is declared by its hash

The digest a bundle signs in the legacy form does not cover the proof, and covers a signature
only in the fee bundle of kinds 26 to 28, so moving them to the witness changes little of
what it covers. But in the legacy form the other
signatures of a transition (of an identity key, an asset lock key, an address, a new key) do
cover the proof, and a state transition without such a signature has nothing that does. With
the hash of the proof in the signed part, a proof is covered in one of two ways:

* a signature made over a slot message (of an identity key, an asset lock key, an address,
  a new key) and a bundle signature made over the split sighash cover the declaration of
  every bundle of the transaction, and so every proof;
* the bundle signatures of a group action cover the hash of their own proof and no other
  declaration.

Nobody but the signers can then replace a proof, with a valid one or an invalid one. An
example of what is signed again, for a protocol version whose batches hold more than one
sub-transition: a batch carries the bundle of a group action and a second bundle that is
not of a group action. A new proof for the second bundle changes its declaration and so the
signed part: the identity key signs again and the second bundle is signed again, and the
signatures of the group bundle stay as they are. A new proof for the group bundle needs all
three: the proposer signs the group bundle again, and the identity key and the second
bundle sign the new signed part. It costs 32 bytes per bundle in the block.

### Why the proof and the signatures of a bundle are absent from the content

The alternative is to keep the legacy layout and fill these fields with zeros. It would cost
about 64 bytes per action and 65 per bundle in every block for as long as the format lives,
to save a second layout in the implementation. The bytes that stay in a block are the point
of this DIP.

### Why a shielded bundle that fails is refused without a fee

In the legacy form a failed proof costs the sender a fee for kinds 18 and 21 and for a batch,
when it is found in a block. For the other ten kinds with a bundle it is refused without a
fee there as well. In the split form no such result can be paid:

* it would depend on witness bytes. A node that executes a block without witnesses cannot
  know that a proof or a bundle signature failed, so it could not reach the same result
  ([Execution and fees](#execution-and-fees));
* anyone who copies a transaction can break a signature in its witness, and would make the
  sender pay. A third party cannot replace the proof, whose hash is signed, so a proof that
  fails beside valid signatures comes from the signers alone; the first reason still
  applies to it.

The failure is therefore a failed authorization like any other.

Admission to a mempool already charges no fee: the fee of the legacy form is charged only
for a failure that is found in a block. The split form changes which proofs can be checked
at admission, and what a failure in a block is. A bundle that fails makes a proposed block
invalid, as an invalid signature does, instead of giving a failure with a fee. And
admission can verify two proofs that it skips in the legacy form because their inputs come
from state. One is that of a `ClaimToPool` of version 0: the split form requires version 1,
which states its amount and which admission verifies in the legacy form as well. The other
is that of a confirming signer of a group action, whose bundle signs the action id that the
content states. Verifying it is work at admission, without a fee, that the legacy form does
not have.

What bounds the work of admission is in
[Security Considerations](#security-considerations). A node MUST apply, before it verifies
a proof, every rule that refuses without a fee, does not read the witness and is checked
before the transition is executed. It SHOULD verify every signature of a pair before any of
its proofs and SHOULD limit the proofs it verifies at a time, and it MAY hold one pair for
a replay key. And a transition that pays, pays for the verification: every result with a
fee charges the verification fee of its bundles, a refusal included
([Execution and fees](#execution-and-fees)).

### Why a group action signs its action id

A group action is sent by each signer with the proposer's bundle. In the legacy form the
bundle signs the proposer's id, which a node reads from the stored action, and the action
stores a digest that includes the spend authorization signatures. Neither can hold in the split form: the
verification of a bundle uses no state, and state cannot depend on a witness. The action id
commits to the proposer and is in every signer's content, so the bundle signs it instead, and
the stored digest leaves the signatures out. The legacy digest cannot be computed without those
signatures, which is why an action keeps the form it was proposed in.

### Why `ClaimToPool` states its amount

The claimed amount, negated, is the value balance the proof is verified with. Version 0 leaves it to
the node, which resolves it from state. The authorization reads no state but the keys its
slots name, so version 1 states the amount, the bundle is verified against the stated
amount, and execution compares it with state.

## Backwards Compatibility

* State transitions in the legacy form stay valid, with the id they have today. Identities,
  addresses and keys need no migration.
* A node that does not implement this DIP cannot follow the chain from block `A` on. The same
  holds for the Parameter Commitment DIP, which activates with it; its own compatibility rules
  ([Backwards Compatibility](dip-consensus-parameter-commitment-platform.md#backwards-compatibility))
  apply to the parameters.
* A client that does not implement this DIP keeps working with the legacy form.
* A tool that reads state transitions from blocks finds transactions without signatures, and
  without the proofs of shielded bundles, after activation. To check a signature or a proof it
  needs the witness sidecar of the block, which a node may have deleted.
* A wallet finds its notes and its spends from the actions of a bundle, which stay in the
  transaction and in state. It needs neither the proof nor the signatures of another party's
  bundle.
* A group action proposed in the legacy form, before or after activation, is confirmed in the
  legacy form.
* Version 0 of the `ClaimToPool` token transition stays valid in the legacy form.
* The same intent sent in both forms is two state transitions with two ids. What lets at
  most one of them succeed is what prevents a replay today: the nonce, for a transition
  funded by an asset lock the outpoint it consumes, or the nullifiers of a shielded bundle.
  Where an asset lock funds the transition, each of the two can still pay a penalty once
  ([Validity](#validity)).
* A P2SH address whose redeem script lists a key more than once is spent in the legacy form
  only ([Authorization slots](#authorization-slots)).
* This DIP does not change asset lock proofs. Their interaction with the Core witness DIP is
  [out of scope](#out-of-scope).

## Security Considerations

* **Nodes that omit witnesses.** A node that executes without witnesses relies on the commit of
  the block. It reaches another state root, and stops, if any result depends on a witness. The
  rule in [Execution and fees](#execution-and-fees) is what prevents this, and an
  implementation SHOULD test every block with witnesses and without them, comparing the complete
  results, and test that a block with the same header and witnesses that do not match its
  witness hashes is rejected. Below a trust anchor the node learns only at the anchor whether the
  blocks it applied are the anchor's ancestors, so a mistyped anchor hash stops it there and not
  earlier (N6).
* **Unauthorized transitions in a block.** Every node executes the split-form transitions of a
  block it accepted as authorized, and a node that omits witnesses accepts a committed block
  without checking them. A rule that let an unauthorized
  transition into a block with an error result would make such a node apply it.
* **Malleability.** The signatures do not cover the witness hash. A third party that could
  turn a valid witness into another valid one could therefore give the same authorization
  another id. Canonical encoding and strict verification exclude alternate encodings of the
  same entry. The slot index in every slot message keeps a signature from verifying in another
  slot, so a third party cannot copy or swap signatures between two slots that a key signs,
  such as two P2SH inputs whose scripts share a key, or a P2PKH input and a P2SH input whose
  script lists its key. Without it a signature made for one of them would verify in the other,
  and with a randomized scheme the two signatures of one key could be swapped. A P2SH script
  in the split form lists every key once and a P2PQSH address holds no key twice, so a
  signature cannot stand in for another signature of the same key at a second position of the
  script or of the key set. A declaration may admit
  several signer subsets, so these checks do not guarantee a unique witness for an intent. The
  signers can make another valid
  witness. So can the proposer of a group action for the transaction of each other signer,
  because every signer's witness carries the proposer's bundle signatures. And so can anyone
  who has seen two witnesses for the same signed part, by combining their entries; the nonce,
  the outpoint or the nullifiers let at most one of those state transitions execute.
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
  the flat P2SH amount and the verification fees. At the rate of 844 credits per
  billable byte, 1,000,000 witness bytes pay at least 844,000,000 credits (0.00844 Dash) in byte
  charges, besides the verification fees and the charge for the bytes of the transaction.
  `BLOCK_MAX_WITNESS_BYTES` bounds the effect to delaying
  other transitions with large witnesses and, while every node keeps every witness, to that
  much disk per block on every node.
* **Proofs of shielded bundles.** Verifying a proof is the most expensive check of a pair, and
  in the split form no failure of it is paid for. Before it verifies a proof, a node MUST
  apply every rule that refuses without a fee, does not read the witness and is checked
  before the transition is executed: the nonce, the structure and the balance checks, and
  at admission its fee and nullifier checks as well. A refusal without a fee that only the
  execution of the transition finds may follow the proof. A node SHOULD verify
  every signature of a pair before any of its proofs, and SHOULD limit the proofs it verifies at a time.
  Anyone can copy a transaction and break a signature in its witness, so a node that remembers
  a split-form pair that failed before every signature of it verified MUST remember it by its
  id only: remembered by its replay key (below), the copy would block the original. A pair
  whose signatures all verify and whose proof has the declared hash but does not verify comes
  from its signers alone, so a node MAY remember that failure by the replay key or the
  outpoint as well, for a bounded time. A node that cannot tell a failed signature from a
  failed proof remembers by the id only.
* **Reservations at admission.** A node MAY refuse further pairs for a replay key while it
  holds a pair for that key that it has authorized, since only the signers, and for a group
  action its proposer, can make such a pair. The replay key is the one Drive's replay
  protection checks for that state transition, with every part of it: for kind 21 the
  identity and its nonce, for a batch the identity, the data contract and the nonce the
  identity has for that contract. A key with fewer parts would let a batch for one contract
  hold back a batch of the same owner for another. Three limits apply:
  * a pair with the id of the pair the node holds is not refused: the node reuses the result
    of its proof verification and verifies no proof again. Every other check of a recheck
    still applies (N2);
  * a reservation is a policy of admission to the mempool of one node. It is never a rule of
    validity: no proposal and no block is checked against it;
  * a reservation SHOULD expire after a bounded time or a bounded number of blocks, also when
    the nonce has not moved. Tenderdash can drop a pair from its mempool without telling
    Drive, and a reservation without a bound would then refuse every other pair for that key
    on that node.
* **History.** The network relies on archive nodes to keep every witness. If every copy of a
  witness is lost anyway, the authorization of its transition can no longer be shown
  independently. See [What is proven](#what-is-proven). For a shielded bundle this includes the
  proof: once a node has deleted the witness, only a holder of it, such as an archive node, can
  verify the proof again, for
  example with a corrected verifier after a flaw in the proof system is found. The balance of
  a shielded pool is kept in state and does not depend on the proofs being available.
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
| E2 | The key holder authorized the state transition | E1, with the proven signatures checked against the keys as they were at that height | For the split form, E1 together with the witness bytes, whose SHA-256 hash is the proven witness hash, proves which witness was committed. A compact proof. Checking its signatures also needs the keys its slots name, as they were at that height: an identity key or a stored address key comes from state. A shielded bundle is checked from the transaction and the witness alone |
| E2' | E2 for a block whose witnesses were deleted | Not applicable: signatures are kept as long as the block | The witness hash stays in the transaction. The network relies on archive nodes to keep every witness, so they, or the client, can still prove E2. Without the witness bytes only the validators' acceptance remains |
| E3 | The effect of a state transition | A state proof against the app hash | Unchanged |
| E4 | An RPC answer: a transition held or committed, a witness returned beside a transaction | Never evidence | Never evidence |

E2' rests on archive nodes, which the network relies on for history and for new nodes that
sync. No protocol rule can enforce that they exist. If no copy of a witness is left, nobody can
show from the chain that the key holder authorized the transition, only that the validators
accepted it, so a party that may need that proof also keeps the witness.

## Test Vectors

The vectors below are pinned in the tests of the reference implementation, the crate `rs-dpp` of
Dash Platform. **Pre-release note:** the links pin the Platform commit that activates protocol
version 16. Before this DIP is final they are to pin a Platform release tag. The vectors of the
parameter commitment, of the parameter record, of `InitChain` and of the activation set are in the
[Parameter Commitment DIP](dip-consensus-parameter-commitment-platform.md#test-vectors).

**State transitions.**
[`split_form/vectors.json`](https://github.com/dashpay/platform/blob/ec8cba972a15b51b263ea8f0bd84bb8e44799683/packages/rs-dpp/src/state_transition/split_form/vectors.json)
holds five state transitions, which cover slot kinds 0, 1, 2 and 9. Each has its legacy form, its
transaction, witness, signed part, witness hash and transition id, the slot message of each
signature of slot kinds 0 to 2, and for each shielded bundle the hash of the proof and the split
or group sighash. Lengths are in bytes:

| State transition | Slot kinds, in order | Transaction | Witness | Transition id |
| --- | --- | --- | --- | --- |
| Identity credit transfer | `0` | 113 | 66 | `98efca89375772bd179d5b9242c2b5deec24eb303df272f227271f315a3cc661` |
| Identity create, three keys with a proof of possession | `1`, `2`, `2`, `2` | 527 | 264 | `0b2490a3cf33640e2a32052bbd0704953791dfde63d75772b0d6edbd4a7b1617` |
| Shielded transfer | `9` | 799 | 7,462 | `8def81333966e8d5fbab5eadd772f011d17e20e5a7dfd5181802611f1313ee12` |
| Token shielded transfer with shielded fee | `9` (token), `9` (fee) | 1,620 | 14,924 | `0eb8d1938d7b64db5712e3f626ffa31836da1dd490d7bbc841cd25cc6a2fec6f` |
| Batch, the proposal of a group action with one `MintToPool` | `0`, `9` (group sighash) | 948 | 7,528 | `7ed3b700d52ab2c6657dbb3fdfa73ae5d6968c3263a8ad2b5f06bdb4783d373f` |

The first of them in full. The signing key has the id 251, `fb00fb` as a `varint`, and is the
ECDSA key on secp256k1 `02989c0b76cb563971fdc9bef31ec06c3560f3249d6ee9e5d83c57625596e05f6f`:

```text
transaction   = ff012ee4bf8281029062c2064c1b6ec51f4ca4e18472fd911cfd8c0cd9d92577a90500070011111111111111111111111111111111111111111111111111111111111111112222222222222222222222222222222222222222222222222222222222222222fc0012d6872a070100fb00fb
witness       = 4120ed4776841bc71a60dcc6a77459a33f8c6f6d8ce0f0b4afe0785190afdaf94cce2e5fc91e36506f1b0548dfd3f523a44272bdaf47c57147f311d80e99e4191295
witness hash  = 2ee4bf8281029062c2064c1b6ec51f4ca4e18472fd911cfd8c0cd9d92577a905
signed part   = ff0100070011111111111111111111111111111111111111111111111111111111111111112222222222222222222222222222222222222222222222222222222222222222fc0012d6872a070100fb00fb
slot message  = ff0100070011111111111111111111111111111111111111111111111111111111111111112222222222222222222222222222222222222222222222222222222222222222fc0012d6872a070100fb00fb00
transition id = 98efca89375772bd179d5b9242c2b5deec24eb303df272f227271f315a3cc661
```

**Digests of shielded bundles.** The split and group sighash are pinned in
[`split_sighash.rs`](https://github.com/dashpay/platform/blob/ec8cba972a15b51b263ea8f0bd84bb8e44799683/packages/rs-dpp/src/shielded/split_sighash.rs),
the bundle commitment in
[`bundle_commitment.rs`](https://github.com/dashpay/platform/blob/ec8cba972a15b51b263ea8f0bd84bb8e44799683/packages/rs-dpp/src/shielded/bundle_commitment.rs).
`[b; n]` stands for `n` bytes of the value `b`:

| Digest | Input | Value |
| --- | --- | --- |
| Split sighash | An empty signed part, bundle index 0 | `dbc781b7591e49de9667cbda860992741fe5a5778777944e8c423337a5761278` |
| Split sighash | An empty signed part, bundle index 1 | `021824db21f0840f8b0473a2dc51ab8b0f79202cee24c2aa076a3c910584a47b` |
| Split sighash | The signed part `ff0100`, bundle index 0 | `de71936aca6183a5e09298b7526a9f9da5c0c055aca3cf058bda8c97533d8751` |
| Split sighash | The signed part `ff0100`, bundle index 1 | `56921fb9a14f3c313647f30e7a38a339ae5a634b3ceead1c8433dfbf57acd246` |
| Group sighash | Bundle digest `[0x11; 32]`, action id `[0x22; 32]`, hash of the proof `[0x33; 32]` | `81f9cb7d9f46340b8258df87323edee38929d4e7150e1999b656b8fcc173b52c` |
| Bundle commitment | Two actions, `s = 1` and `s = 2`, each with the nullifier `[s; 32]`, `rk` `[s + 1; 32]`, `cmx` `[s + 2; 32]`, `cv_net` `[s + 3; 32]` and an encrypted note of the 216 bytes `s`, `s + 1`, ..., `s + 215`; flags `0x02` (outputs only), value balance -1,000, anchor `[0x09; 32]` | `65f1b176fb673862148d280af34b50c02dcbcd2f233be11ade66ac77d0a2c925` |

**To be added.** Vectors for the address slots, slot kinds 3 to 8, and for the cases below that the
published vectors do not cover are to be added before this DIP is final. The complete set, for
witnesses:

* a transaction and its witness for each slot kind, with the slot message of each signature
  of slot kinds 0 to 8, the split sighash with its bundle index, or the group sighash, of each
  signature of slot kind 9, the witness hash and the transition id;
* a signed part signed twice with a randomized scheme, with two witnesses, two witness hashes
  and two ids, and, as an informative example, signed twice deterministically, with one id;
* a witness beside a legacy-form transition, a pair whose witness hash does not match its
  witness, an envelope beside an empty witness,
  a transaction shorter than its envelope and one with an unknown `ENVELOPE_VERSION`, each of
  which Tenderdash drops;
* P2SH two-of-three spends with `checks = 2` and `checks = 3`: the first two keys may sign
  either and pay for two or three checks respectively. The last two keys require `checks = 3`.
  Reject a bound greater than three;
* a P2SH redeem script that lists a key more than once, the two-of-three script with keys
  `[K, K, L]` and `checks = 3`: its entries `[sigK, sigL]` and `[sigK, sigK]` are refused in
  the split form, and the legacy form accepts both;
* a P2SH one-of-two script whose first key is not a valid compressed point of the curve, with a
  signature by the second key and `checks = 2`, which is refused in both forms;
* a signature copied to another slot of the same transaction that names the key that made it,
  between two P2SH inputs whose scripts share a key and between a P2PKH input and a P2SH input
  whose script lists its key, which is refused, and the same transaction with each signature
  made for its own slot, which is accepted;
* P2PQSH spends with different signer subsets meeting the same counts, yielding the same fee
  and witness length. Reject counts exceeding the available keys of a type, totals unequal to
  the threshold, and witness flags with the right total but the wrong counts by type;
* witnesses that a strict verifier refuses: a high-S signature, a compact signature with each
  of the seven other first bytes, a longer `varint`, bytes after the last entry, a P2SH entry
  with a placeholder or with a signature that matches no key, an entry that does not match its
  declaration;
* a transaction with a longer `varint` in its declarations, one with an unknown
  `SPLIT_FORM_VERSION`, and one whose declarations give zero slots;
* a legacy-form and a split-form transition of the same intent, with their two ids;
* a state transition funded by an asset lock in both forms of the same intent, in both
  orders, on a lock with enough credit and enough attempts left: an address funding without
  address inputs, whose outputs exceed its funds, fails with a penalty in the first form
  and with a penalty of its own in the second; the form that failed, sent again, is refused
  without a fee; after a success of one form the other is refused without a fee; and a
  failure at the attempt limit, which consumes the remaining credit and clears the recorded
  names;
* a state transition with one shielded bundle and one with two, each with its content, the
  hash of each proof, the split sighash of each bundle, the witness and the id;
* a group action with a shielded bundle, proposed and confirmed in the split form, with the
  bundle digest, the action id, the group sighash and the two pairs;
* two more confirmations of that action: one whose entry holds a second proof for the same
  bundle and signatures the proposer made over its hash, which is accepted, and one whose
  entry holds the proposer's signatures beside another proof, with the hash of that proof
  in the declaration, which is refused;
* for a protocol version whose batches hold more than one sub-transition, a batch with the
  bundle of a group action and a second bundle, and the same batch with a new proof for the
  second bundle: the signatures that change and those that stay;
* a `ClaimToPool` of version 1 in each form, with the result of each form at blocks `A - 1`,
  `A` and `A + 1` of a running chain and at the initial height of a chain that starts with
  this DIP active;
* a block in which one transition disables an identity key and a later split-form transition
  is authorized by that key: the block is invalid, and a proposer leaves the later transition
  out;
* a refusal with a fee of a split-form state transition with a bundle, decided before the
  step that charges the verification fee of the bundle for a success: the fee holds that
  amount once, and is the same with and without the witness;
* shielded bundle entries that are refused: a proof of another length, a proof with another
  hash, a signature in a non-canonical encoding, a bundle signed for the legacy form, a
  bundle whose binding verification key is the identity point.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
