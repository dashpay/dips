<pre>
  DIP: XXXX
  Title: Post-Quantum Outputs and a Freeze of Large ECDSA-Only Coins
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Consensus (hard fork)
  Created: 2026-12-03
  License: MIT License
</pre>


## Abstract

This DIP, which is in planning, adds an output type whose security does not rest on secp256k1,
and a deployment that freezes large coins that only ECDSA protects. The output commits to the
Merkle root of a tree of scripts. A script checks signatures with one opcode per scheme: ML-DSA-65,
SLH-DSA-SHA2-128s or secp256k1 ECDSA, alone or together. Once the deployment `ecdsa_freeze` is active, an input that
spends an output of more than 100 DASH is invalid if its scripts checked an ECDSA signature and no
post-quantum one. Nothing happens to existing coins before that deployment activates, and the
release that defines it does not activate it.

## Motivation

Every Dash coin is controlled by a secp256k1 key. If discrete logarithms on secp256k1 become
computable, coins whose public key is on chain can be taken at any time, and other coins while
their spend waits in the mempool. Nobody can tell from outside how close that is. This DIP
separates two decisions: a place to move to, available from activation and optional; and a
freeze of large coins that rest on ECDSA alone, defined now and left unscheduled, so that a later
release can schedule it on nodes that follow a signal before any release has masternodes signal it. A freeze limited to coins above 100 DASH keeps
small payments working with every existing wallet while making a large theft impossible.

## Activation

The output type and its rules activate with the second post-quantum deployment, `pqai2`
(`Consensus::DEPLOYMENT_PQAI2`, version bit 17, EHF, `NEVER_ACTIVE` on mainnet and testnet;
devnets and regtest may signal it from genesis). Before `pqai2` is in force, as "Witnesses for
Post-Quantum Spends" (dashpay/dips#203) defines it (the deployment is active and so is `pqai`),
no consensus or relay rule changes, `OP_2 <32 bytes>` is a non-standard script, and a wallet
writes no new record. Wherever this DIP says that `pqai2` is active for a block, it means that
`pqai2` is in force for it.

Activation of `pqai2` is a hard fork: the coinbase payload takes a new version with it
("Witnesses for Post-Quantum Spends", dashpay/dips#203), which a node that has not upgraded
rejects. The freeze, taken alone, is a soft fork.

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

The spend is the input's witness, in the form of BIP 141, as "Witnesses for Post-Quantum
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
bounded by the validation budget (the witnesses DIP adds a count of its own).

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
  without failing or costing anything. A non-empty signature of the wrong size, or one that does
  not verify, fails the script. Each `VERIFY` form is its check followed by `OP_VERIFY`.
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
- Minimal pushes, minimal `OP_IF`/`OP_NOTIF` arguments and a clean stack are consensus.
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
rule of the witnesses DIP and is refused as `bad-witness-size`.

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
context, strictly as "Witnesses for Post-Quantum Spends" (dashpay/dips#203) specifies: the hint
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
lets either sign: the ECDSA leaf is cheap, and from the freeze it no longer spends more than 100 DASH.

## Deployment of the freeze

The freeze is the deployment `ecdsa_freeze` (`Consensus::DEPLOYMENT_ECDSA_FREEZE`), EHF
(DIP-0023), version bit 18, no timeout:

| Network | Start | Window | Threshold start / minimum | Falloff |
|---|---|---|---|---|
| Mainnet | not scheduled; set by a later release | 4032 | 3226 / 2420 | 5 |
| Testnet | not scheduled; set by a later release | 100 | 80 / 60 | 5 |
| Devnets | 0 | 120 | 96 / 72 | 5 |
| Regtest | 0 | 250 | 200 / 150 | 5 |

**Follow-only.** The release that defines the deployment does not schedule it on mainnet or
testnet, and its masternodes sign no EHF signal for it: a node of that release never activates the
freeze, whatever is signalled. A later release that gives the deployment a start time follows the
signal without originating it: its masternodes sign no EHF signal either, but its nodes count a
signal that a still later release mines, and that release activates the freeze on every node of
both. Tests and devnets activate it by miner signalling instead (`-vbparams` with EHF off).

**After `pqai2`.** The deployment counts signals whatever the state of `pqai2`, but the freeze
applies to a block only where `pqai2` is active for that block as well: without post-quantum
outputs a frozen coin would have nowhere to go. In the same way **the freeze is locked in** for a
block where `ecdsa_freeze` and `pqai2` are each locked in or active for it; this DIP calls that the
lock-in of the freeze, as distinct from the lock-in of `ecdsa_freeze` alone. A chain on which
`ecdsa_freeze` became active first is locked in from the lock-in of `pqai2` and frozen from its
activation, so in either order the lock-in of the freeze comes at least one window before the
freeze.

**Timing.** Each deployment is locked in for at least one window before it is active: about seven
days on mainnet, 100 blocks on testnet. The lock-in of the freeze already changes what masternodes
and wallets do (below); consensus changes at activation. Post-quantum outputs are standard only
from the block for which `pqai2` is active, which can come after the lock-in of the freeze.

## The freeze

From the first block in which `ecdsa_freeze` is active, an input is invalid if both hold:

- the output it spends is worth **more than 100 DASH** (`value > 100 × 10^8` duffs);
- its scripts **verified at least one ECDSA signature and no post-quantum signature**.

The rule is per input: the other inputs of the transaction do not help an input that is frozen,
and the values of several inputs are not added up. It holds for every output type, whatever its
creation height. Which checks count, across the whole evaluation of the input (redeem script and
leaf script included), a successful check only:

| Script | Counts as |
|---|---|
| P2PK, P2PKH | ECDSA, one per successful `CHECKSIG`/`CHECKSIGVERIFY` |
| bare and P2SH multisig | ECDSA, one per signature that matches a key in `CHECKMULTISIG(VERIFY)` |
| `CHECKDATASIG(VERIFY)` | ECDSA |
| leaf `OP_CHECKSIG(VERIFY)` | ECDSA |
| leaf `OP_CHECKMLDSA65SIG(VERIFY)`, `OP_CHECKSLHDSA128SSIG(VERIFY)` | post-quantum |

So an input that checks no signature (a hash lock, a time lock alone, a leaf that succeeds by an
`OP_SUCCESSx`) is not frozen: ECDSA never protected it. Neither is a hybrid leaf that checks an ECDSA and a post-quantum signature. A check
with an empty signature that pushes false does not count. A signature that matches its key in
`CHECKMULTISIG` counts, also where the opcode then pushes false because another signature does not.

Dash Core reports a frozen input as
`mandatory-script-verify-flag-failed (Input of more than 100 DASH rests on ECDSA alone)`.

**Exemption of masternode collaterals.** Where the masternode keys DIP ("Post-Quantum Masternode
Keys and the Predefined Withdrawal Address", dashpay/dips#200) is active, an input that spends a
collateral whose predefined withdrawal address is in force at the block is not frozen. That DIP
already makes such a spend pay the whole collateral to the withdrawal address, so whoever can
forge the collateral key's signature can only return the collateral to its owner. A collateral
without an address in force is frozen like any other coin above 100 DASH. Whether the address is
in force is judged as that DIP judges it, by the masternode list of the block before; a
reorganisation to below the height from which it binds takes the exemption away.

**Mempool.** A node records, for each transaction it accepts, which of its inputs above 100 DASH
rest on ECDSA alone. At the activation, and after a reorganisation, it removes the transactions
with such an input that the freeze does not exempt, and every transaction that spends from one.

## Provider transactions

From the first block in which `ecdsa_freeze` is active, a provider transaction needs a
post-quantum authorising signature. Where the masternode keys DIP is active:

- `ProUpServTx` and `ProUpRevTx` are valid only for a masternode that has registered its operator
  lattice key, and are signed with it; otherwise `bad-protx-bls-retired`. The same holds from the
  switch to BLS24-509 quorums, if that comes first.
- `ProUpRegTx` is valid only for a masternode that has registered its owner lattice key, and is
  signed with it; otherwise `bad-protx-ecdsa-retired`.
- The key-registration transaction is valid only if the owner's lattice key authorises it.
  Authorisation by the ECDSA owner key or the BLS operator key gives `bad-protx-pq-auth-retired`.
- The shared-masternode transactions, a shared registration that brings its collateral among
  them (its share owners join by ECDSA signatures, and only a dissolution they sign so would spend
  it), registrations with external collateral, and every other provider transaction that an ECDSA
  key authorises are invalid (`bad-protx-ecdsa-retired`).

BLS24-509 keys never sign provider transactions. Without that DIP no lattice key exists, and every
provider transaction that an ECDSA or BLS key authorises is invalid. The reject reasons keep the
names of an earlier draft.

Asset unlocks, masternode hard-fork signals, quorum commitments and superblocks are not affected.

## InstantSend

**From the lock-in of the freeze, masternodes sign no lock for a transaction in the mempool that
the freeze makes invalid**, nor for one that spends from such a transaction there. This holds for
the lock itself also where its inputs were signed for before the lock-in. Such a transaction is
valid until the activation, so a miner takes it after the usual wait for a lock, and ChainLocks
do not stall. A transaction that is already in a block is locked as before, after the fact. One
that was refused a lock and is still in the mempool after a reorganisation to below the lock-in is
not offered for a lock again; it is locked once it is mined.

A lock signed before the lock-in of the freeze binds as any lock does and is never forgotten. Its
transaction stays valid for at least the whole lock-in window, so a locked payment is normally
mined within blocks. In the remaining case, a locked transaction that no block takes for more
than a window, the lock holds the transaction's other inputs, which belong to its signer; its
frozen input could not move anyway. Every node treats the lock alike, so this costs no consensus.

InstantSend locks keep the format of version 1; this DIP defines no lock epoch.

## Relay policy and wallet

- After `pqai2` activation, paying to the new output is standard. Spending it is standard if the
  witness is within the relay limits of the witnesses DIP (25 000 bytes, and its density of ECDSA
  checks), the leaf version is `0xd0` and the leaf script contains no `OP_SUCCESSx`. Before
  activation paying to it and spending it are not standard.
- The dust threshold assumes a spend of 371 virtual bytes (41 bytes and a witness of 5275 at the
  witness discount of 16): 1242 duffs at the default rate (P2PKH: 546).
- A spend refused only for an upgrade hook, or one that the freeze makes invalid, does not get the
  relaying peer punished: it was valid one block earlier.
- There is no relay rule against creating an output that the freeze will freeze. Other software
  may create one; it simply freezes.
- **From the lock-in of the freeze**, the wallet makes no output of more than 100 DASH whose spend
  rests on ECDSA alone (P2PKH, P2PK, bare multisig, P2SH), change included. Every RPC that builds
  a transaction, `sendall` included, returns an error instead.
- **Until `pqai2` is active for the next block**, post-quantum outputs are not standard. Change of
  100 DASH or less may then go to an ordinary address. Where no change of that kind is possible, the
  wallet returns an error that says so instead of making a transaction that relay refuses.
- **From the block for which `pqai2` is active**, the wallet sends its change to a post-quantum
  address. Post-quantum change and payouts are relied on only from then.
- **From the activation**, it does not offer such coins for a payment and lists them as not
  spendable, and it puts aside the payments it sent that the freeze makes invalid.
- **From the activation**, a masternode collateral that the freeze exempts is offered only where it
  is chosen, and the wallet builds no transaction that does not pay all of it to its withdrawal
  address. From the lock-in of the freeze it prepares no shared registration.
- A governance proposal's collateral transaction may also have post-quantum outputs, such as
  change, when it is mined in a block for which `pqai2` is active. Its other outputs are still
  P2PKH or unspendable, and the burn it must carry is unchanged.

## Masternode payouts

A masternode's payout and collateral scripts may be post-quantum outputs from
`PQMasternodePayoutHeight`, and, where the chain parameter `PQMasternodePayoutsWithFreeze` is set,
from the first block for which the freeze is locked in and `pqai2` is active, so that owners can
move in time.
`PQMasternodePayoutsWithFreeze` is set on every network, and `PQMasternodePayoutHeight` is unset
on mainnet and testnet. So Dash Platform must parse post-quantum payout and withdrawal scripts
before `ecdsa_freeze` is scheduled there: otherwise masternodes could be paid, and withdraw their
collateral, only to outputs that the freeze freezes.

## Removed from earlier drafts

Earlier drafts of this DIP retired ECDSA-only spending of every amount a grace period after a
"tripwire proof": a spend, in a block, of an output of a secp256k1 key with no known private key.
The tripwire key, the proof and its bounty, the grace period, the retirement epoch and era of
InstantSend locks, and the suspension of asset unlocks, hard-fork signals, quorum commitments and
superblocks are not part of this DIP any more. A freeze that the network signals replaces them.
Earlier drafts also defined a Base58Check address for the output; dashpay/dips#204 defines its
address instead.

Earlier drafts checked every signature with `OP_CHECKSIG`, whose key began with a byte that named
the scheme (SHRINCS, SLH-DSA-SHA2-128s, ML-DSA-44, ML-DSA-65 or ECDSA), and accepted any non-empty
signature for a key type not defined yet. They tagged the tree and the signature hash with tags of
their own and limited every element to 8000 bytes. Each scheme now has its own opcodes, unknown
opcodes are `OP_SUCCESSx`, the tags and the signature message are those of BIP 341 and BIP 342, and
SHRINCS and ML-DSA-44 are not defined.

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
without this DIP. The two-leaf address of type 4 is spent through its ML-DSA-65 leaf from the
lock-in of the freeze.

New RPCs: `pqgetnewaddress`, `pqkeypoolrefill`, `pqgetwalletinfo`, `getpqinfo`. `getpqinfo` reports
`ecdsa_freeze` with `locked_in` (the lock-in of the freeze), `active` and the `threshold` of 100 DASH.

## Compatibility

- Nodes: hard fork at `pqai2`; soft fork at `ecdsa_freeze`, which the release that defines it
  never activates and a later release that schedules it follows without signalling. Until the
  freeze activates nothing changes for existing outputs.
- Light clients and explorers: must parse the `OP_2 <32 bytes>` script and its address
  (dashpay/dips#204), and, from the freeze, should not show a large ECDSA-only coin as spendable.
- Dash Platform: masternode payouts to the new outputs stay closed on mainnet and testnet until
  Platform parses them (`PQMasternodePayoutHeight`), or until the freeze is locked in, which
  is therefore scheduled only after Platform parses them.
- InstantSend: unchanged until the lock-in of the freeze; see above.

## Open issues

- A node refuses an AssumeUTXO snapshot of a chain on which `pqai2` is active. Such a node records
  for each block whether it was connected under these rules, and connects again at start the
  blocks that lack the record; the blocks below a snapshot's base have none until the background
  chain state reaches them. Accepting such snapshots needs that check to count those blocks as
  covered by the background chain state.
- A shared masternode registered before the freeze activates keeps its collateral at the shared
  collateral script, which only a dissolution spends, and the freeze refuses the dissolution: the
  collateral stays where it is. A dissolution that the freeze accepts is in planning.

## Test vectors

[`dip-pq-outputs-tripwire/gen_vectors.py`](dip-pq-outputs-tripwire/gen_vectors.py) computes these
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

The freeze, for an input whose scripts succeed once the freeze is active (the unit tests of
`src/test/pq_script_tests.cpp` and `src/test/pq_chain_tests.cpp` and `test/functional/feature_ecdsa_freeze.py`
check them):

| Spent output | Value | Signatures checked | Frozen |
|---|---|---|---|
| P2PKH | 100.00000000 | ECDSA | no |
| P2PKH | 100.00000001 | ECDSA | yes |
| P2PKH 100.00000001 and P2PKH 100.00000000 in one transaction | | ECDSA, ECDSA | the first input; the transaction is invalid |
| P2PK, bare 1-of-1 multisig, P2SH 1-of-1 multisig | 150 | ECDSA | yes |
| P2SH of `OP_TRUE` | 150 | none | no |
| leaf `<ecdsa key> OP_CHECKSIGVERIFY <ML-DSA-65 key> OP_CHECKMLDSA65SIG` | 150 | ECDSA and post-quantum | no |
| leaf with a secp256k1 key alone | 150 | ECDSA | yes |
| leaf with `OP_CHECKMLDSA65SIG` or `OP_CHECKSLHDSA128SSIG` | 150 | post-quantum | no |
| leaf `<ecdsa key> OP_CHECKSIGVERIFY OP_SUCCESS192` (`0xc0`) | 150 | none (the leaf does not run) | no |
| leaf `<key> OP_CHECKSIG OP_NOT` with an empty signature | 150 | none (a failed check) | no |
| collateral with a withdrawal address in force (dashpay/dips#200) | 1000 | ECDSA | no |

Key derivation: `src/wallet/test/hardenedtree_tests.cpp` checks the master node and the eight
paths that `key-wallet` pins (`key-wallet/src/derivation_hardened.rs` at `d57ba6ed19da`), from the mnemonic
`abandon … about`. `key-wallet`'s own tests give the same values.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
