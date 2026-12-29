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
   1. [The Hardened Tree](#the-hardened-tree)
   1. [Key Material](#key-material)
   1. [Hardened Tree Paths](#hardened-tree-paths)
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

This DIP defines how a wallet derives the Dash Platform keys that BIP32 cannot derive, so that every wallet recovers the same keys from one mnemonic.

It adds two derivation trees next to the existing BIP32 tree. All three start from the same BIP39 seed:

* The **hardened tree** derives ML-DSA-44, ML-DSA-65, ML-KEM-768, ML-KEM-1024 and SLH-DSA-SHA2-128s keys, the composite of ML-DSA-65 and ECDSA P-384, and the composite of ML-KEM-768 and ECDH P-384. It has hardened children only and no extended public keys.
* The **P-384 tree** derives ECDSA keys on the NIST P-384 curve. It is BIP32 moved to P-384 with a wider hash output, so it has extended public keys and public derivation.

The paths reuse the feature levels of [DIP-9](dip-0009.md), [DIP-13](dip-0013.md), [DIP-15](dip-0015.md) and [DIP-17](dip-0017.md). The key type level of a path is the key type number of Dash Platform. Existing secp256k1 and BLS derivation does not change.

This DIP also defines the post-quantum addresses that a DashPay user gives to a contact.

## Motivation

Dash Platform has key types besides ECDSA on secp256k1 and BLS12-381: ML-DSA-44, ML-DSA-65, ML-KEM-768, ML-KEM-1024, SLH-DSA-SHA2-128s, ECDSA on P-384, a composite of ML-DSA-65 and ECDSA P-384, and a composite of ML-KEM-768 and ECDH P-384. Without an agreed derivation, a wallet has to create such a key at random and store it, and the key is lost when the wallet is restored from its mnemonic. Two wallets that each invent a derivation recover different keys from the same mnemonic.

BIP32 cannot fill the gap:

* BIP32 child derivation is arithmetic on secp256k1. A child private key is the parent key plus a number, and the child public key is the parent point plus that number times the generator.
* An ML-DSA, ML-KEM or SLH-DSA key pair is generated from a seed. There is no known way to derive the public key of a child from the public key of its parent, so public derivation and extended public keys are not available for these schemes.
* [SLIP-0010](https://github.com/satoshilabs/slips/blob/master/slip-0010.md) extends BIP32 to NIST P-256, Ed25519 and Curve25519. It does not define P-384.

This DIP therefore defines a hardened-only tree for the keys that are generated from a seed, in the way SLIP-0010 derives Ed25519 keys, and a BIP32-style tree for P-384, where public derivation is possible and useful: a watch-only wallet can derive P-384 Platform addresses, and a DashPay contact can derive payment addresses from an extended public key.

## Prior Work

* [BIP-0032: Hierarchical Deterministic Wallets](https://github.com/bitcoin/bips/blob/master/bip-0032.mediawiki)
* [BIP-0039: Mnemonic code for generating deterministic keys](https://github.com/bitcoin/bips/blob/master/bip-0039.mediawiki)
* [SLIP-0010: Universal private key derivation from master private key](https://github.com/satoshilabs/slips/blob/master/slip-0010.md)
* [DIP-0009: Feature Derivation Paths](dip-0009.md)
* [DIP-0013: Identities in Hierarchical Deterministic Wallets](dip-0013.md)
* [DIP-0014: Extended Key Derivation using 256-Bit Unsigned Integers](dip-0014.md)
* [DIP-0015: DashPay](dip-0015.md)
* [DIP-0017: Dash Platform Payment Addresses and HD Derivation](dip-0017.md)
* [FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://doi.org/10.6028/NIST.FIPS.203)
* [FIPS 204: Module-Lattice-Based Digital Signature Standard](https://doi.org/10.6028/NIST.FIPS.204)
* [FIPS 205: Stateless Hash-Based Digital Signature Standard](https://doi.org/10.6028/NIST.FIPS.205)
* [FIPS 186-5: Digital Signature Standard](https://doi.org/10.6028/NIST.FIPS.186-5)
* [RFC 5869: HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869)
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
* `HKDF-SHA256(salt, IKM, info, L)` is HKDF-Extract followed by HKDF-Expand ([RFC 5869](https://www.rfc-editor.org/rfc/rfc5869)) with SHA-256, returning `L` bytes. This DIP always uses an empty salt, which RFC 5869 treats as 32 zero bytes.
* In a path, `i'` is a hardened child and `i` without an apostrophe is a non-hardened child.
* A **32-bit level** takes an index `i` with `0 ≤ i < 2^31`. A **256-bit level** takes a 32-byte value, such as an identity identifier. The bytes of the identifier are used as they are, so they are the `ser256` form of the index. Each path in this DIP states which of its levels are 256-bit levels.
* `coin_type'` is `5'` on mainnet and `1'` on every other network (testnet, devnet and regtest), as in DIP-17.

## Specification

### Overview

A wallet that follows this DIP has three derivation trees. Each starts from the same BIP39 seed `S` under its own HMAC key:

| Tree | Master HMAC key | Key types | Children | Extended public keys |
| ---- | --------------- | --------- | -------- | -------------------- |
| BIP32 (existing, unchanged) | `"Bitcoin seed"` | ECDSA secp256k1 | hardened and non-hardened | yes |
| Hardened tree | `"PQ seed"` | ML-DSA-44, ML-DSA-65, ML-KEM-768, ML-KEM-1024, SLH-DSA-SHA2-128s, ML-DSA-65 with ECDSA P-384, ML-KEM-768 with ECDH P-384 | hardened only | no |
| P-384 tree | `"Dash P-384 seed"` | ECDSA P-384 | hardened and non-hardened | yes |

A path names a node of one tree. The same sequence of numbers in two trees names two unrelated nodes. The key type level of a path decides which tree the path belongs to. The existing derivations of other key types, such as BLS12-381, are not shown in the table and do not change.

### Key Type Level

The key type level of a path is hardened and equals the key type number of Dash Platform. DIP-13 already numbers ECDSA secp256k1 `0'` and BLS12-381 `1'` this way.

| Key type level | Platform key type | Scheme | Tree |
| -------------- | ----------------- | ------ | ---- |
| `0'` | `ECDSA_SECP256K1` | ECDSA on secp256k1 | BIP32, as before |
| `1'` | `BLS12_381` | BLS on BLS12-381 | as before (DIP-13) |
| `5'` | `ML_DSA_65` | ML-DSA-65 (FIPS 204) | Hardened tree |
| `6'` | `ML_KEM_768` | ML-KEM-768 (FIPS 203) | Hardened tree |
| `7'` | `ML_KEM_1024` | ML-KEM-1024 (FIPS 203) | Hardened tree |
| `8'` | `SLH_DSA_SHA2_128S` | SLH-DSA-SHA2-128s (FIPS 205) | Hardened tree |
| `9'` | `ML_DSA_65_HASH256` | ML-DSA-65 (FIPS 204), for which Platform stores a hash of the public key | Hardened tree |
| `10'` | `ECDSA_P384` | ECDSA on NIST P-384 (FIPS 186-5) | P-384 tree |
| `11'` | `ML_DSA_65_ECDSA_P384` | Composite of ML-DSA-65 and ECDSA P-384 (RFC 10073, `id-MLDSA65-ECDSA-P384-SHA512`) | Hardened tree |
| `12'` | `ML_DSA_44` | ML-DSA-44 (FIPS 204) | Hardened tree |
| `13'` | `ML_KEM_768_ECDH_P384` | Composite of ML-KEM-768 and ECDH P-384 (draft-ietf-lamps-pq-composite-kem, `id-MLKEM768-ECDH-P384-SHA3-256`) | Hardened tree |
| `14'` | `ML_DSA_65_ECDSA_P384_HASH256` | The composite of type `11'`, for which Platform stores a hash of the public key | Hardened tree |

This DIP assigns no derivation to the numbers `2'`, `3'` and `4'`.

Types `5'` and `9'` use the same signature scheme, and so do types `11'` and `14'`. Each type has its own key type level and its own label (see [Key Material](#key-material)), so the two keys at otherwise equal paths are different keys.

### The Hardened Tree

A node of the hardened tree is a pair `(k, c)` of a 32-byte **node secret** `k` and a 32-byte **chain code** `c`.

**Master node.** From the seed `S`:

```text
I = HMAC-SHA512(Key = "PQ seed", Data = S)
k = I[0..32]
c = I[32..64]
```

**Child node.** Every child is hardened. From the parent node `(k_par, c_par)`:

```text
32-bit level i':   I = HMAC-SHA512(Key = c_par, Data = 0x00 || k_par || ser32(i + 2^31))
256-bit level i':  I = HMAC-SHA512(Key = c_par, Data = 0x00 || k_par || ser256(i))

k_i = I[0..32]
c_i = I[32..64]
```

The rules are:

* The tree has no non-hardened children. An implementation MUST reject a path that has one.
* Every 32-byte string is a valid node secret, so child derivation never fails and no index is skipped.
* The HMAC data of a 32-bit level is 37 bytes and that of a 256-bit level is 65 bytes. A 256-bit level is always hashed as 32 bytes, also when its value is below 2<sup>32</sup>. The compatibility mode of DIP-14, which hashes such a value as `ser32(i)`, does not apply. The 256-bit child `0x00..05'` is therefore a different node from the 32-bit child `5'`.
* The 32-bit rule is the Ed25519 rule of SLIP-0010 with a different master HMAC key.
* There is no public derivation and no extended public key.

A node secret is never used as a key. A key is expanded from the node secret at the end of its path, as the next section defines.

### Key Material

The **key material** of a key is the secret that the key pair is generated from. It is expanded from the node secret `k` at the end of the path with HKDF-SHA256 under a label of the key type:

```text
key_material = HKDF-SHA256(salt = "", IKM = k, info = label, L)
```

| Key type | Label | L | Key material |
| -------- | ----- | - | ------------ |
| `5` | `"Dash hardened ML_DSA_65"` | 32 | The seed `ξ` of ML-DSA-65 |
| `6` | `"Dash hardened ML_KEM_768"` | 64 | `d \|\| z` of ML-KEM-768 |
| `7` | `"Dash hardened ML_KEM_1024"` | 64 | `d \|\| z` of ML-KEM-1024 |
| `8` | `"Dash hardened SLH_DSA_SHA2_128S"` | 32 | The seed of SLH-DSA-SHA2-128s |
| `9` | `"Dash hardened ML_DSA_65_HASH256"` | 32 | The seed `ξ` of ML-DSA-65 |
| `11` | `"Dash hardened ML_DSA_65_ECDSA_P384 ML_DSA_65"` and `"Dash hardened ML_DSA_65_ECDSA_P384 ECDSA_P384"` | 32 and 72 | The seed `ξ` of ML-DSA-65 followed by the P-384 private key, 80 bytes in total |
| `12` | `"Dash hardened ML_DSA_44"` | 32 | The seed `ξ` of ML-DSA-44 |
| `13` | `"Dash hardened ML_KEM_768_ECDH_P384 ML_KEM_768"` and `"Dash hardened ML_KEM_768_ECDH_P384 ECDH_P384"` | 64 and 72 | `d \|\| z` of ML-KEM-768 followed by the P-384 private key, 112 bytes in total |
| `14` | `"Dash hardened ML_DSA_65_ECDSA_P384_HASH256 ML_DSA_65"` and `"Dash hardened ML_DSA_65_ECDSA_P384_HASH256 ECDSA_P384"` | 32 and 72 | The seed `ξ` of ML-DSA-65 followed by the P-384 private key, 80 bytes in total |

Every label is `"Dash hardened "` followed by the name of the Platform key type. A composite has one label for each half, which is that label followed by a space and the name of the half: `ML_DSA_65` or `ML_KEM_768`, and `ECDSA_P384` or `ECDH_P384`.

The key pair is generated from the key material as follows.

**ML-DSA-65 (types 5 and 9).** The 32 bytes are the seed `ξ`. The key pair is `ML-DSA.KeyGen_internal(ξ)` of FIPS 204 with the ML-DSA-65 parameter set.

**ML-DSA-44 (type 12).** The 32 bytes are the seed `ξ`. The key pair is `ML-DSA.KeyGen_internal(ξ)` of FIPS 204 with the ML-DSA-44 parameter set.

**ML-KEM-768 and ML-KEM-1024 (types 6 and 7).** The first 32 bytes are `d` and the last 32 bytes are `z`. The key pair is `ML-KEM.KeyGen_internal(d, z)` of FIPS 203 with the parameter set of the key type.

**SLH-DSA-SHA2-128s (type 8).** FIPS 205 generates a key pair from three 16-byte values and defines no shorter seed. Dash Platform uses a 32-byte seed, and the key material is that seed. It is expanded once more:

```text
expanded = HKDF-SHA256(salt = "", IKM = key_material, info = "SLH-DSA-SHA2-128s", L = 48)
SK.seed  = expanded[0..16]
SK.prf   = expanded[16..32]
PK.seed  = expanded[32..48]
```

The key pair is `slh_keygen_internal(SK.seed, SK.prf, PK.seed)` of FIPS 205 with the SLH-DSA-SHA2-128s parameter set.

**ML-DSA-65 with ECDSA P-384 (types 11 and 14).** Each half is expanded from the same node secret under its own label. For type 11:

```text
ml_dsa_seed  = HKDF-SHA256(salt = "", IKM = k, info = "Dash hardened ML_DSA_65_ECDSA_P384 ML_DSA_65", L = 32)
r            = HKDF-SHA256(salt = "", IKM = k, info = "Dash hardened ML_DSA_65_ECDSA_P384 ECDSA_P384", L = 72)
d            = (parse(r) mod (n - 1)) + 1
key_material = ml_dsa_seed || ser384(d)
```

The ML-DSA-65 half is `ML-DSA.KeyGen_internal(ml_dsa_seed)`. The ECDSA half has the private key `d` and the public key `d·G`. The reduction of `r` to `d` is the method of FIPS 186-5 appendix A.2.1, applied to 576 bits. It always gives a private key between `1` and `n - 1`.

Type 14 is the same with its own two labels, `"Dash hardened ML_DSA_65_ECDSA_P384_HASH256 ML_DSA_65"` and `"Dash hardened ML_DSA_65_ECDSA_P384_HASH256 ECDSA_P384"`.

**ML-KEM-768 with ECDH P-384 (type 13).** Each half is expanded from the same node secret under its own label:

```text
ml_kem_seed  = HKDF-SHA256(salt = "", IKM = k, info = "Dash hardened ML_KEM_768_ECDH_P384 ML_KEM_768", L = 64)
r            = HKDF-SHA256(salt = "", IKM = k, info = "Dash hardened ML_KEM_768_ECDH_P384 ECDH_P384", L = 72)
s            = (parse(r) mod (n - 1)) + 1
key_material = ml_kem_seed || ser384(s)
```

The first 32 bytes of `ml_kem_seed` are `d` and the last 32 bytes are `z`, as for type 6, and the ML-KEM-768 half is `ML-KEM.KeyGen_internal(d, z)`. The ECDH half has the private key `s` and the public key `s·G`.

### Hardened Tree Paths

Every level of these paths is hardened. `key_type'` is one of `5'`, `6'`, `7'`, `8'`, `9'`, `11'`, `12'`, `13'` and `14'`. The key material at the end of a path is expanded for the key type in the path.

**Identity authentication keys** ([DIP-13](dip-0013.md), sub-feature `0'`):

```text
m / 9' / coin_type' / 5' / 0' / key_type' / identity_index' / key_index'
```

`identity_index'` and `key_index'` are 32-bit levels with the meaning DIP-13 gives them.

DIP-13 names this sub-feature after authentication keys, but the path does not depend on the purpose a key is registered with. A key of type `6'`, `7'` or `13'` signs nothing, and Dash Platform registers one for the ENCRYPTION and DECRYPTION purposes only. A wallet that derives such a key for an identity by index derives it at this path.

**Application session authentication keys** (DIP-13 sub-feature `6'`):

```text
m / 9' / coin_type' / 5' / 6' / key_type' / identity_id' / request_id'
```

`identity_id'` and `request_id'` are 256-bit levels: the 32-byte identifier of the identity and the 32-byte request identifier.

**Application encryption keys** (DIP-13 sub-feature `7'`):

```text
m / 9' / coin_type' / 5' / 7' / key_type' / identity_id' / contract_id' / key_purpose' / rotation'
```

`identity_id'` and `contract_id'` are 256-bit levels: the 32-byte identifiers of the identity and of the data contract. `key_purpose'` is a 32-bit level, `1'` for an ENCRYPTION key and `2'` for a DECRYPTION key. `rotation'` is a 32-bit level that starts at `0'`.

Sub-features `6'` and `7'` and the meaning of their levels are those proposed for DIP-13 in [dashpay/dips#191](https://github.com/dashpay/dips/pull/191). This DIP only adds the key types above to them.

**Platform payment address keys** ([DIP-17](dip-0017.md)):

```text
m / 9' / coin_type' / 17' / account' / key_class' / key_type' / index'
```

`account'`, `key_class'` and `index'` are 32-bit levels with the meaning DIP-17 gives them. This path differs from the secp256k1 path of DIP-17 in two ways: it has a key type level after `key_class'`, and its index is hardened.

This DIP defines the derivation of Platform payment keys and not their addresses. [DIP-18](dip-0018.md) encodes the hash of a compressed secp256k1 public key or of a script. It defines no encoding for a key of the hardened tree or of the P-384 tree. How such a key becomes a Platform address has to be defined by another DIP.

**DashPay receiving keys** ([DIP-15](dip-0015.md)):

```text
m / 9' / coin_type' / 15' / account' / key_type' / user_id' / friend_id' / index'
```

`user_id'` and `friend_id'` are 256-bit levels: the 32-byte identifiers of the two identities, in the order DIP-15 gives them. The user receives with these keys what the friend pays. `account'` and `index'` are 32-bit levels. [DashPay Receiving Addresses](#dashpay-receiving-addresses) defines the addresses made from these keys.

Which key types Dash Platform accepts for which purpose is a rule of Dash Platform and not of this DIP. The derivation is defined for every key type of the hardened tree at every path above.

### DashPay Receiving Addresses

The hardened tree has no extended public key to give to a contact. A user gives a contact addresses instead. Each address is an output `OP_2 <root>` on the Core chain, as [dashpay/dips#202](https://github.com/dashpay/dips/pull/202) specifies. That proposal is a draft. This section follows it at commit `dc0f873`.

The address at index `i` commits to two keys of the [DashPay path](#hardened-tree-paths). Both have the same `account'`, `user_id'`, `friend_id'` and `index' = i'`:

* the ML-DSA-65 key at key type level `5'`, which is the one the user spends with, and
* the SLH-DSA-SHA2-128s key at key type level `8'`, a fallback for when the user no longer relies on ML-DSA.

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
* As in the hardened tree, a 256-bit level is always hashed as 32 bytes, and the compatibility mode of DIP-14 does not apply.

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

`index` is a non-hardened 32-bit level, as in DIP-17. The extended public key at `m / 9' / coin_type' / 17' / account' / key_class' / 10'` derives the public keys of all P-384 payment keys of the account and key class. It derives no secp256k1 key and no key of the hardened tree. As for the hardened tree, the address encoding of these keys is not defined here.

**DashPay incoming funds** ([DIP-15](dip-0015.md)):

```text
m / 9' / coin_type' / 15' / account' / 10' / user_id / friend_id / index
```

`user_id` and `friend_id` are non-hardened 256-bit levels: the 32-byte identifiers of the two identities, in the order DIP-15 gives them. `index` is a non-hardened 32-bit level. The extended public key at `.../user_id/friend_id` is the one a contact would receive, and it derives the public keys of the payment addresses. This path differs from the secp256k1 path of DIP-15 in the key type level `10'` after `account'`.

This DashPay path of the P-384 tree cannot be used in contact requests yet. The `encryptedPublicKey` field of the DIP-15 `contactRequest` document is fixed at 96 bytes: a 16-byte initialization vector and 80 bytes of ciphertext, which hold a 4-byte parent fingerprint, a 32-byte chain code and a 33-byte secp256k1 public key. A P-384 public key is 49 bytes, so the chain code and public key alone are 81 bytes, and encrypted in the same way they need 112 bytes. P-384 contact requests need a change to the DashPay data contract and a serialized form of the extended public key. This DIP defines neither.

This DIP also does not define which addresses are made from the keys of the DashPay path. The secp256k1 keys of DIP-15 receive funds on the Core chain. Dash Core verifies no P-384 signatures, so a P-384 key cannot receive Core chain funds unless Dash Core adds that support. A Platform address for a P-384 key needs an address encoding, which is not defined either, as noted above.

### Wallet Behavior

* Both trees start from the BIP39 seed `S`. A wallet without the seed, such as one that holds only a BIP32 extended private key or only BIP32 extended public keys, cannot compute the master node of the hardened tree or the master key of the P-384 tree. It MUST report that it cannot derive these keys, and it MUST NOT substitute another derivation, such as one that starts from a BIP32 key.
* A wallet that holds an extended P-384 public key MAY derive the public keys of its non-hardened children, as [The P-384 Tree](#the-p-384-tree) defines. It needs no seed for that.
* A wallet MUST derive a key of the types in this DIP only at the paths of this DIP when the key is meant to be recovered from the mnemonic.
* A watch-only wallet cannot derive any key of the hardened tree, public or private. Of the keys in this DIP it can derive only P-384 public keys below an extended P-384 public key it was given.
* A wallet MUST NOT use the key material of one key type as a key of another type, and MUST NOT use either half of a composite key as a key of its own.
* Hardware wallets SHOULD show the tree and the key type next to the path, because a path alone does not name a key.

## Rationale

* **Three master HMAC keys.** Each tree has its own master HMAC key, so equal paths in two trees give unrelated keys, and a mistake that derives a path in the wrong tree gives a key that matches nothing.
* **Hardened-only tree.** The schemes of the hardened tree generate a key pair from a seed and offer no public derivation. A tree without curve arithmetic, like the Ed25519 tree of SLIP-0010, is then enough: it never produces an invalid key and has no index to skip.
* **A key type level with Platform's numbers.** One table serves the wallet and Platform, and a new Platform key type gets its level without a new assignment.
* **Expansion at the end of the path.** The node secret is not handed to any scheme. HKDF with a label of the key type gives each scheme a secret of the length it needs, and the label separates key types even at one node. RFC 10073 and draft-ietf-lamps-pq-composite-kem, each in section 3.1, forbid reusing the key of a composite half in another key. The two labels of a composite make each half differ from a standalone key, and from the halves of the other composites, at any node.
* **Levels for the hashed key types.** Types 5 and 9 differ only in how Platform stores the public key, and so do types 11 and 14. Separate levels and labels keep an identity from registering one key under both types by accident.
* **P-384 in its own tree.** ECDSA on P-384 allows public derivation. Watch-only wallets and DashPay contacts depend on it, so type 10 does not use the hardened tree. SLIP-0010 does not define P-384, so this DIP does.
* **The composites in the hardened tree.** Their ML-DSA-65 or ML-KEM-768 half cannot be derived publicly, so the whole key cannot be either.
* **104 bytes for each P-384 step.** A private key on P-384 needs more than the 256 bits that `I_L` of BIP32 holds. A 256-bit value would confine the master key to a range of 2<sup>256</sup> values, where generic methods for a discrete logarithm in a known range need about 2<sup>128</sup> group operations, below the strength of the curve. Two HMAC-SHA512 outputs give 72 bytes for the private key and 32 for the chain code.
* **72 bytes for a P-384 private key.** FIPS 186-5 appendix A.2.1 reduces a value that is 64 bits longer than the order, which is 448 bits (56 bytes) for P-384. This DIP reduces 576 bits (72 bytes) with the same formula. The bias of the result is below 2<sup>-192</sup> where 448 bits would leave it below 2<sup>-64</sup>. The same reduction is used for the master key, for every child step and for the P-384 half of each composite.
* **No invalid index in the P-384 tree.** The value added to the parent key is reduced into the range `1` to `n - 1`, so the only failure is a zero sum.
* **256-bit levels hashed whole.** A level is a 256-bit level because its path says so, not because of its value. The input lengths differ, so a 256-bit child can never equal a 32-bit child of the same parent. The identifiers used at these levels are 32-byte hashes.
* **Hardened index for Platform addresses in the hardened tree.** The tree has no other kind of child.
* **Two keys in a DashPay address.** A contact keeps the addresses it was given, and a request cannot be changed or deleted. A fallback key cannot be added to an address later, so each address has one from the start. It costs the payer nothing: the output is the same 32 bytes.
* **Indexes from the version of the request.** The version is already in the request, so a wallet needs no counter of its own, and two requests to one contact never carry the same address.

## Backwards Compatibility

* The BIP32 tree and every existing path stay as they are: BIP44 funds, masternode keys, CoinJoin, the ECDSA and BLS identity keys of DIP-13, the DashPay paths of DIP-15 and the secp256k1 Platform payment path of DIP-17. Their test vectors do not change.
* The key type levels `0'` and `1'` of DIP-13 keep their meaning and their derivation.
* No DIP-9 feature index is added. The new paths live under the features `5'`, `15'` and `17'`.
* Existing mnemonics stay valid. A wallet adds the new keys without any migration.
* A wallet that does not implement this DIP never derives these keys. When it restores a mnemonic, it sees keys of these types on an identity as keys it does not hold.
* This DIP changes no consensus rule of Dash Core or Dash Platform.

## Reference Implementation

The reference implementation is the `key-wallet` crate of [dashpay/rust-dashcore](https://github.com/dashpay/rust-dashcore), at commit `89c4470017387208602c8affd95e814ac15403d5`:

* `key-wallet/src/derivation_hardened.rs`: the hardened tree and the key material.
* `key-wallet/src/derivation_p384.rs`: the P-384 tree.
* `key-wallet/src/dip9.rs`: the paths (`HardenedKeyType`, `HardenedKeyPath` and `P384KeyPath`).
* `crypto/src/ecdsa_p384.rs`: the reduction of 72 bytes to a P-384 private key.
* `crypto/src/slh_dsa.rs`: the expansion of the SLH-DSA-SHA2-128s seed.

It was added in [dashpay/rust-dashcore#1615](https://github.com/dashpay/rust-dashcore/pull/1615), [dashpay/rust-dashcore#1618](https://github.com/dashpay/rust-dashcore/pull/1618) and [dashpay/rust-dashcore#1620](https://github.com/dashpay/rust-dashcore/pull/1620), key type 13 in [dashpay/rust-dashcore#1636](https://github.com/dashpay/rust-dashcore/pull/1636) and key type 14 in [dashpay/rust-dashcore#1742](https://github.com/dashpay/rust-dashcore/pull/1742). The DashPay path of the hardened tree and the leaf scripts were added in [dashpay/rust-dashcore#1740](https://github.com/dashpay/rust-dashcore/pull/1740) and [dashpay/rust-dashcore#1739](https://github.com/dashpay/rust-dashcore/pull/1739). The test vectors below are the vectors its tests pin, except hardened vectors 15, 16, 18 and 19 and the DashPay address vectors, which say where they come from.

## Security Considerations

* **One seed.** Every key of the three trees derives from the mnemonic. Whoever learns the mnemonic learns all of them. A derived key is no stronger than the seed: a 12-word BIP39 mnemonic carries 128 bits of entropy and a 24-word mnemonic 256 bits, whatever the parameter set of the derived key.
* **Separation between trees and keys.** The derivation is built from PBKDF2, HMAC-SHA512 and HKDF-SHA256. As long as these behave as pseudorandom functions, a private key of one tree reveals nothing about the seed or about the keys of another tree, and the key material of one key reveals nothing about its node secret or about other keys.
* **Node secrets.** A node `(k, c)` of the hardened tree derives every key below it. Node secrets and chain codes need the same protection as private keys and SHOULD NOT leave the wallet.
* **No extended public keys in the hardened tree.** Every public key of the hardened tree is computed from its private key. A device that should only watch balances cannot be given less than the node secrets, so it has to be given the public keys or addresses themselves.
* **Public derivation in the P-384 tree.** As in BIP32, an extended public key together with the private key of one of its non-hardened children reveals the private key of the parent. The exposure stops at the nearest hardened level above. For Platform addresses that is the key at `.../key_class'/10'`, so one account and key class. For DashPay the levels `user_id` and `friend_id` are not hardened: an attacker who also holds the extended public keys of those levels reaches the key at `.../account'/10'`, which covers every relationship of the account.
* **Composite keys.** RFC 10073 and draft-ietf-lamps-pq-composite-kem require that the component keys of a composite key are used in no other key. The separate labels meet this for keys derived under this DIP. A wallet MUST NOT import a derived half as a standalone key.
* **SLH-DSA-SHA2-128s seed.** The key pair is generated from a 32-byte seed through HKDF. The seed MUST NOT also be used as the private key of another scheme.
* **Side channels.** The reduction to a P-384 private key and the addition of private keys handle secrets and SHOULD run in constant time. Seeds, node secrets, chain codes and key material SHOULD be erased from memory after use.
* **Path confusion.** A path names a key only together with its tree. Signing devices SHOULD show both.

## Privacy Considerations

* An extended P-384 public key lets its holder derive every address below it and link them to each other. Wallets SHOULD share one only where that is intended, as for a DashPay contact.
* Keys of the hardened tree cannot be linked to each other through the derivation. Their public keys are linked by how they are used on Dash Platform, for example by being registered on one identity.
* A contact that is given DashPay addresses of the hardened tree learns those addresses only. Unlike an extended public key, they do not let it derive or link any other address of the user.
* The advice of DIP-17 against reusing addresses applies to Platform addresses of every key type.

## Test Vectors

Mnemonic (test only): `abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about`  
Passphrase: empty  
Seed `S`: `5eb00bbddcf069084889a8ab9155568165f5c453ccb85e70811aaed6f6da5fc19a5ac40b389cd370d086206dec8aa6c43daea6690f20ad3d8d48b2d2ce9e38e4`

All values are lowercase hexadecimal. In the paths, `0x11..11` stands for 32 bytes of `0x11`, `0x22..22` for 32 bytes of `0x22` and `0x33..33` for 32 bytes of `0x33`.

### Hardened Tree Vectors

Master node:

```text
k = 0dfed934f180600c7f52c0d0ba4d13345ec80186f8edff3b31e329e3c0c4c001
c = 119f6564fd75049d5c2175c456a932cf294d1cd6fde515787000a1cf5ed3cccd
```

In the vectors below, `k` and `c` are the node secret and the chain code of the node at the end of the path. The public key that is hashed is:

* for types 5 and 9, the 1,952-byte encoded ML-DSA-65 public key;
* for type 8, the 32-byte SLH-DSA-SHA2-128s public key;
* for types 6 and 7, the 1,184-byte ML-KEM-768 or the 1,568-byte ML-KEM-1024 encapsulation key;
* for types 11 and 14, the 1,952-byte ML-DSA-65 public key followed by `serP` of the P-384 public key;
* for type 12, the 1,312-byte encoded ML-DSA-44 public key;
* for type 13, the 1,184-byte ML-KEM-768 encapsulation key followed by `serP` of the P-384 public key.

In the application paths, `0x11..11` is the identity identifier, `0x22..22` the request identifier and `0x33..33` the contract identifier.

#### Hardened vector 1: Identity authentication, ML-DSA-65, mainnet

```text
path                = m/9'/5'/5'/0'/5'/0'/0'
key type            = 5 (ML_DSA_65)
k                   = 87b56645b312ade7a7522767f3dd3bd8384d52aa19c6718c90fdb4ec0a8a3abb
c                   = 9e34021fee1cadd6f7238d01259a782b38c861ed3d473f12ac68efd1ea3891af
key material        = 49292269c9b7a3617e500d3d6106a565539e73763d5e9decb7e76c6584972b17
SHA-256(public key) = 9a1f7fcaceac203a1b362671c18807a75abf6b8edfb135f164bde765382f5945
```

#### Hardened vector 2: Identity authentication, SLH-DSA-SHA2-128s, mainnet

```text
path                = m/9'/5'/5'/0'/8'/0'/0'
key type            = 8 (SLH_DSA_SHA2_128S)
k                   = 7e4a078a962f1c3b1f93314f1b45efea16129e9347d302659a99fd35a24bbbd3
c                   = ce497bcaca135d70346c30ae6aa1f8779bd6876b1e7e9aa95e41672e3e3b98eb
key material        = cc98baa251f7222545a3dcdc02a463b8b9d67defe1abfb37b9bb57cd2712db41
SHA-256(public key) = dbd4be9205dfb8d14ccb40335d7bc173f5084772aec42cd503bb9af625ba1b5d
```

#### Hardened vector 3: Identity authentication, hashed ML-DSA-65, mainnet

```text
path                = m/9'/5'/5'/0'/9'/0'/0'
key type            = 9 (ML_DSA_65_HASH256)
k                   = 2ff21c787999d06f0565c6d910bfbce9c9a6ac6066f05d54daab21909c741766
c                   = 246d847a1f46cb6876599f6a28ffb719166f20a7a6df6f58e63a248a92b4c68e
key material        = 3f16dc6a80366e55bfa8e21a87c9da00a2954eb05ee2059c5af8884904196f13
SHA-256(public key) = af9b7dbe024de43ee6f24fbcb63d6110aef9e69786c237227c9db8c4e25b2c7d
```

#### Hardened vector 4: Identity authentication, ML-DSA-65, testnet, identity 1, key 2

```text
path                = m/9'/1'/5'/0'/5'/1'/2'
key type            = 5 (ML_DSA_65)
k                   = 58a3881d14973877c696dbdb7857165841cc7aea15ac64570c4abbafdc6ebc9f
c                   = 503cb38a6627ed6298bd73dd255de61980c43e79f8eb1794b9269a5b1beaaea3
key material        = 47ec49862f0eff151083bbf7c09bb6dca920fc7050bcbc91120028f58f061fdf
SHA-256(public key) = 20bb003de00cd2656b638d6271497430db26f2bac337bad14b94d1497ef61483
```

#### Hardened vector 5: Application session authentication, ML-DSA-65, testnet

```text
path                = m/9'/1'/5'/6'/5'/0x11..11'/0x22..22'
key type            = 5 (ML_DSA_65)
k                   = 64d29957a04f642c7506bb0ac4fac2c9938bd383abff755d0c85ecd40ceda18d
c                   = f1beda99d9884999de22950c13d955dfab268936625a46d9e441e96aae3b8872
key material        = b13d19ed2c5e76305941e0e782a119b21b48d08d1a6de97299d495a650960b73
SHA-256(public key) = 9202c4d6bdc424eb85942fa5c0e6329a6d5239ecf2fc1bdb53f6805402997fbe
```

#### Hardened vector 6: Application encryption, ML-DSA-65, mainnet, ENCRYPTION, rotation 0

```text
path                = m/9'/5'/5'/7'/5'/0x11..11'/0x33..33'/1'/0'
key type            = 5 (ML_DSA_65)
k                   = e93c54bcef5fb5f8465412336c6c9d845fd6caddd781a6b561e355b135def195
c                   = bf97482269a1ce80e0a02753d66ad64da1ff795c647c4877d212591b8c6f342e
key material        = 49dcbb3dcff15a6245df1cc6bed9b54a49d18e6f82c4787248fb3c5962fbfc2b
SHA-256(public key) = dafc885075cfecc4941b78809f26b9445fa296bd561e407169af8d8f266f62de
```

#### Hardened vector 7: Platform payment address, ML-DSA-65, mainnet

```text
path                = m/9'/5'/17'/0'/0'/5'/0'
key type            = 5 (ML_DSA_65)
k                   = c0ca2cad41b61e93a67c109ce3d852a066c23cdd35749fd4bc269b81df24ff32
c                   = def86d88441757079aee198e06a7e1efabe596d855dabfa37b76105337befb35
key material        = 31af06301512b52de9c62e75c87c899c79dc4f4aad343ea791cf3220c95175b0
SHA-256(public key) = 9c96c6cd3f70b677d6b20fbb5b71890760340a43cc5571d02024f5384c41bafd
```

#### Hardened vector 8: Platform payment address, SLH-DSA-SHA2-128s, testnet, index 3

```text
path                = m/9'/1'/17'/0'/0'/8'/3'
key type            = 8 (SLH_DSA_SHA2_128S)
k                   = df9fb6ae5cecb957f9787a25d23add603529e47600f1af1d6b099a6dcd76d303
c                   = 488f9fae9b3d0582f5ab935c85d9d4f688fdd17c8af18835131112f7d5c197fe
key material        = c1aa188cfc16c77eda247512d28b5e7f4cb60d2162d47a9b1b2903ba1af19340
SHA-256(public key) = f99758e86619e4ea836d331051a974489b821b0d3fff9550a26e5802b6dd6455
```

#### Hardened vector 9: Identity authentication, composite, mainnet

```text
path                = m/9'/5'/5'/0'/11'/0'/0'
key type            = 11 (ML_DSA_65_ECDSA_P384)
k                   = 9271046c352311876afd3fe7fd179b323350839ca1fceb7b6bb2d71c6f34468f
c                   = 2f73e99f4d64286a70ca770739ea6dc874173925e63690d369057da0fc42c99c
key material        = 691fe6336c332b8b4e4c15e7e1deb170c0c80a4e3b3adac05f1f612a2ffbb2b9b71ef91d32ae3c6763af3897275b4b701e0d2fdf1c2a88b362ccdf8bacba63efbc458bdf52a09d7d6863cf0bc8216fe9
SHA-256(public key) = 77e579d9cf70a599ab17567bcee87141a21c60aa641f142d16e2180e8dd6ba82
```

#### Hardened vector 10: Application encryption, ML-KEM-768, mainnet, ENCRYPTION, rotation 0

```text
path                = m/9'/5'/5'/7'/6'/0x11..11'/0x33..33'/1'/0'
key type            = 6 (ML_KEM_768)
k                   = 624121bf50653b18c9f3378969b062be7d5d1918d436495233e4c6eb96a796d6
c                   = 487b381a491bc172b78dd396f1fe09f9386c487126b8f6901ef0cc05adf29403
key material        = 11ca9e9a3ed25c694e737aff0b4ceb3af65c91876a7b978bfbf28d891ae2e85a7510a939b70983cddfe4ccabe72b99ebad09884a3aadaccfa47ec7c916ad3952
SHA-256(public key) = 10205f7de97adf6e94af898b5d98de6a87dfadf8ecb6ed8a507d1cee72df951d
```

#### Hardened vector 11: Application encryption, ML-KEM-1024, testnet, DECRYPTION, rotation 1

```text
path                = m/9'/1'/5'/7'/7'/0x11..11'/0x33..33'/2'/1'
key type            = 7 (ML_KEM_1024)
k                   = 0d4e4463765360b508e6e83fdd9da97edb9fa36d248b39342e0e91267d650e74
c                   = e734ec51bcdeb33cad5529bfb7161ca0a0511b879647b39c47218443b75386a2
key material        = a57666fb62341ef717fdb100b71f14d0f4bc457a1da05a1d8e9c3fa154ec2f2929f073b3670124aae5235f6c0f1484aad6b4a32a32ab899f3b0775c7c544aa43
SHA-256(public key) = 2a0613ed8720c80d92825c3f677c41fe4dde65867bc29283ab2f192722d77786
```

#### Hardened vector 12: Platform payment address, composite, mainnet

```text
path                = m/9'/5'/17'/0'/0'/11'/0'
key type            = 11 (ML_DSA_65_ECDSA_P384)
k                   = 905ffd4a50a73683e1d7d258a5f0b801a6be5fa4f8b0143a4cac840ac621a298
c                   = 3d354173d469e3e3d38d1abe5ff8dc86cbf65877b365310860913eefd02adfde
key material        = e04eeeb3c2bca8ab8647c0233bae861cf8d32f2d3a910a45ce125976cfb8fb61200b6fb6baeb20b04bbb0380c32951addae6591c407ec81c7a525a6f658ccdd6b4f4260c70c4d28bc383a7b775ea0354
SHA-256(public key) = 2c95f8b2129d9bc8a3874c671edde5efa6e4d86cd7314db9cb436474e865f139
```

#### Hardened vector 13: Identity authentication, ML-DSA-44, mainnet

```text
path                = m/9'/5'/5'/0'/12'/0'/0'
key type            = 12 (ML_DSA_44)
k                   = 3aaeaf20c8da499104b92be0509fadcf57f0d226f529bed89e782d793c383bc0
c                   = e9efaee3d265525d5b7acb57b4b086ad1606fb4514d6893d78353adcae18e43c
key material        = eeebfe568a0e12facfe364ef6da072a4b2d40db9ee546d67a1471eea05cbf155
SHA-256(public key) = 745357017ce93e20c8910e97002b77ec0c252e324880e0afae30f203d070a5f7
```

#### Hardened vector 14: Platform payment address, ML-DSA-44, testnet, index 2

```text
path                = m/9'/1'/17'/0'/0'/12'/2'
key type            = 12 (ML_DSA_44)
k                   = 6f4c188cdb3bfa2e81b3b17ddae4143218cdd1cd65c3dc95cdc61b9125c6d391
c                   = 60cd760425afc1f78cb0fd3c87fc998a99161fe8df008baaacac92fa3846e393
key material        = 3cee1df40ef5081cb78901e09751f843068c22fc095246d35b6d8c4051b5d39a
SHA-256(public key) = aa7143dc3ab23845d19f8089f480ab5ed5077cff5a5c50f6c4d419d55af14ebb
```

The two vectors that follow are not pinned by `key-wallet`, which has no ML-KEM vector at an identity authentication path. At this path an ML-KEM key is an encryption or decryption key of the identity, not an authentication key. Their key material and public key hashes are the ones the tests of Dash Platform pin (`packages/rs-dpp/src/identity/identity_public_key/hardened_derivation.rs` of [dashpay/platform](https://github.com/dashpay/platform) at commit `faf5be8ce156eff80a998130874571b770a059ea`, merged in [dashpay/platform#6606](https://github.com/dashpay/platform/pull/6606)). Those tests do not pin `k` and `c`, which are computed from this specification.

#### Hardened vector 15: Identity authentication path, ML-KEM-768, mainnet

```text
path                = m/9'/5'/5'/0'/6'/0'/0'
key type            = 6 (ML_KEM_768)
k                   = 2a0ef59e1e77ea4f42719cac247abb4a400d590ae80f445bc24b00dd2bcacc09
c                   = 85dbff390b45c3c41c418700dd71f5c37155a5237139db769fd3167039779a61
key material        = 03643915c53f9dad5c977566f76e4192be7a33cca4b17f3e13a84aa861c0d0352d4b22f6a34c8d51a9b19f9f284266c024edb46a683e47a5bcc4337dc75d831e
SHA-256(public key) = e56c40c084b864832ee8c5847aec6e04a5692fd24bc96f258456d9430b69a573
```

#### Hardened vector 16: Identity authentication path, ML-KEM-1024, testnet, identity 1, key 2

```text
path                = m/9'/1'/5'/0'/7'/1'/2'
key type            = 7 (ML_KEM_1024)
k                   = ac846dd2ae1d45fc74685c26aa85436be45515d0e8b1014835add9e280798e4b
c                   = 479ca6e905e6635cb2070f745d2ace40024aa3fdbefbb4d14c51496910db1eb5
key material        = 11014b8c4f0b9782ef93e687d5935afe91bfd19bc9321124b7fb740b4682a59c34905614e7677bff917a576bddd2a51173e0f363cf62ff3190211627817261e3
SHA-256(public key) = 6815727c287f5def757a4b5d0f183c292f0c2e035cb58c3a31a5899099be3dac
```

The four vectors that follow are at the DashPay path. There `0x11..11` is the user identifier and `0x22..22` the friend identifier. Vectors 17 and 20 are the ones [dashpay/rust-dashcore#1740](https://github.com/dashpay/rust-dashcore/pull/1740) pins. All four were also computed from this specification with Python's standard library and the key generation of OpenSSL 4.1.0.

#### Hardened vector 17: DashPay receiving key, ML-DSA-65, mainnet

```text
path                = m/9'/5'/15'/0'/5'/0x11..11'/0x22..22'/0'
key type            = 5 (ML_DSA_65)
k                   = d48fc906fd6fb609612c86ac3398f5befd85aff316f35a549348906e230e9e57
c                   = 7aebcaf93712fe99a4924a3f9a107325cc723f193d5aebec8f58c2b10865536c
key material        = c804e73e50bb239953889490c5108529eb6658ac171ac190ec4417257982c05d
SHA-256(public key) = 2a21b1e59b84a89f6b599c30fb3515efdf4cdafd4866913c882c580343e05002
```

#### Hardened vector 18: DashPay receiving key, ML-DSA-65, testnet, account 3, index 17

```text
path                = m/9'/1'/15'/3'/5'/0x11..11'/0x22..22'/17'
key type            = 5 (ML_DSA_65)
k                   = 07cfa4d139895ef0b97eaec9cf65edeb2aa0734b83845b682136328dfaeca39e
c                   = 464e5ad7bb1abf51bde97228e023e93342935559bbb6bb28dbeb4cabf193eb43
key material        = c59a498fad73a9eb7bf22da673baca80da99e56235741517cc16aaff3abadfc6
SHA-256(public key) = 62760efb2d95ae58cb67e4fa849e9fc219b19a72103450643f7961f8f7715fb1
```

#### Hardened vector 19: DashPay receiving key, SLH-DSA-SHA2-128s, mainnet

```text
path                = m/9'/5'/15'/0'/8'/0x11..11'/0x22..22'/0'
key type            = 8 (SLH_DSA_SHA2_128S)
k                   = 7af7b47f3e2b830fde44f83d41ea5bc1e71aacdf56c71896d38747a133ba3265
c                   = 5785433ee0c640e43d3c882a65a7378dcae59da0d14becf02803653b5a9a1f69
key material        = 85c9de46a4eebe1ed68a2af89001ae31928949c90bf0e7c8c0d1915e461b80bb
SHA-256(public key) = 3338da11b88b6f636c415561ad3ae10f54d801767fe1b5a4a8255fa5f3b771b2
```

#### Hardened vector 20: DashPay receiving key, SLH-DSA-SHA2-128s, testnet, account 3, index 17

```text
path                = m/9'/1'/15'/3'/8'/0x11..11'/0x22..22'/17'
key type            = 8 (SLH_DSA_SHA2_128S)
k                   = 0a250fc33a86391dd89c19516c628f3cf01ea65a315e66bd323f1c76df9c2a4b
c                   = 11dc276633ec0ac4176446ef3c5c403baec3a4c54c17f89ff8135f871407e4e4
key material        = 586cc129fa6c5b8e064ce135e18fe55ba100a824e5150b7a921c7baaba88c26a
SHA-256(public key) = 60f7af39c8717808430a9a1448a6d3c5bf47f48c028dd727e16c05f45c2639ff
```

The four vectors that follow are pinned by `key-wallet`, like vectors 1 to 14. For key type 14, SHA-256(public key) is also the value that Dash Platform stores.

#### Hardened vector 21: Identity authentication, hashed composite, mainnet

```text
path                = m/9'/5'/5'/0'/14'/0'/0'
key type            = 14 (ML_DSA_65_ECDSA_P384_HASH256)
k                   = 72031d37632d8de6bee2eda78d4bcfc1f7a12db4e180529bcb9e38b23ab89bb3
c                   = ecef0b1464bf181d402f78d71fe9a92f24bea91e8decd5f1ec9615adcbda6a4d
key material        = 0cc92ec9e84604cc1e97922895f81490c3a0788045b2f51db80206afa73f7fc693449d68b82f570afc151b81eae9f0eb6defe4b08084368c3e4b2d27cc09d3ea9a6dcad31ce7c825bc26a9c0212522f6
SHA-256(public key) = 891a193b50a9cfe5a0593254265d5edca926fbaa91394df1674f3dfdc7b4cf45
```

#### Hardened vector 22: Identity authentication path, composite KEM, mainnet

```text
path                = m/9'/5'/5'/0'/13'/0'/0'
key type            = 13 (ML_KEM_768_ECDH_P384)
k                   = b6ca23584511fa6590eafe7695751dfab2dada30598ff62ba996236a60d8f5cf
c                   = c4638c8aa7c9c067204cc4d4980352f4c242e46ec5cb27173fc026e7ec9dc497
key material        = cd79273adbea172b73ee63e1c44ec50c3f831be26b0bebbefc97cb7cf711d079db805d18ca5b34bd3b2b6ab30d249b20da8935f707fc46a784db2fe17a6e43c785e360bdf41297398181173f9b97bd12383aca44fc057e24af041a389e5daa9dba369a68464edbedd19a9f7a9ac6c5c9
SHA-256(public key) = 77b5088be5a4ce7594f7cdb928ff81948c600c80e6d63382f4817d62f5b64b79
```

#### Hardened vector 23: Application encryption, composite KEM, mainnet, ENCRYPTION, rotation 0

```text
path                = m/9'/5'/5'/7'/13'/0x11..11'/0x33..33'/1'/0'
key type            = 13 (ML_KEM_768_ECDH_P384)
k                   = 171d4346562f70a649fe534cf6ef3447af66752b543c711d6c07c4574f43ec26
c                   = 6d8e938e31369276c86189114d7a3f79d46bf4e38fad07a62dd50c810b7bb4aa
key material        = d43d23de3f96590e2cde3e0221be67963b071cc2e458de01f0cff58a77430c8f02a9dfea2671404023e2dcab1658d192e849d90a004a12b396b037e4a25affb4c438bbdd7dc71f89ef8576ac2ff8a773e899e6392086b57d483aceffd81161f2f5a6909701686bbcd9e2ce3741994013
SHA-256(public key) = 0cbe622f0e73a9d4b5e83cf2e3d779d9b46c1b3db609ac442471d72b0a6475d4
```

#### Hardened vector 24: Application encryption, composite KEM, testnet, DECRYPTION, rotation 1

```text
path                = m/9'/1'/5'/7'/13'/0x11..11'/0x33..33'/2'/1'
key type            = 13 (ML_KEM_768_ECDH_P384)
k                   = a32555bae0b829eabbabc2477918476533c37dd6f718c340998796c605b68185
c                   = c096daae61838184f560b1445774cdfdb77d89ec89eafdeddfb69d298e319dde
key material        = 9e1005277f405708f77419b4091251f5c86d68da948e08edd331fbad32901a80142fc461bc0c55dbc350b4d259d0dd7a2432722b55648168198e47224af3469c50e67dac2e111629a69fd5b6f751a9d2c3b83a6be9838439db154835be60d13557c3f5c5d089913cb31a607b8f31b23c
SHA-256(public key) = e1fdc6caed713e5d787b9d512198992ec3f3ccfa32963cda700087d0be51da6a
```

### DashPay Address Vectors

These roots were computed in the same way as hardened vectors 17 to 20. The same program gives the leaf hashes and the root of the vectors in dashpay/dips#202.

#### DashPay address 1: mainnet, account 0, index 0 (hardened vectors 17 and 19)

```text
leaf_hash(script_5) = 789891590fb721e1920e1aa8aef5cefc5cc9cd5cda570f3e3b15ecf6d71c3597
leaf_hash(script_8) = 832b265b0fb145b72feec7949f186823f2ed0d6e63423bf67c8189dd33916842
root                = 0d084fab5f8958d59a4f4c787f6a87ff1fd9ed8ad0e3ad9ca71a7c60ab9a7f47
```

#### DashPay address 2: testnet, account 3, index 17 (hardened vectors 18 and 20)

```text
leaf_hash(script_5) = f9102cb465c3da822e532bc670643264f79962c015a694ae60a1f405740e6ccd
leaf_hash(script_8) = f3a4fc62293d0e6bf9f24c328c2b0376165b25f7ee8383cf0668b84c27cd923c
root                = e614ba6cd68438e54e5f154696cfa75501c6d6626b45573bcec27f10acb1e672
```

#### DashPay address 3: mainnet, account 0, index 255, the last one of the sixteenth request

```text
leaf_hash(script_5) = 745c286c9acbc7dcb883728b7511fe9ac2212afca2892ce71b659d0fd4c7cafe
leaf_hash(script_8) = 7ea07b1da59389c0e8b55c14adbc649caf30fdb49d1486e3b2e0eede2c5ad7f9
root                = 0de33c711b4b30c6bdfb0fc44fd7ea182c9396e438d748ad7a5353aceefdbacb
```

#### DashPay address 4: mainnet, account 0, index 0, user `0x22..22` and friend `0x11..11`

```text
leaf_hash(script_5) = c09f37b059e66850171b45a3600a09e5c0b4ed522f96a16492d24e3555c81fe9
leaf_hash(script_8) = eb0cd0a5a0ee4ce3b30be3f8800ffd6837ad1c347979aebedab0712d330df3ce
root                = fb80c86a2c6092af8729e97130554c3f40176e758c3d74c9bd0d08fa3de924c9
```

#### The addresses of two contact requests, mainnet, account 0

`addressRoots` is the 16 roots one after another, 512 bytes.

```text
version 0, indexes 0 to 15
first root            = 0d084fab5f8958d59a4f4c787f6a87ff1fd9ed8ad0e3ad9ca71a7c60ab9a7f47
last root             = 6cc57d3f897464b8a0600990c003051897cdb8857595eaf3d477acad56eabd58
SHA-256(addressRoots) = 1518f065c22e09cf51e2ca6ea6825b739f76527acfded092988562a643b8656f

version 1, indexes 16 to 31
first root            = 42fd9a8c7569f0dd1872715a8f82f5e4cd16bd4eb06076403b968cd380e321f1
last root             = 3ddfd8a132fe6cab61949a57c3dd3354d34ee7a7b36d70c5739131136db1451e
SHA-256(addressRoots) = 27cec63846648b25c8da582a43c97fde7255debf96843d9f6dced4831382ee3f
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

* [DIP-9](dip-0009.md) states that a feature path can name a node of the hardened tree or of the P-384 tree. Its [registry](dip-0009/assignments.md) lists the key types `5'` to `14'` under feature `5'`, and the new sub-paths under features `15'` and `17'`.
* [DIP-13](dip-0013.md) lists the key types `5'` to `14'` at the path of identity authentication keys.
* [DIP-15](dip-0015.md) notes the P-384 path under feature `15'`, that contact requests cannot carry its extended public key yet, and the path of the hardened tree for post-quantum receiving addresses.
* [DIP-17](dip-0017.md) lists the Platform payment paths for keys of the hardened tree and of the P-384 tree.
* [DIP-18](dip-0018.md) limits its rule on the P2PKH encoding to secp256k1 keys.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
