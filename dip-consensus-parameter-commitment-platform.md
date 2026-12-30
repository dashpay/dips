<pre>
  DIP: XXXX
  Title: Full Consensus Parameter Commitment for Platform
  Chain: Platform
  Author(s): Łukasz Klimek, Ivan Shumkov
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Created: 2026-12-10
  Requires: Prunable Signatures for Platform State Transitions
  License: MIT License
</pre>

## Table of Contents

1. [Abstract](#abstract)
1. [Motivation](#motivation)
1. [Prior Work](#prior-work)
1. [Specification](#specification)
    * [Relation to the Prunable Signatures DIP](#relation-to-the-prunable-signatures-dip)
    * [Terminology](#terminology)
    * [Parameters](#parameters)
    * [Consensus version and the hash rule](#consensus-version-and-the-hash-rule)
    * [The parameter set](#the-parameter-set)
    * [Canonical bytes and hash](#canonical-bytes-and-hash)
    * [Activation and ordinary updates](#activation-and-ordinary-updates)
    * [Application version](#application-version)
    * [Initial protocol version](#initial-protocol-version)
    * [The parameter record](#the-parameter-record)
    * [The activation set](#the-activation-set)
    * [InitChain](#initchain)
    * [Block A and later updates](#block-a-and-later-updates)
    * [Per-network handling](#per-network-handling)
    * [Proposer liveness durations](#proposer-liveness-durations)
    * [Node requirements](#node-requirements)
    * [Verifiers and history](#verifiers-and-history)
    * [Out of scope](#out-of-scope)
1. [Rationale](#rationale)
1. [Backwards Compatibility](#backwards-compatibility)
1. [Security Considerations](#security-considerations)
1. [Test Vectors](#test-vectors)
1. [Copyright](#copyright)

## Abstract

Tenderdash consensus version 3 commits to every consensus parameter in the block header.
Today the hash in the header covers only a few of them, so the rest can differ between nodes,
or be forged towards a node that takes them from an untrusted source, without any block
showing it. From consensus version 3 the `ConsensusHash` and `NextConsensusHash` of every header
hash the complete effective parameters, all seven groups of them, in one canonical encoding.
The application version leaves the consensus parameters.

This DIP specifies the Platform side of that change:

* the hash rule, the parameter snapshot (`HashedParamsV2`), its canonical encoding and the
  hash, and the rules an update of the parameters must follow, so that a Platform implementer or
  verifier can read the commitment without the Tenderdash repository;
* the removal of the application version from the consensus parameters, and where Platform takes
  its initial protocol version from instead;
* how Drive supplies and keeps the parameters: its parameter record, the activation set, the
  `InitChain` paths of a chain that starts active and of one that starts below consensus
  version 3, the complete update of block `A`, later updates, the proposer liveness durations,
  and the handling of networks with different parameters.

It activates with Platform protocol version 16 (`ACTIVATION_VERSION`) and with Tenderdash
consensus version 3, in the
same hard fork as the [Prunable Signatures DIP](dip-prunable-signatures-platform.md), which specifies
prunable signatures (similar to Bitcoin's Segregated Witness, BIP 141). This DIP is the
normative home of the protocol-level content; the Tenderdash commitment specification
([dashpay/tenderdash#1593](https://github.com/dashpay/tenderdash/pull/1593)) keeps what belongs
to Tenderdash (code, ABCI semantics, validation order, genesis handling, node behaviour) and
refers here for the rest.

## Motivation

Before consensus version 3 the parameter hash of a header covers the maximum block size and gas,
the consensus version and, from consensus version 2, the two proposer liveness timeouts.
Evidence limits, the validator key types and voting power threshold, the synchrony bounds, the
other timeouts and the ABCI recheck option are outside it. The application version is a field
of the version group that the hash never included. A node that takes its parameters from a
source it does not trust, and a full node or light client that checks a parameter answer
against a signed header, can verify only that subset; every other value is taken on trust.

A forged value does different damage by parameter:

| Parameter | Forged lower or narrower | Forged higher or wider |
| --- | --- | --- |
| `evidence.max_age_num_blocks`, `evidence.max_age_duration` | Rejects valid evidence; halts on a committed block that contains it | Accepts expired evidence; its own proposals that carry it are rejected |
| `evidence.max_bytes` | Rejects blocks with more evidence; halts on such a committed block | Its proposals with more evidence are rejected |
| `validator.pub_key_types` | Rejects valid validator updates; halts at the next rotation | Accepts key types that honest nodes reject; it cannot commit alone, so this matters only if validators share the forged view |
| `validator.threshold` | A configuration risk, not forgeable at bootstrap where the threshold is pinned to the trusted genesis value: it lets a minority create prevote quorums (polkas) that unlock honest validators across rounds, see below | Likewise not forgeable at bootstrap; it would refuse valid prevote quorums and commits, and halt |
| `synchrony.*` | Treats timely proposals as too early or late and prevotes nil | Accepts untimely proposals |
| `timeout.*`, except the proposer liveness pair that consensus version 2 hashes | Leaves rounds early and casts more nil votes; local unsafe overrides take precedence | Slower rounds; affects its own liveness |
| `abci.recheck_tx` | Invalid transactions linger in the mempool and in its proposals | Needless `CheckTx` load |

A lowered voting power threshold cannot finalize a commit alone: a commit is a threshold BLS
signature, which needs the threshold of the quorum's distributed key generation. A prevote
quorum, the polka that locks and unlocks validators, uses the configurable threshold and
recovers no signature. A threshold low enough that fewer validators than the strict two thirds
plus one can reach it therefore lets a small minority create polkas that unlock honest
validators, so the classic cross-round fork no longer needs a third of the voting power to be
Byzantine. This is a configuration risk that the existing threshold override of Tenderdash
([dashpay/tenderdash#1052](https://github.com/dashpay/tenderdash/pull/1052)) permits through
genesis or a parameter update, not a bootstrap-forgery one: where state sync is used, it pins the
threshold to the trusted local value. Dropping that pin without the full commitment would let a
forged low threshold make a state-synced validator unlock on minority polkas.

Halting is the common outcome and survives a restart, because the forged values are stored and
later partial updates replace only the groups they carry; recovery requires wiping the node and
re-syncing from a trusted source. Divergence is the worse case: a node
that serves clients answers from a different parameter view. A validator with forged parameters
reduces liveness in proportion to its voting power. Nothing detects the forgery today, because
the check of a header's `ConsensusHash` covers only the same subset. A network-wide safety effect needs
many nodes or validators to take their parameters from the same malicious source, such as a widely
used public RPC endpoint. Dash Platform
does not support state sync, so no Platform node takes parameters from a state provider; the
commitment gives full nodes and light clients a hash that covers every value
([Verifiers and history](#verifiers-and-history)).

The same hard fork adds two consensus parameters for witnesses
([Prunable Signatures DIP](dip-prunable-signatures-platform.md)). A parameter that limits blocks
needs to be one that every node provably applies.

## Prior Work

* Full Consensus Parameter Commitment, the Tenderdash specification of the Tenderdash side of
  this change
  ([`spec/consensus/consensus-params-commitment.md`](https://github.com/dashpay/tenderdash/blob/ce58ec8907b66f0f8e3f3d0ab058117678ea125d/spec/consensus/consensus-params-commitment.md)
  in [dashpay/tenderdash#1593](https://github.com/dashpay/tenderdash/pull/1593)), referred to
  below as the Tenderdash commitment specification. **Pre-release note:** until the pull requests
  of this specification and the next one merge, each link pins a commit of its pull request.
  Before this DIP is final both are to pin the Tenderdash release tag that contains them
* [Prunable Signatures for Platform State Transitions](dip-prunable-signatures-platform.md), the
  Prunable Signatures DIP, which activates in the same hard fork and uses the commitment for its
  two witness parameters
* Prunable signatures in Tenderdash
  ([`spec/core/prunable-signatures.md`](https://github.com/dashpay/tenderdash/blob/34665308f9fa4e70d0fb48819aa7fb863e93bce9/spec/core/prunable-signatures.md)
  in [dashpay/tenderdash#1673](https://github.com/dashpay/tenderdash/pull/1673)), which defines
  the two witness fields of the block group
* Proposer liveness of Tenderdash consensus version 2, which adds the two timeouts that the
  commitment covers ([Proposer liveness durations](#proposer-liveness-durations))
* The [Tenderdash ABCI specification](https://github.com/dashpay/tenderdash/blob/master/spec/abci/methods.md),
  which defines the methods named here: `InitChain`, `PrepareProposal`, `ProcessProposal`,
  `FinalizeBlock` and `CheckTx`
* The override of the voting power threshold
  ([dashpay/tenderdash#1052](https://github.com/dashpay/tenderdash/pull/1052))
* [Protobuf: serialization is not canonical](https://protobuf.dev/programming-guides/serialization-not-canonical/),
  on why the encoding below is defined by rules and not by a library setting

## Specification

The key words "MUST", "MUST NOT", "SHOULD", "SHOULD NOT" and "MAY" in this document are to be
interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).

This DIP is normative for the hash rule, the snapshot, the canonical encoding and hash, the
activation and update rules and the Platform side, and can be read alone. The Tenderdash
commitment specification specifies the Tenderdash implementation of them: where the code stands,
ABCI semantics, the order of validation, genesis handling and node behaviour. It points here for
the rules, and where it repeats one because the implementation needs it, this DIP wins.

### Relation to the Prunable Signatures DIP

* Both DIPs activate at the same Platform protocol version, `ACTIVATION_VERSION` (16), and at
  the same Tenderdash consensus version, 3, the required consensus version of
  `ACTIVATION_VERSION`: one hard fork. Neither activates without the other, which is
  why each lists the other in its `Requires` header; the dependency of content is as follows.
* **Dependency direction.** The Prunable Signatures DIP uses the parameter record and the
  commitment of this DIP for its two witness parameters. This DIP does not depend on the witness
  format, the sidecar or any rule about authorizing state transitions: the commitment treats
  `block.max_witness_bytes` and `block.witness_retention` as two ordinary integer fields of the
  block group. Its content depends on the two witness parameters at three places only:
  1. the requirement of the Prunable Signatures DIP that the activation set states both
     witness parameters with positive values
     ([The activation set](#the-activation-set));
  1. the `InitChain` rules that refuse a positive witness parameter below `ACTIVATION_VERSION`
     and require both witness parameters to be positive on a chain that starts active at
     consensus version 3 or higher ([InitChain](#initchain));
  1. the rule that every later update of the block group states the intended values of both witness parameters
     ([Block A and later updates](#block-a-and-later-updates)).
* **Owners.** This DIP owns `ACTIVATION_VERSION`, block `A`, the activation mechanism and every
  rule about the parameter record, the activation set and `InitChain`, including the
  three rules just listed. The Prunable Signatures DIP owns the meaning, the bounds and the
  default values of the two witness parameters, and every rule about witnesses otherwise.
* The hard fork is also held back by the ABCI transport precondition of the Prunable Signatures DIP
  ([Activation](dip-prunable-signatures-platform.md#activation)), which this DIP does not repeat.

### Terminology

| Term | Meaning |
| --- | --- |
| Consensus version | `Version.ConsensusVersion`, the `consensus_version` field of the version group: the version of the Tenderdash consensus protocol, which selects the hash rule below |
| FULL, LEGACY | A parameter set is FULL when its consensus version is 3 or higher, and LEGACY when it is lower |
| Group | One of the seven groups of consensus parameters: block, evidence, validator, version, synchrony, timeout, ABCI |
| Effective parameters | A validated, fully resolved set of consensus parameters, after the rule of presence and validation |
| Update | A consensus parameter update that Drive returns: `consensus_param_updates` of a block, or `ResponseInitChain.consensus_params` |
| Activation update | An update that raises the consensus version from below 3 to 3 or higher |
| Complete set | A parameter set that holds all seven groups and every duration field, each valid, with an explicit voting power threshold at consensus version 3 or higher |
| Required consensus version | The Tenderdash consensus version that a Platform protocol version at or above `ACTIVATION_VERSION` requires: 3 for `ACTIVATION_VERSION` |
| Snapshot | The `HashedParamsV2` message of effective parameters ([The parameter set](#the-parameter-set)) |
| Parameter record | Drive's copy of the complete consensus parameters in force ([The parameter record](#the-parameter-record)) |
| Activation set | The complete set that Drive returns in an activation update, one per chain ([The activation set](#the-activation-set)) |
| Block `A` | On a running chain, the first block whose protocol version is `ACTIVATION_VERSION` or higher while the protocol version of the block before it is lower. This covers an upgrade that skips `ACTIVATION_VERSION` |
| Node tooling | The tooling that installs and configures a Platform node: it configures Drive and Tenderdash and provides the genesis |
| Height `H` | The first height whose current parameters have consensus version 3 or higher. The update that block `A` returns takes effect at `H`, so `H` is `A + 1` |

### Parameters

| Name | Value | Meaning |
| --- | --- | --- |
| `ACTIVATION_VERSION` | 16 (Platform 5.2) | The Platform protocol version that activates this DIP and the Prunable Signatures DIP |
| `INITIAL_PROTOCOL_VERSION` | 1 | The first Platform protocol version, the initial protocol version of mainnet and testnet |
| `PARAMS_HASH_DOMAIN` | the ASCII string `tenderdash/consensus-params/v2` | The domain prefix of the hash of a snapshot |

### Consensus version and the hash rule

The consensus version selects the hash rule of the parameter set that contains it:

| Effective consensus version | Hash rule for `ConsensusHash` and `NextConsensusHash` |
| --- | --- |
| 0, 1 | The legacy hash of Tenderdash (`HashedParams`, fields 1 to 3: block maximum bytes and gas, consensus version), unchanged |
| 2 | The legacy hash with the proposer liveness timeouts (fields 4 and 5), unchanged |
| 3 | `FullHash` of the complete snapshot ([Canonical bytes and hash](#canonical-bytes-and-hash)) |
| Any other value | Rejected |

This table is normative: a later consensus version, even one that keeps the snapshot schema, is
rejected until a specification gives its hash rule.

Consensus version 3 keeps the behaviour of version 2, including the proposer selection of
version 1 and proposer liveness, and adds the full commitment. The Prunable Signatures DIP
activates at the same version.

The rule is self-describing: each parameter set is hashed by its own consensus version. In the
block before `H`, `NextConsensusHash` is computed from the next parameters, which already carry
version 3 or higher, so it uses the full rule while `ConsensusHash` is still legacy. The domain prefix
starts with the byte `0x74`, with which no legacy encoding starts, so a legacy and a full
preimage never coincide.

Validation MUST enforce two checks, on genesis, on `InitChain` and on every update:

1. **Known versions only.** A consensus version that is negative or above the highest one the
   software knows (3 in software that implements this DIP) is rejected.
2. **Never decrease.** An update whose candidate has a lower consensus version than the current
   one is rejected. This holds at every height, before and after activation. No supported
   network has lowered its consensus version (Dash Platform mainnet and testnet started at
   version 0 and have only raised it), so block sync and replay of their history meet no
   decrease. It covers `InitChain` too: a `ResponseInitChain.consensus_params` that lowers the
   consensus version below the genesis value is refused, including a present version group
   with 0 against a genesis above 0. Protobuf cannot tell an omitted enum inside a present
   group from an explicit 0, so a present version group with a lower value, including 0, is a
   decrease; omitting the version group keeps the version.

Activation uses the existing mechanism: Drive returns `consensus_param_updates` with
`version.consensus_version` set to the required consensus version, 3 or higher. A genesis
document without a version group resolves to consensus version 0, so LEGACY.

Every Platform protocol version at or above `ACTIVATION_VERSION` requires one consensus
version. The activation update, of block `A` or in `InitChain`, sets the consensus version that
the protocol version of block `A`, or the initial protocol version, requires: 3 today. The
specification of a later consensus version adds its hash rule to the table above, and any
fields it commits. It defines no other activation path, also not for a chain that starts at that version
from a genesis below 3.

Activation MUST NOT bump `version.BlockProtocol`. The consensus version is the only switch. The
block version in every header is checked against the constant of the binary, state takes that
constant at genesis and peers must match it, so a bump would make the new binary reject every
historical block in block sync and replay, and would split the network while nodes upgrade
instead of switching at height `H`.

### The parameter set

Two naming schemes are in use. The Protobuf names are those of ABCI updates and of the snapshot
(`consensus_version`, `voting_power_threshold`). The genesis JSON uses the names of the
Tenderdash genesis document (`consensus_params`), which differ in two
places: `version.consensus` for the consensus version and `validator.threshold` for the voting
power threshold. A key that a parser does not know is ignored by Tenderdash's JSON decoding, so
the genesis names matter. The seven groups and their fields, by genesis JSON name:

| Group | Fields |
| --- | --- |
| `block` | `max_bytes`, `max_gas`, `max_witness_bytes`, `witness_retention` |
| `evidence` | `max_age_num_blocks`, `max_age_duration`, `max_bytes` |
| `validator` | `pub_key_types`, `threshold` (Protobuf `voting_power_threshold`) |
| `version` | `consensus` (the consensus version; Protobuf `consensus_version`) |
| `synchrony` | `message_delay`, `precision` |
| `timeout` | `propose`, `propose_delta`, `vote`, `vote_delta`, `proposer_heartbeat`, `proposer_silence` |
| `abci` | `recheck_tx` |

`block.max_witness_bytes` and `block.witness_retention` are defined by the Prunable Signatures
DIP; `0` in `max_witness_bytes` forbids witnesses. This DIP commits them and defines nothing
else about them.

The snapshot, `HashedParamsV2`, is a flat message of effective parameters. The mapping below is
exhaustive for the seven groups. Durations are signed 64-bit nanosecond counts, and tags 1
to 19 are contiguous:

| Tag | Snapshot field | Protobuf type | Effective source (genesis JSON name) |
| --- | --- | --- | --- |
| 1 | `consensus_version` | `int32` | `version.consensus`; always 3 or higher, so always encoded |
| 2 | `block_max_bytes` | `int64` | `block.max_bytes` |
| 3 | `block_max_gas` | `int64` | `block.max_gas` |
| 4 | `evidence_max_age_num_blocks` | `int64` | `evidence.max_age_num_blocks` |
| 5 | `evidence_max_age_duration_ns` | `int64` | `evidence.max_age_duration` |
| 6 | `evidence_max_bytes` | `int64` | `evidence.max_bytes` |
| 7 | `validator_pub_key_types` | repeated `string` | `validator.pub_key_types`, preserving order |
| 8 | `validator_voting_power_threshold` | `uint64` | `validator.threshold`, zero for the quorum default or a positive override |
| 9 | `synchrony_message_delay_ns` | `int64` | `synchrony.message_delay` |
| 10 | `synchrony_precision_ns` | `int64` | `synchrony.precision` |
| 11 | `timeout_propose_ns` | `int64` | `timeout.propose` |
| 12 | `timeout_propose_delta_ns` | `int64` | `timeout.propose_delta` |
| 13 | `timeout_vote_ns` | `int64` | `timeout.vote` |
| 14 | `timeout_vote_delta_ns` | `int64` | `timeout.vote_delta` |
| 15 | `abci_recheck_tx` | `bool` | `abci.recheck_tx` |
| 16 | `timeout_proposer_heartbeat_ns` | `int64` | `timeout.proposer_heartbeat`, after applying its default |
| 17 | `timeout_proposer_silence_ns` | `int64` | `timeout.proposer_silence`, after applying its default |
| 18 | `block_max_witness_bytes` | `int64` | `block.max_witness_bytes`; `0` forbids witnesses |
| 19 | `block_witness_retention` | `int64` | `block.witness_retention` |

* Tags 16 and 17 commit the proposer liveness pair in effect, the values that the legacy hash of
  consensus version 2 commits. A parameter set below consensus version 3 may leave either duration
  unset, stored as 0, and the pair in effect is then derived from the stored pair as follows, in
  integer nanoseconds:
  * neither is stated: the heartbeat is 1 s and the silence is 5 s;
  * only the silence is stated: the heartbeat is the smaller of 1 s and the silence divided by 5, rounded down;
  * only the heartbeat is stated: the silence is the larger of 5 s and 5 times the heartbeat, and
    the largest `int64` where 5 times the heartbeat would overflow;
  * both are stated: as stated.

  The activation update and a genesis at consensus version 3 or later MUST state both durations
  with positive values.

  The validation of parameters requires the derived heartbeat to be positive and the derived
  silence to be longer than the derived heartbeat. Below consensus version 3 the rule of consensus
  version 2 stays: an update that states either of the two sets the pair from that update alone,
  and the one it does not state is cleared and derived as above. From consensus version 3 on the
  two merge field by field under the rule of presence ([Activation and ordinary
  updates](#activation-and-ordinary-updates)): an absent one keeps the value in force, a stated
  one sets it, a stated zero is rejected, and the merged pair must satisfy the validation above.
  Version 3 conformance vectors MUST encode both effective durations as positive values.
  Below version 3, tests MUST cover deriving the pair when only the heartbeat, only the silence
  or neither is set. Node tests cover how partial updates merge at version 3
  ([Test Vectors](#test-vectors)).
* Tags 18 and 19 are fields 4 and 5 of the block group.
* **Freeze.** The `HashedParamsV2` field meanings, tags, wire types and canonical encoding are
  frozen when the first implementation of the schema merges into Tenderdash, and in any case
  before activation. A change after the freeze and before activation needs a separate maintainer
  decision, applied in step in every repository that implements the snapshot. A future parameter
  or a changed interpretation after activation requires a new consensus version with a reviewed
  hash rule, never a silent omission or mutation of this snapshot. The legacy hash and
  its historical bytes remain unchanged. The `V2` names the snapshot schema, not a release: a
  later consensus version may keep this schema or define a new one.
* Public key types are neither sorted nor deduplicated for the hash: their order is part of the
  committed value, even if validation treats the list as a membership set.
* A duration is converted exactly and MUST be within the range of `int64`; an overflow or an
  invalid effective value is rejected.
* Nodes MUST use the same effective parameter values for validation and for the commitment.
  Neither a response patch, nor pointer addresses, nor JSON, nor local timeout overrides, nor
  opaque encoded parameter bytes are hashed.

### Canonical bytes and hash

For validated effective parameters `P`:

```text
FullHash(P) = SHA256(PARAMS_HASH_DOMAIN || 0x00 || EncodeV2(P))
```

`EncodeV2` is Protobuf wire encoding of the snapshot with these additional rules:

1. Fields are encoded in ascending tag order, each singular field at most once. Repeated
   strings appear consecutively in their original order.
1. Tags, lengths, unsigned integers and positive signed integers use the minimal unsigned
   varint. A negative `int64` is its two's-complement 64-bit value as a ten-byte varint:
   `block_max_gas = -1` is valid. Zigzag encoding is not used.
1. Zero scalars and `false` booleans are omitted. Field 8 is therefore omitted for the quorum
   default. A positive threshold is encoded as tag 8 with a varint value. A non-empty repeated
   list keeps every entry, including an empty string if validation ever permits one.
1. Strings are valid UTF-8, encoded as their exact bytes without Unicode normalization. The
   snapshot has no maps, no nested messages and no `Duration` encoding.
1. A decoder rejects an unknown tag, a duplicate singular field, a wrong wire type, a
   non-minimal varint, a malformed length, invalid UTF-8, a snapshot whose `consensus_version`
   is absent, below 3 or not a known version, and any byte sequence that differs from the
   canonical re-encoding. An unsupported effective parameter field is rejected before the
   snapshot is built, never dropped.

The domain prefix applies to FULL only; it is never applied retroactively to a legacy hash. A
generic "deterministic Protobuf" setting alone is not a sufficient contract: an implementation
MUST satisfy these rules and the [test vectors](#test-vectors).

The block header already includes `ConsensusHash` and `NextConsensusHash` in its hash, and that
hash enters the block id and every vote's signing digest. Authenticating both parameter hashes
therefore needs no new signature field and no new state id field, and the vote layout, its
fixed-width height and round encoding and its signing domains are unchanged. Actual evidence
proofs already contribute to the evidence hash of a block; the commitment adds their
configurable limits, not a second commitment to the proofs.

### Activation and ordinary updates

On a running chain the parameter hashes around activation are:

| Block height | Current version and `ConsensusHash` | Next version and `NextConsensusHash` |
| --- | --- | --- |
| `A - 1` | Below 3, historical hash | Below 3, historical hash |
| `A` | Below 3, historical hash | The required consensus version of the protocol version of block `A` (3 for `ACTIVATION_VERSION`), hash of the parameters at `H` under the rule of that version (`FullHash` for 3) |
| `H` and later | 3 or higher, hash of its own parameters under the rule of their version | 3 or higher, hash of the next parameters under the rule of their version |

**The rule of presence.** One rule merges every source of parameters: the genesis, the
`InitChain` response, the activation update and the update of a block. Each source is merged
field by field onto a base: for the genesis the default parameters of Tenderdash, for every
other source the parameters in force. A value that is not legal for its field, such as a zero
where zero is not allowed, is rejected after the merge and never reinterpreted, so a stated
synchrony or timeout group of zeros is rejected, not replaced by defaults.

* An absent group keeps the values of the base, at every consensus version.
* A stated group replaces its fields without presence on the wire (the scalars of the block,
  evidence and ABCI groups, the key type list and the version): a field it leaves out is zero.
* A field with presence on the wire (the synchrony and timeout durations, the voting power
  threshold and, from consensus version 3, the proposer liveness pair) keeps the value of the
  base when it is absent, also inside a stated group, and a stated value sets it, a stated zero
  included. A field that must be positive is therefore rejected when a source states zero.
* The exceptions are below consensus version 3: an absent threshold in a stated validator group
  clears the override, and the proposer liveness pair is set as a pair
  ([The parameter set](#the-parameter-set)).

The completeness requirements of the activation update and of a genesis at consensus version 3
or higher (below) apply in addition to this rule; they do not change how a source is merged.
The activation update is checked as stated, before it is merged; a genesis is checked once it is
merged onto the defaults, except for the fields that it MUST state itself.
The activation set has no exception: its values are taken as given.

**The activation update.** The update that raises the consensus version from below 3 to 3 or
higher MUST explicitly
supply all seven groups: block, evidence, validator, version, synchrony, timeout and ABCI.
The validator group MUST state `voting_power_threshold`.
Every duration field MUST be supplied and positive. The non-nullable
`evidence.max_age_duration` counts as supplied only when it is positive.
Each supplied group is the complete intended replacement under the rule of
presence above; a zero scalar is an intentional value where zero is legal.
An update that omits a required group or field or fails normal validation is rejected before
the candidate is accepted, so that an unauthenticated legacy value cannot seed the first full
snapshot. The proposer and the validators MUST derive identical next commitments from the
validated candidate before they accept it. The order of the checks in Tenderdash is in the
Tenderdash commitment specification.

**The voting power threshold.** Below consensus version 3 an update keeps its current behaviour:
a present validator group replaces the whole group, so an absent threshold clears the override.
At activation and in later updates, a stated `0` selects the quorum default (the canonical
threshold of the quorum type, or the size-based floor for an unknown type). A positive value
sets the override. After activation an update may omit the threshold to keep the value in force.

At consensus version 3 or later the live threshold of the candidate validator set is derived from
the merged parameters even when membership does not change. A signed parameter hash MUST NOT coexist
with a validator set threshold that differs from the merged value.

**A genesis at consensus version 3 or higher.** Its resolved parameters, the genesis merged
onto the defaults of Tenderdash under the rule of presence, MUST be a complete, validated
parameter snapshot; `RequestInitChain.consensus_params` carries them. The genesis itself MUST
state the voting power threshold and both `timeout.proposer_heartbeat` and
`timeout.proposer_silence`, positive, and `RequestInitChain.consensus_params` MUST state the
threshold. The default parameters of Tenderdash hold no proposer liveness pair, so Tenderdash
fills in no value and genesis validation rejects an absent or zero value. Every other field
follows the rule of presence: an omitted group and an omitted synchrony or timeout duration keep
their defaults, while `evidence.max_age_duration` has no presence, so a stated evidence group
that omits it sets it to zero, which is rejected. A genesis below
version 3 may leave the threshold and the pair unset. When the `InitChain` response raises it to
3 or higher, that response MUST be complete, and the merged result MUST be the complete,
validated snapshot (below).

**`ResponseInitChain.consensus_params`.** It can start a chain at version 3 or later from a
genesis below version 3 or without a version group. A response that raises the version from
below 3 to 3 or later is an activation update: it MUST itself state the voting power threshold,
every group and every duration, including both proposer liveness timeouts. Tenderdash validates
the genesis parameters merged with it. A response to a genesis already at version 3 or later is an ordinary update of the genesis
snapshot. Every response that supplies `consensus_params` and results in consensus version 3 or
later MUST state `validator.voting_power_threshold`, also when the genesis is at version 3 or
higher and states it. A response that omits `consensus_params` keeps the genesis parameters. No response
lowers the genesis consensus version.

**Ordinary updates.** After activation an update may be partial. Tenderdash merges it into the
last complete parameters, keeps the consensus version when the version group is omitted,
validates the result, including the never-decrease rule, and hashes the complete effective
value. Unchanged updates produce unchanged hashes, and different partial updates that reach the
same state produce the same bytes and hash: raw updates are never hashed.

### Application version

`Version.AppVersion` (field 1 of the version group) is removed from the consensus parameters.
The legacy hash never included it, so no historical or LEGACY hash changes and the removal needs
no activation height. For Platform:

1. **The header.** `ResponsePrepareProposal.app_version` is the only source of `Header.Version.App`
   and MUST be non-zero; Tenderdash already rejects a zero, so a proposer cannot produce a
   proposal without it. The value enters the signed state id. Tenderdash does not check
   `Version.App` of a proposal on a non-proposer: Drive MUST verify it in `ProcessProposal`.
1. **Compatibility.** Field 1 and the name `app_version` are reserved in the version group, and
   a value that an older application or a genesis document still carries is ignored; a generated
   ABCI client drops the field, which requires a coordinated application release. The
   Tenderdash side of the removal is in the Tenderdash commitment specification.
1. **`InitChain`.** `RequestInitChain.consensus_params` carries no application version, and
   Tenderdash adds no dedicated field for it. Drive determines its initial protocol version as
   [Initial protocol version](#initial-protocol-version) states.

This is breaking for Platform, which before this change selects its starting protocol version
from `RequestInitChain.consensus_params.version.app_version` (the genesis value 1 on mainnet and
testnet) and falls back to its desired version when the value is 0. Drive MUST determine its
initial protocol version itself before it upgrades to a Tenderdash without this field.
Otherwise a node that syncs from genesis starts at the wrong protocol version and halts on an
app hash mismatch.

An update of the version group from an older application that sets only `app_version` is a
present group whose consensus version decodes as 0. The never-decrease rule rejects it while the
current consensus version is above 0; on a chain at consensus version 0 it leaves the version
at 0, which this rule does not refuse.
Before the removal Platform set both fields in every version group it sent; the group now
carries only the consensus version.

### Initial protocol version

The initial protocol version of mainnet and testnet is `INITIAL_PROTOCOL_VERSION`, regardless of
the application state of their genesis documents, which Drive does not read there. Every other
network takes its initial protocol version from the application state of its genesis document,
a versioned structure that a later release can extend, for example:

```json
{"version": 1, "initial_protocol_version": 16}
```

Drive receives these bytes, UTF-8 JSON, in `RequestInitChain.app_state_bytes`; the genesis
document of Tenderdash holds them base64-encoded in `app_state`, which the node tooling writes.
Drive MUST refuse to start on bytes that are not such JSON or on a structure version it does not
know. An absent or empty application state selects `INITIAL_PROTOCOL_VERSION`. The node tooling
always writes the number.

### The parameter record

Drive first stores its **parameter record** at block `A`, or in `InitChain` if the chain starts
active. It contains the complete consensus parameters in force, every group with every duration.
The record is kept outside the app hash. From consensus version 3 on every block
header commits to the complete parameters that Tenderdash holds (`ConsensusHash`, the snapshot
of [The parameter set](#the-parameter-set)). The header does not authenticate Drive's record
itself: a record that differs shows only when Drive returns an update built from it, and that
update is then refused, as is a proposal or vote of a node that applies other parameters.

Drive writes the record in the transaction of the committed block, in `FinalizeBlock` (or with
the state that `InitChain` stores), never when it returns an update in `PrepareProposal` or
`ProcessProposal`, since a proposal may not be committed.

The Prunable Signatures DIP reads the two witness parameters from the record
([Parameters](dip-prunable-signatures-platform.md#parameters)).

### The activation set

The **activation set** is the complete set that Drive returns in an activation update: at
block `A` of a running chain, and in `InitChain` when the response raises the consensus version
from below 3 to 3 or higher. It is one value per chain. Every node of a chain MUST return the
same set whenever it executes that update, including during sync or replay and in every later
release. A set that each node derives from the parameters it holds below consensus version 3
does not meet this rule: no hash covers them, and they can differ between nodes.

The set states all seven groups with the required consensus version of the activation (3 for
`ACTIVATION_VERSION`), and every value of it is taken as given under the rule of presence: a
stated block group replaces all four of its fields, and a field it leaves out is zero. The
Prunable Signatures DIP requires both witness parameters to be stated with positive values, and
Tenderdash enforces that requirement when it validates the activation update. Their values are
`BLOCK_MAX_WITNESS_BYTES` and `WITNESS_RETENTION` of the Prunable Signatures DIP
([Parameters](dip-prunable-signatures-platform.md#parameters)) unless a network sets others.

The set MUST state `validator.threshold`: zero selects the quorum default and a positive value
sets an override. Every current Dashmate network uses the quorum default, so the sets that
Drive holds state zero.

Where the set comes from is an implementation detail, as long as these rules hold. Drive holds
its sets in its code: one for mainnet, one for testnet and one default set for every other
network ([Per-network handling](#per-network-handling)). Before using an activation set, Drive
MUST verify that it is complete, states exactly the required consensus version, states
`validator.threshold` and states both witness parameters with positive values, and MUST stop
with an error that says so if it does not. Tests during development also check that Tenderdash
accepts each set Drive holds as an activation update.

An implementation MAY also accept the set of one chain from outside its code, for example as a
file in the format of a Tenderdash genesis document that every node of that chain is given. It
MUST then verify the set when it starts with a protocol version below `ACTIVATION_VERSION`, or
on an empty state whose `InitChain` raises the consensus version from below 3, and before it
uses the set: all seven groups and every duration are stated, its consensus version is exactly
the required consensus version (3 for `ACTIVATION_VERSION`), `validator.threshold` is stated
and both witness parameters are positive. It MUST refuse to start, or stop at block `A`, if
the set fails this verification. It SHOULD also compute the hash of the set
([Canonical bytes and hash](#canonical-bytes-and-hash)), compare it with an expected hash from
its configuration, and refuse to start if the two differ.

A node whose activation update Tenderdash refuses at block `A` stops with an error that says
so.

### InitChain

The consensus parameters of a chain at its initial height are merged in layers under the
[rule of presence](#activation-and-ordinary-updates): the genesis parameters onto Tenderdash's
defaults, then the update Drive returns in `InitChain`, if any, onto the result. Drive's `InitChain` handles four cases, in this order:

1. **A start that cannot be active.** If the initial protocol version is lower than
   `ACTIVATION_VERSION` and `RequestInitChain.consensus_params` has consensus version 3 or
   higher, or a positive witness parameter, Drive MUST refuse to start, before it builds a
   response. The rule that a consensus version never decreases is a backstop, not this check.
1. **A pre-activation start.** If the initial protocol version is below `ACTIVATION_VERSION`,
   the request's consensus version is below 3 and neither witness parameter is positive,
   Drive returns the same `InitChain` response it would have returned before this DIP,
   including any ordinary parameter update. It keeps no parameter record until block `A`.
1. **A chain that starts with this DIP active and a genesis at consensus version 3 or higher.**
   The initial protocol version is `ACTIVATION_VERSION` or higher and
   `RequestInitChain.consensus_params` has consensus version 3 or higher. Tenderdash has merged the
   genesis parameters onto its defaults in memory. The genesis states the voting power threshold and both proposer liveness
   durations. Drive MUST refuse to start, with an error that says why, if that consensus version
   is not the required consensus version of the initial protocol version, if the request omits
   the threshold or if either witness parameter or either proposer liveness duration is not
   positive. It then takes the parameters as its record and returns no parameter update.
1. **A chain that starts with this DIP active and a genesis below consensus version 3.** The
   initial protocol version is `ACTIVATION_VERSION` or higher and the consensus version of the
   request is below 3, as the node tooling writes the genesis today, with no version group.
   Drive MUST return its [activation set](#the-activation-set) in its `InitChain` response.
   The response raises the consensus version to the required consensus version of the initial
   protocol version and states every group, every duration, the witness parameters and the voting
   power threshold as the set states them, whatever the genesis states. Tenderdash treats that
   response as an activation update and validates the genesis merged with it. Drive keeps the
   set it returned as its record.
   The exception is a local test network (`regtest`) whose genesis states a non-zero
   `validator.threshold`, which Drive MUST use in the set it returns.

In both active cases the result MUST be the complete, validated snapshot that the commitment
requires of a chain that starts at consensus version 3 or higher. On such a chain no block is an
activation block: the rules of this DIP and of the Prunable Signatures DIP stated in terms of
block `A` apply to a running chain only.

### Block A and later updates

**Block `A`.** Block `A` returns a consensus parameter update with the
[activation set](#the-activation-set): it sets the consensus version to the required consensus
version of the protocol version of block `A` and both witness parameters as the set states them,
and states every other parameter. As the update that raises the consensus version from below 3 to
3 or higher it MUST satisfy [the activation update rule](#activation-and-ordinary-updates):
it supplies all seven groups, every duration field and the voting power threshold.
Drive keeps the set it returned as its record, written as
[The parameter record](#the-parameter-record) states.

**Later updates.** Later updates may be partial: Tenderdash merges them into the last complete
parameters and hashes the complete result. Every update Drive returns states whole groups, and
Drive applies it to its record as Tenderdash merges it: in a validator group, an absent
`voting_power_threshold` keeps the value in force, and a stated `0` selects the quorum default.
A block group replaces all four of its fields. Drive MUST state both witness parameters in
every block group it returns, using the value in force for each parameter it intends to keep
and the new value for each one it changes. Setting `block.max_witness_bytes` to zero disables
witnesses. Tenderdash interprets an omitted scalar in a supplied block group as zero.

### Per-network handling

The activation set is one value per chain, not per node. Below consensus version 3
most parameters are not hashed and can differ between nodes, so a set built by each node from
its own parameters could split the network at block `A`. Networks differ too: in their
timeouts, and possibly in their public key types or their voting power threshold. Drive
therefore holds one reviewed set for mainnet, one for testnet and one default set for every
other network, such as a devnet or a local network. It keeps them in every later release, so
that a node that joins after activation can execute block `A`.

The sets of mainnet and of testnet carry the parameters in force on that network, except for
what activation changes: the required consensus version of the activation (3 for
`ACTIVATION_VERSION`), the witness parameters, and any other value that the protocol version of
block `A` sets. The witness parameters have the values `BLOCK_MAX_WITNESS_BYTES` and
`WITNESS_RETENTION` unless the network sets others. The timeout and synchrony values are
revisited together with `BLOCK_MAX_WITNESS_BYTES` and the other witness limits before activation
([Parameters](dip-prunable-signatures-platform.md#parameters) of the Prunable Signatures DIP); a
value chosen then goes into the set, and the table and the hashes below change with it.

At `ACTIVATION_VERSION` the maximum block size changes too: activation halves `block.max_bytes`,
from the 2,097,152 bytes (2 MiB) of the mainnet and testnet genesis to 1,048,576 bytes (1 MiB).
Witness bytes do not count against it; they have a limit of their own, `block.max_witness_bytes`.

The activation sets of `ACTIVATION_VERSION`, by genesis JSON name. The default set has the same
values as the set of mainnet:

| Field | Mainnet and the default set | Testnet |
| --- | --- | --- |
| `block.max_bytes` | 1,048,576 | 1,048,576 |
| `block.max_gas` | 57,631,392,000 | 57,631,392,000 |
| `block.max_witness_bytes` | 1,048,576 | 1,048,576 |
| `block.witness_retention` | 100,000 | 100,000 |
| `evidence.max_age_num_blocks` | 100,000 | 100,000 |
| `evidence.max_age_duration` | 172,800 s | 172,800 s |
| `evidence.max_bytes` | 0 | 0 |
| `validator.pub_key_types` | `["bls12381"]` | `["bls12381"]` |
| `validator.threshold` | 0 (quorum default) | 0 (quorum default) |
| `version.consensus` | 3 | 3 |
| `synchrony.message_delay` | 70 s | 32 s |
| `synchrony.precision` | 1 s | 0.5 s |
| `timeout.propose` | 50 s | 30 s |
| `timeout.propose_delta` | 5 s | 1 s |
| `timeout.vote` | 10 s | 2 s |
| `timeout.vote_delta` | 1 s | 0.5 s |
| `timeout.proposer_heartbeat` | 1 s | 1 s |
| `timeout.proposer_silence` | 5 s | 5 s |
| `abci.recheck_tx` | true | true |
| `FullHash` of the set | `b70bc006b06c08313954c2d19cc8e748b86d6e70cdae419ccdbec2f9cfd29e37` | `5ed2b564420605f0159f08f75679e210366a13c2767048881de78bc58bf17930` |

The canonical encodings of both sets are in [Test Vectors](#test-vectors).

A network that the default set does not fit, for example in its timeouts, its public key types
or its voting power threshold, gets its own parameters in one of two ways:

* **A new network** that starts active states them in a genesis at the required consensus version
  (3 or higher; case 3 of [InitChain](#initchain)). That genesis is the complete set of the
  chain: Drive returns no update, and no activation set is used. A new network that starts active
  from a genesis below consensus version 3 gets the default set, which replaces the parameters of
  that genesis (case 4).
* **A running network** below consensus version 3 gets the default set at block `A`. The set
  replaces every parameter the network ran with, on all its nodes alike, so the network does
  not split, but it does not keep its own values, and a network that cannot run with the
  default set cannot activate with it. Keeping its values across block `A` needs an
  implementation that accepts a set for that chain
  ([The activation set](#the-activation-set)), given to all its nodes before the upgrade.

The protocol version holds the default witness parameters, one pair for every network.

### Proposer liveness durations

The proposer liveness pair is the two durations of the timeout group that Tenderdash consensus
version 2 introduced: `proposer_heartbeat`, how often the proposer of a round that waits for
transactions sends a heartbeat, and `proposer_silence`, how long a validator waits without a
heartbeat before it votes to skip the round.

At consensus version 3 or later, the activation update and a genesis starting at that version
MUST state both durations with positive values. The activation set supplies the pair
in force (1 s and 5 s on mainnet today, as `/consensus_params` reports them), including when
`InitChain` raises the consensus version from below 3 to 3 or higher. An ordinary update merges the durations
individually. Omitting either keeps its value in force, and stating zero is invalid.
Below version 3 the existing [rules for the pair](#the-parameter-set) apply.

### Node requirements

Every node MUST run software that implements the required consensus version of the protocol
version of block `A` (3 for `ACTIVATION_VERSION`), and the Platform upgrade that goes with it,
before block `A`: the candidate of block `A` already needs to construct
and validate a full next-parameter commitment. A validator MUST NOT signal
`ACTIVATION_VERSION` or a later protocol version before it does.

A node MUST NOT set the Tenderdash consensus version to 3 or higher at a protocol version lower
than `ACTIVATION_VERSION`. Consensus version 3 activates this DIP and the Prunable Signatures DIP
together, so a chain does not run consensus version 3 or higher without both.

Both DIPs activate by the protocol upgrade mechanism of Platform; they need no deployment on the
Core chain.

### Verifiers and history

State sync is unsupported in Tenderdash for Dash Platform and out of scope of this DIP: nothing
here requires a state provider to authenticate parameters, and a node that uses state sync gets
no guarantee from the commitment.

A light client or other verifier that checks parameters MUST select the hash rule from the
consensus version that the candidate parameter set states (`version.consensus_version`), compute
the hash under that rule, and compare it with the `ConsensusHash` of the signed header of that
height, or with the `NextConsensusHash` of the signed header before it. It MUST reject a mismatch
and a version it does not know. The block header carries no consensus version of its own:
`Header.Version` holds the block and the application version. A claimed version is authenticated
only by reproducing the signed hash under the rule it selects; structural validation, a claimed
response height or a claimed version of 3 or higher is no evidence. The requirements on Tenderdash light clients and
RPC (height binding, Dash Core quorum verification) are in the Tenderdash commitment
specification.

For LEGACY history, the existing quorum-binding defenses stay; FULL is no reason to weaken the
verification of old blocks. Each historical hash variant stays applicable to its original protocol
and height. A client that does not know consensus version 3 cannot safely follow activation:
interoperability is an upgrade requirement, not a fallback to legacy verification.

### Out of scope

* **State sync.** See [Verifiers and history](#verifiers-and-history).
* **Signer-count attestation.** A threshold BLS signature proves recovery under the quorum key;
  it does not prove that a raised application voting power threshold was met by enough distinct
  signers. Attesting the signer count is a separate issue.
* **Authentication of Drive's parameter record.** The header commits to the parameters that
  Tenderdash holds, not to the record that Drive keeps ([The parameter record](#the-parameter-record)).
* **Witness rules.** Everything about witnesses is in the
  [Prunable Signatures DIP](dip-prunable-signatures-platform.md).

## Rationale

### Why commit every parameter

Every value that the legacy hash leaves out is taken on trust by a node or a verifier that gets
its parameters from anyone but its own genesis ([Motivation](#motivation)). Committing all seven
groups, every field of them, closes the gap in one rule instead of one per parameter. A
parameter that a later protocol version adds needs a new consensus version with a reviewed hash
rule, so that it is never left out silently.

### Why a flat snapshot with a domain prefix

One flat message with contiguous tags, one canonical encoding and a domain prefix is simple to
reproduce in any language and cannot collide with the legacy encoding. The encoding is defined
by rules because a Protobuf serializer alone does not define one unique byte string, and a
commitment needs exactly one.

### Why the consensus version selects the rule, and never decreases

Each parameter set is hashed by its own consensus version, so the header of block `A` can commit
to the next parameters under the full rule while it commits to the current ones under the
legacy rule, and history keeps its original hashes. A parameter update that lowers the
consensus version is rejected, so no update silently downgrades the rule under which
parameters are verified. A protocol version names the consensus version it requires, so a
later consensus version activates by the same update as version 3 and only adds its hash
rule.

### Why the activation update is complete

A partial activation update would take the values it leaves out from parameters that no signed
hash covers, and an unauthenticated earlier value could seed the first full snapshot. Requiring
every group, every duration and the voting power threshold before the update is merged
ensures that the activation update supplies the entire first snapshot.

### Why the application version leaves the parameters

The application version was never part of the hash, and the block header takes it from
`ResponsePrepareProposal.app_version`, which makes it the only source of `Header.Version.App`.
Removing it from the parameters therefore needs no activation height. Platform selected its
starting protocol version from it, so Platform has to get the initial protocol version
elsewhere ([Initial protocol version](#initial-protocol-version)); otherwise a node that syncs from
genesis would start at the wrong protocol version and halt on an app hash mismatch.

### Why one activation set per chain, and why its source is left open

Below consensus version 3 most parameters are not hashed, so two nodes can hold different
values without any block showing it. A set built by each node from its own parameters could
make the nodes submit different complete sets at block `A`, and the network would split. One
set per chain makes the set at block `A` a property of the chain. Every node that ever
executes block `A` needs it, including a node that joins after activation.

This DIP requires that property, not a source. A set held in the application is the same on
every node that runs the release, is reviewed with it like any other consensus constant, and
stays available to a node that joins later with no artefact to distribute. A file per chain
with an expected hash gives the same property, but every operator has to supply it correctly: a
node with a missing or different file stops at block `A`. The cost of a set in the application
is that a value changes only with a release, and that a network other than mainnet and testnet
gets a default. Such a network states its own values in a genesis at the required consensus
version (3 or higher), and an implementation may accept a set for a running chain
([Per-network handling](#per-network-handling)).

## Backwards Compatibility

* A node that does not implement this DIP cannot follow the chain from block `A` on: block `A`
  already commits to the new parameters, and its header carries a full next-parameter hash that
  an older node cannot reproduce.
* A client or light client that does not know consensus version 3 cannot verify headers from
  block `A` on, and has no fallback to legacy verification.
* The hashes of all blocks before `A` are unchanged: LEGACY history keeps its original hash
  variants, and the removal of the application version changes no legacy hash.
* A genesis document that contains `consensus_params.version.app_version` still loads and the
  value is ignored. An older application that sends an update of the version group without a
  consensus version has it rejected as a decrease while the current consensus version is above
  0.
* A Drive release that implements this DIP no longer takes its initial protocol version from
  the application version of `RequestInitChain`. The node tooling provides the initial
  protocol version of every network that is not mainnet or testnet in the genesis application
  state.
* A network that is not mainnet or testnet and runs below consensus version 3 with parameters
  other than the default activation set does not keep them at block `A`
  ([Per-network handling](#per-network-handling)).
* The Prunable Signatures DIP activates in the same hard fork and is specified separately.

## Security Considerations

* **Unauthenticated parameters.** Before consensus version 3, a parameter outside the legacy
  hash can differ between nodes and be forged towards a node that takes it from an untrusted
  source. The effect is described in [Motivation](#motivation); the complete commitment closes
  it for full nodes and light clients, and Platform has no state sync that would take
  parameters from a provider.
* **Substituted snapshot.** Any change of an effective parameter changes the hash, including an
  evidence limit, a timeout or the voting power threshold. A parameter answer
  whose snapshot does not reproduce the signed hash is rejected.
* **Voting power threshold.** A low threshold lets a small minority create polkas that unlock
  honest validators. The commitment makes the threshold value part of what is signed. The live
  threshold of a validator set is derived from the merged parameters, so that a copied threshold never survives an update. The commitment does not
  attest how many validators signed.
* **A record that differs.** Drive's parameter record is not authenticated by the header. A node
  with a different record builds updates that Tenderdash refuses, and a node that applies other
  parameters has its proposals and votes refused; the failure shows at the first update that
  depends on the difference, not before.
* **An activation set that differs between nodes.** Each node builds the activation update
  itself. The set is therefore one value per chain, held by the application and reviewed with
  it; an implementation that accepts a set from outside its code verifies it and compares its
  hash with an expected one. A node with another set does not follow the chain past block `A`,
  and an update that Tenderdash refuses at block `A` stops the node.
* **Collision between rules.** The domain prefix starts with a byte (`0x74`) with which no
  legacy encoding starts, so a legacy and a full preimage cannot coincide, and the canonical
  encoding admits one byte string per set of parameters.
* **Unknown versions.** An unknown consensus version, an unsupported parameter field or a
  non-canonical snapshot fails closed: it is never silently downgraded and a new parameter is
  never silently omitted.
* **The proposal's application version.** Tenderdash does not check `Version.App` of a
  proposal on a non-proposer, so Drive's check in `ProcessProposal` is the only one.
* **A wrong initial protocol version.** A node that starts from genesis with another initial
  protocol version than the chain's halts on an app hash mismatch. This is why Drive refuses
  to start on an application state it cannot read ([Initial protocol version](#initial-protocol-version)).

## Test Vectors

Cross-language conformance vectors of the Tenderdash commitment specification are in
[`consensus-params-commitment-vectors.json`](https://github.com/dashpay/tenderdash/blob/v3.0.0-dev.1/spec/consensus/consensus-params-commitment-vectors.json)
of Tenderdash `v3.0.0-dev.1`. The Rust implementation tests against
[the same file](https://github.com/dashpay/rs-tenderdash-abci/blob/v3.0.0-dev.1/abci/tests/data/consensus-params-commitment-vectors.json)
in `rs-tenderdash-abci` `v3.0.0-dev.1`. **Pre-release note:** before this DIP is final both links
are to pin the release tags. The file holds
valid complete snapshots with their encodings and hashes, and invalid encodings with the reason
each is refused. An implementation MUST reproduce the encodings and hashes of valid complete
snapshots and reject invalid inputs. A version 3 input that omits either liveness duration or
states it as zero MUST be rejected even if a fixture labels the snapshot valid.
One of the valid vectors, whose block
group sets the two witness limits to illustrative values:

```json
{
  "block": {"max_bytes": "22020096", "max_gas": "-1", "max_witness_bytes": "1048576", "witness_retention": "100000"},
  "evidence": {"max_age_num_blocks": "100000", "max_age_duration": "172800000000000", "max_bytes": "1048576"},
  "validator": {"pub_key_types": ["bls12381"], "threshold": 0},
  "version": {"consensus": "3"},
  "synchrony": {"precision": "505000000", "message_delay": "12000000000"},
  "timeout": {"propose": "3000000000", "propose_delta": "500000000", "vote": "1000000000", "vote_delta": "500000000", "proposer_heartbeat": "2000000000", "proposer_silence": "10000000000"},
  "abci": {"recheck_tx": true}
}
```

```text
EncodeV2 = 0803108080c00a18ffffffffffffffffff0120a08d06288080f89492a527308080403a08626c7331323338314880f085da2c50c0e0e6f0015880bcc1960b6080cab5ee01688094ebdc037080cab5ee017801800180a8d6b907880180c8afa02590018080409801a08d06
FullHash = 6d92bc5f771ce3676f7be5490025dbff5954f3ba99047ea7c7eef26f42d78c73
```

Every valid version 3 snapshot in the conformance vectors MUST state both proposer liveness
durations with positive values. The vectors also cover a zero or positive voting power
threshold; `max_gas` at `-1`, zero and positive; `recheck_tx` false;
a zero evidence `max_bytes`; the order of two and of three public key types; duration and integer
boundaries; both witness limits set; and key types that are non-ASCII in their two Unicode normal
forms or empty. It contains invalid encodings with the reason each is refused: empty, a consensus
version below 3 or unknown, a duplicate singular field, an unknown tag, descending tags, a
non-minimal varint, an explicit zero scalar (including field 8) or `false`, a wrong wire type, a
truncated length and invalid UTF-8.

**The activation sets.** The encodings and hashes of the sets in
[Per-network handling](#per-network-handling), mainnet and the default set first, then testnet.
Drive builds the sets in
[`activation.rs`](https://github.com/dashpay/platform/blob/ec8cba972a15b51b263ea8f0bd84bb8e44799683/packages/rs-drive-abci/src/execution/engine/consensus_params_update/v3/activation.rs)
and pins both hashes in
[its tests](https://github.com/dashpay/platform/blob/ec8cba972a15b51b263ea8f0bd84bb8e44799683/packages/rs-drive-abci/src/execution/engine/consensus_params_update/v3/tests.rs);
these links are to pin a Platform release tag as well:

```text
EncodeV2 = 080310808040188082e5d8d60120a08d06288080f89492a5273a08626c7331323338314880f8cce28402508094ebdc035880e8eda1ba016080e497d0126880c8afa025708094ebdc03780180018094ebdc03880180e497d01290018080409801a08d06
FullHash = b70bc006b06c08313954c2d19cc8e748b86d6e70cdae419ccdbec2f9cfd29e37

EncodeV2 = 080310808040188082e5d8d60120a08d06288080f89492a5273a08626c733132333831488080e59a775080cab5ee015880d88ee16f608094ebdc036880a8d6b9077080cab5ee01780180018094ebdc03880180e497d01290018080409801a08d06
FullHash = 5ed2b564420605f0159f08f75679e210366a13c2767048881de78bc58bf17930
```

An implementation additionally tests:

* every mapped scalar and each list element and its order mutated, including a change from the quorum
  default to a positive threshold: every effective change changes the hash, which the file alone does not
  exercise for every field;
* the application version: field 1 from an old application, and in genesis JSON, ignored, with
  legacy hashes unchanged;
* a genesis at consensus version 3 that states `synchrony.message_delay` and omits
  `synchrony.precision`, which takes the default precision, an ordinary update with the same
  partial synchrony group, which keeps the precision in force, and a stated zero precision in
  either, which is refused;
* a genesis at consensus version 3 with a stated evidence group without `max_age_duration`,
  which is refused, and one without an evidence group, which takes the default evidence
  parameters;
* an `InitChain` response that supplies `consensus_params` at consensus version 3 or later
  without `voting_power_threshold`, refused also when the genesis is at version 3 and states
  the threshold, and a response that omits `consensus_params`, which keeps the genesis
  parameters;
* the node behaviour at `A - 1`, `A` and `H`, of updates, of recovery and of the authentication
  of RPC answers, which the vectors do not cover; these node tests are listed in the Tenderdash
  commitment specification ("Required verification before runtime release").

To be added before this DIP is final, for Drive:

* a genesis application state with the initial protocol version, as its JSON bytes and as the
  base64 text of the genesis document, one with an unknown structure version and one that is
  not JSON, which Drive refuses, and an empty one, which selects `INITIAL_PROTOCOL_VERSION`;
* a mainnet and a testnet genesis whose application state names another initial protocol
  version, or is not JSON, which start at `INITIAL_PROTOCOL_VERSION`;
* a genesis without a version group, started at `ACTIVATION_VERSION`, and the complete
  `InitChain` response that raises it to consensus version 3 with the activation set;
* a genesis at consensus version 3 with a voting power threshold, both witness parameters
  positive and both proposer liveness durations, which Drive takes as its record with no update
  because 3 is the required consensus version of `ACTIVATION_VERSION`.
  Drive refuses a request missing the threshold or a positive witness parameter or proposer
  liveness duration, and a genesis at a consensus version of 3 or higher other than the
  required consensus version of the initial protocol version, which a test protocol version
  that requires another consensus version exercises. It also refuses a start below `ACTIVATION_VERSION` whose request has
  consensus version 3 or a positive witness parameter;
* each activation set above as the update of block `A`, which Tenderdash accepts. Also sets that
  are not valid as an activation set: one whose consensus version is not the required consensus
  version, one that leaves a witness parameter out or states it as zero, and one that omits the
  voting power threshold.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
