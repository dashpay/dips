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
Merkle root of a tree of scripts. A script checks signatures with typed keys: a post-quantum
scheme, secp256k1 ECDSA, or both. Once the deployment `ecdsa_freeze` is active, an input that
spends an output of more than 100 DASH is invalid if its scripts checked an ECDSA signature and no
post-quantum one. Nothing happens to existing coins before that deployment activates, and the
release that defines it does not activate it.

## Motivation

Every Dash coin is controlled by a secp256k1 key. If discrete logarithms on secp256k1 become
computable, coins whose public key is on chain can be taken at any time, and other coins while
their spend waits in the mempool. Nobody can tell from outside how close that is. This DIP
separates two decisions: a place to move to, available from activation and optional; and a
freeze of large coins that rest on ECDSA alone, defined now so that every node already enforces
it when a later release has masternodes signal it. A freeze limited to coins above 100 DASH keeps
small payments working with every existing wallet while making a large theft impossible.

## Activation

The output type and its rules activate with the second post-quantum deployment, `pqai2`
(`Consensus::DEPLOYMENT_PQAI2`, version bit 17, EHF, `NEVER_ACTIVE` on mainnet and testnet;
devnets and regtest may signal it from genesis). Before `pqai2` is active no consensus or relay
rule changes, `OP_2 <32 bytes>` is a non-standard script with no address, and a wallet writes no
new record.

Activation of `pqai2` is a hard fork: a spend of the new output pushes elements over 520 bytes,
which a node that has not upgraded rejects. The freeze, taken alone, is a soft fork.

## The output type

**Script.** `OP_2 <root>`: the bytes `0x52 0x20` followed by the 32-byte root. Any other script,
including another encoding of the push, is not this output type.

**Tree.** BIP 341's construction under this type's own tags:

```
leaf_hash   = SHA256(SHA256("DashPQ/leaf")   || SHA256("DashPQ/leaf")   || leaf_version || compact_size(len(script)) || script)
branch_hash = SHA256(SHA256("DashPQ/branch") || SHA256("DashPQ/branch") || min(a, b) || max(a, b))
```

A tree with one leaf has `root = leaf_hash`. Depth is at most 128. The only leaf version defined
is `0xd0`.

**Address.** Base58Check of a two-byte prefix and the root, 52 characters:

| Network | Prefix bytes | First characters |
|---|---|---|
| Mainnet | 208, 102 | `Xq` |
| Testnet, devnets, regtest | 181, 91 | `Tq` |

## Spending

The `scriptSig` is push-only, minimally encoded, at most 100 000 bytes, with at least two and
at most 1000 elements, each at most 8000 bytes. From the top: the control block
(`leaf_version | 1`, then `32 × m` bytes of path, `m ≤ 128`), the leaf script, and the leaf
script's initial stack. So a leaf script is at most 8000 bytes, and its initial stack at most 998
elements.

1. Fail if the control block's low bit is 0 or its length is not `1 + 32m`.
2. Compute the leaf hash, fold in the path, and fail unless the result is `root`.
3. If the leaf version is not `0xd0`, succeed (an upgrade hook; relay refuses it).
4. Run the leaf script on the initial stack under the rules below. It must end with exactly one
   true element. A one-leaf tree is executed like any other.

Post-quantum inputs do not count toward the legacy signature-operation limits; their checks are
bounded by the validation budget.

## Leaf scripts

Version `0xd0` scripts follow the legacy rules with these changes:

- `OP_CHECKSIG` and `OP_CHECKSIGVERIFY` take `<signature> <key>` and dispatch on the key's first
  byte:

  | First byte | Scheme | Key | Signature element |
  |---|---|---|---|
  | `0x01` | SHRINCS | 49 bytes | signature plus 1 hash-type byte |
  | `0x02`, `0x03` | secp256k1 ECDSA, compressed | 33 bytes | strict DER, low S, plus 1 hash-type byte |
  | `0x10` | SLH-DSA-SHA2-128s | 33 bytes | 7856 bytes plus 1 hash-type byte |
  | `0x00`, `0x04`, `0x06`, `0x07` | invalid: the script fails | | |
  | other | unknown: succeeds for a non-empty signature, costs 50, counts as a post-quantum check | | |

  An empty key, or a known type of the wrong length, fails the script. An empty signature pushes
  false without failing or costing anything. A non-empty signature that does not verify fails the
  script.
- `OP_CHECKMULTISIG(VERIFY)`, `OP_CHECKDATASIG(VERIFY)` and `OP_CODESEPARATOR` fail the script
  wherever they appear.
- `OP_DUP`, `OP_2DUP`, `OP_3DUP`, `OP_OVER`, `OP_2OVER`, `OP_PICK`, `OP_TUCK` and `OP_IFDUP` fail
  if they would copy an element over 520 bytes. Pushes in the leaf script and results of
  `OP_CAT` stay at 520 bytes.
- Minimal pushes, minimal `OP_IF`/`OP_NOTIF` arguments and a clean stack are consensus.
- The operations (201) and stack depth (1000) limits apply to the leaf script. Its size is
  bounded by the 8000 bytes of an element, so the script size limit (10 000) is never reached.

**Validation budget.** Each input has `50 + size of its scriptSig` to spend. A check with a
non-empty signature costs 50 (ECDSA and unknown types), 500 (SHRINCS) or 1000 (SLH-DSA); the
script fails if the budget goes below zero.

## Signature hash

```
sighash = SHA256(SHA256("DashPQ/sighash") || SHA256("DashPQ/sighash") || data)
```

`data` is, in order: epoch `0x00`; `hash_type`; `nVersion` and `nType` (two little-endian 16-bit
integers); `nLockTime`; unless `ANYONECANPAY`, the SHA-256 of all outpoints, of all spent amounts,
of all spent `scriptPubKey`s (serialised) and of all `nSequence`s; if `ALL`, the SHA-256 of all
outputs; always, the SHA-256 of the special-transaction payload as serialised (compact-size length
and bytes; `0x00` for none); if `ANYONECANPAY`, this input's outpoint, spent output and
`nSequence`, otherwise its index (4 bytes, little-endian); if `SINGLE`, the SHA-256 of the output
with this input's index; the leaf hash; the key's type byte.

`hash_type` is `ALL` (1), `NONE` (2) or `SINGLE` (3), optionally `| ANYONECANPAY` (0x80); any other
value, or `SINGLE` without a matching output, fails the check. SHRINCS and SLH-DSA sign the 32-byte
`sighash` with an empty context; ECDSA signs it as the digest.

## Signature schemes

**SLH-DSA-SHA2-128s** (FIPS 205): key 32 bytes after the type byte, signature 7856 bytes.

**SHRINCS** (draft BIP, reference commit `ab78e53e`): key 48 bytes after the type byte; a
stateful one-time path (548 bytes for the first signature of a key) and a stateless path of 5777
bytes. Verification accepts either. The wallet of this implementation signs on the stateless path
only.

**Every scheme is a leaf, and choosing one is a wallet's choice.** Consensus accepts SHRINCS on both
paths, SLH-DSA, and ML-DSA (defined together with the witness, which carries its keys). A wallet
commits to any primary leaf with any fallback leaf in one output. Which leaves users get is decided
later, by wallets, with no change to consensus. The Core wallet's default, for now, is one SHRINCS
leaf signed on the stateless path.

**Hybrids** need no mechanism. Both keys in one leaf
(`<ecdsa key> OP_CHECKSIGVERIFY <pq key> OP_CHECKSIG`) require both signatures. A leaf for each key
lets either sign: the ECDSA leaf is cheap, and from the freeze it no longer spends more than 100 DASH.

## Deployment of the freeze

The freeze is the deployment `ecdsa_freeze` (`Consensus::DEPLOYMENT_ECDSA_FREEZE`), EHF
(DIP-0023), version bit 18, no timeout:

| Network | Start | Window | Threshold start / minimum | Falloff |
|---|---|---|---|---|
| Mainnet | the release that ships it (to be set) | 4032 | 3226 / 2420 | 5 |
| Testnet | the release that ships it (to be set) | 100 | 80 / 60 | 5 |
| Devnets | 0 | 120 | 96 / 72 | 5 |
| Regtest | 0 | 250 | 200 / 150 | 5 |

**Follow-only.** The release that defines the deployment has its masternodes sign no EHF signal
for it. Its nodes accept and count a signal that a later release mines, so that release activates
the freeze on every node of this one. Tests and devnets activate it by miner signalling instead
(`-vbparams` with EHF off).

**After `pqai2`.** The deployment counts signals whatever the state of `pqai2`, but the freeze,
its lock-in included, applies to a block only where `pqai2` is active for that block as well:
without post-quantum outputs a frozen coin would have nowhere to go. A chain on which
`ecdsa_freeze` became active first is frozen from the first block on which `pqai2` is active.

**Timing.** The deployment is locked in for at least one window before it is active: about seven
days on mainnet, 100 blocks on testnet. The lock-in already changes what masternodes and wallets
do (below); consensus changes at activation.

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
| leaf check with a secp256k1 key | ECDSA |
| leaf check with any other key type, known or unknown | post-quantum |

So an input that checks no signature (a hash lock, a time lock alone) is not frozen: ECDSA never
protected it. Neither is a hybrid leaf that checks an ECDSA and a post-quantum signature. A check
with an empty signature that pushes false does not count.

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

**From the lock-in, masternodes sign no lock for a transaction in the mempool that the freeze
makes invalid**, nor for one that spends from such a transaction there. Such a transaction is
valid until the activation, so a miner takes it after the usual wait for a lock, and ChainLocks
do not stall. A transaction that is already in a block is locked as before, after the fact.

A lock signed before the lock-in binds as any lock does and is never forgotten. Its transaction
stays valid for at least the whole lock-in window, so a locked payment is normally mined within
blocks. In the remaining case, a locked transaction that no block takes for more than a window,
the lock holds the transaction's other inputs, which belong to its signer; its frozen input could
not move anyway. Every node treats the lock alike, so this costs no consensus.

InstantSend locks keep the format of version 1; this DIP defines no lock epoch.

## Relay policy and wallet

- After `pqai2` activation, paying to the new output is standard. Spending it is standard if the
  `scriptSig` is at most 25 000 bytes, the leaf version is `0xd0` and every key in an executed
  check has a known type.
- The dust threshold assumes a 650-byte spend: 2079 duffs at the default rate (P2PKH: 546).
- A spend refused only for an upgrade hook, or one that the freeze makes invalid, does not get the
  relaying peer punished: it was valid one block earlier.
- There is no relay rule against creating an output that the freeze will freeze. Other software
  may create one; it simply freezes.
- **From the lock-in**, the wallet makes no output of more than 100 DASH whose spend rests on
  ECDSA alone (P2PKH, P2PK, bare multisig, P2SH), change included, and sends its change to a
  post-quantum address. Every RPC that builds a transaction, `sendall` included, returns an error instead.
- **From the activation**, it does not offer such coins for a payment and lists them as not
  spendable, and it puts aside the payments it sent that the freeze makes invalid.
- **From the activation**, a masternode collateral that the freeze exempts is offered only where it
  is chosen, and the wallet builds no transaction that does not pay all of it to its withdrawal
  address. From the lock-in it prepares no shared registration.
- A governance proposal's collateral transaction may also have post-quantum outputs, such as
  change, when it is mined in a block for which `pqai2` is active. Its other outputs are still
  P2PKH or unspendable, and the burn it must carry is unchanged.

## Masternode payouts

A masternode's payout and collateral scripts may be post-quantum outputs from
`PQMasternodePayoutHeight`, and, where the chain parameter `PQMasternodePayoutsWithFreeze` is set,
from the first block at which `ecdsa_freeze` is locked in, so that owners can move in time.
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

The 32-byte key is expanded into the seed of the scheme's key generation with HKDF-SHA256: info
`"SLH-DSA-SHA2-128s"`, 48 bytes, for SLH-DSA (as `dashcore-crypto` does); info `"SHRINCS"`, 48 bytes,
for SHRINCS. A secp256k1 key in a leaf is the 32 bytes themselves. It is derived in this tree, not
by BIP 32, because a descriptor wallet stores its BIP 32 master public key unencrypted. The
wallet has one account and no change chain. The shape is the address type: 1 SHRINCS, 2 SLH-DSA,
3 hybrid, 4 either of ECDSA and SHRINCS, 5 either of SHRINCS and SLH-DSA (`address_type`
`shrincs-slhdsa`). Its level keeps one key out of several addresses. **F (`64'`), the shape level
and the key types of SHRINCS (`10`) and of a secp256k1 key in a leaf (`0`) are placeholders**
until `key-wallet` defines them. Platform's numbers are used where
`key-wallet` has them: SLH-DSA `8`, ML-DSA-65 `5`.

A wallet without its mnemonic has no post-quantum addresses: the tree starts from the seed, and a
BIP 32 fallback would put the keys under a master key whose public half the wallet file holds. It
is told so once post-quantum outputs are active on its chain; before that it loads as it does
without this DIP. The two-leaf address of type 4 is spent through its SHRINCS leaf from the
lock-in of the freeze.

New RPCs: `pqgetnewaddress`, `pqkeypoolrefill`, `pqgetwalletinfo`, `getpqinfo`. `getpqinfo` reports
`ecdsa_freeze` with `locked_in`, `active` and the `threshold` of 100 DASH.

## Compatibility

- Nodes: hard fork at `pqai2`; soft fork at `ecdsa_freeze`, which the release that defines it
  follows without signalling. Until the freeze activates nothing changes for existing outputs.
- Light clients and explorers: must parse the 52-character address and the `OP_2 <32 bytes>`
  script, and, from the freeze, should not show a large ECDSA-only coin as spendable.
- Dash Platform: masternode payouts to the new outputs stay closed on mainnet and testnet until
  Platform parses them (`PQMasternodePayoutHeight`), or until `ecdsa_freeze` is locked in, which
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

`src/test/pq_script_tests.cpp` (`dip_test_vectors`) checks these, and
`contrib/pqsig/gen_dip_vectors.py` computes them from this text with no code of the implementation.

```
Root 000102…1f        mainnet  Xq2RrfSBvQJw4eQ6vSrQHQs7jPSvyc5fbr4iSNdjV99N7LVahLSd
                      testnet  Tq12EN9xqstnGC1yERpToDnNVamYYA1maGDR9RdcNHb5EyHrR88U
                      script   5220000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Leaf A  script        21100102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f20ac
                      (SLH-DSA key 0102…20, OP_CHECKSIG)
        leaf hash     469005860639b70e270dcf9b76691037b25ebbcc1864c7a969407d018c76416a
        one-leaf tree mainnet  Xq2xvzLfz9b9WdCJCLpDX7SVNL6N29pXmKm2AW4yFG1TKcCpgv9j
                      testnet  Tq1ZJh4SudAziApAWKnH2vMk8XQyahkdjjuisZ4r8QTATEye7NiP
                      control  d1
Leaf B  script        31010102…2f30ac   (SHRINCS key 0102…30, OP_CHECKSIG)
        leaf hash     ffbf7a80a03a5f76ee14be30ef94939b6f30bcc23b74540dbbe2500924c103b0
Leaf C  script        210279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798ac
                      (ECDSA key: the generator point, OP_CHECKSIG)
        leaf hash     6e083c7c4c0e68871137e3b582cb9f20a1617290589d705a2a992bc663f644ac
Tree of A and B       root     b5f1d484fbbb53afdede90802432d51bf1d931318d98dd46f7791fe35a2d9d33
                      mainnet  Xq3oz6T5kgdzmVzAHdtdJNKfjCMfUEfEq646thvovsAnWeLT8CPM
                      control for A   d1 || leaf hash of B
                      control for B   d1 || leaf hash of A
```

Signature hashes. Version 2, type 0, lock time 7, no payload; inputs `0100…00:0` (sequence
`0xfffffffe`) and `0200…00:1` (sequence `0xfffffffd`); outputs 40.00000000 to `51` and 2.00000000
to `527551`. Input 0 spends 50.00000000 at the one-leaf tree of leaf C, input 1 spends 30.00000000
at the tree of A and B.

```
input 0, leaf C, key type 02, ALL                 74b0db6c246606f273b31ee5294d493176457a5dbdafb068f9b069435d158f3c
input 1, leaf A, key type 10, ALL                 a6c956caae95d2c0f7a5e7be21f96099ab2a2b7dffd8e6891856b32bea0a9bf6
input 1, leaf B, key type 01, ALL                 f9573f248bb28d537beba1b5c888f9cfbdfa37e35974a613f1763f3763034808
input 1, leaf B, key type 01, NONE                e136a39fbae9cfa4fe66375bdc71bee88a902ceeced09706f5909bbd3361466e
input 1, leaf B, key type 01, SINGLE              486a5a386c3279c93124b358dd32c262c11b2ebf92791d079a730c956d0f8b17
input 1, leaf B, key type 01, ALL|ANYONECANPAY    797e2a6b51032e7e27a5aab80ccc8fca5657143983a2548a63f3f4aaae96b0ec
input 1, leaf B, key type 01, NONE|ANYONECANPAY   346863dc5f6139f74199d84595794970b7970b74efdef7b474253736a6246b50
input 1, leaf B, key type 01, SINGLE|ANYONECANPAY 2df0e77698ec6182394c6712fb092751493bf85cd4f19654f711d8ff5ac30fdc
```

The same transaction with version 3, type 8 and the 16-byte payload `a0a1…af`:

```
input 0, leaf C, key type 02, ALL                 cef87661a593a509f1ba83a2131bfc5c8fdeca70807145fba11b1949300a1044
input 1, leaf A, key type 10, ALL                 9cee19ef939ac1a0f2da513056086e04645d29d31e50225f1be9b4f20b5cbb48
input 1, leaf B, key type 01, ALL                 da0a918b8c517eff99579fccd66962bf2236e90832e13dc2325efcb2138b337d
```

SHRINCS and SLH-DSA vectors: `src/test/data/pqsig_shrincs.json` (from the reference at
`ab78e53e`) and `src/test/data/pqsig_slhdsa_acvp.json` (NIST ACVP).

The freeze, for an input whose scripts succeed once the freeze is active (the unit tests of
`src/test/pq_script_tests.cpp` and `test/functional/feature_ecdsa_freeze.py` check them):

| Spent output | Value | Signatures checked | Frozen |
|---|---|---|---|
| P2PKH | 100.00000000 | ECDSA | no |
| P2PKH | 100.00000001 | ECDSA | yes |
| P2PKH 100.00000001 and P2PKH 100.00000000 in one transaction | | ECDSA, ECDSA | the first input; the transaction is invalid |
| P2PK, bare 1-of-1 multisig, P2SH 1-of-1 multisig | 150 | ECDSA | yes |
| P2SH of `OP_TRUE` | 150 | none | no |
| leaf `<ecdsa key> OP_CHECKSIGVERIFY <SHRINCS key> OP_CHECKSIG` | 150 | ECDSA and post-quantum | no |
| leaf with a secp256k1 key alone | 150 | ECDSA | yes |
| leaf with a SHRINCS or SLH-DSA key | 150 | post-quantum | no |
| leaf `<key> OP_CHECKSIG OP_NOT` with an empty signature | 150 | none (a failed check) | no |
| collateral with a withdrawal address in force (dashpay/dips#200) | 1000 | ECDSA | no |

Key derivation: `src/wallet/test/hardenedtree_tests.cpp` checks the master node and the eight
paths that `key-wallet` pins (`key-wallet/src/derivation_hardened.rs` at `d57ba6ed19da`), from the mnemonic
`abandon … about`. The SLH-DSA public keys there are checked as well. `key-wallet`'s own tests give the
same values.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
