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
Core wallet's default is an ML-DSA-65 leaf, which signs, and an SLH-DSA-SHA2-128s leaf as a backup
in case ML-DSA-65 has to be disabled (see [Wallet keys](#wallet-keys)).

**Hybrids** need no mechanism. Both keys in one leaf
(`<ecdsa key> OP_CHECKSIGVERIFY <ML-DSA-65 key> OP_CHECKMLDSA65SIG`) require both signatures. A leaf for each key
lets either sign: the ECDSA leaf is cheap.

## Relay policy and wallet

- After `pqai` activation, paying to the new output is standard. Spending it is standard if the
  witness is within the relay limits of the prunable signatures DIP (25 000 bytes, and its density of ECDSA
  checks), the leaf version is `0xd0` and the leaf script contains no `OP_SUCCESSx`. As in other
  scripts, a leaf script that runs `OP_NOP1` or `OP_NOP4` to `OP_NOP10`, or that reads a number
  which is not minimally encoded, is not standard either. Before activation paying to it and
  spending it are not standard; a payment or a spend in the mempool leaves it when the chain is
  reorganised to a block after which `pqai` is not active.
- The dust threshold assumes a spend of 371 virtual bytes (41 bytes and a witness of 5275 at the
  witness discount of 16): 1242 duffs at the default rate (P2PKH: 546).
- A spend refused only for an upgrade hook does not get the relaying peer punished.
- A wallet sends its change to a post-quantum address at the earliest **from the block for which
  `pqai` is active**: before it, anyone can spend such an output (see [Defaults](#defaults)).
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

This section is about wallets. It changes no consensus rule.

ML-DSA-65 and SLH-DSA key pairs are generated from a seed. Nobody can derive a public key from an
earlier one, so there is no extended public key, and every new address needs a secret.

### Derivation

Keys come from the post-quantum tree of the key derivation DIP (dashpay/dips#206). It follows
[SLIP-0027](https://github.com/satoshilabs/slips/blob/master/slip-0027.md), which builds on the key
tree of SLIP-0021: a node is 64 bytes, its children are named by labels, and the inputs of the key
generation are the secret keys of child nodes. The tree starts from the BIP39 seed.

A wallet does not use hardened children of its BIP32 tree instead. It stores and shows extended
public keys of that tree. Whoever can compute a secp256k1 private key from its public key would
have the private key of such a node, and with the chain code next to it every hardened child too.

### Payment path

```
m / "DIP-0009" / coin_type / "64" / account / form / SCHEME / change / index
```

Numbers are labels too: their decimal digits in ASCII, without leading zeros.

| Level | Value |
|---|---|
| `"DIP-0009"` | the purpose of DIP-9 |
| `coin_type` | `5` on mainnet, `1` on every other network |
| `"64"` | the DIP-9 feature index of layer-1 post-quantum payments |
| `account` | from `0` |
| `form` | the script tree of the address, see below |
| `SCHEME` | the scheme label of SLIP-0027: `"ML-DSA-65"` or `"SLH-DSA-SHA2-128s"` |
| `change` | `0` for addresses given to others, `1` for change |
| `index` | from `0`, the same for all keys of one address |

Below the last level are the input labels of the scheme: `"seed"` for ML-DSA-65, and `"SK.seed"`,
`"SK.prf"` and `"PK.seed"` for SLH-DSA-SHA2-128s.

**Form.** One key is in the addresses of one form only. If a key were in two forms, spending from one
address would show the link to the other.

| `form` | Script tree | Descriptor |
|---|---|---|
| `1` | one ML-DSA-65 leaf | `mr(mldsa65(KEY))` |
| `2` | one SLH-DSA-SHA2-128s leaf | `mr(slhdsa128s(KEY))` |
| `5` | an ML-DSA-65 leaf and an SLH-DSA-SHA2-128s leaf | `mr({mldsa65(KEY),slhdsa128s(KEY)})` |

`3` and `4` are reserved. The leaf scripts are `<key> OP_CHECKMLDSA65SIG` and
`<key> OP_CHECKSLHDSA128SSIG`, with leaf version `0xd0`.

A wallet that restores a mnemonic looks for payments in every form that it supports, on both change
levels.

### Defaults

These are the defaults of Dash Core v25.0. Another wallet may choose others, as long as it restores
all forms.

- A new post-quantum address has form `5`: an ML-DSA-65 leaf, which signs, and an
  SLH-DSA-SHA2-128s leaf as a backup. The backup costs 2 virtual bytes per spend and cannot be added
  to an address later. If ML-DSA-65 has to be disabled, the coins can still be spent.
- Change goes to a post-quantum address only in a wallet that has been asked for a post-quantum
  address before. Otherwise a second wallet that was restored from the same mnemonic, and does not
  know these paths yet, would show a balance that is too low.

### Text form and public name of a node

The first 32 bytes of a node derive every key below it. The other 32 bytes are the secret key of the
node itself, which no path of this section uses. A node has two text forms, both in Base58Check.

| | Payload | Version bytes, mainnet | Version bytes, other networks |
|---|---|---|---|
| Secret | the first 32 bytes of the node | `1099eaa6`, text starts with `pqsk` | `11fba8e5`, `tpqs` |
| Name | 32 bytes, below | `1099acfe`, `pqid` | `11fba7d8`, `tpqi` |

The name is the secret key of the child with the label `"node name"`, which is on no path to a key.
With `N` for the node:

```
name = HMAC-SHA512(Key = N[0..32], Data = 0x00 || "node name")[32..64]
```

The secret gives every key below the node and needs the care of a private key. The name identifies
the node. No key and no other node can be computed from it. The first 4 bytes of the name are the
fingerprint of the node where a key origin needs one.

A wallet that holds a node, but not the seed, can derive every key below that node.

### Descriptors

`mr(TREE)` describes a post-quantum output. `TREE` is `mldsa65(KEY)`, `slhdsa128s(KEY)`, or
`{TREE,TREE}` for a branch. `KEY` is one of:

- a public key in hex: 1952 bytes for ML-DSA-65, 32 bytes for SLH-DSA-SHA2-128s;
- a node, by its secret or by its name, followed by steps `/LABEL` and optionally by `/*` for all
  numbers from 0.

A step is the label itself: a number from 0 to 2147483647, the scheme label of the expression, or
`DIP-0009` as the first step. The scheme label is `ML-DSA-65` in `mldsa65(KEY)` and
`SLH-DSA-SHA2-128s` in `slhdsa128s(KEY)`, and it occurs exactly once, so the node is one above it. A
number has no leading zeros and no apostrophe or `h`. Every other step is an error: it would be
another label and give other keys without a warning. The input labels are not written. The
receiving addresses of form 5, from an account node:

```
mr({mldsa65(NODE/5/ML-DSA-65/0/*),slhdsa128s(NODE/5/SLH-DSA-SHA2-128s/0/*)})
```

A descriptor with a node's name can be shown and stored. Expanding it needs the secret, or public
keys that were computed with the secret before.

### Watch-only wallets

A wallet without the secret cannot make an address. What it can do depends on what it is given:

| Given | It can |
|---|---|
| addresses | see payments and balances |
| public keys, or descriptors with public keys | also estimate fees and prepare a spend that the holder of the secret signs |
| a descriptor with a node's name | nothing more, until it also has the public keys |

To watch future payments it needs the public keys of future addresses in advance.

### Wallet test vectors

Mnemonic `abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about`,
no passphrase. A private key is the input values one after another, in the order given above.

```
master node, first half   26408d122d9d019869f4ef483d1e4d85654ccaf5864008e07e9566bff3f667c7
master node, second half  c375d231c07e3758c13e7b1f823798b2c60648d34e91377c0152cf48b84b4f60
name                      7b72aa45fb07c4857d8b2737aa73e0878725fa020b01c8122adfdb18d76c055c
secret, mainnet           pqskVegrU1bPqfa6pArhgB7yvnVfxd2bqN5hiGXEmjujhoAUmSXAhY
name, mainnet             pqidWGGanXsVcQSMQQvp6s9aNsiZcKSEmG8Geikw3DcRw4JL49NEMz
secret, others            tpqsVDwgWZ5Hb86crRdU7rgEJnWfSbCCP77WtoaWvSAP6ywheWzfKg
name, others              tpqiUyDSPcohGwXpPqCe5LM792hZpszhjEeZH45HCDGs7z5uEQc7oT
```

The node of account 0 on test networks, `m/"DIP-0009"/"1"/"64"/"0"`:

```
secret                    tpqsWEw77tndJ1j7vZfXFHEu5ZKbLKgqnB52Vo5BgtM127cJcFkdhK
name                      tpqiVZMJb1Hq1T4q36XgJ7dsHHJt8UcjcAPXZjDpDPWs9ZjV6siCRJ
```

Mainnet, form 1, first address for payments from others:

```
path                m/"DIP-0009"/"5"/"64"/"0"/"1"/"ML-DSA-65"/"0"/"0"
private key         5c3dd664cfb6c26ea6cdbb25990584f96595fd73916a47de70927cbeba79effa
SHA-256(public key) b45c4d034ad1768260abeed4ce02e2bb9cdfcd81b68c21a69d3617ad7737d166
leaf hash           718406ce5ad1157bb5c9edb8d8ebbf8c5d161da689be1df38e245dd1d6f0ec79
address             dash1xpccgpkwttg327a4e8km3k8th7x969sa56ymu80n3cj9m5wk7rk8jwng5qr
```

The leaf hash is the root.

Test networks, form 5, fourth change address:

```
path                m/"DIP-0009"/"1"/"64"/"0"/"5"/"ML-DSA-65"/"1"/"3"
private key         56f5a864a3874a172a8c6c64084a0a95cb2012e79d3512eb9cba94518e4d753f
SHA-256(public key) 452d2174018d1b3ecef2fbf02862d631479095ede27fa0437910d4b3fcb411ea
leaf hash           54b5a488f1114040d3553d7a993c8d6e141f01e8a5a46a70b5a34a7eddb9ca47

path                m/"DIP-0009"/"1"/"64"/"0"/"5"/"SLH-DSA-SHA2-128s"/"1"/"3"
private key         be22782907a23481e8a6dba0cedea06280575d013f334abc27f8c25a5cc4e472e33722ee8c10b52d0583332081ff85e2
SHA-256(public key) a46faf13798c78f39e9edb97b53c6d69cf4d37d43ab111fff94ef75f83c824c6
leaf hash           a076cf2ef1169a23a3371edca9f095edf7a71d6ec00495362c646a2f7fb64de0

root                821a969a60c2daa519c19c99b229a6d21307f7242fce745b60b8e9cbcb4e275b
address             tdash1xzpp4956vrpd4fgecxwfnv3f5mfpxplhyshuuazmvzuwnj7tfcn4khdt3wh
```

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

Key derivation: the vectors of dashpay/dips#206, and those of the payment path under
[Wallet keys](#wallet-keys).

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
