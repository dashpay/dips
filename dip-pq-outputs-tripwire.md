<pre>
  DIP: XXXX
  Title: Post-Quantum Outputs and an ECDSA Tripwire
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Consensus (hard fork)
  Created: 2026-12-03
  License: MIT License
</pre>


## Abstract

This DIP adds an output type whose security does not rest on secp256k1, and an objective trigger
for retiring ECDSA. The output commits to the Merkle root of a tree of scripts. A script checks
signatures with typed keys: a post-quantum scheme, secp256k1 ECDSA, or both. The tripwire is a
secp256k1 key that nobody has the private key of; a block that spends an output of it proves that
ECDSA can be forged, and a grace period later a spend that rests on ECDSA signatures alone is
invalid. Nothing happens to existing coins before that block.

## Motivation

Every Dash coin is controlled by a secp256k1 key. If discrete logarithms on secp256k1 become
computable, coins whose public key is on chain can be taken at any time, and other coins while
their spend waits in the mempool. Nobody can tell from outside how close that is. This DIP
separates two decisions: a place to move to, available from activation and optional; and a
retirement of ECDSA that starts only when the chain holds a proof that ECDSA is broken, which only
someone who has broken it can produce.

## Activation

Everything here activates with the second post-quantum deployment, `pqai2`
(`Consensus::DEPLOYMENT_PQAI2`, version bit 17, EHF, `NEVER_ACTIVE` on mainnet and testnet;
devnets and regtest may signal it from genesis). Before `pqai2` is active no consensus or relay
rule changes, `OP_2 <32 bytes>` is a non-standard script with no address, and a wallet writes no
new record.

Activation is a hard fork: a spend of the new output pushes elements over 520 bytes, which a node
that has not upgraded rejects. The retirement of ECDSA, taken alone, is a soft fork.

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
lets either sign: the ECDSA leaf is cheap until the retirement and stops working with it.

## The tripwire

The tripwire key is `0x02 || SHA256(tag || counter)` for the smallest 32-bit big-endian counter
that gives a secp256k1 x-coordinate, with the tag
`"Dash PQ tripwire: secp256k1 point with unknown discrete logarithm"`. It is
`02bc0372…9523d` (counter 4). Nobody can know its private key.

A **tripwire proof** is a transaction input, in a block for which `pqai2` is active, that spends a
pay-to-pubkey or pay-to-pubkey-hash output of that key. The first block of the chain that holds
one sets `tripwire_height`. Anyone may fund a bounty at the key, with a pay-to-pubkey-hash output
that every wallet can make; it pays whoever can claim it, which is the incentive to publish a
break.

**The tripwire is the only trigger.** A retirement of ECDSA without a proof is not part of this
DIP; if the network wants one, it is a later soft fork with its own deployment.

## Retirement of ECDSA-only spending

`retirement_height = tripwire_height + grace`. The grace is 4032 blocks on mainnet, 864 on
testnet and devnets, 100 on regtest. No chain but regtest may have one shorter than two DKG
cycles of its InstantSend quorums, their mining window and the signing offset (634 blocks with
mainnet's quorums).

From `retirement_height` on, an input is invalid if its scripts verified at least one ECDSA
signature and no post-quantum signature (a check against an unknown key type counts as
post-quantum). This holds for every output type: P2PKH, P2SH and the ECDSA leaf of a new output
alike. Scripts that need no signature, and scripts that also check a post-quantum signature, keep
working. The same block on stops what only an ECDSA or BLS signature authorises outside a
transaction input:

- provider transactions need a post-quantum authorising signature. Where the masternode keys DIP
  ("Post-Quantum Masternode Keys and the Predefined Withdrawal Address") is active:
  - `ProUpServTx` and `ProUpRevTx` are valid only for a masternode that has registered its
    operator lattice key, and are signed with it; otherwise `bad-protx-bls-retired`. The same
    holds from the switch to BLS24-509 quorums, if that comes first.
  - `ProUpRegTx` is valid only for a masternode that has registered its owner lattice key, and is
    signed with it; otherwise `bad-protx-ecdsa-retired`.
  - The key-registration transaction is valid only if the owner's lattice key authorises it.
    Authorisation by the ECDSA owner key or the BLS operator key gives
    `bad-protx-pq-auth-retired`.
  - The shared-masternode transactions, registrations with external collateral, and every other
    provider transaction that an ECDSA key authorises are invalid (`bad-protx-ecdsa-retired`).

  BLS24-509 keys never sign provider transactions. Without that DIP no lattice key exists, and
  every provider transaction that an ECDSA or BLS key authorises is invalid;
- asset unlocks and masternode hard-fork signals are invalid;
- no superblock is paid, and a quorum commitment no longer counts against a masternode.

A masternode's payout and collateral scripts may be post-quantum outputs from
`PQMasternodePayoutHeight`, and, where the chain parameter `PQMasternodePayoutsWithRetirement` is
set, from the block that holds the tripwire proof. Both are unset on mainnet and testnet until
Dash Platform can parse such a payout.

## InstantSend lock epochs

InstantSend lock epochs are specified in the section "InstantSend lock epochs" of the DIP
Post-Quantum Masternode Keys and the Predefined Withdrawal Address (dashpay/dips#200): the
version 2 `ISDLOCK`, the partition of the epoch numbers, the request ids of an epoch and their test
vectors, acceptance, storage and binding, forgetting and signing. This DIP defines the fixed epoch
1, the retirement epoch, and the rule that follows.

## InstantSend at the retirement

**The signers.** Once a tripwire proof is in a block, masternodes sign no lock for a transaction
that the retirement makes invalid, nor for one that spends from such a transaction in the mempool.
They count a parent as locked only by a lock that will still bind once ECDSA is retired. They sign
no lock for a transaction that is already in a block until the best ChainLock covers the block
before the retirement; from then on every block that no ChainLock covers has ECDSA retired, and a
transaction in one is locked after the fact under epoch 1.

**The retirement epoch.** A lock of epoch 1 is accepted only where the tripwire proof is in the
chain of the tip; before that it is dropped as a lock of an unknown version is. With the proof in
the chain, the era is 1, a masternode signs every transaction under epoch 1 and none under epoch 0,
and a lock of any epoch other than 0, whichever DIP gives it its epoch, is signed only by a quorum
of the new era: one whose cycle (the block its `cycleHash` names) is in the chain at a height of at
least `retirement_height − grace`, the height of the proof. A transaction with an input whose
selected quorum is older waits for one of the new era.

**The rule.** A lock binds the block built on block `P` if ECDSA is not retired for that block, or
if its epoch is neither 0 nor an event epoch of era 0 and the cycle of its quorum is in the chain
of `P` at a height of at least `retirement_height − grace`. This is what the retirement asks of
every lock; a DIP that gives a lock another epoch may ask more of it, and the lock binds only if
every such DIP lets it. The members of such a quorum knew of the retirement when they were chosen
and lock nothing it makes invalid. Every node judges each block by its own height: below the
retirement every lock binds, as on develop; at or above it only those locks.

**Forgetting.** Once the best ChainLock is in the active chain at or above `retirement_height`,
every lock that a quorum of the old era signed is forgotten: every lock of epoch 0 and of an event
epoch of era 0, and every lock whose quorum's cycle is in the active chain below the proof, among
the four cycles before the cycle of the proof (no older quorum is still selected to sign). Until
then it stays: a chain may still go back below the retirement, where it binds. A node starts with
the best ChainLock that the coinbase of its tip carries, which covers at most the tip's parent: a
node restarted with the retirement block as its tip forgets the older locks again once the
ChainLock over that block arrives or the next block is connected, and one restarted later forgets
them from its start. A node whose chain changes so that a lock binds again, back below the retirement or to
a branch that holds the cycle of the lock's quorum, removes from its mempool every transaction that
conflicts with that lock. From the retirement on, a payment in no block counts as locked, for the
wallet and for every RPC, only by a lock that binds the next block.

**First cost.** A payment from post-quantum outputs that was locked before the proof, and that is
still in no block at the retirement, loses that lock there. It stays valid; masternodes lock it
again under epoch 1, and until then it waits for a block, about one block on mainnet. Its lock is
at least the grace period old, 4032 blocks on mainnet, because no lock of epoch 0 is signed after
the proof.

**Second cost.** From the proof until a quorum of the new era holds each place in the quorum
rotation, a payment with an input that falls to an older quorum is not locked, and waits for a
ChainLock. The first cycle that begins after the proof brings such quorums once its commitments
are mined, so for up to about one cycle all payments wait, and fewer as the places are taken. A
place whose DKG fails waits for the next cycle. With the grace period of two cycles, the mining
window and the signing offset, a place still held by an older quorum at the retirement takes 13
failed DKGs in a row there on mainnet, 2 on testnet.

## Relay policy

- After activation, paying to the new output is standard. Spending it is standard if the
  `scriptSig` is at most 25 000 bytes, the leaf version is `0xd0` and every key in an executed
  check has a known type.
- The dust threshold assumes a 650-byte spend: 2079 duffs at the default rate (P2PKH: 546).
- A spend refused only for an upgrade hook, or one that rests on ECDSA alone after the retirement,
  does not get the relaying peer punished.

## Wallet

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
without this DIP.

New RPCs: `pqgetnewaddress`, `pqkeypoolrefill`, `pqgetwalletinfo`, `getpqinfo`. After the retirement
the wallet puts aside the payments that the retirement makes invalid and offers its post-quantum
coins.

## Compatibility

- Nodes: hard fork at `pqai2`. Until a tripwire proof, nothing changes for existing outputs.
- Light clients and explorers: must parse the 52-character address and the `OP_2 <32 bytes>`
  script; they need no new consensus code before the retirement.
- Dash Platform: masternode payouts to the new outputs stay closed on mainnet and testnet until
  Platform parses them (`PQMasternodePayoutHeight`).
- InstantSend: unchanged until a tripwire proof; see above for the retirement.

## Test vectors

`src/test/pq_script_tests.cpp` (`dip_test_vectors`) checks these, and
`contrib/pqsig/gen_dip_vectors.py` computes them from this text with no code of the implementation.

```
Tripwire key          02bc037283009246c426ddbaf5d310790b31e58da8e3af9a67f13c415249f9523d   (counter 4)
  HASH160             529a6642dae95ae305e71872372c106f0a1175ec
  mainnet address     XiDcCr21QL3cpqkoxEhwHKVaFzYSa5ogY2
  testnet address     yTrDDo6SqshhAagMX62LKLuvYH2p45VYSm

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

Key derivation: `src/wallet/test/hardenedtree_tests.cpp` checks the master node and the eight
paths that `key-wallet` pins (`key-wallet/src/derivation_hardened.rs` at `d57ba6ed19da`), from the mnemonic
`abandon … about`. The SLH-DSA public keys there are checked as well. `key-wallet`'s own tests give the
same values.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. Licensed under the MIT License.
