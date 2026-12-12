<pre>
  DIP: XXXX
  Title: Witnesses for Post-Quantum Spends
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Consensus (hard fork)
  Created: 2026-12-05
  License: MIT License
</pre>

## Abstract

The spending data of a post-quantum output (signature, leaf script, control block) moves from
the `scriptSig` into a per-input witness, serialized as BIP 144 serializes it. The `scriptSig`
of such an input is `OP_RETURN` followed by a 32-byte hash of its witness, so the transaction
id still commits to every byte of the witness. There is no second transaction id and no
commitment in the coinbase. Witness bytes count a quarter towards block cost and fee size,
have a cap of their own per block, and are counted against the block's signature operations.

## Motivation

A post-quantum signature is 3.3 to 16.2 kB where an ECDSA input is 148 bytes. In the `scriptSig`
it is paid for at the full rate, counts in full against the block size, and is kept for as
long as the block. A witness that the txid commits to keeps every guarantee that names a
transaction by its id (InstantSend locks, ChainLocks, Merkle proofs, the mempool, relay)
while letting signatures be discounted, and leaves room to drop them from old blocks later. It must ship with post-quantum outputs:
once those are active with their data in the `scriptSig`, any other form needs a new output
version and a second migration.

## Activation

This DIP activates together with post-quantum outputs on the v25.1 Enhanced Hard Fork
deployment (the second deployment after `DEPLOYMENT_PQAI`; `useEHF = true`). It has no
deployment of its own.

- On a chain whose parameters do not schedule the deployment, nothing in this DIP applies, a
  transaction is never read in the extended form, and a node differs from one without this
  DIP only in its protocol version (70243), in the message length limit and in the memory an
  input takes (an empty witness, 24 bytes on a 64-bit machine).
- On a chain that schedules it, the parser reads the extended form from start-up; the
  consensus rules apply from the first block for which the deployment is active.

**Activation before the parent is connected.** Whether an EHF deployment is active for a block
follows from a record made when the block's parent is connected. For a block whose parent is
not connected a node answers: *inactive* where the parent's median time is before the start
time, the window the block is in starts below the minimum activation height, or the state at
the closest ancestor that the node has connected, on its active chain or on a branch it has
left, cannot reach ACTIVE by the block's height (one state step per window end); *active* where
that state is ACTIVE, or LOCKED_IN and the block lies past the next window end; *unknown*
otherwise. An *unknown* block is requested with witnesses, from a peer that sends
them. If it has neither a witness nor an input whose `scriptSig` is a commitment (see below), it
is judged the same under both answers and is accepted as a block is today. Otherwise it is held
to the rules with witnesses, and nothing it fails is held against the block (a copy with a
witness that an input does not commit to is the block under neither answer); a complete copy is
stored, and the verdict is final when the parent is connected. A stored block
with witnesses for which witnesses then turn out not to be active is invalid
(`bad-witness-premature`) whatever the copy: every input that has a witness commits to it, and
the commitment fails as a script.

## Serialization

Transactions have two forms:

- **Base form:** the serialization of today.
- **Extended form** (BIP 144 with Dash's payload after the lock time):

```
[nVersion 2][nType 2][0x00][0x01][inputs][outputs][witness of each input][nLockTime 4][extra payload, if nVersion >= 3 and nType != 0]
```

A witness is a vector of byte strings: a compact size count, then each item as a compact size
and its bytes. A transaction is in the extended form if and only if some input has a
non-empty witness. A parser reads a zero input count as the marker of the extended form when the
byte after it, the flags, is not zero, and refuses flags other than `0x01` and an extended form
in which no input has a witness, except that **a transaction of type 5, 6, 7 or 9 is never read or
written in the extended form, at any version** (these types have no spending inputs; an asset
unlock with one output is otherwise byte for byte a marker and a flag). A parser refuses a
witness of more than 1,000 items at its count, before reading the items.

The txid is computed from the base form exactly as today: `SHA256d(base form)`, and for an asset
unlock (version 3 or later, type 9) whose 145-byte payload has payload version 2 or later,
`SHA256d` of the base form with the last 132 bytes of the payload (the requested height, quorum
hash and quorum signature) set to zero. A transaction of type 9 never has a witness, so this
DIP changes no txid. Base size is the size of the base form; total size the size of
the form in which the transaction is held. `weight = 3 × base size + total size`;
`vsize = ceil(weight / 4)`.

## Witness inputs

```
witness_hash(w) = SHA256(SHA256("Dash/witness") || SHA256("Dash/witness") || ser(w))
```

where `ser(w)` is the witness as serialized above.

- A **witness input** has `scriptSig` exactly `0x6a 0x20 <witness_hash(w)>` (34 bytes).
- **Form rule** (context-free): an input has a non-empty witness if and only if it is a
  witness input, and then `witness_hash` of its witness equals the committed hash. A coinbase
  input has no witness, and its `scriptSig` is never read as a commitment; no input of a
  transaction of type 5, 6, 7 or 9 has a witness. A commitment to a witness with no items is
  invalid (`bad-txns-witness-commitment-empty`): no witness can meet it, so the transaction is
  invalid by its txid.
- **Spend rule:** an output `OP_2 <32 bytes>` is spent only by a witness input, and the
  stack of the post-quantum spend is read from the witness: the last item is the control
  block, the item before it the leaf script, the items before that the initial stack. A
  witness input that spends any other output fails (`OP_RETURN`).
- **Limits:** at most 1,000 items, each at most 16,225 bytes, at most 100,000 bytes serialized
  (`bad-witness-size`). A witness is judged against them only once it is known to match its
  commitment, so a transaction that fails them is invalid by its txid.
  The post-quantum outputs DIP limits the leaf script and the initial stack further (8,000 bytes,
  or 16,225 for the initial stack of a leaf that contains `0xbe` or `0xbf`), after its upgrade
  hooks.
- **Validation budget:** the budget of the post-quantum outputs DIP is, for a witness input,
  `50 + size of ser(w)`.

A copy of a transaction is **complete** (every committed witness present and matching),
**stripped** (a committed witness missing, nothing else wrong) or **malformed** (a witness
that does not match its commitment, a witness on an input without one, or any witness in a
coinbase or in a transaction of type 5, 6, 7 or 9). The form is a function of the bytes alone.
A stripped copy has the txid of the complete transaction and is not that transaction: it is
refused as `bad-witness-missing`, a malformed copy as `bad-witness-commitment`, and a copy with
a witness where witnesses are not active as `bad-witness-premature`. None of the three is held
against the txid, since the transaction may be valid in another copy. A commitment to a witness
with no items is not a stripped copy: see the form rule.

The same holds for a copy of a block. One with a stripped transaction is refused without the
block being marked invalid. A peer of protocol version 70243 or later that sends such a copy of
a block for which witnesses are active or *unknown* is penalised, since such a peer sends
witnesses; a peer below that version is not, and is not asked for such a block. One with a
malformed transaction, or with a witness where witnesses are not active, is refused as any
block whose bytes do not match its header is: the block is not marked invalid, and the peer is
penalised.
Every other failure of this DIP is a property of the block hash, which commits to the witnesses
of a complete copy.

## Block limits

For the block after `prev`, with `S` the block size limit (2,000,000 bytes, or the adaptive
limit where that is active). Once witnesses are active, `S` is in units of virtual size: a
block's virtual size is `weight / 4`, and it is what the block size check measures against `S`.
The size a coinbase reports for the adaptive block size (`blockSizeCounted`) is a virtual size too.

| Rule | Limit | Reject reason |
|---|---|---|
| block weight, which is the block's virtual size against `S` | `4 × S` (8,000,000) | `bad-blk-length` |
| witness bytes in the block (total size − base size) | `min(2 × S, 4,000,000)` (4,000,000) | `bad-blk-witness-length` |
| transaction base size | 100,000 bytes | `bad-txns-oversize` |
| transaction weight | 400,000 | `bad-txns-overweight` |
| signature operations | today's limit (`S / 50`, 40,000), counting the witnesses as below | `bad-blk-sigops` |

A block's virtual size is therefore at most `S`, and its base size, which is never larger,
stays within `S` too. `blockSizeCounted` is the sum of the virtual sizes, `ceil(weight / 4)` each,
of the block's transactions other than the coinbase. Each is rounded up on its own and the block's
virtual size once, so the sum can exceed the block's virtual size, and `S`, by up to three quarters
of a byte for each transaction with a witness. Nothing bounds it by `S`: the state transition of the
adaptive block size limit counts a size above the limit as the limit (`x = min(counted × 256,
control + buffer)`), so such a block is valid and the block after it is held to the state that
follows a full block. A block with witnesses serializes to at
most `S + 3/4 × min(2 × S, 4,000,000)` bytes, since every byte of witness takes a quarter of a
byte from what the rest of the block may have. A copy of a block with a witness where witnesses
are not active is refused (`bad-witness-premature`, see above). A block or transaction that
breaks more than one of these limits is refused for either.

Post-quantum spends per block stop growing with `S` once the witnesses of a block reach
4,000,000 bytes (at `S = 2 MB`); above that only the base size grows. A later deployment can
raise the cap.

### Signature operations of a witness

For each input that spends an `OP_2 <32 bytes>` output, in a block for which this DIP is
active, add:

```
sigops(w) = number of signature-check opcodes in the leaf (0xac, 0xad and 0xbc to 0xbf)
          + floor(size of ser(w) / 400)
```

1. The **leaf** is the item before the last, whatever the control block says: also for a leaf
   version that is not defined, a malformed or an empty control block. A stack of fewer than
   two items has no leaf.
2. The leaf is read as a script from its first byte, pushes skipped with their data; opcodes
   are counted executed or not. No other opcode counts. **Reading stops at the first opcode
   that does not decode**; what was counted before it stays. `MAX_OPS_PER_SCRIPT` does not
   apply to the count.
3. Nothing is added for an input that spends any other output.

This bounds the verification work of witnesses in a block by today's limit: a leaf has no
loops and no multi-signature opcodes, and every non-ECDSA signature is longer than the 520
bytes a stack copy allows, so its work is paid for in bytes (SLH-DSA-SHA2-192s, the dearest
per byte, needs one ECDSA verification's work per 590 bytes; ML-DSA-65 per 751).

## Policy

- Fee rates and package limits use `vsize`; a transaction's size for fees is
  `max(vsize, 20 × sigops)`.
- A witness larger than 25,000 bytes is not relayed.
- A witness input is not relayed if its leaf verified more ECDSA signatures than one per 168
  units of `(300 + size of ser(w))`, the density of the densest standard input today.
- A stripped or malformed copy is dropped without being recorded against its txid (no reject
  filter, orphan pool, extra-transaction pool or InstantSend state); a malformed one scores
  the sending peer 100. A transaction with a witness that arrives before witnesses are active
  for the block after the tip is refused (`bad-witness-premature`) without a penalty: the
  sender's tip may be a block ahead.

## Peer-to-peer

- **Protocol version 70243** (`WITNESS_VERSION`). A peer of this version on a chain that
  schedules the deployment reads and sends witnesses.
- **`getdata` flag** `MSG_WITNESS_FLAG = 1 << 30`, on `MSG_TX` (1), `MSG_DSTX` (16) and
  `MSG_BLOCK` (2). A request with the flag is answered in the extended form; without it, in the
  base form. A node sets the flag only towards a peer of version 70243 or later, and only for
  what can have a witness: a block for which witnesses are active or *unknown*, a transaction
  once they are active for the block after the tip. From a peer below 70243 the flag makes an
  unknown inventory type, which is ignored.
- **Peers below 70243:** a transaction with a witness is neither announced nor sent to them
  (a request for it is answered `notfound`), unless the peer has loaded a bloom filter, in
  which case it gets the base form. Blocks are served to them in the base form; a
  `getblocktxn` that asks for a transaction with a witness is answered with the block in the
  base form.
- **Orphans:** the parent of an orphan is requested as `MSG_DSTX` with the flag. A stripped
  answer to a request counts as answered by that peer, and the next announcer is asked at once.
- **Unrequested stripped copies** from a peer of 70243 or later: the whole transaction is
  requested from that peer with the flag. So it is where the copy answers a request that the
  node made without the flag, before witnesses were active for the block after its tip.
- **`cmpctblock`, `blocktxn`:** a compact block prefills the coinbase, which has no witness.
  `blocktxn` carries transactions in the extended form to and from a peer of 70243 or later. A
  block that is filled in from a compact block is checked as any other copy: if it lacks a
  witness, the peer whose compact block it was is not penalised, and the block is requested
  from a peer that sends witnesses. A `blocktxn` is read only from a peer that was asked for
  transactions of the block. A peer whose `blocktxn` has a malformed transaction, or a
  witness for a block for which witnesses are not active, is penalised; where a prefilled
  transaction of the compact block is malformed, or has a witness for such a block, the block
  is requested and judged as it comes. A compact block from a
  peer below 70243 for a block for which witnesses are active or *unknown* announces its
  header and nothing more: that peer is asked for neither the transactions nor the block.
  Where a node answers a request for a compact block, or for transactions of a block, with the
  block itself, a peer of 70243 or later gets it in the extended form.
- **Message length:** a message may be up to `L` bytes, whatever its type and on every chain.
  `L` is the largest block, `R = S_max + 3/4 × min(2 × S_max, 4,000,000)` with `S_max` the
  ceiling of the adaptive block size, plus 1 MiB for what a message puts around a block, rounded
  up to a whole MiB. With the ceiling of 8,000,000 bytes `R` is 11,000,000 and `L` is 12 MiB
  (12,582,912 bytes); a ceiling of 4,000,000 bytes would give `R` = 7,000,000 and `L` = 8 MiB
  (8,388,608 bytes). Both transports buffer a message as its bytes arrive, so the limit costs a
  node nothing that a peer has not sent.
- **Witness bytes of a message:** a node may stop reading a `block`, `cmpctblock` or `blocktxn`
  message once the witnesses in it come to more than 4,000,000 bytes, and a `tx` or `dstx`
  message once they come to more than 400,000 bytes, and treat it as a message that does not
  decode. The count is of each input's serialized witness, without marker and flag, which is
  less than the rules above count, so nothing they allow is refused. An item of a witness may
  be a single byte in a message and takes more than that in memory; the stop bounds what a
  message makes a node allocate before any rule is checked. For the same reason a node may
  decline to keep a compact block whose prefilled transactions take more memory than the
  largest block takes in a message, and request the block instead.
- No service bit: a node of protocol 70243 or later on a chain that schedules the deployment
  serves every block it has with its witnesses.

## Storage and pruning

A block is stored in `blk?????.dat` in the extended form, as it travels to a peer that asks for
witnesses; a block without witnesses is stored byte for byte as before. Undo data, the
transaction index (its offsets count the extended form), `-reindex` and `-reindex-chainstate`
read it as it is. A record may be up to `R` bytes (5,000,000 with `S = 2 MB`, 11,000,000 with
`S = 8 MB`), or `S_max` where the deployment is not scheduled. `-reindex` and `-loadblock` read
blocks before their parents are connected, and judge them as blocks that arrive so. A node
connects only the copy of a block that it stored: another copy of a block it already has is not
looked at. A stored copy that is not complete when the block is connected is treated as a
damaged block file: the node stops, and `-reindex` makes it fetch the block again. A node that
stored blocks with software from before this DIP while witnesses were active has such copies,
without their witnesses and marked as invalid for their scripts. Dash Core looks, each time it
starts, at the stored copy of every block that it has as invalid and for which witnesses are
active, and stops if one lacks a witness or has one that is not the block's, so such a node
stops at its first start after the upgrade and needs `-reindex`. It looks again once it has
connected the blocks it has stored: a node that rebuilds its chainstate (`-reindex-chainstate`)
knows only then for which blocks witnesses are active, and stops then. `-prune` drops old blocks with
their witnesses; there is no way to keep a block and drop its witnesses. A peer that does not ask for witnesses is sent the base form, serialized
from the stored block.

## RPC, REST and ZMQ

- `-rpcserialversion` (default 0): hex from RPC and REST is in the base form; 1 gives the
  extended form. A transaction or block that has a witness cannot be submitted in the base
  form. `-zmqserialversion` (default 0) does the same for the raw ZMQ topics; under 1
  a parser of `rawtxlocksig` / `rawchainlocksig` must know the extended form to find the lock
  that follows.
- Decoded transactions show `txinwitness` (hex items), `vsize` and `weight`; an input whose
  witness is missing from the copy shows `"witness_missing": true`. `getblock` shows
  `strippedsize` and `weight`. `getblockstats` gives its fee rates by `vsize`.
- `getblocktemplate` includes transactions with witnesses only for a client that sends the
  deployment's rule name; `data` is then the extended form and `hash` the txid. A template
  that has such a transaction lists the rule with a leading `!`, as one that a client has to
  know to use the template. Its `sizelimit` bounds the virtual size of the block
  (`weightlimit / 4`), and its `witnesslimit` the witness bytes of the block
  (`min(2 × sizelimit, 4,000,000)`); both `weightlimit` and `witnesslimit` are given where
  witnesses are active for the block.
- The calls that sign or combine a transaction read the extended form and leave an input as
  it is that has a witness or whose scriptSig commits to one. A combiner takes witnesses only
  from copies of the same transaction (equal but for scriptSigs and witnesses). For an input
  that one of them has a witness or a commitment for, every copy that unlocks the input has to
  unlock it the same way, a witness without a scriptSig counting as its commitment; otherwise
  the copies are different transactions and the combiner fails. It puts a commitment and the
  witness it commits to together from whichever copies have them, and otherwise keeps what
  there is, the commitment alone or the witness alone, so that the result does not depend on
  the order of the copies.
- A PSBT carries the witness of a finalized input in `PSBT_IN_FINAL_SCRIPTWITNESS` (`0x08`,
  BIP 174) and the commitment to it as that input's final scriptSig; an extractor puts both on
  the input. Where an input has the final witness and no final scriptSig, a finalizer adds the
  commitment. The final fields of an input agree where it has no final witness and its final
  scriptSig is not a commitment, or where it has a final witness, its transaction's type may
  have witnesses, and its final scriptSig is empty or the commitment to that witness. A PSBT
  whose final fields of an input do not agree is invalid, and a combiner fails where two PSBTs
  both have final fields for an input and their final witnesses differ. A final witness
  is read with the limits of a witness in a transaction: at most 1,000 items, and at most
  400,000 bytes over the final witnesses of all inputs; a combiner fails where its result would
  have more, a witness that both PSBTs have counting once. An input is signed once its final
  scriptSig is set; one with a final witness alone is still to be finalized, and a signer that
  finalizes adds the commitment to it. The unsigned transaction of a PSBT has
  empty scriptSigs, as in BIP 174, so it has no commitment and no witness.
  `PSBT_IN_NON_WITNESS_UTXO` may be given in either form; only its outputs and its txid are used.
- Dash Core's wallet stores a transaction in the extended form. A wallet file that holds a
  transaction with a witness has the flag `witness_txs` (bit 48), which versions that cannot
  read such a transaction refuse to load. A wallet that holds such a transaction without the
  flag gets it when it is loaded.

## ML-DSA-65 and SLH-DSA-SHA2-192s in a witness

The post-quantum outputs DIP gives each scheme of a leaf its own opcodes on raw public keys:
`OP_CHECKSIG(VERIFY)` for secp256k1 ECDSA, `OP_CHECKMLDSA65SIG(VERIFY)` (`0xbc`, `0xbd`) for
ML-DSA-65 and `OP_CHECKSLHDSA192SSIG(VERIFY)` (`0xbe`, `0xbf`) for SLH-DSA-SHA2-192s. A witness
carries their keys and signatures:

| Scheme | Key in the leaf | Signature item | Cost of a check |
|---|---|---|---|
| ML-DSA-65 | 1,952 bytes | 3,309 bytes plus 1 hash-type byte | 400 |
| SLH-DSA-SHA2-192s | 48 bytes | 16,224 bytes plus 1 hash-type byte | 1,500 |

An ML-DSA-65 signature is verified with an empty context by FIPS 204 `ML-DSA.Verify`, strictly:
the hint decoded by `HintBitUnpack` (indices of each polynomial strictly increasing, unused index
bytes zero, running counts non-decreasing and at most ω = 55), `‖z‖∞ < γ1 − β` (524,092), and
exact lengths. Signers use 32 fresh random bytes (hedged signing). The cost against the validation
budget follows the work of a verification: 1.94 million instructions for ML-DSA-65 and 12.09
million for SLH-DSA-SHA2-192s, against 0.44 million for an ECDSA check at 50.

A signature item of SLH-DSA-SHA2-192s has 16,225 bytes. It is allowed only in a leaf that contains
an SLH-DSA opcode (see the limits of a witness input); a spend through such a leaf has a witness of
about 16.3 kB, within the relay limit of 25,000 bytes, and a budget of about 16,350 against a
check's 1,500.

Dash Core's wallet makes ML-DSA-65 keys: an address of one ML-DSA-65 leaf, or of an ML-DSA-65 leaf
and an SLH-DSA-SHA2-192s leaf, the second spent only when the owner chooses not to rely on
ML-DSA. Its ML-DSA-65 keys are key type 5 of the Dash hardened derivation tree, Dash Platform's
`ML_DSA_65`.

## Compatibility

- **Nodes that have not upgraded** follow the chain until the first block with a post-quantum
  spend and stop there (the commitment's `OP_RETURN` fails for them). This DIP is a hard fork.
  An old node scores the peer that serves it that block, and needs `-reindex` once it is
  upgraded (see Storage and pruning).
- **Wallets and libraries** read the base form by default from every interface. A library
  that knows BIP 144 reads the extended form of every type but 5, 6, 7 and 9 as Bitcoin does;
  rust-dashcore already applies the same type exception.
- **Light clients** ask without the flag and get the base form.
- **Platform** reads txids, outputs and asset lock proofs, none of which changes.

## Test vectors

1. One legacy input and one witness input: txid
   `6d7f81842497695d8059e2e155336a7a75345f54ba08e419f83220c1be06e4c5`, base size 309, total
   size 951, weight 1,878, vsize 470; the witness input's commitment is
   `6a2037680a43361395354956cf91385cdf9a5e441a5a9e953e19919cf32219b7d2ca`; SHA-256 of the
   extended form `bf229d54b75f20af9ab9064d134cff13123e55167a7469f5db720d3917e10661`.
   Version 3, type 0, lock time 0. Input 1 spends output 0 of the transaction whose hash is
   serialized as `SHA256("b")`, with a `scriptSig` of a push of 71 bytes `0x30` and a push of 33
   bytes `0x02`. Input 2 spends output 5 of `SHA256("c")` with the witness (549 bytes `0x44`;
   `0x31 0x01`, 48 bytes `0x55`, `0xac`; `0xd1`, 32 bytes `0x66`). Both sequences are
   `0xfffffffe`. Output 1 pays 1 duff to `76a914 000102…13 88ac`, output 2 pays 2 duffs to
   `OP_2 <SHA256("root")>`.
2. One witness input: txid
   `40ec348dbfc7c9b44dc9d95301dfe6eb9ebe1897b01d4fa933c0f6d32ac267d7`, base size 119, total
   size 5,957, weight 6,314, vsize 1,579; the commitment is
   `6a20e0cac87c7da224e12b4bcb1de403f78fac5040cab808edd92ee721de6ae19f51`; SHA-256 of the
   extended form `a41ad18661130d0b1f4ad53b9225a2ac2582d7b2621ed91a3ed50bf6fcd8a738`.
   Version 3, type 0, lock time 777. The input spends output 1 of `SHA256("a")`, sequence
   `0xfffffffe`, with the witness (5,778 bytes `0x11`; `0x21 0x01`, 48 bytes `0x33`, `0xac`;
   `0xd1`). The output pays 12,345,678 duffs to the script of vector 1's first output.

   The bytes of both, in the base and in the extended form, are in
   [`dip-pq-witness/tx-vectors.json`](dip-pq-witness/tx-vectors.json), which
   [`dip-pq-witness/gen_tx_vectors.py`](dip-pq-witness/gen_tx_vectors.py) builds from the
   descriptions above.
3. Signature operations of a witness (items in hex, first to last):

| Witness stack | Size | Opcodes | `sigops(w)` |
|---|---|---|---|
| no items | 1 | 0 | 0 |
| `acacac` | 5 | 0 | 0 |
| `acacad`, `d1` | 7 | 3 | 3 |
| `acacad`, `c1` | 7 | 3 | 3 |
| `acacad`, empty | 6 | 3 | 3 |
| `00`, `ac4c05acac`, `d1` | 11 | 1 | 1 |
| `02acadac`, `d1` | 8 | 1 | 1 |
| `63ac67ad68`, `d1` | 9 | 2 | 2 |
| `aeafbabb`, `d1` | 8 | 0 | 0 |
| `bcbdbebf`, `d1` | 8 | 4 | 4 |
| `c0ac`, `d1` | 6 | 1 | 1 |
| 391 zero bytes, `51`, `d1` | 399 | 0 | 0 |
| 392 zero bytes, `51`, `d1` | 400 | 0 | 1 |
| 791 zero bytes, `ac`, `d1` | 799 | 1 | 2 |
| 792 zero bytes, `ac`, `d1` | 800 | 1 | 3 |
| 396 bytes `ac` (one item) | 400 | 0 | 1 |

4. ML-DSA-65 strict verification. Key `ML-DSA.KeyGen_internal(00 01 … 1f)` (SHA-256 of the
   public key `d666806e11cee19a7c989f7445f90dd419cf4d2d51db8c0fdb4c0f0a542238c9`), message
   `00` followed by 31 bytes `5a`, empty context, `rnd` 32 zero bytes; valid signature
   SHA-256 `37e7bcb9f334dcf6805f460c3bfaf8b36f5869c29da49daeb515a3354393ee79`. Each of these
   must be refused:

| Signature | SHA-256 | Taken by |
|---|---|---|
| bytes 3,248 and 3,249 swapped | `1d8b2dbf985597cf3c6e7f379ec4643885abd76d3582fb1c1b4441075f4addd6` | a loose hint decoder |
| first unused hint byte (byte 3,286) set to 1 | `4e7b7c42f1bfbbd74db59eb2ea4d2c0c3db9a1564308b8a344ce7a7cfaea546f` | a loose hint decoder |
| last count (byte 3,308) set to 56 | `d34674078ac998d31735a286717ac97ce0231d6b3d3e7f1c040931ad79748082` | none |
| second count set to the first less one | `897aa455148e49c1fee0487f07346d1f5501be9bee639c4653d550cc2d20fed3` | none |
| signed with `‖z‖∞ = γ1 − β` (524,092) | `22a709db7628a189b17664f5d3c1f86c6272a9a1373a12adf4b5399fe3ea3953` | a verifier that checks `≤` |
| signed with `‖z‖∞ = 524,163` | `cb6c6ea0940c95b04e8e793a90c6da82cbc5e48b1172962d892e590b511f3a3f` | a verifier that does not check `z` |

   The last two are in [`dip-pq-witness/mldsa-z-vectors.json`](dip-pq-witness/mldsa-z-vectors.json).
   [`dip-pq-witness/gen_mldsa_vectors.py`](dip-pq-witness/gen_mldsa_vectors.py) makes all of them with
   the pure-Python FIPS 204 of `dilithium-py` 1.5.1. OpenSSL 3.5's ML-DSA-65 derives the same key and,
   signing deterministically, the same valid signature; it accepts that signature and refuses the
   six. NIST ACVP known answers: `src/test/data/pqsig_mldsa65_acvp.json`.

## Copyright

Copyright (c) 2026 The Dash Core developers. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
