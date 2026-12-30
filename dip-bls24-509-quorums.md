<pre>
  DIP: XXXX
  Title: Long-Living Masternode Quorums on BLS24-509
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Consensus (hard fork)
  Created: 2026-12-06
  License: MIT License
</pre>

## Abstract

This DIP runs Dash's long-living masternode quorums (DIP-6, DIP-7, DIP-24) on a second pairing curve, BLS24-509,
whose groups have a 409-bit prime order, and moves ChainLocks, InstantSend, EHF signals and (where a network says
so) Platform's asset-unlock authorisation to those quorums at a height that the chain decides. The DKG, signature
shares and recovery work as before; the curve, the sizes, the quorum type numbers and the encryption of DKG shares are
new. Masternodes hold a second operator key on the new curve. The rules activate with the `pqai2` Enhanced Hard Fork
deployment (`DEPLOYMENT_PQAI2`, version bit 17).

## Motivation

BLS12-381's groups have a 255-bit order, and every ChainLock, InstantSend lock, EHF signal and asset unlock rests on
it. A break of that size of pairing group would let a forger sign for any quorum. BLS24-509 (Aranha, Fotiadis,
Guillevic, IACR CiC 1(3), 2024) keeps the same construction, implementation and protocol shape at a 409-bit group
order and a target field of 12,216 bits. It is a defence against a break that reaches BLS12-381 after the switch.
It protects nothing against an adversary who can forge the keys that authorise the registration of the new key
before the switch; that authority is the subject of the masternode-keys DIP (dashpay/dips#200, role 4).

## Activation

`DEPLOYMENT_PQAI2` is **in force** for a block if the state of the deployment is active for that block. It is
scheduled after `DEPLOYMENT_PQAI`, which this DIP takes as active wherever `DEPLOYMENT_PQAI2` is: coinbase payload
version 6 extends version 5, which `pqai` brings.

- Before `DEPLOYMENT_PQAI2` is in force nothing changes: no type of this DIP takes members, no new message is read,
  the coinbase payload stays at its previous version. An operator key on BLS24-509 registered before then (role 4
  of the masternode-keys DIP, which `DEPLOYMENT_PQAI` brings) is kept in the entry and signs nothing.
- Mainnet and testnet have neither `DEPLOYMENT_PQAI2` dates nor the quorum types below until a release gives them.
  Devnets and regtest have both from genesis.
- From the first block for which `DEPLOYMENT_PQAI2` is in force (height `A`):
  - operator keys on BLS24-509 count (they are registered as role 4 of the masternode-keys DIP), and a masternode
    with one is operated with it (below);
  - the quorum types on BLS24-509 run DKGs and are mined, with no role. A rotating type begins with the first cycle
    whose first block (its height is a multiple of the DKG interval) is at or above `A`, and all quorum indexes of a
    cycle go by that block. `A` can fall between two indexes of a cycle; the type is not enabled in the rest of that
    cycle;
  - the coinbase payload is version 6 (below);
  - a block may decide the switch height `S`.
- From `S` the roles pass to the quorums on BLS24-509 (below).
- A message that names a quorum type of this DIP (a final commitment, a DKG message, a quorum data request, a
  signature share, a recovered signature, a session announcement) is judged against the node's own tip:
  - if the network's parameters do not have the type (every type of this DIP on a network that has none), the message
    gets the verdict of a quorum type the node does not know, as before this DIP;
  - if the network has the type but it is not enabled for the block after the node's tip (`DEPLOYMENT_PQAI2` is not
    in force there yet, or not any more after a reorganisation), the message is dropped without penalising its sender.
    Its sender may be ahead of the node, and a node that is behind must not penalise the peers that are ahead of it,
    or it would cut itself off from them once it has caught up.

  A block is different: one that carries a commitment of a type of this DIP that is not enabled at its parent is
  invalid, null commitment or not.

## Curve and scheme

**Curve.** Seed `x = -2^51 - 2^28 + 2^11 - 1`; `r = x^8 - x^4 + 1` (409 bits); `p = (x - 1)^2 * r / 3 + x`
(509 bits, `p = 3 mod 4`); `E: y^2 = x^3 + 1` over `F_p`; `F_p2 = F_p[u]/(u^2 + 1)`,
`F_p4 = F_p2[v]/(v^2 - (1 + u))`; D-type twist `E': y^2 = x^3 + (b1 + b2*u)*v` over `F_p4` with
`b1 = (p + 1) / 2` and `b2 = (p - 1) / 2`, which is `x^3 + 1/v`; embedding degree 24.
G1 and G2 are the subgroups of order `r` of `E(F_p)` and `E'(F_p4)`, with the cofactors `h = (x - 1)^2 / 3` and
`h2 = #E'(F_p4) / r` (1,626 bits).

**Generators.** No standard fixes generators for this curve; they are fixed here by value. Each is the cofactor of
its group times the point with the least positive integer abscissa that the cofactor does not take to the point at
infinity, and with the larger ordinate of the two (the one whose encoding has the sign bit, see Encodings):
`g1 = [h](3, y)` on `E` and `g2 = [h2](2, y)` on `E'`, the integer 2 being the element `(2, 0, 0, 0)` of `F_p4`.
Encoded:

```text
g1 = 918f08cec4c82dcaa9c240b50ec60aaff53da181abb24f4f1bb96c09c696da1f
     fb1794746cf9a0582e5ed2ecb5689c3d57a6140ee29d099619c455279c82e2d3

g2 = 886c71f1c9a51ae6aeec302981522c554f80479568fbd94cc88f13507a9dfb99
     6eedbb728f17104aa0b8bdc129ef769a644f991180ed0ea144b6b335ea6c48a5
     03de8a4c14160d408a6bea37ba5d3444acd95078eca5a76ca38efaf845f41385
     40b701bb015b5a69ce63d0c815b94d4a566e0860e776b2910be8fc05926fd0f6
     0f97c7e528532cf37f3b8a21fdc07f53f2260d16bb6fa7aecfbce14537716760
     0553784fe96252efecbb3720d2f07bc6f33dfd5aa25dbffd4510405463ffc9f3
     123cc561d1499dae80798048d9f46fdbfcbcd51c4508d60a0c46179bcbff78f8
     0d597747c6b5b97953e9d62586992e2c2a1fc5462c47ae295c72638e85273f8f
```

`g2` is the public key of the secret key 1. The test vectors give the affine coordinates of both. An implementation
holds the generators by value and refuses to run with others; RELIC 0.8.0 has this `g1` and another generator of G2,
`[h2](2 + v, y)`.

**Layout.** Signatures in G1 (64 bytes), public keys in G2 (256 bytes). Secret keys are integers in `[1, r - 1]`,
52 bytes big-endian. `pk = sk * g2`.

**Scheme.** The proof-of-possession scheme of the IETF BLS signature draft
([draft-irtf-cfrg-bls-signature-07](https://datatracker.ietf.org/doc/html/draft-irtf-cfrg-bls-signature-07), section
3.3) in its minimal-signature-size variant: Sign and Verify are CoreSign and CoreVerify (sections 2.6 and 2.7), and a
sum of signatures of one message is verified under the plain sum of the keys, which is FastAggregateVerify (section
3.3.4). The keys whose signatures are summed are operator keys, and each is used only after its proof of possession
has been verified; quorum public keys and public key shares are derived from the verification vectors of the DKG. The
proof of possession is the draft's, PopProve and PopVerify (sections 3.3.2 and 3.3.3).

**Hash to G1.** RFC 9380 `hash_to_curve`, random-oracle variant: `expand_message_xmd` with SHA-384, `L = 88`,
two field elements, Shallue-van de Woestijne with `Z = 2`, `sgn0` the parity, cofactor clearing by
`h_eff = 1 - x`. Domain separation tags (43 ASCII bytes each), the ones section 4.1 of the draft gives the
proof-of-possession scheme, with the hash-to-curve suite ID `BLS24509G1_XMD:SHA-384_SVDW_RO_` and `SC_TAG` `POP`:

| Use | Tag |
|---|---|
| every signature (quorum, signature share, operator key) | `BLS_SIG_BLS24509G1_XMD:SHA-384_SVDW_RO_POP_` |
| proof of possession of an operator key | `BLS_POP_BLS24509G1_XMD:SHA-384_SVDW_RO_POP_` |

Nothing other than a proof of possession is ever hashed under the second tag.

**Sign and verify.** `sig = sk * H(m)`; valid iff `e(sig, g2) == e(H(m), pk)`, with `sig` and `pk` in their groups
and neither the point at infinity. `m` is a 32-byte hash in serialised order (the reverse of the RPC hex string).

**Key derivation.** `KeyGen` of the draft (section 2.3) with SHA-512 in place of SHA-256, for the salt and for
both steps of HKDF: salt `"BLS-SIG-KEYGEN-SALT-"` hashed before each use, `IKM` of at least 32 bytes followed by one
zero byte, `L = 77`, `key_info` empty, `SK = OS2IP(OKM) mod r`, repeated while `SK == 0`. The draft requires of this
hash at least `ceil(log2(r))` bits, which are 409 here; SHA-384, the hash of the message mapping, has fewer.

```text
IKM = 000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f
SK  = 00a5cf807bde80bb1cb9be7477e9693f9a9a729d541451f72abf15e18efc251cacb317b7e417ce4a4c0980293749e2f70252fff3

IKM = ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff
SK  = 00224187a348d517dbdcdb40be93d4af6a75377e625a718567800f3f55760071234880a08da6ed0a0f10d036c3042fb7b993769b
```

**Proof of possession.** `proof = sk * H_pop(pk)` over the 256-byte encoding of the public key; valid iff
`e(proof, g2) == e(H_pop(pk), pk)`, with `proof` and `pk` in their groups and neither the point at infinity. It is what
an entry of role 4 of the masternode-keys DIP carries. It names no masternode and no chain. Every operator key on BLS24-509 in any masternode list entry entered with a verified proof; this is what
makes the plain sum below sound.

**Threshold operations** are DIP-6's with integers modulo the new `r`. A member's id is the 32 bytes of its
proTxHash in serialised order read as a big-endian integer, not reduced. A recovery refuses id zero and a repeated
id. A secret share is 52 bytes.

**Members' signature of a commitment** is the plain sum of the signers' signatures, verified under the plain sum of
their operator keys (FastAggregateVerify). There is no weighted aggregate on this curve; a verifier refuses one.

**Share encryption (DKG).** A dealer encrypts the 52-byte share of each member to the member's operator key on this
curve with AES-256-GCM, under a key that HKDF-SHA256 (RFC 5869) derives from a Diffie-Hellman exchange. It draws one
ephemeral key pair for all shares of a contribution and uses it for nothing else. For the member at index `i` of the
quorum, with the operator public key `pk_i`:

```text
shared     = encode(ephemeral_sk * pk_i)                                                  256 bytes
info       = "BLS24-509-envelope/aes256gcm/v1" ‖ i ‖ encode(ephemeral_pk) ‖ encode(pk_i)
okm        = HKDF-SHA256(salt = empty, IKM = shared, info, L = 44)
key, nonce = the first 32 bytes of okm, the last 12
aad        = llmqType ‖ quorumHash ‖ proTxHash of the dealer                              65 bytes
ciphertext = AES-256-GCM(key, nonce, plaintext = share, aad), the 16-byte tag at the end  68 bytes
```

`i` is 4 bytes big-endian and counts from 0, the label has 31 ASCII bytes, `llmqType` is 1 byte, and both hashes are
in serialised order.

- In a contribution, `ephemeral_pk` (256 bytes), a CompactSize count and one ciphertext a member, each behind its
  CompactSize length, take the place of DIP-6's `ephemeralPubKey`, `ivSeed`, `skCount` and `skContributions`. A
  contribution with another count than the quorum has members, or with a ciphertext of another length than 68 bytes, is
  malformed.
- In `qdata`, each encrypted share is the `ephemeral_pk` of its dealer's contribution and the member's ciphertext
  behind its CompactSize length.
- A member treats a ciphertext that does not authenticate as DIP-6 treats an invalid share. The same holds for a
  plaintext that is not 52 bytes or not an integer in `[1, r - 1]`.

A ciphertext that was altered, or that was made for another member, quorum or dealer, does not authenticate. So a dealer
cannot pass off as its own a share that it cannot read, and a member notices a ciphertext that was damaged in `qdata`,
which passes ciphertexts on without the signature of the contribution. DIP-6's cipher has no tag, and nothing in it
names the quorum or the dealer. The tag does not prove who encrypted a share: the signature of the contribution does
that, and every share is still checked against the dealer's verification vector.

## Encodings

All integers big-endian; a coordinate is 64 bytes.

- **G1 (64 bytes):** the abscissa, with flags in the top three bits of byte 0: `0x80` always set, `0x40` the point
  at infinity (all other bits zero), `0x20` the ordinate is the larger of `y` and `p - y`.
- **G2 (256 bytes):** the abscissa `(c0 + c1*u) + (c2 + c3*u)*v` written `c3 ‖ c2 ‖ c1 ‖ c0`, the same flags in
  byte 0; "larger" compares the first non-zero coordinate of `y` in the order `c3, c2, c1, c0`.
- A decoder refuses a wrong length, a clear `0x80`, contradictory flags, a coordinate not below `p`, an abscissa
  with no point, and a point outside the subgroup. The point at infinity decodes and is refused as a key or
  signature. All bytes zero means "not set" in an object, as for BLS12-381.

## Quorum types

| No. | Name | Size | Threshold | Rotation | DKG interval | Active | Role |
|---|---|---|---|---|---|---|---|
| 110 | `llmq_test_bls24` | 3 | 2 | no | 24 | 2 | regtest ChainLocks, EHF |
| 112 | `llmq_test_dip0024_bls24` | 4 | 3 | yes | 24 | 2 | regtest InstantSend |
| 113 | `llmq_test_platform_bls24` | 3 | 2 | no | 24 | 2 | regtest Platform |
| 114 | `llmq_devnet_bls24` | 12 | 6 | no | 24 | 4 | devnet ChainLocks, EHF |
| 115 | `llmq_devnet_dip0024_bls24` | 8 | 4 | yes | 48 | 2 | devnet InstantSend |
| 116 | `llmq_devnet_platform_bls24` | 12 | 8 | no | 24 | 4 | devnet Platform |
| 117 | `llmq_50_60_bls24` | 50 | 30 | no | 24 | 24 | testnet ChainLocks, EHF |
| 118 | `llmq_60_75_bls24` | 60 | 45 | yes | 288 | 32 | mainnet and testnet InstantSend |
| 119 | `llmq_25_67_bls24` | 25 | 17 | no | 24 | 24 | testnet Platform |
| 142 | `llmq_100_67_bls24` | 100 | 67 | no | 48 | 12 | mainnet Platform, if it moves |
| 143 | `llmq_100_67_cl_bls24` | 100 | 67 | no | 288 | 4 | mainnet ChainLocks |
| 144 | `llmq_100_85_bls24` | 100 | 85 | no | 576 | 4 | mainnet EHF (provisional) |

- A type number is bound for ever to one curve, size, threshold and rotation flag. 140 and 141 are retired and are
  never assigned again; 111 is never used. If EHF takes 200/170 it is 145 and 144 is retired.
- Ranges: 110–119 BLS24-509 test/devnet/testnet shapes; 120–139 reserved; 140–149 BLS24-509
  mainnet shapes.
- `minSize`, phase lengths, mining windows and PoSe parameters are consensus inside Core and may change until a
  testnet has run the type; a verifier depends only on the columns above.
- PoSe for a missed DKG on a type of this curve starts at a height each network sets per type, and never below `S`.

**Members.** Candidates for a type on BLS24-509 are the masternodes that are selectable (not PoSe-banned and not
otherwise excluded: the predicate that the simplified list entry's `isValid` reports) and hold an operator key on
the curve; Evo masternodes only for the Platform role. Below `S` a type takes members at all only while
`registered * 100 >= selectable * 80`, where `selectable` counts the selectable masternodes of the class the type
draws from (all masternodes, or the Evo masternodes for the Platform role) in the list the members are drawn from (the
quorum's work block), and `registered` those of them that hold an operator key on the curve. Scores,
the modifier and rotation are as for BLS12-381, with one difference and one addition:

- A new quarter can select a masternode again that is in one of the three earlier quarters. On BLS12-381 it then takes
  over the masternode's list entry of that earlier quarter, with the operator key of that time. On this curve it takes
  the entry in the list of the new quarter's work block, so that the present operator is the member. Earlier quarters
  keep the entries they were formed with.
- In a rotating cycle in which the type takes no members, its quorums have none at all, also none from the earlier
  quarters. The new quarters of that cycle are empty, and later cycles build on them as on any quarter.

**Commitments.** Versions 5 (not rotating) and 6 (rotating) of the final commitment are of BLS24-509: a 256-byte
quorum key, 64-byte `quorumSig` and `membersSig`. Other versions of a type of this curve are refused, for null
commitments too. Version 5 or 6 of a BLS12-381 type means what it meant before this DIP (a null commitment of such a
type is valid at any version), so a decoder takes the sizes from the type and the version together.

## The switch

Parameters (mainnet and testnet / devnet / regtest): `delay` 2304 / 144 / 120 blocks, `window` 288 / 288 / 24.

- A block at height `D` may decide the switch if `D` is a multiple of `window` and `D >= A + delay`.
- It decides it exactly when its parent meets all of:
  - every role that passes to the curve has at least `signingActiveQuorumCount` mined quorums of its type;
  - `registered * valid_seats / seats >= ceil(selectable * 80 / 100)`, where `seats` and `valid_seats` count the
    members and the valid members of those quorums (a key whose holder skips the DKGs does not count);
  - the same for Evo masternodes, if Platform moves;
  - if Platform moves, the deployment that carries asset unlock version 3 is active.
- `S = D + window`. The coinbase of `D` names `S`, and every later block repeats it. A coinbase that names another
  height, or names one before `D` or without the conditions, is invalid (`bad-cbtx-bls24-switch`).

From `S`:

| Role | Type from `S` | What changes |
|---|---|---|
| ChainLocks | the network's ChainLock type of this curve | a block at height `h` is locked by the type in force for `h + 1`: the last ChainLock of BLS12-381 is for `S - 2`, so the first ChainLock of this curve is for `S - 1`, if that block is locked before the next one arrives |
| InstantSend | the network's InstantSend type of this curve | locks of version 3 (below) |
| EHF signals | the network's EHF type of this curve | signal version 2, a 64-byte signature |
| Platform | its type of this curve, or BLS12-381 where the network leaves it there | asset unlock version 3 |

The types of BLS12-381 that a role leaves are no longer enabled from `S`: they run no DKG and their commitments are
refused. From `S` a masternode without an operator key on BLS24-509 has no operator signature on the network: every
message its operator signs as itself (`mnauth`, governance votes and triggers, `dsq`, `dstx`) is signed, from `A`,
with the key of this curve where the masternode has one, else with the BLS12-381 key, and from `S` only with the key
of this curve. Verifiers apply the same rule with the masternode list they check against. The key of this curve is
role 4 of the entry's key entries, and the entry holds it nowhere else.

A key on BLS24-509 never signs a provider transaction. The operator's BLS12-381 key signs its provider transactions
(`ProUpServTx`, with which it also registers its own keys as the masternode-keys DIP describes, and `ProUpRevTx`) until
`S`, whether or not the masternode has a key of this curve; while `DEPLOYMENT_PQAI2` is in force and before `S` an empty
BLS signature there is invalid (`bad-protx-sig-before-switch`). From `S` no BLS key authorises a provider
transaction: a `ProUpServTx` or `ProUpRevTx` carries the empty BLS signature, encoded as its zero bytes, and the
operator's lattice key (role 3 of the masternode-keys DIP) authorises it alone. One with a BLS signature, or of a
masternode without that key, is invalid (`bad-protx-bls-retired`); another encoding of the empty signature is a
signature that fails.

From `A` a `ProUpRegTx` that the ECDSA owner key signs, which can give a masternode its first lattice owner key,
does not name another operator key on BLS24-509 than the one the masternode has, if it has one
(`bad-protx-bls24-auth-key-set`). A secp256k1 key could otherwise put a key of its own in the place of the
masternode's in that same transaction, and with it take the masternode's seats in the quorums that form before `S` and
sign from it. A `ProUpRegTx` that names no such key leaves the masternode's as it is.

`mnauth` keeps its 96-byte BLS12-381 signature; from `A` a signature of the same challenge by the node's key of this
curve (64 bytes) may follow it, and the masternode-keys DIP's lattice signature may follow either. What is left of
the message after the BLS12-381 signature says whether the 64 bytes are there: 64 bytes, or 64 more than a lattice
signature can take. In a governance vote or trigger of an
operator that also has a lattice key, the BLS signature (64 or 96 bytes) comes first and the lattice signature
after it.

A masternode whose key of this curve was set or replaced in the last `G` blocks (the masternode-keys DIP's `mnauth`
grace, the blocks in which a new lattice operator key may be left out) may, before `S`, authenticate with its
BLS12-381 signature alone: its node may not hold the new key yet, and its quorums of BLS12-381 still need its
connections. A
connection that has the masternode's identity by its BLS12-381 key keeps it when the masternode is given its first
key of this curve, and loses it once the key is `G` blocks old. From `S` there is no such grace: a BLS12-381
signature authenticates nobody, and a masternode that registers its key of this curve after `S`, without an operator
signature until then, has none until its node holds the key.

## InstantSend across the switch

- Masternodes sign InstantSend locks with the BLS12-381 type while the next block is below `S - 4`, sign none while
  it is in `[S - 4, S - 1]`, and sign with the type of this curve from `S`. At the block `S - 1` they sign for what
  waits in the mempool without a lock.
- A node takes a lock of version 1 while its next block is below `S`, and a lock of version 3 once its chain has
  decided `S`, both where the lock arrives and where it is written.
- A lock binds until its transaction is mined, whichever its version: one lock per input, and a lock that a node
  holds stays. An input voted or locked by the BLS12-381 type for one transaction is not voted for another by the
  type of this curve.
- Four blocks (ten minutes on mainnet) are far more than the seconds a lock takes to be signed and relayed.

## Messages and payloads

| Object | Form on BLS24-509 |
|---|---|
| InstantSend lock (`isdlock`) | version 3: the fields of version 1 with a 64-byte signature |
| ChainLock | message `clsigbls24`: height (4), block hash (32), scheme id 1, the signature as a byte string |
| Batched signature shares | message `qbsigs24`: the layout of `qbsigs` with 64-byte shares |
| `qsigshare`, `qsigrec`, DKG messages, `qdata` | unchanged messages; the LLMQ type says the curve, sizes follow, and Share encryption says how shares are encrypted |
| EHF signal | version 2, 64-byte signature |
| Asset unlock | version 3: scheme id 1 and the proof as a byte string; the txid excludes the proof |
| Final commitment | versions 5 and 6 (above) |
| `mnlistdiff` | version 2 when a ChainLock signature in `quorumsCLSigs` is of this curve: each entry carries scheme id and signature as a byte string |

A batch of signature shares names the signing session that `qsigsesann` announced, not the quorum type, so the
message says the size of its shares: `qbsigs` carries the shares of sessions of BLS12-381 types and `qbsigs24` those
of BLS24-509 types. A batch for a session of the other curve is refused.

Sign hashes and request ids are those of DIP-6/7/8 unchanged:
`signHash = SHA256d(llmqType ‖ quorumHash ‖ requestId ‖ msgHash)`. The `llmqType` byte is what separates two
types of one curve.

`isdlock` version 3 has the fields of version 1 (`nVersion`, the inputs, `txid`, `cycleHash`) with the 64-byte
signature in place of the 96-byte one. Its request ids, of the lock and of each input, are those of DIP-10. A lock
signed by a type of this curve is version 3, any other version 1. Version 3 is known only on a network with the
quorum types of this curve; elsewhere it is a version that is not known, as before.

Signer scheme ids (one byte): 0 a quorum on BLS12-381 (96-byte signature), 1 a quorum on BLS24-509 (64-byte
signature); others are refused.

## Coinbase payload version 6

When `DEPLOYMENT_PQAI2` is in force the coinbase payload version MUST be 6 (`bad-cbtx-version` otherwise). Version 6
is version 5 (the block-size state and the witness root of `pqai`) followed, flat, by:

| Field | Size | Description |
|---|---|---|
| `bestCLScheme` | 1 | scheme id of the best ChainLock |
| `bestCLProof` | CompactSize + up to 96 | its signature when the scheme is 1; empty for scheme 0, whose 96 bytes stay in `bestCLSignature` |
| `bls24SwitchHeight` | 4, uint32 | `S` once decided, 0 before |

`bestCLSignature` keeps its place and its 96 bytes; it is zero when the best ChainLock is of scheme 1.

## Simplified masternode list entry

From block `A` the entry of a masternode that holds an operator key on BLS24-509 carries it:

- In a message, bit 14 (`0x4000`) of `nVersion` says that `pubKeyOperatorBls24` (256 bytes, the key of role 4)
  follows `platformNodeID`, before any optional field with a higher bit. Sent only to peers of the protocol
  version that knows it.
- In the hash, an entry with an optional field appends one byte `extFlags` (bit 0: the BLS24-509 key) and then the
  optional fields in ascending bit order. An entry with none hashes as before.
- A client computes the members of a quorum of this curve from the entries alone (selectable, confirmed, with a key)
  and checks `membersSig` with the sum of the signers' keys.

## Compatibility

- A node of a release without this DIP cannot follow a chain on which `DEPLOYMENT_PQAI2` is in force.
- Light clients, Platform and SDKs need: the new type numbers, the 64-byte and 256-byte encodings, `clsigbls24`,
  `isdlock` version 3, commitment versions 5 and 6, coinbase version 6, `mnlistdiff` version 2 and the list entry
  above.
- Until `A` every message and payload is as before; a version 3 lock or a `clsigbls24` is treated as unknown. A
  message that names a quorum type of this DIP is judged as Activation says.

## Test vectors

The reference implementation of the curve is the `bells` crate of dashpay/base-sdk
([pull request 144](https://github.com/dashpay/base-sdk/pull/144)). Its vectors are committed with it in
`pkgs/bells/corpus`, and the programs that computed them, none of which uses the crate, in `pkgs/bells/contrib`:

- `bls24_509_curve.json5` has the constants of the curve and both generators by their affine coordinates.
  `gen_bls24_curve.py` derives them from the seed over the Python standard library, the generators by the rule
  above. It also writes `bls24_509_inputs.json5`, the inputs of the other programs.
- `bls24_509_keygen.json5` has keys from seeds, computed by `gen_keygen.py` over the Python standard library. The
  two keys of Key derivation above are among them.
- `bls24_509_relic.json5` and `bls24_509_kamel.json5` have multiples of the generators, pairings, accepted and
  refused encodings of points, hashes to G1, signatures, sums and threshold recoveries, computed by RELIC and by
  kamel78/efficient-rust-pairings.

These vectors and this DIP have the same curve, generators, encodings, hash to G1, tags, signatures, proofs of
possession and `KeyGen`. They have no serialised examples of the messages and payloads of this DIP.

**Encrypted shares.** A dealer encrypts the shares of the members 0 and 1 of a quorum of type 118.
`dip-bls24-509-quorums/gen_share_vectors.py` computes these values from the text of this DIP over the Python standard
library. Hashes are in serialised order.

```text
llmqType:
  118
quorumHash:
  000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f
proTxHash of the sender:
  202122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f
associated data:
  76000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f202122232425262728292a2b2c2d2e
  2f303132333435363738393a3b3c3d3e3f
ephemeral secret key:
  006ff14114b73e127e261f0b86a6d884587703a873f6e1d7f6f940771c18f96c222055f59d128884f2e75af19d38e035
  3a767fff
ephemeral public key:
  b20d187eec80719a603f2358420f73701dd4f99c407cfedbeaf6651e852a630eefb840fbdb2bf86abcbd81ba646e76f2
  bb2421b91cab04e5d4101f58fe1d3a020b28388462768c19210f00b2af89a6f54ac3ecf6fab5f7b32a9722c95284b9d0
  63ee7d9d67b19085b92090444c39252554755d6659caedb2becec0b0e16ef5820459b59e3a861160612f3972cf518042
  ba753bec0ea7000898642e3ce471ebd014fde9cce7ca720c5a6a64cc9572c6376b964e703272c13306e2790842b713de
  04e23c2865733b4311c98c6e7d343c4c49af0a25d7ca79b55ab90608e7d31eaf5f05001cc2dc6f89467560592821caf0
  544d81e49b1831411da85e3fa18aa11d
operator secret key 0:
  0017e2394fbc168205adaf95bd8dfdcbb2ffb24ded54486ddc6a1dcd2ec20a0b8e47b84f960b5ac6b67656f7fcba72fb
  0e9fca47
operator public key 0:
  b03922ec5bcc194ad8093aeb807c75abe44ff8b4914c993e48fc1487125fb9ee1e8f519b1dd1c0bce8480c2246f9cf93
  af3a2c0c7497a0a4d19ae725f2cc30e704a3c61994ae4d6aa1605dd3313b7faf36967463d95c801eddb481dda6c2afac
  a4ae5cfef9a311b9a05980c633776da19c5bcdc44868d459c3d241a9b199462c06e9b3f36676b1944a5e58a14f5ce9b6
  9350ce12044e59ee65d32afa6779b7830f8819c70ce7fb08d3eeb0fc3a9671377fdf23e0e734fa3140d8c72cbeab229b
  13229174b6eaee12af96d06984bf8b839150562320782f24fabd7a3d1872fcdfd4caa0843cbf58feaf951c3432ce0571
  22cec0533e78281169fc3f9621561dcc
shared point 0:
  90593af1ca467ba0a02720f0e41c1b53458cb7d363cbb3fe598fc23d71de95cea692bd92c7b04f55b9f9c5c31ea9a026
  190fa40d8366345b618fd70070512fbf15175595768beba359d35486b9d7922d56a1006a0bb636e2f60f9ce069d9192e
  c8b158b346348ceedf073066acbf64e558a86a7f395e148e6f92e4e9e6c89c0d0c214d0cfabedce0e0075c0e22ec51c2
  46b2c7f7c0c7b430809c45bd88db044a14488375909cfd30d17190f2a7dae8996e5030f12bea77f6a41adf4952c5d834
  08ab2188bb48e24c55a690fad319506f61805967906c96aeb6929a99ce3cdaac639c88573dca41c28101760251718755
  44a1a4453767cd5d8a34b0f639001ba6
AES-256 key 0:
  6925d85861ae45c0e0e035555b88a08e94bea16ad26a466e697cb71f0bdab58b
nonce 0:
  c80abe929b24009281fb566a
share 0:
  001b04a008d8b389efbcd888be14658865955985135254f1890caf6f331b83da8cd94fd6d8d679dbc91a8998d3dc80bf
  d3fb6b44
ciphertext 0:
  562be14e098030b92fb166e04ac2ac8f41c9060aebffad5b18cf88f26e1574ddeacfbb3a1ca1a5a06cfa24908a711df8
  e444b6e029b62f0c3f12803b66db9695bb6879b3
operator secret key 1:
  000657f7e9628a44494e374c149eab29a69e5fd4fa9f3660a5ab4d297c0d71a73f2ce4c8d6a90093ef3affe5065a571b
  93ffa382
operator public key 1:
  afb6f35c0f1a39d12cfc885668825b15bf29632267d949e8de3ad3c08a393142fe53209e3b034fd80dfae0c5dd4c6b45
  55d09598e024ca9a293ede484bd1796102d6620f529b2f482f08f7ecd4b07ac3b46ead9f9b30af0960bcfede10f22fe3
  ba64956e5b3983eca9349b0be201ff9dcdeec7bb05b890b5289e053de3ce3fcb0728a0e526d0882d4aa8a1a3c004376b
  43141e871ab0c97af6f4980620f6fa1b42ed59acc95bf0d8577bc93af303065ccbdd84b22fb75064d1a7ea9c414edd26
  06bd57bf542ec33de34230f9d4ea9d48b19d9368ef05c0e3aa1dbfe784a9eae463a8b14d2c0bef5311f93b1c8afe178a
  8d01b74980e829a1271fc97aaa818536
shared point 1:
  af15977beb8daea09223dfe8d7527d8ae4ac0d6219e15e1502e761e5afb3a73b7e571c85ec7bcd5a8a8b84306a14e663
  b54542483d63f59af978ca852da27e70038e1bb06544e6833e1de0d36ff4b5d75fa9271ed8752fcc4dfb5e0dd3de3f4a
  676874d3d3256f09a2bb36c74a521c9fafe0382ffaa72153c77a006bff944ac4130cc766d34f158e36e318ab7d805484
  ec4bf5affb4cc7495483205c50127c227d16f02e671cd4a749b5eaa0e36eef8ba0191df674293c0d824c0d37d52b92ab
  03db14722351015055716badd5723290dcb9cffa50287f89067e74769e99932ebbd7cd481b789bf0790fd283439108bd
  bc1262b3bcf3592e623ba21ffe776811
AES-256 key 1:
  9aade99da530b572de6cb7eaf4c65cbabf4946816df476ade53f7ef33f433f1a
nonce 1:
  e35b5ee1cffb38881560f20b
share 1:
  0049c6443ca2163ea8238e3fa687444f048cf48ddd083e08843c0220fc114c5076148b2f545c4b0432df200921be14f0
  cfe19c6e
ciphertext 1:
  e16ba249d516bcaf69179f5c23ba1ef4ef0d68a1fe668128f2166390c647456f33a0c0bbae36a73159ee513a78439079
  503bc6cbeae763687eb072ae58d31de5cf3c33f0
SHA-256 of the encoded contributions:
  17fc3853ddda712aca7314ee3e7b0e7de4a6e2ac2881855bc4f77da1a5d90ffa
```

The last value is that of the bytes from `ephemeral_pk` to the end of the second ciphertext, as in a contribution to a
quorum of two members.

Dash Core is to take its implementation of the curve from dashpay/base-sdk. Until Dash Core can consume base-sdk,
it builds the stand-alone library dashpay/bls24 (dashpay/dash#8389), so that the code that uses the curve can be
merged and tested. What this DIP specifies does not depend on which of the two provides the curve.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
