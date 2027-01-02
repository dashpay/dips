<pre>
  DIP: TBD
  Title: Derivation of Post-Quantum and P-384 Keys in Hierarchical Deterministic Wallets
  Author(s): Samuel Westrich
  Special-Thanks: Dash Platform Team
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Created: 2026-12-07
  License: MIT License
  Requires: 0009, 0013, 0014, 0015, 0017
</pre>

## Table of Contents

1. [Abstract](#abstract)
1. [Motivation](#motivation)
1. [Prior Work](#prior-work)
1. [Conventions](#conventions)
1. [Specification](#specification)
   1. [Overview](#overview)
   1. [Key Type Level](#key-type-level)
   1. [The Post-Quantum Tree](#the-post-quantum-tree)
   1. [Key Generation](#key-generation)
   1. [Post-Quantum Tree Paths](#post-quantum-tree-paths)
   1. [DashPay Receiving Addresses](#dashpay-receiving-addresses)
   1. [The P-384 Tree](#the-p-384-tree)
   1. [P-384 Tree Paths](#p-384-tree-paths)
   1. [Wallet Behavior](#wallet-behavior)
1. [Rationale](#rationale)
1. [Backwards Compatibility](#backwards-compatibility)
1. [Reference Implementation](#reference-implementation)
1. [Security Considerations](#security-considerations)
1. [Privacy Considerations](#privacy-considerations)
1. [Test Vectors](#test-vectors)
1. [Changes to Other DIPs](#changes-to-other-dips)
1. [Copyright](#copyright)

## Abstract

This DIP defines how a wallet derives the Dash keys that BIP32 cannot derive, so that every wallet recovers the same keys from one mnemonic.

It adds two derivation trees next to the existing BIP32 tree. All three start from the same BIP39 seed:

* The **post-quantum tree** follows [SLIP-0027](https://github.com/satoshilabs/slips/blob/master/slip-0027.md), the standard of the wider ecosystem for schemes without public derivation. It derives ML-DSA-44, ML-DSA-65, ML-KEM-768, ML-KEM-1024 and SLH-DSA-SHA2-128s keys. This DIP defines the paths that Dash uses in it, and extends it with the composite of ML-DSA-65 and ECDSA P-384 and the composite of ML-KEM-768 and ECDH P-384, which SLIP-0027 does not list.
* The **P-384 tree** derives ECDSA keys on the NIST P-384 curve. It is BIP32 moved to P-384 with a wider hash output, so it has extended public keys and public derivation. SLIP-0027 has no such keys.

The paths reuse the feature levels of [DIP-9](dip-0009.md), [DIP-13](dip-0013.md), [DIP-15](dip-0015.md) and [DIP-17](dip-0017.md). Existing secp256k1 and BLS derivation does not change.

This DIP also defines the post-quantum addresses that a DashPay user gives to a contact.

## Motivation

Dash Platform has key types besides ECDSA on secp256k1 and BLS12-381: ML-DSA-44, ML-DSA-65, ML-KEM-768, ML-KEM-1024, SLH-DSA-SHA2-128s, ECDSA on P-384, a composite of ML-DSA-65 and ECDSA P-384, and a composite of ML-KEM-768 and ECDH P-384. Without an agreed derivation, a wallet has to create such a key at random and store it, and the key is lost when the wallet is restored from its mnemonic. Two wallets that each invent a derivation recover different keys from the same mnemonic.

BIP32 cannot fill the gap:

* BIP32 child derivation is arithmetic on secp256k1. A child private key is the parent key plus a number, and the child public key is the parent point plus that number times the generator.
* An ML-DSA, ML-KEM or SLH-DSA key pair is generated from a seed. There is no known way to derive the public key of a child from the public key of its parent, so public derivation and extended public keys are not available for these schemes.
* [SLIP-0010](https://github.com/satoshilabs/slips/blob/master/slip-0010.md) extends BIP32 to NIST P-256, Ed25519 and Curve25519. It does not define P-384.

For the keys that are generated from a seed, SLIP-0027 is the common answer: it derives the inputs of the key generation of each scheme as [SLIP-0021](https://github.com/satoshilabs/slips/blob/master/slip-0021.md) secret keys, and leaves the path to the specification of the application. A wallet that supports several coins, or a hardware wallet, then needs one derivation for all of them. This DIP is the specification of the application for Dash. Where SLIP-0027 has no answer, it adds its own: labels for the two composites, and a BIP32-style tree for P-384, where public derivation is possible and useful: a watch-only wallet can derive P-384 Platform addresses, and a DashPay contact can derive payment addresses from an extended public key.

## Prior Work

* [BIP-0032: Hierarchical Deterministic Wallets](https://github.com/bitcoin/bips/blob/master/bip-0032.mediawiki)
* [BIP-0039: Mnemonic code for generating deterministic keys](https://github.com/bitcoin/bips/blob/master/bip-0039.mediawiki)
* [SLIP-0010: Universal private key derivation from master private key](https://github.com/satoshilabs/slips/blob/master/slip-0010.md)
* [SLIP-0021: Hierarchical derivation of secret keys](https://github.com/satoshilabs/slips/blob/master/slip-0021.md)
* [SLIP-0027: Hierarchical key generation without public derivation](https://github.com/satoshilabs/slips/blob/master/slip-0027.md)
* [DIP-0009: Feature Derivation Paths](dip-0009.md)
* [DIP-0013: Identities in Hierarchical Deterministic Wallets](dip-0013.md)
* [DIP-0014: Extended Key Derivation using 256-Bit Unsigned Integers](dip-0014.md)
* [DIP-0015: DashPay](dip-0015.md)
* [DIP-0017: Dash Platform Payment Addresses and HD Derivation](dip-0017.md)
* [FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://doi.org/10.6028/NIST.FIPS.203)
* [FIPS 204: Module-Lattice-Based Digital Signature Standard](https://doi.org/10.6028/NIST.FIPS.204)
* [FIPS 205: Stateless Hash-Based Digital Signature Standard](https://doi.org/10.6028/NIST.FIPS.205)
* [FIPS 186-5: Digital Signature Standard](https://doi.org/10.6028/NIST.FIPS.186-5)
* [RFC 10073: Composite Module-Lattice-Based Digital Signature Algorithm (ML-DSA) for Use in X.509 Public Key Infrastructure](https://www.rfc-editor.org/rfc/rfc10073)
* [draft-ietf-lamps-pq-composite-kem: Composite ML-KEM for use in X.509 Public Key Infrastructure](https://datatracker.ietf.org/doc/draft-ietf-lamps-pq-composite-kem/)

## Conventions

The key words "MUST", "MUST NOT", "SHOULD", "SHOULD NOT" and "MAY" are to be interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).

* `S` is the 64-byte seed that BIP39 produces from the mnemonic and the passphrase.
* `a || b` is the byte string `a` followed by the byte string `b`.
* `X[i..j]` is the bytes of `X` from index `i` up to but not including index `j`, counting from zero.
* A string in double quotes is its ASCII bytes, with no length prefix and no terminator.
* `ser32(i)`, `ser256(i)` and `ser384(i)` serialize the unsigned integer `i` as 4, 32 and 48 bytes, most significant byte first.
* `parse(b)` reads the byte string `b` as an unsigned integer, most significant byte first.
* `G` is the base point of NIST P-384 (secp384r1) and `n` is its order.
* `serP(K)` is the 49-byte compressed SEC 1 encoding of the P-384 point `K`: one byte, `0x02` if the y coordinate is even and `0x03` if it is odd, followed by the 48-byte x coordinate.
* `HMAC-SHA512(Key, Data)` is HMAC ([RFC 2104](https://www.rfc-editor.org/rfc/rfc2104)) with SHA-512. Its output is 64 bytes.
* `m / "a" / b / "c"` is a path of labels in the post-quantum tree. A string in double quotes is the label itself. A name without quotes is a level that takes a value, encoded as [The Post-Quantum Tree](#the-post-quantum-tree) says.
* In a path of the P-384 tree or of BIP32, `i'` is a hardened child and `i` without an apostrophe is a non-hardened child.
* In the P-384 tree, a **32-bit level** takes an index `i` with `0 ≤ i < 2^31`. A **256-bit level** takes a 32-byte value, such as an identity identifier. The bytes of the identifier are used as they are, so they are the `ser256` form of the index. Each path in this DIP states which of its levels are 256-bit levels.
* `coin_type` is `5` on mainnet and `1` on every other network (testnet, devnet and regtest), as in DIP-17.

## Specification

### Overview

A wallet that follows this DIP has three derivation trees. Each starts from the same BIP39 seed `S` under its own HMAC key:

| Tree | Master HMAC key | Key types | Children | Extended public keys |
| ---- | --------------- | --------- | -------- | -------------------- |
| BIP32 (existing, unchanged) | `"Bitcoin seed"` | ECDSA secp256k1 | numbered, hardened and non-hardened | yes |
| Post-quantum tree (SLIP-0021) | `"Symmetric key seed"` | ML-DSA-44, ML-DSA-65, ML-KEM-768, ML-KEM-1024, SLH-DSA-SHA2-128s, ML-DSA-65 with ECDSA P-384, ML-KEM-768 with ECDH P-384 | named by labels | no |
| P-384 tree | `"Dash P-384 seed"` | ECDSA P-384 | numbered, hardened and non-hardened | yes |

A path names a node of one tree. The existing derivations of other key types, such as BLS12-381, are not shown in the table and do not change.

### Key Type Level

Platform keys have a level for the key type in their path. Its value is the key type number of Dash Platform. DIP-13 already numbers ECDSA secp256k1 `0` and BLS12-381 `1` this way. In the BIP32 tree and the P-384 tree this level is hardened.

| Key type | Platform key type | Scheme | Tree | Scheme label |
| -------- | ----------------- | ------ | ---- | ------------ |
| `0` | `ECDSA_SECP256K1` | ECDSA on secp256k1 | BIP32, as before | none |
| `1` | `BLS12_381` | BLS on BLS12-381 | as before (DIP-13) | none |
| `5` | `ML_DSA_65` | ML-DSA-65 (FIPS 204) | Post-quantum tree | `"ML-DSA-65"` |
| `6` | `ML_KEM_768` | ML-KEM-768 (FIPS 203) | Post-quantum tree | `"ML-KEM-768"` |
| `7` | `ML_KEM_1024` | ML-KEM-1024 (FIPS 203) | Post-quantum tree | `"ML-KEM-1024"` |
| `8` | `SLH_DSA_SHA2_128S` | SLH-DSA-SHA2-128s (FIPS 205) | Post-quantum tree | `"SLH-DSA-SHA2-128s"` |
| `9` | `ML_DSA_65_HASH256` | ML-DSA-65 (FIPS 204), for which Platform stores a hash of the public key | Post-quantum tree | `"ML-DSA-65"` |
| `10` | `ECDSA_P384` | ECDSA on NIST P-384 (FIPS 186-5) | P-384 tree | none |
| `11` | `ML_DSA_65_ECDSA_P384` | Composite of ML-DSA-65 and ECDSA P-384 (RFC 10073, `id-MLDSA65-ECDSA-P384-SHA512`) | Post-quantum tree | `"ML_DSA_65_ECDSA_P384"` |
| `12` | `ML_DSA_44` | ML-DSA-44 (FIPS 204) | Post-quantum tree | `"ML-DSA-44"` |
| `13` | `ML_KEM_768_ECDH_P384` | Composite of ML-KEM-768 and ECDH P-384 (draft-ietf-lamps-pq-composite-kem, `id-MLKEM768-ECDH-P384-SHA3-256`) | Post-quantum tree | `"ML_KEM_768_ECDH_P384"` |
| `14` | `ML_DSA_65_ECDSA_P384_HASH256` | The composite of type `11`, for which Platform stores a hash of the public key | Post-quantum tree | `"ML_DSA_65_ECDSA_P384"` |

This DIP assigns no derivation to the numbers `2`, `3` and `4`.

The scheme labels of types `11`, `13` and `14` are those of this DIP, see [Key Generation](#key-generation). The others are those of the registry of SLIP-0027.

Types `5` and `9` use the same signature scheme, and so do types `11` and `14`. The key type is a level of every Platform path, so the two keys at otherwise equal paths are different keys.

### The Post-Quantum Tree

The post-quantum tree is the key tree of SLIP-0021. A node `N` is 64 bytes. From the seed `S`:

```text
master node:   m = HMAC-SHA512(Key = "Symmetric key seed", Data = S)
child node:    ChildNode(N, label) = HMAC-SHA512(Key = N[0..32], Data = 0x00 || label)
secret key:    Key(N) = N[32..64]
```

A path is the sequence of labels from the master node. Its structure follows SLIP-0027: context labels, one scheme label, key pair labels, and below them the input labels of the scheme.

* The first label of every path to a key is `"DIP-0009"`. It stands for the purpose level `9'` of DIP-9. The levels `coin_type` and feature follow it, with the values that DIP-9 registers.
* A level that takes a number is encoded as SLIP-0027 says: the decimal digits of the number in ASCII, without leading zeros, and `"0"` for zero. Numbers are below 2<sup>31</sup>.
* A level that takes an identifier, such as that of an identity, is the 32 bytes of the identifier. They are not encoded in any other way.
* Each path has one scheme label. The labels before it determine at which level it is.
* Every 64-byte string is a valid node, so derivation never fails and no number is skipped.
* There is no public derivation and no extended public key.

`N[0..32]` derives everything below a node, and `Key(N)` derives nothing. Whoever is to derive the keys below a node needs `N[0..32]` only.

### Key Generation

Let `K` be the node at the end of a path of [Post-Quantum Tree Paths](#post-quantum-tree-paths). Each **input value** of the key generation is the secret key of a child of `K`, or of a node below such a child, cut to the length given here:

| Scheme label | Input labels | Length of each | Key generation |
| ------------ | ------------ | -------------- | -------------- |
| `"ML-DSA-44"`, `"ML-DSA-65"` | `"seed"` | 32 | `ML-DSA.KeyGen_internal(ξ)` of FIPS 204, `ξ` being the value of `"seed"` |
| `"ML-KEM-768"`, `"ML-KEM-1024"` | `"d"`, `"z"` | 32 | `ML-KEM.KeyGen_internal(d, z)` of FIPS 203 |
| `"SLH-DSA-SHA2-128s"` | `"SK.seed"`, `"SK.prf"`, `"PK.seed"` | 16 | `slh_keygen_internal(SK.seed, SK.prf, PK.seed)` of FIPS 205 |
| `"ML_DSA_65_ECDSA_P384"` | `"seed"`, and `"P-384"` with a block | 32 and 72 | below |
| `"ML_KEM_768_ECDH_P384"` | `"d"`, `"z"`, and `"P-384"` with a block | 32, 32 and 72 | below |

The first three rows repeat the registry of SLIP-0027. The last two are an extension of this DIP.

**The composites.** The post-quantum half is an ML-DSA-65 or an ML-KEM-768 key pair, generated as in the first two rows from the input labels below `K`. The P-384 half needs 72 bytes, which are the secret keys of three nodes, one for each block, cut to 72 bytes:

```text
r = (Key(K / "P-384" / "0") || Key(K / "P-384" / "1") || Key(K / "P-384" / "2"))[0..72]
d = (parse(r) mod (n - 1)) + 1
```

`d` is the private key and `d·G` the public key. The reduction of `r` to `d` is the method of FIPS 186-5 appendix A.2.1, applied to 576 bits. It always gives a private key between `1` and `n - 1`.

**Private keys.** Where a wallet stores or hands over the private key of one of these types as bytes, it is the input values one after another in the order of the table, and for a composite the post-quantum half followed by `ser384(d)`:

| Key type | Private key | Bytes |
| -------- | ----------- | ----- |
| `5`, `9`, `12` | `ξ` | 32 |
| `6`, `7` | `d \|\| z` | 64 |
| `8` | `SK.seed \|\| SK.prf \|\| PK.seed` | 48 |
| `11`, `14` | `ξ \|\| ser384(d)` | 80 |
| `13` | `d \|\| z \|\| ser384(d)`, the last `d` being that of the P-384 half | 112 |

### Post-Quantum Tree Paths

`key_type` is one of `5`, `6`, `7`, `8`, `9`, `11`, `12`, `13` and `14`, and `SCHEME` is the scheme label of that key type in the table of [Key Type Level](#key-type-level).

**Identity authentication keys** ([DIP-13](dip-0013.md), sub-feature `0`):

```text
m / "DIP-0009" / coin_type / "5" / "0" / identity_index / key_type / SCHEME / key_index
```

`identity_index` and `key_index` have the meaning DIP-13 gives them.

DIP-13 names this sub-feature after authentication keys, but the path does not depend on the purpose a key is registered with. A key of type `6`, `7` or `13` signs nothing, and Dash Platform registers one for the ENCRYPTION and DECRYPTION purposes only. A wallet that derives such a key for an identity by index derives it at this path.

**Application session authentication keys** (DIP-13 sub-feature `6`):

```text
m / "DIP-0009" / coin_type / "5" / "6" / identity_id / key_type / SCHEME / request_id
```

`identity_id` and `request_id` are identifiers: that of the identity and that of the request.

**Application encryption keys** (DIP-13 sub-feature `7`):

```text
m / "DIP-0009" / coin_type / "5" / "7" / identity_id / contract_id / key_purpose / key_type / SCHEME / rotation
```

`identity_id` and `contract_id` are the identifiers of the identity and of the data contract. `key_purpose` is `1` for an ENCRYPTION key and `2` for a DECRYPTION key. `rotation` is a number that starts at `0`.

Sub-features `6` and `7` and the meaning of their levels are those proposed for DIP-13 in [dashpay/dips#191](https://github.com/dashpay/dips/pull/191). This DIP only adds the key types above to them.

**Platform payment address keys** ([DIP-17](dip-0017.md)):

```text
m / "DIP-0009" / coin_type / "17" / account / key_class / key_type / SCHEME / index
```

`account`, `key_class` and `index` have the meaning DIP-17 gives them.

This DIP defines the derivation of Platform payment keys and not their addresses. [DIP-18](dip-0018.md) encodes the hash of a compressed secp256k1 public key or of a script. It defines no encoding for a key of the post-quantum tree or of the P-384 tree. How such a key becomes a Platform address has to be defined by another DIP.

**DashPay receiving keys** ([DIP-15](dip-0015.md)):

```text
m / "DIP-0009" / coin_type / "15" / account / user_id / friend_id / SCHEME / index
```

`user_id` and `friend_id` are the identifiers of the two identities, in the order DIP-15 gives them. The user receives with these keys what the friend pays. `account` and `index` are numbers. These keys are for outputs on the Core chain and not for Platform, so the path has no key type. `SCHEME` is `"ML-DSA-65"` or `"SLH-DSA-SHA2-128s"`. [DashPay Receiving Addresses](#dashpay-receiving-addresses) defines the addresses made from these keys.

Which key types Dash Platform accepts for which purpose is a rule of Dash Platform and not of this DIP. The derivation is defined for every key type above at every path that has a key type.

The keys of payments on the Core chain that are not for DashPay have a path of their own in [dashpay/dips#202](https://github.com/dashpay/dips/pull/202), under feature `64`.

### DashPay Receiving Addresses

The post-quantum tree has no extended public key to give to a contact. A user gives a contact addresses instead. Each address is an output `OP_2 <root>` on the Core chain, as [dashpay/dips#202](https://github.com/dashpay/dips/pull/202) specifies. That proposal is a draft. This section follows it at commit `dc0f873`.

The address at index `i` commits to two keys of the [DashPay path](#post-quantum-tree-paths). Both have the same `account`, `user_id`, `friend_id` and `index = i`:

* the key with the scheme label `"ML-DSA-65"`, which is the one the user spends with, and
* the key with the scheme label `"SLH-DSA-SHA2-128s"`, a fallback for when the user no longer relies on ML-DSA.

Each key has a leaf script of its own, and the two leaves form one tree:

```text
script_5 = 0x4d 0xa0 0x07 || ML-DSA-65 public key (1952 bytes) || 0xbc
script_8 = 0x20 || SLH-DSA-SHA2-128s public key (32 bytes) || 0xbe
root     = branch_hash(leaf_hash(script_5), leaf_hash(script_8))
```

`leaf_hash`, with leaf version `0xd0`, and `branch_hash` are those of dashpay/dips#202. `branch_hash` sorts its two inputs, so the order of the leaves does not matter.

The keys of this path MUST NOT be used in an address of another form, such as one with a single leaf. The path has no level that names the form, so another form needs a path of its own.

**Addresses of a contact request.** From protocol version 16 of Dash Platform, a `privateContactRequestV2` document carries 16 roots in its `addressRoots` field. The top four bits of its `accountReference` are its version `v`, from 0 to 15. The request carries the roots at the indexes `16·v` to `16·v + 15`, in ascending order:

| Request to one contact | `v` | Indexes |
| ---------------------- | --- | ------- |
| first | 0 | 0 to 15 |
| second | 1 | 16 to 31 |
| sixteenth | 15 | 240 to 255 |

A wallet restored from the mnemonic therefore derives the same roots from the account number, the two identifiers and the version, and has to store nothing else. How `accountReference` is computed is defined by Dash Platform (proposed in [dashpay/platform#7788](https://github.com/dashpay/platform/pull/7788)) and not by this DIP. It depends on the roots, so a wallet derives the roots first.

**Paying a contact.** Of the requests of this type that one user sent to one contact, the contact pays to the latest, in the order Dash Platform stores them. A later request replaces the earlier one without asking the contact again, so the advice of DIP-15 for a further `contactRequest` from the same identity does not apply here. Within a request, the contact pays to the root with the lowest index that it has seen no payment to. Once all 16 have been paid, it picks one of them uniformly at random for each payment.

The user watches all 16 roots of a request, and SHOULD keep watching those of its earlier requests, because the contact may pay before it has read the latest one. What follows the sixteenth request to one contact is not defined yet. Nor does this DIP define how such a request ranks against a `contactRequest` of DIP-15 from the same user.

**Before activation.** The Core chain does not enforce the rules of these outputs before the deployment of dashpay/dips#202 is active, and until then anyone can spend one. A wallet MUST NOT pay to such an address before that. A root of 32 zero bytes is no address. Requests made by development versions carry such roots, and a wallet MUST NOT pay to them at any time.

### The P-384 Tree

The P-384 tree is BIP32 on the curve NIST P-384. An extended private key is a pair `(k, c)` of a private key `k`, with `1 ≤ k ≤ n - 1`, and a 32-byte chain code `c`. An extended public key is the pair `(K, c)` with `K = k·G`.

Each derivation step uses 104 bytes of hash output, taken from two HMAC-SHA512 calls that differ in a final counter byte:

```text
wide(Key, D):
    I = HMAC-SHA512(Key, D || 0x01) || HMAC-SHA512(Key, D || 0x02)
    s = (parse(I[0..72]) mod (n - 1)) + 1
    c = I[72..104]
    return (s, c)
```

`s` is always between `1` and `n - 1`. The last 24 bytes of `I` are not used.

**Master key.** From the seed `S`:

```text
(k, c) = wide(Key = "Dash P-384 seed", D = S)
```

**Private parent key to private child key.** From the parent `(k_par, c_par)`, with `K_par = k_par·G`:

```text
Non-hardened 32-bit level i:    D = serP(K_par) || ser32(i)
Hardened 32-bit level i':       D = 0x00 || ser384(k_par) || ser32(i + 2^31)
Non-hardened 256-bit level i:   D = serP(K_par) || ser256(i)
Hardened 256-bit level i':      D = 0x00 || ser384(k_par) || ser256(i)

(t, c_i) = wide(Key = c_par, D)
k_i      = (k_par + t) mod n
```

**Public parent key to public child key.** From the parent `(K_par, c_par)`, for a non-hardened child only:

```text
Non-hardened 32-bit level i:    D = serP(K_par) || ser32(i)
Non-hardened 256-bit level i:   D = serP(K_par) || ser256(i)

(t, c_i) = wide(Key = c_par, D)
K_i      = K_par + t·G
```

The rules are:

* Public derivation of a hardened child is not possible and MUST fail.
* For a non-hardened child, private and public derivation give the same key: `K_i = k_i·G`.
* Derivation fails if `k_i` is zero, which is the same event as `K_i` being the point at infinity. The chance is about 2<sup>-384</sup>. An implementation MUST return an error in this case. This DIP defines no rule to move on to the next index.
* The case `I_L ≥ n` of BIP32 cannot happen, because `t` is always between `1` and `n - 1`.
* A 256-bit level is always hashed as 32 bytes, and the compatibility mode of DIP-14 does not apply.

This DIP defines no serialized form of an extended P-384 key: no version bytes, depth, parent fingerprint or child number. A later DIP has to define one before extended P-384 keys can be exchanged between applications.

### P-384 Tree Paths

The key type level of these paths is `10'`.

**Identity authentication keys** ([DIP-13](dip-0013.md), sub-feature `0'`):

```text
m / 9' / coin_type' / 5' / 0' / 10' / identity_index' / key_index'
```

Every level is hardened, as in DIP-13. This DIP defines no P-384 path for the sub-features `6'` and `7'`.

**Platform payment address keys** ([DIP-17](dip-0017.md)):

```text
m / 9' / coin_type' / 17' / account' / key_class' / 10' / index
```

`index` is a non-hardened 32-bit level, as in DIP-17. The extended public key at `m / 9' / coin_type' / 17' / account' / key_class' / 10'` derives the public keys of all P-384 payment keys of the account and key class. It derives no secp256k1 key and no key of the post-quantum tree. As for that tree, the address encoding of these keys is not defined here.

**DashPay incoming funds** ([DIP-15](dip-0015.md)):

```text
m / 9' / coin_type' / 15' / account' / 10' / user_id / friend_id / index
```

`user_id` and `friend_id` are non-hardened 256-bit levels: the 32-byte identifiers of the two identities, in the order DIP-15 gives them. `index` is a non-hardened 32-bit level. The extended public key at `.../user_id/friend_id` is the one a contact would receive, and it derives the public keys of the payment addresses. This path differs from the secp256k1 path of DIP-15 in the key type level `10'` after `account'`.

This DashPay path of the P-384 tree cannot be used in contact requests yet. The `encryptedPublicKey` field of the DIP-15 `contactRequest` document is fixed at 96 bytes: a 16-byte initialization vector and 80 bytes of ciphertext, which hold a 4-byte parent fingerprint, a 32-byte chain code and a 33-byte secp256k1 public key. A P-384 public key is 49 bytes, so the chain code and public key alone are 81 bytes, and encrypted in the same way they need 112 bytes. P-384 contact requests need a change to the DashPay data contract and a serialized form of the extended public key. This DIP defines neither.

This DIP also does not define which addresses are made from the keys of the DashPay path. The secp256k1 keys of DIP-15 receive funds on the Core chain. Dash Core verifies no P-384 signatures, so a P-384 key cannot receive Core chain funds unless Dash Core adds that support. A Platform address for a P-384 key needs an address encoding, which is not defined either, as noted above.

### Wallet Behavior

* Both trees start from the BIP39 seed `S`. A wallet without the seed, such as one that holds only a BIP32 extended private key or only BIP32 extended public keys, cannot compute the master node of the post-quantum tree or the master key of the P-384 tree. It MUST report that it cannot derive these keys, unless it holds a node or an extended key above them, and it MUST NOT substitute another derivation, such as one that starts from a BIP32 key.
* A wallet that holds an extended P-384 public key MAY derive the public keys of its non-hardened children, as [The P-384 Tree](#the-p-384-tree) defines. It needs no seed for that.
* A wallet MUST derive a key of the types in this DIP only at the paths of this DIP when the key is meant to be recovered from the mnemonic.
* A wallet that holds the first half `N[0..32]` of a node of the post-quantum tree MAY derive every key below that node. It needs no seed for that.
* A watch-only wallet cannot derive any key of the post-quantum tree, public or private. Of the keys in this DIP it can derive only P-384 public keys below an extended P-384 public key it was given.
* A wallet MUST NOT use the input values of one key type for a key of another type, and MUST NOT use either half of a composite key as a key of its own.
* Hardware wallets SHOULD show the tree and the key type next to the path, because a path alone does not name a key.

## Rationale

* **SLIP-0027 and no tree of our own.** An earlier draft of this DIP had a hardened tree with its own master HMAC key `"PQ seed"` and expanded keys with HKDF under Dash labels. It had no advantage in security that would outweigh a derivation that no other wallet has. With SLIP-0027, hardware wallets and wallets for several coins can use one derivation.
* **`"DIP-0009"` as the first label.** SLIP-0021 asks for a label that identifies the application. DIP-9 registers the features whose numbers follow.
* **Scheme labels from the registry.** They are the names of the standards and give each parameter set its own keys.
* **Labels of this DIP for the composites.** SLIP-0027 asks that a hybrid scheme with its own key generation gets a scheme label of its own, and lists none yet. The labels here are the names of the Platform key types, which no standard uses, so a later entry of the registry cannot give the same label another meaning. RFC 10073 and draft-ietf-lamps-pq-composite-kem, each in section 3.1, forbid reusing the key of a composite half in another key. A scheme label of its own ensures it.
* **Blocks for the P-384 half.** SLIP-0027 foresees for longer input values that the secret keys of numbered blocks are concatenated and cut. This DIP does that.
* **The scheme label above the last number.** SLIP-0027 recommends this place: a wallet derives the node of the scheme once and then one node for each key. An identity, an application or an account lies above it, so that one node gives its keys of every scheme.
* **A key type level besides the scheme label.** Types 5 and 9 differ only in how Platform stores the public key, and so do types 11 and 14. A level of its own keeps an identity from registering one key under both types by accident, and a new Platform key type needs no new assignment.
* **P-384 in its own tree.** ECDSA on P-384 allows public derivation. Watch-only wallets and DashPay contacts depend on it, so type 10 does not use the post-quantum tree. SLIP-0010 does not define P-384, and SLIP-0027 is for keys without public derivation, so this DIP does.
* **The composites in the post-quantum tree.** Their ML-DSA-65 or ML-KEM-768 half cannot be derived publicly, so the whole key cannot be either.
* **104 bytes for each P-384 step.** A private key on P-384 needs more than the 256 bits that `I_L` of BIP32 holds. A 256-bit value would confine the master key to a range of 2<sup>256</sup> values, where generic methods for a discrete logarithm in a known range need about 2<sup>128</sup> group operations, below the strength of the curve. Two HMAC-SHA512 outputs give 72 bytes for the private key and 32 for the chain code.
* **72 bytes for a P-384 private key.** FIPS 186-5 appendix A.2.1 reduces a value that is 64 bits longer than the order, which is 448 bits (56 bytes) for P-384. This DIP reduces 576 bits (72 bytes) with the same formula. The bias of the result is below 2<sup>-192</sup> where 448 bits would leave it below 2<sup>-64</sup>. The same reduction is used for the master key, for every child step and for the P-384 half of each composite.
* **No invalid index in the P-384 tree.** The value added to the parent key is reduced into the range `1` to `n - 1`, so the only failure is a zero sum.
* **256-bit levels of the P-384 tree hashed whole.** A level is a 256-bit level because its path says so, not because of its value. The input lengths differ, so a 256-bit child can never equal a 32-bit child of the same parent. The identifiers used at these levels are 32-byte hashes.
* **Two keys in a DashPay address.** A contact keeps the addresses it was given, and a request cannot be changed or deleted. A fallback key cannot be added to an address later, so each address has one from the start. It costs the payer nothing: the output is the same 32 bytes.
* **Indexes from the version of the request.** The version is already in the request, so a wallet needs no counter of its own, and two requests to one contact never carry the same address.

## Backwards Compatibility

* The BIP32 tree and every existing path stay as they are: BIP44 funds, masternode keys, CoinJoin, the ECDSA and BLS identity keys of DIP-13, the DashPay paths of DIP-15 and the secp256k1 Platform payment path of DIP-17. Their test vectors do not change.
* The key type levels `0'` and `1'` of DIP-13 keep their meaning and their derivation.
* Development versions of Dash Platform derive the keys of types 5 to 9 and 11 to 14, and the DashPay receiving keys, in the hardened tree of earlier drafts of this DIP. Keys from that tree are not the keys of this DIP. A wallet that is restored from its mnemonic does not find them again. No stable release of Dash Platform had them. The keys of type 10 are the same as before.
* No DIP-9 feature index is added. The new paths live under the features `5'`, `15'` and `17'`.
* Existing mnemonics stay valid. A wallet adds the new keys without any migration.
* A wallet that does not implement this DIP never derives these keys. When it restores a mnemonic, it sees keys of these types on an identity as keys it does not hold.
* This DIP changes no consensus rule of Dash Core or Dash Platform.

## Reference Implementation

The `key-wallet` crate of [dashpay/rust-dashcore](https://github.com/dashpay/rust-dashcore) implements the P-384 tree (`key-wallet/src/derivation_p384.rs`), its paths (`P384KeyPath` in `key-wallet/src/dip9.rs`), the reduction of 72 bytes to a P-384 private key (`crypto/src/ecdsa_p384.rs`) and the leaf scripts of DashPay addresses. Its tests pin the P-384 vectors below.

Its post-quantum tree (`key-wallet/src/derivation_hardened.rs`) still follows the earlier drafts of this DIP and has to be changed.

## Security Considerations

* **One seed.** Every key of the three trees derives from the mnemonic. Whoever learns the mnemonic learns all of them. A derived key is no stronger than the seed: a 12-word BIP39 mnemonic carries 128 bits of entropy and a 24-word mnemonic 256 bits, whatever the parameter set of the derived key.
* **Separation between trees and keys.** The derivation is built from PBKDF2 and HMAC-SHA512. As long as these behave as pseudorandom functions, a private key of one tree reveals nothing about the seed or about the keys of another tree, and the input values of one key reveal nothing about the nodes above it or about other keys.
* **Nodes.** The first half of a node of the post-quantum tree derives every key below it. It needs the same protection as all those private keys and SHOULD NOT leave the wallet.
* **No extended public keys in the post-quantum tree.** Every public key of the tree is computed from its private key. A device that should only watch balances cannot be given less than a secret node, so it has to be given the public keys or addresses themselves.
* **Public derivation in the P-384 tree.** As in BIP32, an extended public key together with the private key of one of its non-hardened children reveals the private key of the parent. The exposure stops at the nearest hardened level above. For Platform addresses that is the key at `.../key_class'/10'`, so one account and key class. For DashPay the levels `user_id` and `friend_id` are not hardened: an attacker who also holds the extended public keys of those levels reaches the key at `.../account'/10'`, which covers every relationship of the account.
* **Composite keys.** RFC 10073 and draft-ietf-lamps-pq-composite-kem require that the component keys of a composite key are used in no other key. The separate labels meet this for keys derived under this DIP. A wallet MUST NOT import a derived half as a standalone key.
* **Side channels.** The reduction to a P-384 private key and the addition of private keys handle secrets and SHOULD run in constant time. Seeds, nodes, chain codes and input values SHOULD be erased from memory after use.
* **Path confusion.** A path names a key only together with its tree. Signing devices SHOULD show both.

## Privacy Considerations

* An extended P-384 public key lets its holder derive every address below it and link them to each other. Wallets SHOULD share one only where that is intended, as for a DashPay contact.
* Keys of the post-quantum tree cannot be linked to each other through the derivation. Their public keys are linked by how they are used on Dash Platform, for example by being registered on one identity.
* A contact that is given DashPay addresses of the post-quantum tree learns those addresses only. Unlike an extended public key, they do not let it derive or link any other address of the user.
* The advice of DIP-17 against reusing addresses applies to Platform addresses of every key type.

## Test Vectors

Mnemonic (test only): `abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about`  
Passphrase: empty  
Seed `S`: `5eb00bbddcf069084889a8ab9155568165f5c453ccb85e70811aaed6f6da5fc19a5ac40b389cd370d086206dec8aa6c43daea6690f20ad3d8d48b2d2ce9e38e4`

All values are lowercase hexadecimal. `0x11..11` in a path stands for 32 bytes of `0x11`, `0x22..22` for 32 bytes of `0x22` and `0x33..33` for 32 bytes of `0x33`.

### Post-Quantum Tree Vectors

The post-quantum vectors were computed from this specification with Python's standard library, and the public keys with OpenSSL 3.5. The same program reproduces the input values and public key hashes of all ML-DSA, ML-KEM and SLH-DSA vectors of SLIP-0027. A second implementation, written from the text alone in another language with other libraries, gives the same values for all vectors of this DIP.

The nodes of the path of vector 1, with the node that holds its input value:

```text
m
  N[0..32]  = 26408d122d9d019869f4ef483d1e4d85654ccaf5864008e07e9566bff3f667c7
  N[32..64] = c375d231c07e3758c13e7b1f823798b2c60648d34e91377c0152cf48b84b4f60
m/"DIP-0009"
  N[0..32]  = d143727b862a679b60087004058c378cf77d8de8038c303f3652c40bae8e0d6d
  N[32..64] = cee0def773cb74f114d1bcdf3a82c5ee9c4a0b69fd2ad469ae36f03417b9004e
m/"DIP-0009"/"5"
  N[0..32]  = 819d566c61e3543133c67eadfb180a1a968e07202bad3214442698e7f1f1a237
  N[32..64] = 759970ec42eff93fef37f84418b26b277389d55495e8788548f051024190d1a2
m/"DIP-0009"/"5"/"5"
  N[0..32]  = 85236f290f57cbdfe82ef1461666c2d17e26d65e4caeade3af992f00d39db0af
  N[32..64] = 92650607e027933a7bee2f69da24d215c1be7629b4fadf08caa48ea038d49004
m/"DIP-0009"/"5"/"5"/"0"
  N[0..32]  = 9ef3a672c4bea79f1f7f01a2cf3419b9d0154ccc49f801d861fec05294236687
  N[32..64] = 3bc401785216c222a48d899da1b1e451f540e47494ba49aa51688e0f91427932
m/"DIP-0009"/"5"/"5"/"0"/"0"
  N[0..32]  = f1ad461443765729221913ef677b07d02cd0336aa070745f696252d34092a327
  N[32..64] = 54bc1f50ae1e71d523d86ed41814187b0e953225683b07e9abb7bcd0f1970e4c
m/"DIP-0009"/"5"/"5"/"0"/"0"/"5"
  N[0..32]  = 2151153a55da203d16a67ecdd95a41a2ba456b28da02a6886de3e03e47757478
  N[32..64] = 39b6be1aca868f8aac09da7bab768c9d0ba9f3e7a0538ed84944ca33008299c7
m/"DIP-0009"/"5"/"5"/"0"/"0"/"5"/"ML-DSA-65"
  N[0..32]  = f13e60f93edd6f930eaaef2c5986ed7b6aa880fcb333d6548826941edce4ac96
  N[32..64] = fd7d63dcf7b541a81d32de85c53d258c4080553074663a1ec44ae335e2c93c6f
m/"DIP-0009"/"5"/"5"/"0"/"0"/"5"/"ML-DSA-65"/"0"
  N[0..32]  = 9a276d02c8fa9fd9d8b99a2151d32c343cff175788fe4d5b1296bb12479e3952
  N[32..64] = 9dd79d39e9883460038faa5578f6c16bce8224a78bf2beca4908f7cec1f70290
m/"DIP-0009"/"5"/"5"/"0"/"0"/"5"/"ML-DSA-65"/"0"/"seed"
  N[0..32]  = ec84355967062e05cd76703b9f1f33f458dfdba33a25081a7c4841b9d4b8f697
  N[32..64] = bfd9cd38982f9242e8f64d67986a78122e6c15f15e36f687558a7d21ca415233
```

In the vectors below, the private key has the form of [Key Generation](#key-generation). The public key that is hashed is:

* for types 5 and 9, the 1,952-byte encoded ML-DSA-65 public key;
* for type 8, the 32-byte SLH-DSA-SHA2-128s public key;
* for types 6 and 7, the 1,184-byte ML-KEM-768 or the 1,568-byte ML-KEM-1024 encapsulation key;
* for types 11 and 14, the 1,952-byte ML-DSA-65 public key followed by `serP` of the P-384 public key;
* for type 12, the 1,312-byte encoded ML-DSA-44 public key;
* for type 13, the 1,184-byte ML-KEM-768 encapsulation key followed by `serP` of the P-384 public key.

In the application paths, `0x11..11` is the identity identifier, `0x22..22` the request identifier and `0x33..33` the contract identifier. In the DashPay paths, `0x11..11` is the user identifier and `0x22..22` the friend identifier. Vector 25 has identifiers of different bytes, written in full, which shows their byte order.

#### Post-quantum vector 1: Identity authentication, ML-DSA-65, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"0"/"0"/"5"/"ML-DSA-65"/"0"
key type            = 5 (ML_DSA_65)
private key         = bfd9cd38982f9242e8f64d67986a78122e6c15f15e36f687558a7d21ca415233
SHA-256(public key) = 5a99ec11d93be03616b20e3afd8f3f2cfadedc5f1c5da9d5e84300c3203ba39b
```

#### Post-quantum vector 2: Identity authentication, SLH-DSA-SHA2-128s, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"0"/"0"/"8"/"SLH-DSA-SHA2-128s"/"0"
key type            = 8 (SLH_DSA_SHA2_128S)
private key         = 11c8bd981d08b1358b17c4ea4299d8862e08dda62657749c70eb74eabe5bf61a6393ca27d2f87f09726528736f360000
SHA-256(public key) = c6a520c77774a9b8ffc084bbaea68971b0b204dd7c2ec840985456556a7c2bb6
```

#### Post-quantum vector 3: Identity authentication, hashed ML-DSA-65, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"0"/"0"/"9"/"ML-DSA-65"/"0"
key type            = 9 (ML_DSA_65_HASH256)
private key         = 63c12ad48e1d7608dd8a5b47a5d726e7ccb0f3476943bb8929fe338076afd6d3
SHA-256(public key) = e4e1a1d1eddc0ba95f6fb918a46727953afa8bc6a13b2af32b7aca843384b787
```

#### Post-quantum vector 4: Identity authentication, ML-DSA-65, testnet, identity 1, key 2

```text
path                = m/"DIP-0009"/"1"/"5"/"0"/"1"/"5"/"ML-DSA-65"/"2"
key type            = 5 (ML_DSA_65)
private key         = 9a5ef8e21b054ca33bca80ef8e32294cf799daf5a4455eb477f42456ccc73459
SHA-256(public key) = e2ce2a865409f556a610eae7e262837e072160149358f8fbf39d4e43eef4636c
```

#### Post-quantum vector 5: Application session, ML-DSA-65, testnet

```text
path                = m/"DIP-0009"/"1"/"5"/"6"/0x11..11/"5"/"ML-DSA-65"/0x22..22
key type            = 5 (ML_DSA_65)
private key         = 29d2625d500c6ba29b14a98007c0cbe63218eef9b56f6f4c71ad8e360aee92e3
SHA-256(public key) = 4c08e3fe5ff7790c2c470caa3bebf97add331e72f53b8cdebf1139ae00cab94f
```

#### Post-quantum vector 6: Application encryption, ML-DSA-65, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"7"/0x11..11/0x33..33/"1"/"5"/"ML-DSA-65"/"0"
key type            = 5 (ML_DSA_65)
private key         = 6a9e3b804145982baeaa35e383ec8b33d62a3afe228ce37979c527fe97dccaeb
SHA-256(public key) = ad195e19aabc3811d8b320d63be02e46f5a531d05b4f3a46a43e994b95002bbc
```

#### Post-quantum vector 7: Platform payment, ML-DSA-65, mainnet

```text
path                = m/"DIP-0009"/"5"/"17"/"0"/"0"/"5"/"ML-DSA-65"/"0"
key type            = 5 (ML_DSA_65)
private key         = 12936ec8a46c58f6c7a5932cb8942cf75141f069a546777f693a20ec9b64574e
SHA-256(public key) = 0c5c5a5b80f044877f10deb80fe430d79dbbfcdf9ff2b53ee9901bfff7449c32
```

#### Post-quantum vector 8: Platform payment, SLH-DSA-SHA2-128s, testnet, index 3

```text
path                = m/"DIP-0009"/"1"/"17"/"0"/"0"/"8"/"SLH-DSA-SHA2-128s"/"3"
key type            = 8 (SLH_DSA_SHA2_128S)
private key         = eb9b5c54623c2a4a3677a852073367ab76ec324fa22084bad986142adcf60eb1b1e40c243b8d244711fd61b2ab0c11a8
SHA-256(public key) = fa03c6afd546dd30c5d03d2557e0cefbe55c1571200275d6d291fd2646673b29
```

#### Post-quantum vector 9: Identity authentication, ML-DSA-65 with ECDSA P-384, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"0"/"0"/"11"/"ML_DSA_65_ECDSA_P384"/"0"
key type            = 11 (ML_DSA_65_ECDSA_P384)
private key         = 45465a11f53589f5a40c063eb1bb6b549112b9a04e2ae5c19240f539641dee00a8c4a4928791b4d03dbec73b339d3e9f3731011db18751baa241801882fd88d14d5d5fc797e679d45a4e573a12d45368
SHA-256(public key) = 55d4b2fc3378fa00f52814dc355c832c483bf55b12d5b2e0fa19fef4dcbfafd2
```

#### Post-quantum vector 10: Application encryption, ML-KEM-768, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"7"/0x11..11/0x33..33/"1"/"6"/"ML-KEM-768"/"0"
key type            = 6 (ML_KEM_768)
private key         = 8375654c63b891f7f3fafcf863b144a493491563514be4bb7b1c8cb22541698db6437a9adba62d75543cd873bbeaf77aae6a7e6f1f04a359483983ad987c9144
SHA-256(public key) = 6241d1b5818d6f519f3405f0c10f7ec6dc4bd75bd711a31954b4895d951433eb
```

#### Post-quantum vector 11: Application decryption, ML-KEM-1024, testnet, rotation 1

```text
path                = m/"DIP-0009"/"1"/"5"/"7"/0x11..11/0x33..33/"2"/"7"/"ML-KEM-1024"/"1"
key type            = 7 (ML_KEM_1024)
private key         = 5ce0f706e3bb5a57f0da22c390a734f086242ef27f5e4b0203e88fb98045e4f79fab4a77786893f33064d6ba1443e9f68b2e22975ff7bfa63799bc7fee99822e
SHA-256(public key) = be105479f831ba1a0bc8ec33a8faf89409a14912b33d8d934f9a5935f27f6c3a
```

#### Post-quantum vector 12: Platform payment, ML-DSA-65 with ECDSA P-384, mainnet

```text
path                = m/"DIP-0009"/"5"/"17"/"0"/"0"/"11"/"ML_DSA_65_ECDSA_P384"/"0"
key type            = 11 (ML_DSA_65_ECDSA_P384)
private key         = 00d2aef185bf24a56c7aa031c15e44e4c3df1ed167dd782fcbd39fd48c66562ea87ea5761a0c126eefc28f75f581feca7bbc990ddc75b58d89923ed615f41702c17d81ec9054fc51a5ce3124745f2afb
SHA-256(public key) = 7aa29c8ccc971e2e6d532b69d428351b9460ffcf4c0b91abd1a712e4ce523053
```

#### Post-quantum vector 13: Identity authentication, ML-DSA-44, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"0"/"0"/"12"/"ML-DSA-44"/"0"
key type            = 12 (ML_DSA_44)
private key         = 021e922a02c712e9ab80f8f5c1170934f184b162231c6be38c8d6abe6be8719b
SHA-256(public key) = 97c7e3ab61b58a11ccd5d948263bdc2dfd0e286cadedd3063854c1cf60d49c3e
```

#### Post-quantum vector 14: Platform payment, ML-DSA-44, testnet, index 2

```text
path                = m/"DIP-0009"/"1"/"17"/"0"/"0"/"12"/"ML-DSA-44"/"2"
key type            = 12 (ML_DSA_44)
private key         = fb737d30a1d0328989d31ef76cdec65d1864be98d3ae44724e319d01b7a28dca
SHA-256(public key) = 1c85cf439f71da06079b6718568c73713c91d6fec4b4d6164b23d85451ea0b10
```

#### Post-quantum vector 15: Identity authentication path, ML-KEM-768, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"0"/"0"/"6"/"ML-KEM-768"/"0"
key type            = 6 (ML_KEM_768)
private key         = dea6bfa5a8da66567746d66c8a748539b4d96639ee0bc78282145791d26e24dba9f1840449151ea455909c28e482d8c1cd477790c6810d1ab1f72efc952ef355
SHA-256(public key) = 92c7b43a76d0277437fc664e577e7ddbbaa13beee3af4ae565019b655236cf3d
```

#### Post-quantum vector 16: Identity authentication path, ML-KEM-1024, testnet, identity 1, key 2

```text
path                = m/"DIP-0009"/"1"/"5"/"0"/"1"/"7"/"ML-KEM-1024"/"2"
key type            = 7 (ML_KEM_1024)
private key         = 40dea7f45dad4e001025e274eb05fe20569c40f82568ddb6d80ecb940899f05769764dd61e46c6b884a055f94c02e95adf56967e368777da7a1e914d832bc933
SHA-256(public key) = 0bfb4b51adc423ed4883fc473f82b90c606ef32326405eef2f6d3fd80899dd95
```

#### Post-quantum vector 17: DashPay receiving key, ML-DSA-65, mainnet

```text
path                = m/"DIP-0009"/"5"/"15"/"0"/0x11..11/0x22..22/"ML-DSA-65"/"0"
private key         = e28eac89bc40ae399578d233028def81377c8eb30716e0eb4da73f8ca81a0b39
SHA-256(public key) = e827ad1d0c2839bca80879de0f5a5c40010b052dc88248f85d2c61c42f232457
```

#### Post-quantum vector 18: DashPay receiving key, ML-DSA-65, testnet, account 3, index 17

```text
path                = m/"DIP-0009"/"1"/"15"/"3"/0x11..11/0x22..22/"ML-DSA-65"/"17"
private key         = 8dc40d5e913f87f5e62a1371cec74db570a592c70fdc8cb4dc7ed6ee443d210c
SHA-256(public key) = 17ca70b96f16c2792545e97b3426817905808bc0271b88afa7225aaaaa4a440e
```

#### Post-quantum vector 19: DashPay receiving key, SLH-DSA-SHA2-128s, mainnet

```text
path                = m/"DIP-0009"/"5"/"15"/"0"/0x11..11/0x22..22/"SLH-DSA-SHA2-128s"/"0"
private key         = dd78cda857cfe9564b5fa13f64c8d4958b0685a81f62fbad142791c642d75fadb74d8fbe766351cb1f3ef4eeb40deace
SHA-256(public key) = 9856badd37f91f9ddfeec8f8d8759fa434f06a316f24ebf2e3d113285419854a
```

#### Post-quantum vector 20: DashPay receiving key, SLH-DSA-SHA2-128s, testnet, account 3, index 17

```text
path                = m/"DIP-0009"/"1"/"15"/"3"/0x11..11/0x22..22/"SLH-DSA-SHA2-128s"/"17"
private key         = d3175d0bb7b4e409cf1ea40d389fd3b3b7d875d2562e8bcae316f9ef6132c62af70c7f56fc30cc71ebe72e24cf5c511c
SHA-256(public key) = c01c5044d57abbffe4de931a9a2b8b3a163e24589f01bb18d209dc2001fbe612
```

#### Post-quantum vector 21: Identity authentication, hashed ML-DSA-65 with ECDSA P-384, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"0"/"0"/"14"/"ML_DSA_65_ECDSA_P384"/"0"
key type            = 14 (ML_DSA_65_ECDSA_P384_HASH256)
private key         = ed903123ba8070098c64050ee9c4b2a27430f33a7f77cbfbc62b7ba708ffd489f10479cd75b026d038bac988d3f0ef0f36fc0d39eb6bd8e9331123eaaa1cdec4dc085573e1a321cf29537239942e67b7
SHA-256(public key) = 83bb742b9dfc815a77a2bb5a15a88414a649eb2012ae3ea35115d372ac0ea5c5
```

#### Post-quantum vector 22: Identity authentication path, ML-KEM-768 with ECDH P-384, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"0"/"0"/"13"/"ML_KEM_768_ECDH_P384"/"0"
key type            = 13 (ML_KEM_768_ECDH_P384)
private key         = 7c30633a1a285ca9003cd188b976cf5d6c2d2c54fcc52a1eca6775caff6228bb6ec457adac9e4c5fc2eaf8fd24aefa86ea439454a843dd6415239dff6ba511254c2bbf972bc8544243e82f998a43aa6738d32a3812cc60de50b8b1f1e828d072ffb7679e97a5a490d3755b471cf4abb8
SHA-256(public key) = 809a41b51c22f621cea6e6ba9a7ea74319acf9c2f3e7e0061113cc2ed4c6b5d7
```

#### Post-quantum vector 23: Application encryption, ML-KEM-768 with ECDH P-384, mainnet

```text
path                = m/"DIP-0009"/"5"/"5"/"7"/0x11..11/0x33..33/"1"/"13"/"ML_KEM_768_ECDH_P384"/"0"
key type            = 13 (ML_KEM_768_ECDH_P384)
private key         = d8b357bc4543143bc997ed6616ea4eda7284bb8357fced2c2692acc205406bda8c139bfeac5e81863018046d1d74501c365a4f83fd6d5e6d84809116c61499b8465799fc76667fe60f50a1005e2687adef3b165d3ffc5b292dc555d55a9214e2a28fb0089704a90276bde9b93a5493a6
SHA-256(public key) = d9140ed4dfd4202dfbe10bd4530fde7be4ce81891c299d1dd6445b65debb3e80
```

#### Post-quantum vector 24: Application decryption, ML-KEM-768 with ECDH P-384, testnet, rotation 1

```text
path                = m/"DIP-0009"/"1"/"5"/"7"/0x11..11/0x33..33/"2"/"13"/"ML_KEM_768_ECDH_P384"/"1"
key type            = 13 (ML_KEM_768_ECDH_P384)
private key         = ac76713cadcf6951d62302efdf6fd39380c9e5ac02655b23a4efd5aa0a6debd230a020815de8b24d731986ed4aec907daad5fe5086a477e18d0ce3932325dedc60266b8584fc3f7ce96f848d35bd049b4b1df1e52e2c322da67abd9410a05872391f938dd99baf66d712eabcad9f4cc3
SHA-256(public key) = 7e9ee691135e3d423f02ad3ee0fae8b3b622ef82b1b672c7cb349ea5358516ac
```

#### Post-quantum vector 25: Application session, ML-DSA-65, mainnet, with identifiers of different bytes

```text
path                = m/"DIP-0009"/"5"/"5"/"6"/0x000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f/"5"/"ML-DSA-65"/0x202122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f
key type            = 5 (ML_DSA_65)
private key         = 9a80a44226e2199ec60e8f949cfb646d50e3ae720c1be63531e86cd8cd698b5f
SHA-256(public key) = 27f281e9bf2e9440659dec44e5af24b31e4a3b736f6ff0ce9a4577ddfb4f7463
```

### DashPay Address Vectors

These roots were computed in the same way as the vectors above.

#### DashPay address 1: mainnet, account 0, index 0 (post-quantum vectors 17 and 19)

```text
leaf_hash(script_5) = dacd7f418fa60eb4151ae4bc13b440b1b51e28fd9dfae166ea731f5bec1c5647
leaf_hash(script_8) = 9ea8d7cfda0bd98440795b88f9878a80552ca9dc9de0125306c69b2931190f7c
root                = fa9b590e636498ace2073ec7c3c227c849c07257f5a86be726c519a9ce26e372
```

#### DashPay address 2: testnet, account 3, index 17 (post-quantum vectors 18 and 20)

```text
leaf_hash(script_5) = 9c2a10980acd18db3c3f0452668dde7ab9fff17286e1297f71f7f1ed668216b2
leaf_hash(script_8) = 8dee53c29c5691d48c4a2d8e13c81b00cd3a091d04633ce92d0f7f12c45b1175
root                = 7d19a08b5fa20a8383d65b4c5323addb766e211d96d76fd234c640d6c38fe7ef
```

#### DashPay address 3: mainnet, account 0, index 255, the last one of the sixteenth request

```text
leaf_hash(script_5) = e93a0dc257b23adc77b2d8fb8e285faa1c1da7e77942dbb54e8b6ef1f07ae4c1
leaf_hash(script_8) = bd3075e700076c02e1b5c5e791e975c5b9d3fd8ff8dddcf327069ac9684e1a9d
root                = ac6e77f2e83106d6366efca76c983e250d5c4aca0c45a872dcf865e1dbba8f20
```

#### DashPay address 4: mainnet, account 0, index 0, user `0x22..22` and friend `0x11..11`

```text
leaf_hash(script_5) = 1bd982d707975d6f47e438cdd566587fcc810e6731e2514925afa43dc21aeac8
leaf_hash(script_8) = b37963f1efa2152dc48a4e888751c53c0a03b896f4caaebdd31a383fc13658f9
root                = be91a8f6f61d7c0d98b343e9c76fbe186752e68cf9a0b246f2886278c6869835
```

#### The addresses of two contact requests, mainnet, account 0

`addressRoots` is the 16 roots one after another, 512 bytes.

```text
version 0, indexes 0 to 15
first root            = fa9b590e636498ace2073ec7c3c227c849c07257f5a86be726c519a9ce26e372
last root             = c5780bf1215e300c16cf52ddb255e59c23b2a4e1af54d42c003a73883a4ad13f
SHA-256(addressRoots) = 2a63dde9397b36d449de14b96d03fbe03e3acca0c38df6e5142b01fb8c94ba55

version 1, indexes 16 to 31
first root            = 026ba90994d280f30268231d1081dbbca8ae4112ac435aa47727c48dfab5d700
last root             = dafb9bd9b8464433f38369c29e992f47b81f272c8c61b512a45394dfc6c1b1b2
SHA-256(addressRoots) = 4892ed16ffd88ce8428c4bb1dc89480d6cba1a26f145aef3b2bdb2c51e0378e3
```

### P-384 Tree Vectors

Master key:

```text
k = 664d86b023dd98065ef874775ae86ae39a8c1d8d834060ab537518d3b9a24704dae285e517a0cec514fdfae324599083
c = cdfbf7de3cd8089d1a860849a582d083b4dff7d07390f4e3e63dae5ae40cc986
K = 0243af53ea72a98ca7c1a578d6a0ca2f83cdf5a7984a0d8a377897c729636b7d7cdc0c7f056811488d01ff74d15969468a
```

In the vectors below, `k` is the private key as `ser384(k)`, `c` the chain code and `K` the public key as `serP(K)`. In the DashPay paths, `0x11..11` is the user identifier and `0x22..22` the friend identifier. A path that ends in `/0` or `/1` is a non-hardened child. Its `K` and `c` are also the result of public derivation from the extended public key of the path before it.

#### P-384 vector 1: Identity authentication, mainnet

```text
path = m/9'/5'/5'/0'/10'/0'/0'
k    = 6b2093d435d053097917a9984f633aaea89c5f7963aeca304267f4db391077e3ad7d2fe76177e3d7608480db6c7aec95
c    = 9f16c66dc4ff0d2b30a1bdd830ad0325ee62164ec1e8f658d201da5e0445a1a4
K    = 029fc999543dd78e6ecb086e76d21b94c84bfa76ba06e358421b5e8e47439a351972afb5446f72ffa8e9ffffabd881e05f
```

#### P-384 vector 2: Identity authentication, testnet, identity 1, key 2

```text
path = m/9'/1'/5'/0'/10'/1'/2'
k    = 7af6fe78e83ee778e6c059684480001bd0024e90e2eb567badab1abce4ff365ad75e66f7974eccb33b353fa2205dd595
c    = 73540c2450eb559bb8532f14efa341c888620e1e69efa1e89e55ea01894fcf6b
K    = 02f18a8354677251aa35ee6e654458893134c1cdcfd67fa0e13fa83af79a8fc16cc3252702007f1fce95ee51bf0bb3655d
```

#### P-384 vector 3: Platform payment account, mainnet

```text
path = m/9'/5'/17'/0'/0'/10'
k    = 829ad380bdb6b6b49c01da9549725fb3b796dd859fe6c05e9435a52f8050f932a3472524ab445142bbc46dc920d24412
c    = 644ba40c2e378ae1de168805b189a34bd813fcaa1f491630a67e13cc8dde26fb
K    = 02f3d5a978e25ae49c24233db3985165a63dda7a050cb1776ff7d0c0a73a963a4aa0f850605ae1a74e8c240ae9080e8f8d
```

#### P-384 vector 4: Platform payment address 0, mainnet

```text
path = m/9'/5'/17'/0'/0'/10'/0
k    = 08833c7d16732ddf1690add9c11d109c0d9d5768917069106ccb34872a62a8ccf52787ff70d95549d83bf1f109b0e5fa
c    = 8cd6fadbce97ef52744d0029956cec8a4551d368ba68d65c9a985a743078a784
K    = 02f33e8abd0b01c46491e5cbf1f5f8f366adb5c6bdb455b43bc715e4e095fd09c55cd3836fb8223174c23cefffe8c8f70b
```

#### P-384 vector 5: Platform payment address 1, mainnet

```text
path = m/9'/5'/17'/0'/0'/10'/1
k    = 358d781d5bca44b5b38bf1aabbd525154d09f4881b1b222e6cc67edbe1d6747cdcb8ba206a3a436cb05cd861f115f597
c    = 437c8c06c033ba90e58b552fd0703fe71a5b9547e2d61b0bcdbdefff825a6234
K    = 021344af2a7e054669a37ab5baf87bceb73c70f91b33ec2bc15e963649557cebf6920fc2ff0ead608a8f21d946081053b2
```

#### P-384 vector 6: Platform payment account, testnet, key class 1

```text
path = m/9'/1'/17'/0'/1'/10'
k    = dd68034dd3900393c98b892f93c80b5fad4b9d0c6fa4834e9f38500514ca5f06675990a1a56f09aad01c16ad7315bea9
c    = f7b503b58449c0f6afc0de4a6ba83b3f20dc29408eed6b59375354631014ffc8
K    = 0320224d610262276063ddbd4b1355a64c32cb7a537b16bfc749b061bf7fd5f06eef5af605ce2fcb980737a88e8041a68d
```

#### P-384 vector 7: Platform payment address 0, testnet, key class 1

```text
path = m/9'/1'/17'/0'/1'/10'/0
k    = 3bce8b2232244cff9d31848299a8e55aa791f14bbe792b4c703372356336a5d4c4bd784817ef0dbbd3e4582c7a355dc0
c    = 61fe0a9c1d15a4e6c871e6aafae4a072be984b991fee8d205d1a5163cac59dd4
K    = 024d3b6e870ecf6e6662069bdd425457ff83a06d67d43c2dba0cf7440f0b07eb9e00305ada5f8eedb6abc2673ab87ab7c5
```

#### P-384 vector 8: Platform payment address 1, testnet, key class 1

```text
path = m/9'/1'/17'/0'/1'/10'/1
k    = 117ab8c7f606046737bef7c4d1aa3349c1c79a42c6c31dcf5714de0c47fc96d171b82d94e5fac07cdc5480feb189ed43
c    = c8a5450f7b4ef6a350d85a8a924b2e91ca75ffa35229f267b97ebc9ed11616ef
K    = 03c13f287602e0326635b076ba6fa6249803f1ba376da8bde14b31fa57af24f810547d11a38729ff6e46ac179b7a8c0ef4
```

#### P-384 vector 9: DashPay incoming funds, mainnet

```text
path = m/9'/5'/15'/0'/10'/0x11..11/0x22..22
k    = acc023febf513aa4ee20a09c8f03b7de2740abbc88a19f388085bcded913fe6e71645f767d47c21f87ab92a2c08006e5
c    = d930166920f8071948293598e02c54b4097190197a0a7c1fbcaf082b9af2944f
K    = 02d62dc51b51e60af13886ef4c0be76b53fe5ff30d7af50b32e3194ecebda75e31811b52e3d201f42e4124f30989b448df
```

#### P-384 vector 10: DashPay payment address 0, mainnet

```text
path = m/9'/5'/15'/0'/10'/0x11..11/0x22..22/0
k    = b772ecd2610c2235cb7fecc45cd2f21a9804a1f5961f89f7bfba8d4c42388cb3505cceed91a7e2e8bac85350fb612900
c    = 2f945c9f76b5dd28ad4e3269add6a1376972a50aabb0e0e5f92470ce0529cbaa
K    = 03986efb7be1f0067648039defef06ba7fa86c4cc4b124d02b5a736e844a66d66a9c97d115b93dd75c05708804c02a0867
```

#### P-384 vector 11: DashPay payment address 1, mainnet

```text
path = m/9'/5'/15'/0'/10'/0x11..11/0x22..22/1
k    = 7386767782023b3fed6f1492294e8208e8c2f4988b6718086ae2a60d7c6417b10445494048fd7d810f9e84ed643d821b
c    = 54ccf7d83133de7d59c40a02836b2f2c5dcddfec38fcaccbed6b1af3598b64c1
K    = 02c3e5dbb6e6b15fa8121d6250027af12a4b116ceacd8d17a284e2e134fd03b9c2d9d14e66776f584a4a0c429d09ff23df
```

## Changes to Other DIPs

This DIP comes with the following changes, which register the new levels and point here:

* [DIP-9](dip-0009.md) states that a feature path can name a node of the post-quantum tree or of the P-384 tree. Its [registry](dip-0009/assignments.md) lists the key types `5` to `14` under feature `5'`, and the new sub-paths under features `15'` and `17'`.
* [DIP-13](dip-0013.md) lists the key types `5` to `14` at the path of identity authentication keys.
* [DIP-15](dip-0015.md) notes the P-384 path under feature `15'`, that contact requests cannot carry its extended public key yet, and the path of the post-quantum tree for receiving addresses.
* [DIP-17](dip-0017.md) lists the Platform payment paths for keys of the post-quantum tree and of the P-384 tree.
* [DIP-18](dip-0018.md) limits its rule on the P2PKH encoding to secp256k1 keys.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
