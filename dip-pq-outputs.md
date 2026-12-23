<pre>
  DIP: XXXX
  Title: Post-Quantum Outputs
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Consensus (hard fork)
  Created: 2026-12-03
  License: MIT License
</pre>


## Abstract

This DIP, which is in planning, adds an output type whose security does not rest on secp256k1.
The output commits to the Merkle root of a tree of scripts. A script checks signatures with one
opcode per scheme: ML-DSA-65, SLH-DSA-SHA2-128s or secp256k1 ECDSA, alone or together.

## Motivation

Every Dash coin is controlled by a secp256k1 key. If discrete logarithms on secp256k1 become
computable, coins whose public key is on chain can be taken at any time, and other coins while
their spend waits in the mempool. Nobody can tell from outside how close that is. This DIP
defines a place to move to, available from activation and optional. A separate DIP, "Freeze of
Large ECDSA-Only Coins" (dashpay/dips#212), defines a possible freeze of large coins that rest
on ECDSA alone and names post-quantum outputs as the place such coins can move to.

## Activation

The output type and its rules activate with the deployment `pqai`
(`Consensus::DEPLOYMENT_PQAI`, version bit 16, EHF, `NEVER_ACTIVE` on mainnet and testnet;
devnets and regtest may signal it from genesis), together with the adaptive block size limit
(dashpay/dips#199) and prunable signatures (dashpay/dips#203). Before `pqai` is active no consensus or relay
rule changes, `OP_2 <32 bytes>` is a non-standard script, and a wallet writes no new record.

Activation of `pqai` is a hard fork: the coinbase payload takes a new version with it
(dashpay/dips#199, dashpay/dips#203), which a node that has not upgraded rejects.

## The output type

**Script.** `OP_2 <root>`: the bytes `0x52 0x20` followed by the 32-byte root. Any other script,
including another encoding of the push, is not this output type.

**Tree.** BIP 341's construction with its tags, as BIP 360 uses it:

```
leaf_hash   = SHA256(SHA256("TapLeaf")   || SHA256("TapLeaf")   || leaf_version || compact_size(len(script)) || script)
branch_hash = SHA256(SHA256("TapBranch") || SHA256("TapBranch") || min(a, b) || max(a, b))
```

A tree with one leaf has `root = leaf_hash`. Depth is at most 128. The only leaf version defined
is `0xd0`. Every other version, `0xc0` (BIP 342 tapscript) included, is an upgrade hook.

**Address.** This DIP defines no address encoding. "Bech32m Addresses for Post-Quantum Outputs"
(dashpay/dips#204) specifies how an output of this type is written as an address: DIP-0018's
Bech32m layout under `dash` and `tdash`, with the type byte `0x30` followed by the root.

## Spending

The spend is the input's witness, as "Prunable Signatures for Post-Quantum
Spends" (dashpay/dips#203) specifies: the input's `scriptSig` is empty, the transaction id does
not cover the witness, and a block commits to the witnesses of its transactions in its coinbase
payload. An input without a witness does not spend this output type. That DIP limits the
witness to 100 items, each at most 16 225 bytes, and 100 000 bytes serialized. From the top of
the witness: the control block (`leaf_version | 1`, then `32 × m` bytes of path, `m ≤ 128`), the
leaf script, and the leaf script's initial stack. A witness of fewer than two items fails. So
the initial stack has at most 98 elements; step 5 limits the sizes of the leaf script and of the
initial stack's elements further.

1. Fail if the control block's low bit is 0 or its length is not `1 + 32m`.
2. Compute the leaf hash, fold in the path, and fail unless the result is `root`.
3. If the leaf version is not `0xd0`, succeed (an upgrade hook; relay refuses it).
4. Decode the leaf script from its first byte, pushes skipped with their data. The only decoding
   failure is a push that runs past the end of the script. If an `OP_SUCCESSx` (below) comes
   before such a push, succeed (an upgrade hook; relay refuses it); if the push comes first,
   fail. No other rule applies in this step: minimal pushes, disabled opcodes and the opcodes
   that fail wherever they appear are rules of step 6, which an `OP_SUCCESSx` pre-empts.
5. Fail if the leaf script has more than 8000 bytes, or an element of the initial stack more
   than 8000 bytes.
6. Run the leaf script on the initial stack under the rules below. It must end with exactly one
   true element. A one-leaf tree is executed like any other.

Post-quantum inputs do not count toward the legacy signature-operation limits; their checks are
bounded by the validation budget (the prunable signatures DIP adds a count of its own).

## Leaf scripts

Version `0xd0` scripts follow the legacy rules with these changes:

- A signature check takes `<signature> <key>`, and its opcode names the scheme:

  | Opcodes | Scheme | Key | Signature element | Cost | `key_version` |
  |---|---|---|---|---|---|
  | `OP_CHECKSIG` (`0xac`), `OP_CHECKSIGVERIFY` (`0xad`) | secp256k1 ECDSA | 33 bytes, compressed (`0x02` or `0x03` first) | strict DER, low S, plus 1 hash-type byte | 50 | `0x00` |
  | `OP_CHECKMLDSA65SIG` (`0xbc`), `OP_CHECKMLDSA65SIGVERIFY` (`0xbd`) | ML-DSA-65 | 1952 bytes | 3309 bytes plus 1 hash-type byte | 400 | `0x01` |
  | `OP_CHECKSLHDSA128SSIG` (`0xbe`), `OP_CHECKSLHDSA128SSIGVERIFY` (`0xbf`) | SLH-DSA-SHA2-128s | 32 bytes | 7856 bytes plus 1 hash-type byte | 1000 | `0x02` |

  Keys are the raw public keys of FIPS 204 and FIPS 205 and the compressed secp256k1 encoding,
  with no type prefix. The key is checked first: a key of another size, or a secp256k1 key that is
  not compressed, fails the script whatever the signature. Then an empty signature pushes false
  without failing or costing anything. A non-empty signature is charged to the validation budget
  before anything else is checked on it; then one of the wrong size, or one that does not verify,
  fails the script. Each `VERIFY` form is its check followed by `OP_VERIFY`.
- **`OP_SUCCESSx`:** the opcodes `0xc0` to `0xfe`. Found by the decoding of step 4, executed or
  not, they make the leaf succeed without running it and without the limits of step 5. A scheme
  added later takes opcodes from this range; retiring a scheme disables its opcodes and changes the
  meaning of no other.
- `OP_CHECKMULTISIG(VERIFY)`, `OP_CHECKDATASIG(VERIFY)` and `OP_CODESEPARATOR` fail the script
  wherever they appear.
- `OP_DUP`, `OP_2DUP`, `OP_3DUP`, `OP_OVER`, `OP_2OVER`, `OP_PICK`, `OP_TUCK` and `OP_IFDUP` fail
  if they would copy an element over 520 bytes. Results of `OP_CAT` and `OP_NUM2BIN` stay at 520
  bytes. A push in the leaf script may have up to 8000 bytes (an ML-DSA-65 key is 1952); the
  initial stack is limited by step 5.
- A push that is executed has to be minimal (one in a branch that is not executed need not be),
  the argument of `OP_IF`/`OP_NOTIF` has to be minimal, and the stack has to be clean at the end:
  these are consensus.
- The operations (201) and stack depth (1000) limits apply to the leaf script. Its size is
  bounded by the 8000 bytes of step 5, so the script size limit (10 000) is never reached.

**Validation budget.** Each input has `50 + size of its serialized witness` to spend. A check with a
non-empty signature costs what the table above gives; the script fails if the budget goes below
zero.

**Reject reasons.** Dash Core reports a spend that breaks a rule of this DIP as
`mandatory-script-verify-flag-failed (<reason>)`:

| Rule | Reason |
|---|---|
| no witness | `Post-quantum output spent without a witness` |
| fewer than two witness items | `Witness has no leaf script and control block` |
| step 1 | `Invalid control block` |
| step 2 | `Leaf script and path do not match the Merkle root` |
| step 4, a push past the end | `Opcode missing or not understood` |
| step 5, the leaf script | `Script is too big` |
| step 5, an element; a copy over 520 bytes | `Push value size limit exceeded` |
| a key of the wrong size or type | `Public key of the wrong size for its signature opcode` |
| a signature of the wrong size | `Signature of the wrong size for its signature opcode` |
| an ECDSA signature not strict DER, or with a high S | `Non-canonical DER signature`, `Non-canonical signature: S value is unnecessarily high` |
| a hash type not defined, or `SINGLE` without its output | `Signature hash type missing or not understood` |
| a signature that does not verify | `Invalid signature in a leaf script` |
| the validation budget | `Signature checks exceed the validation budget of the witness` |
| an opcode that fails wherever it appears | `Opcode not allowed in a leaf script` |
| a non-minimal `OP_IF`/`OP_NOTIF` argument | `OP_IF/NOTIF argument must be minimal` |
| a non-minimal push | `Data push larger than necessary` |
| not exactly one element at the end, or a false one | `Stack size must be exactly one after execution`, `Script evaluated without error but finished with a false/empty top stack element` |

A spend that relay policy alone refuses is reported as `non-mandatory-script-verify-flag (<reason>)`:
`Leaf version reserved for soft-fork upgrades`, `OP_SUCCESSx reserved for soft-fork upgrades`, or
`Too many ECDSA signature checks for the size of the witness`. An item over 16 225 bytes breaks a
rule of the prunable signatures DIP and is refused as `bad-witness-size`.

## Signature hash

The message is BIP 342's: BIP 341's `SigMsg` with the extension of BIP 342, followed by the hash
of the special-transaction payload.

```
sighash = SHA256(SHA256("TapSighash") || SHA256("TapSighash") || 0x00 || SigMsg(hash_type, 1) || ext || sha_payload)
```

- `SigMsg(hash_type, 1)` is BIP 341's, field for field. Its 4-byte `nVersion` is Dash's `nVersion`
  and `nType` (two little-endian 16-bit integers, the transaction's first 4 bytes). There is no
  annex, so `spend_type` is 2.
- `ext` is BIP 342's: `tapleaf_hash` (the leaf hash), `key_version` (from the table of the opcode:
  `0x00` ECDSA, `0x01` ML-DSA-65, `0x02` SLH-DSA-SHA2-128s) and `codesep_pos` `0xffffffff`.
- `sha_payload` is the SHA-256 of the special-transaction payload as serialised (compact-size
  length and bytes; `0x00` for none). It is always present.

`hash_type` is `ALL` (1), `NONE` (2) or `SINGLE` (3), optionally `| ANYONECANPAY` (0x80); any other
value (BIP 341's `0x00` included), or `SINGLE` without a matching output, fails the check. ML-DSA-65
and SLH-DSA sign the 32-byte `sighash` in their pure form with an empty context; ECDSA signs it as
the digest.

## Signature schemes

**ML-DSA-65** (FIPS 204): key 1952 bytes, signature 3309 bytes. `ML-DSA.Verify` with an empty
context, strictly as "Prunable Signatures for Post-Quantum Spends" (dashpay/dips#203) specifies: the hint
decoded by `HintBitUnpack` with every check of FIPS 204, `‖z‖∞ < γ1 − β`, and exact lengths. Signers
use 32 fresh random bytes (hedged signing).

**SLH-DSA-SHA2-128s** (FIPS 205): key 32 bytes, signature 7856 bytes, `slh_verify` with an
empty context.

**Every scheme is a leaf, and choosing one is a wallet's choice.** Consensus accepts ML-DSA-65 and
SLH-DSA-SHA2-128s. A wallet commits to a primary leaf and any fallback leaf in one output. The
Core wallet's default is one ML-DSA-65 leaf, or an ML-DSA-65 leaf with an SLH-DSA-SHA2-128s leaf
that is spent only when the owner chooses not to rely on ML-DSA.

**Hybrids** need no mechanism. Both keys in one leaf
(`<ecdsa key> OP_CHECKSIGVERIFY <ML-DSA-65 key> OP_CHECKMLDSA65SIG`) require both signatures. A leaf for each key
lets either sign: the ECDSA leaf is cheap.

## Relay policy and wallet

- After `pqai` activation, paying to the new output is standard. Spending it is standard if the
  witness is within the relay limits of the prunable signatures DIP (25 000 bytes, and its density of ECDSA
  checks), the leaf version is `0xd0` and the leaf script contains no `OP_SUCCESSx`. Before
  activation paying to it and spending it are not standard.
- The dust threshold assumes a spend of 371 virtual bytes (41 bytes and a witness of 5275 at the
  witness discount of 16): 1242 duffs at the default rate (P2PKH: 546).
- A spend refused only for an upgrade hook does not get the relaying peer punished.
- **From the block for which `pqai` is active**, the wallet sends its change to a post-quantum
  address. Post-quantum change and payouts are relied on only from then.
- A governance proposal's collateral transaction may also have post-quantum outputs, such as
  change, when it is mined in a block for which `pqai` is active. Its other outputs are still
  P2PKH or unspendable, and the burn it must carry is unchanged.

## Masternode payouts

A masternode's payout and collateral scripts may be post-quantum outputs from
`PQMasternodePayoutHeight`. `PQMasternodePayoutHeight` is unset on mainnet and testnet.

## Removed from earlier drafts

Earlier drafts checked every signature with `OP_CHECKSIG`, whose key began with a byte that named
the scheme (SHRINCS, SLH-DSA-SHA2-128s, ML-DSA-44, ML-DSA-65 or ECDSA), and accepted any non-empty
signature for a key type not defined yet. They tagged the tree and the signature hash with tags of
their own and limited every element to 8000 bytes. Each scheme now has its own opcodes, unknown
opcodes are `OP_SUCCESSx`, the tags and the signature message are those of BIP 341 and BIP 342, and
SHRINCS and ML-DSA-44 are not defined.

Earlier drafts also defined a Base58Check address for the output; dashpay/dips#204 defines its
address instead.

## Wallet keys

Descriptor wallets with private keys that hold their mnemonic. The keys come from the BIP 39 seed
through the hardened tree of `key-wallet` (`dashpay/rust-dashcore`, branch
`feat/key-wallet-hardened-pq-derivation`; Core matches its commit `d57ba6ed19da`), shared with
Platform's post-quantum keys:

```
master       = HMAC-SHA512(key = "PQ seed", data = seed)
child(n, i)  = HMAC-SHA512(key = chain_code(n), data = 0x00 || secret(n) || ser32_be(i | 2^31))
key(n, type) = HKDF-SHA256(salt = empty, ikm = secret(n), info = "Dash hardened " || type name, L = 32)
path         = m/9'/coin'/F'/account'/shape'/change'/key_type'/index'
```

The 32-byte key is ML-DSA-65's seed `ξ`. For SLH-DSA-SHA2-128s it is expanded with HKDF-SHA256,
info `"SLH-DSA-SHA2-128s"`, into 48 bytes: `SK.seed`, `SK.prf` and `PK.seed`, 16 bytes each. A
secp256k1 key in a leaf is the 32 bytes themselves. It is derived in this tree, not
by BIP 32, because a descriptor wallet stores its BIP 32 master public key unencrypted. The
wallet has one account and no change chain. The shape is the address type: 1 ML-DSA-65, 2 SLH-DSA-SHA2-128s,
3 hybrid (ECDSA and ML-DSA-65 in one leaf), 4 either of ECDSA and ML-DSA-65, 5 either of ML-DSA-65
and SLH-DSA-SHA2-128s (`address_type` `mldsa65-slhdsa128s`). Its level keeps one key out of several addresses. **F (`64'`), the shape level
and the key type of a secp256k1 key in a leaf (`0`) are placeholders**
until `key-wallet` defines them. Platform's numbers are used where
`key-wallet` has them: ML-DSA-65 `5`, SLH-DSA-SHA2-128s `8` (type name `SLH_DSA_SHA2_128S`). The derivation follows the hardened key derivation DIP
(dashpay/dips#206) and changes with it.

A wallet without its mnemonic has no post-quantum addresses: the tree starts from the seed, and a
BIP 32 fallback would put the keys under a master key whose public half the wallet file holds. It
is told so once post-quantum outputs are active on its chain; before that it loads as it does
without this DIP.

New RPCs: `pqgetnewaddress`, `pqkeypoolrefill`, `pqgetwalletinfo`, `getpqinfo`.

## Compatibility

- Nodes: hard fork at `pqai`.
- Light clients and explorers: must parse the `OP_2 <32 bytes>` script and its address
  (dashpay/dips#204).
- Dash Platform: masternode payouts to the new outputs stay closed on mainnet and testnet until
  Platform parses them (`PQMasternodePayoutHeight`).

## Open issues

- A node refuses an AssumeUTXO snapshot of a chain on which `pqai` is active: the background
  chain state checks the blocks below the snapshot's base and needs their witnesses for it, and
  how it gets them, as the prunable signatures DIP has a node get them in initial sync, is not specified.

## Test vectors

[`dip-pq-outputs/gen_vectors.py`](dip-pq-outputs/gen_vectors.py) computes these
from this text with the Python standard library alone; an independent computation with Bitcoin
Core's BIP 341/342 test framework gives the same values. The addresses of these roots are among
the vectors of dashpay/dips#204.

```
Root 000102…1f        script   5220000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Leaf A  script        200102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f20be
                      (SLH-DSA-SHA2-128s key 0102…20, OP_CHECKSLHDSA128SSIG)
        leaf hash     3f8180dc28dbfc8ff9995b8052ba808c3a85b9f8e3053fb8e011ac3c83290749
        one-leaf tree control  d1
Leaf B  script        4da007 || key || bc, key the 1952 bytes 01 02 … ff 00 01 … (byte i is (i + 1) mod 256)
                      (ML-DSA-65 key, OP_CHECKMLDSA65SIG); SHA-256 of the script
                      332af85477710a42823f41b5a861f1c15c0e4bf35776fb294c7ae2d44e416dfb
        leaf hash     50124229cc72192d9772716f64f92cfba628aac96ee713b93a840a1f4d6fe7ec
Leaf C  script        210279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798ac
                      (ECDSA key: the generator point, OP_CHECKSIG)
        leaf hash     0e2116d8b22a2e0680da863531caf1fdcb91a76ace824e779d75f02273f49086
Tree of A and B       root     e359b5d92990b29500572cad9b78541064b4ba656c89673d728c7b8b8c909fa0
                      control for A   d1 || leaf hash of B
                      control for B   d1 || leaf hash of A
```

Signature hashes. Version 2, type 0, lock time 7, no payload; inputs `0100…00:0` (sequence
`0xfffffffe`) and `0200…00:1` (sequence `0xfffffffd`); outputs 40.00000000 to `51` and 2.00000000
to `527551`. Input 0 spends 50.00000000 at the one-leaf tree of leaf C, input 1 spends 30.00000000
at the tree of A and B.

```
input 0, leaf C, OP_CHECKSIG, ALL                       85232e7778b68e4c25ecadeef70a553e1cba92c0a040f1f1955f1376e36d5141
input 1, leaf A, OP_CHECKSLHDSA128SSIG, ALL             49d85400fa1b9472baa8f33182373ccd0c17804ef0e560b9b54b2afcf6790f0d
input 1, leaf B, OP_CHECKMLDSA65SIG, ALL                bd5ac0e36f21405152bb564c757f50f5bfe5389de31134d8c5c2b0cb0f23bd8e
input 1, leaf B, OP_CHECKMLDSA65SIG, NONE               0273fc2408f4f408df92abdda21b6a3e8776db492e73d0853fa904c2f282cb22
input 1, leaf B, OP_CHECKMLDSA65SIG, SINGLE             b6600b56779682395ad1994bcd779da49f719c0e07b8f0da4caaa9701f154312
input 1, leaf B, OP_CHECKMLDSA65SIG, ALL|ANYONECANPAY    d8ddb9988fcd51cf353ccd0e86e06be654755cef8e86771731dfb6a46a48f0c9
input 1, leaf B, OP_CHECKMLDSA65SIG, NONE|ANYONECANPAY   da3407a3b352931b313180c73e73caabfdd3262d69a7c321334a7d0450beb3e8
input 1, leaf B, OP_CHECKMLDSA65SIG, SINGLE|ANYONECANPAY fa558fa7fb64949b384065074ddcbfbca1621431a256363e513cf80ec817d10a
```

The same transaction with version 3, type 8 and the 16-byte payload `a0a1…af`:

```
input 0, leaf C, OP_CHECKSIG, ALL                       584378c1299b46bad2f96e23d25f2dd3b7e7e41c6f759279ddf6a567e3e7c912
input 1, leaf A, OP_CHECKSLHDSA128SSIG, ALL             b873735687ba7d2bd1bbe8c05c1cc742ec13ded6e7371956d3f2454aed3c5d87
input 1, leaf B, OP_CHECKMLDSA65SIG, ALL                67152944e649a921e1b2abdb4ba4856666fb225f09599dea63ebdb147a619e88
```

ML-DSA-65 and SLH-DSA-SHA2-128s known answers: NIST ACVP. Strict ML-DSA-65 verification: the
vectors of dashpay/dips#203.

Key derivation: `src/wallet/test/hardenedtree_tests.cpp` checks the master node and the eight
paths that `key-wallet` pins (`key-wallet/src/derivation_hardened.rs` at `d57ba6ed19da`), from the mnemonic
`abandon … about`. `key-wallet`'s own tests give the same values.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
