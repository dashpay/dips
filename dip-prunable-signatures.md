<pre>
  DIP: XXXX
  Title: Prunable Signatures for Post-Quantum Spends
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Consensus (hard fork)
  Created: 2026-12-05
  License: MIT License
</pre>

## Abstract

Prunable signatures move the spending data of a post-quantum output (signature, leaf script,
control block) out of the `scriptSig` into a per-input witness: the input's `scriptSig` is
empty, the transaction id does not cover the witness, and a second id, the wtxid, does. A
block commits to the witnesses of its transactions with a Merkle root over their wtxids in the
coinbase payload, and is sent and stored without them, in the form that it has today: the
witnesses of a block are requested, checked against that root and kept apart. Witness bytes count a sixteenth
towards block size and fee size and are counted against the block's signature operations.
Transactions are announced between peers by wtxid (BIP 339) and travel with their witnesses;
compact blocks keep their version and compute their short ids from wtxids. A node may be set
to rely on ChainLocks instead of fetching the witnesses of blocks; a masternode cannot.

## Motivation

A post-quantum signature is 3.3 to 7.9 kB where an ECDSA input is 148 bytes. In the `scriptSig`
it is paid for at the full rate, counts in full against the block size, and is kept for as
long as the block. A witness lets signatures be discounted, and lets a block be sent and kept
without them: the signatures of a block are several times its other bytes, and a node that
does not check them, or has checked them, need not carry them. Signing devices, wallets and
libraries that handle Dash handle it as a parameter set on code written for Bitcoin, and that
code knows one form of witness: an empty `scriptSig`,
a transaction id computed without the witness, and the serialization of BIP 144. This DIP takes
that form unchanged and departs from Bitcoin only where Dash has something Bitcoin does not:
the special transaction payload, the coinbase payload, and transactions that have no inputs. It
must ship with post-quantum outputs: once those are active with their data in the `scriptSig`,
any other form needs a new output version and a second migration.

A block is sent and stored fully apart from its witnesses, unlike in BIP 144, for two reasons:

- **The limit on the length of a message does not bound them.** A witness byte counts a
  sixteenth towards the block size, so a block at a limit of 2 MB can have close to 32 MB of
  witnesses, and one at the ceiling of 8 MB close to 128 MB. A message is limited to 9 MiB, and
  a packet of the v2 transport of BIP 324 to 16 MiB. Sent apart, a block fits in one message as
  it does today, and its witnesses come in as many messages as they need, from as many peers.
- **They can be pruned.** A node can take, keep and serve a block without its witnesses, and
  fetch the witnesses later without the block.

## Activation

This DIP activates together with the adaptive block size limit and post-quantum outputs on the
Enhanced Hard Fork deployment `pqai` (`Consensus::DEPLOYMENT_PQAI`, version bit 16;
`useEHF = true`). It has no deployment of its own.

**In force.** `pqai` is in force for a block if the state of the deployment is active for
that block. The deployment stays active along a chain once it is, so `pqai`, once in force,
is in force for every later block. **The height from which it is in force** is the
deployment's activation height; every rule that counts from the activation of `pqai` counts
from that height. The DIP *Adaptive Block Size Limit* is in force for the same blocks, and
coinbase payload version 5 holds the fields of both.

**Every chain.** The consensus rules of this DIP depend on `pqai` being in force for a block,
and on nothing else. What the DIP changes outside consensus (how a transaction is read,
relayed and held, the messages between peers, the interfaces) is the same on every chain, and
does not depend on whether, or for when, the chain's parameters schedule the deployment.
Before `pqai` is in force for the block after a node's tip, the node refuses a transaction
with a witness (`no-witness-yet`, see [Policy](#policy)) and no block has witnesses. What is
then seen of this DIP between peers is the protocol version, and that peers of that version
announce and request transactions by wtxid, which for every transaction but an asset unlock is
then its txid.

Whether an EHF deployment is active for a block is known only once the block's parent is
connected. A block arrives without witnesses (see [Blocks](#blocks)), and nothing of this DIP
is checked of it before it is connected; the version of its coinbase payload is checked
against the deployment when the block is connected (`bad-cbtx-version`). Which blocks a node
may connect does depend on the answer (rule 1 of [Who needs them](#who-needs-them)). A block
whose parent is not connected, and that descends from no block for which `pqai` is known to
be in force, counts as arrived until its parent is connected and `pqai` is found in force
for it; a reorganisation that then reaches it without its witnesses returns to the chain of
most work among the blocks that have arrived. The node has then found `pqai` in force for
that block: it asks for the block's witnesses and takes them, although the chain it returned
to may be below the activation again.

**A node of an earlier version** follows the chain up to the first block for which `pqai` is
in force, and refuses that block: it does not know version 5 of the coinbase payload
(`bad-cbtx-version`). Up to there it has every block, byte for byte as a node of this
version has it, since a block did not change its form. It is sent no transaction with a
witness. So before the activation it checks everything that it is sent, and after it nothing:
it does not follow the chain. A node of this version needs nothing from it that it did not
need before. It takes blocks from before the activation from it as from any peer. It cannot
get from it a block for which `pqai` is in force, which that node refused, nor a witness: a
peer below 70300 does not know `getwitnesses` and is not asked.

**A node that is upgraded after the activation** holds the first block of the deployment as
invalid, and its stored copy is the block. It reconsiders the blocks that it holds as invalid
when it starts, as Dash Core does today, finds that `pqai` is in force for that block, asks
peers for its witnesses and goes on. It needs no `-reindex`. Nothing at start looks at stored
blocks for their witnesses but under rule 3 of [Who needs them](#who-needs-them): only at
blocks for which `pqai` is in force.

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
witness of more than 100 items at its count, before reading the items. This is where that
limit is enforced: a transaction with such a witness does not decode, so it is no transaction
to a node. Nor does a `witnesses` message with such a witness decode, so a block that commits
to one never gets its witnesses and is never connected (see
[The witnesses of a block](#the-witnesses-of-a-block)); no block is marked invalid for it.

A transaction has two ids:

- The **txid** is computed from the base form exactly as today: `SHA256d(base form)`, and for an
  asset unlock (version 3 or later, type 9) whose 145-byte payload has payload version 2 or
  later, `SHA256d` of the base form with the last 132 bytes of the payload (the requested
  height, quorum hash and quorum signature) set to zero. This DIP changes no txid. Outpoints,
  the Merkle root of the block header, InstantSend locks and every payload that names a
  transaction use the txid.
- The **wtxid** is `SHA256d` of the whole transaction as it is serialized: of the extended form
  where the transaction has a witness, of the base form otherwise. It equals the txid for every
  transaction but one with a witness and an asset unlock of payload version 2 or later, for
  which it is what DIP-0027 calls the instance hash.

Base size is the size of the base form; total size is the size of the extended form where the
transaction has a witness, and the base size otherwise. A byte of a witness counts as `1 / F`
of a byte, where **the witness discount `F` is 16**:

```text
weight = (F − 1) × base size + total size = 15 × base size + total size
vsize  = ceil(weight / F)
```

Three limits of this DIP are multiples of `F`, so that each keeps its meaning in virtual
bytes whatever the discount: the weight of a block (`F × S`), the weight of a transaction
(`100,000 × F`) and the witness bytes that count as one signature operation (`100 × F`).

## Witness inputs

An output `OP_2 <32 bytes>` is, in the terms of BIP 141, a witness program of version 2, and is
spent through a witness. No other output is.

- **Spend rule:** the input that spends an output `OP_2 <32 bytes>` has an empty `scriptSig`
  (`Witness requires empty scriptSig` otherwise), and the stack of the post-quantum spend is its
  witness: the last item is the control block, the item before it the leaf script, the items
  before that the initial stack. The post-quantum outputs DIP says when the spend succeeds.
- **No other witness:** an input that spends any other output has no witness
  (`Witness provided for non-witness script` otherwise). A coinbase input has no witness, and no
  input of a transaction of type 5, 6, 7 or 9 has one. So a third party cannot attach a witness
  to an input that does not need one.
- **Limits:** an item of a witness has at most 16,225 bytes, and a witness at most 100,000
  bytes serialized (`bad-witness-size`); it has at most 100 items, which the parser enforces
  (see Serialization): an item of one byte takes far more than a byte of memory, and no leaf
  that this DIP or the post-quantum outputs DIP knows needs more. That DIP limits the leaf
  script and the initial stack further (8,000 bytes), after its upgrade hooks.
- **Validation budget:** the budget of the post-quantum outputs DIP is, for an input with a
  witness `w`, `50 + size of ser(w)`, where `ser(w)` is the witness as serialized above.

Dash Core reports the two script failures above as
`mandatory-script-verify-flag-failed (<reason>)`.

**Copies of a transaction.** The txid fixes what a transaction spends and creates and not how
its inputs are unlocked: two copies with one txid can differ in their witnesses, and so in
their wtxids. At most one copy of a txid is ever in a block chain, and whichever it is has the
same effect. A copy can be invalid for its witness while another is valid, so:

- nothing that a copy fails for its witness is held against the txid;
- a copy that lacks the witness of an input that spends `OP_2 <32 bytes>` is not valid and says
  nothing about the transaction: the transactions of a block arrive as such copies, and a
  peer that was asked without the flag sends them. A node tells such a copy as soon as it has
  looked up the outputs that the copy spends, before it runs a script;
- a node keeps the first valid copy that it sees and does not replace it with another. Where a
  leaf leaves room for a larger witness, a copy with one that arrives first holds the
  transaction at the lower fee rate until a block has it;
- what a third party can change in the witness of someone else's valid transaction is limited
  to what the leaf script leaves open: the post-quantum outputs DIP makes minimal pushes, minimal
  `OP_IF` arguments and a clean stack consensus, so for the leaves that wallets make (a key and
  a signature check) the only other valid witnesses are other valid signatures, which only the
  signer can make. ML-DSA-65 and SLH-DSA signing are randomized, so the signer itself makes a
  different witness each time it signs.

## Blocks

A block is sent and stored as it is without this DIP. A `block` message, the prefilled
transactions of a `cmpctblock` message, a `blocktxn` message and a block in a block file have
every transaction in the base form, on every chain and towards every peer; a reader of them
never reads the extended form. The witnesses of a block's transactions are not part of the
block as it travels or is kept. The block commits to them (see
[Block commitment](#block-commitment)), and a node that needs them gets them apart (see
[The witnesses of a block](#the-witnesses-of-a-block)).

So a block is at most `S` bytes, the block size limit of [Block limits](#block-limits): at
most 8,000,000 bytes at the ceiling of the adaptive block size limit, as without this DIP.
The limit on the length of a message (9 MiB), the bound on a stored block, the block and undo
files and the transaction index, whose offsets are into the base form, stay what they are.

## Block commitment

While this DIP is in force the coinbase payload version MUST be 5 (`bad-cbtx-version`
otherwise), as the DIP *Adaptive Block Size Limit* requires for the same blocks. Version 5 is
version 4 followed by the block size state of that DIP (20 bytes) and then by:

| Field | Type | Size | Description |
|---|---|---|---|
| `merkleRootWitnesses` | `uint256` | 32 B | Merkle root over the wtxids of the block's transactions |

The payload ends there. The DIP *Long-Living Masternode Quorums on BLS24-509* defines version
6, which appends its fields after this one.

A payload **has `merkleRootWitnesses`** when its version is 5 or later and, read with the
fields of its version, it ends with no bytes left over. The version is the first two bytes of
the payload of a coinbase of type 5; a payload shorter than that has no version.

`merkleRootWitnesses` is computed as the Merkle root of the block header is (pairs hashed with
`SHA256d`, an odd last node paired with itself), over one leaf for each transaction of the
block in block order: 32 zero bytes for the coinbase, the wtxid for every other transaction. A
block whose only transaction is the coinbase has a root of 32 zero bytes. The coinbase is a
transaction of type 5, has no witness, and its txid, which the header's Merkle root commits to,
covers the payload: so the block hash commits to the witness of every transaction of the
block, although the block does not carry them, and to the quorum signing fields of its asset
unlocks a second time (the field `merkleRootAssetUnlocks` of version 4 is unchanged).

**Checks on a copy of a block.** They are the checks of today and this DIP adds none: a copy
of a block has no witnesses. They need nothing but the copy, are made before anything else is
looked at, and say nothing about the block:

| Check | Reject reason |
|---|---|
| the header's Merkle root is that of the txids | `bad-txnmrklroot` |
| no node of that tree is a duplicate of its sibling | `bad-txns-duplicate` |
| where the coinbase payload has `merkleRootAssetUnlocks` (version 4 or later), it equals the root over the instance hashes of the copy's asset unlocks (DIP-0027) | `bad-cbtx-assetunlockmerkleroot` |

A copy that fails one of them is not the block: it is refused, the block is not marked
invalid, and it is fetched again. The peer that sent it is penalised as for any block whose
bytes do not match its header, whether or not it was asked for the block; a peer whose compact
block could not be completed into such a copy is not, and the block is then requested whole. A
copy that passes is the block byte for byte, so every other failure that needs no witness, of
this DIP or any other, is a property of the block hash. From version 5 on
`merkleRootAssetUnlocks` repeats what `merkleRootWitnesses` covers; it keeps its place in the
payload and is still checked.

`merkleRootWitnesses` is not checked of a copy of a block. It is checked of the wtxids of the
block's transactions when a node gets the witnesses (see
[The witnesses of a block](#the-witnesses-of-a-block)). The witness tree has one leaf for each
transaction of the block, and the block, which has passed the checks above, fixes their number
and order: the weakness of this Merkle construction (CVE-2012-2459), a run of leaves that is
repeated, cannot be used on the witness tree. Where a node treats a transaction of 64 bytes as
a possible inner node of the tree of txids, the size it measures is that of the base form,
which is what that tree hashes.

## Block limits

For the block after `prev`, with `S` the block size limit (2,000,000 bytes, or the adaptive
limit where that is active). Once witnesses are active, `S` is in units of virtual size: a
block's virtual size is `weight / F`, and it is what the block size check measures against `S`.
The size a coinbase reports for the adaptive block size (`blockSizeCounted`) is a virtual size too.

The base size of a block is its size as a `block` message has it: the header, the transaction
count and the base form of each transaction. Its total size is that plus, for each transaction
with a witness, what the extended form adds: the marker, the flag and the witnesses. Its
weight is `(F − 1) × base size + total size`, as for a transaction.

| Rule | Limit | Reject reason |
|---|---|---|
| block weight, which is the block's virtual size against `S` | `F × S` (32,000,000 at `S` = 2,000,000, 128,000,000 at the ceiling) | `bad-blk-length` |
| transaction base size | 100,000 bytes | `bad-txns-oversize` |
| transaction weight | `100,000 × F` (1,600,000) | `bad-txns-overweight` |
| signature operations | today's limit (`S / 50`, 40,000 at `S` = 2,000,000), counting the witnesses as below | `bad-blk-sigops` |

There is no limit on the witness bytes of a block other than its weight. A block's virtual size
is at most `S`, and its base size, which is never larger, stays within `S` too: this is the
bound of [Blocks](#blocks). Its witnesses come to less than `F × S` bytes: 32,000,000 at `S` =
2,000,000 and 128,000,000 at the ceiling of 8,000,000. A block full of payments with one
ML-DSA-65 input and two outputs (137 bytes and 5,277 bytes of witness each, 467 virtual bytes)
has about `0.29 × S` bytes of block and `11.3 × S` bytes of witnesses. The weight limit of a
transaction is the weight of a transaction of 100,000 bytes that has no witness, so every
transaction that is valid by its size without this DIP stays valid.

`blockSizeCounted` is the sum of the virtual sizes, `ceil(weight / F)` each, of the block's
transactions other than the coinbase. Each is rounded up on its own and the block's virtual
size once, so the sum can exceed the block's virtual size, and `S`, by up to fifteen
sixteenths of a byte for each transaction with a witness. Nothing bounds it by `S`: the state
transition of the adaptive block size limit counts a size above the limit as the limit
(`x = min(counted × 256, control + buffer)`), so such a block is valid and the block after it
is held to the state that follows a full block.

A block or transaction that breaks more than one of these limits is refused for either.

### Signature operations of a witness

For each input that spends an `OP_2 <32 bytes>` output, in a block for which this DIP is
active, add:

```
sigops(w) = number of signature-check opcodes in the leaf (0xac, 0xad and 0xbc to 0xbf)
          + floor(size of ser(w) / (100 × F))        (100 × F = 1,600)
```

1. The **leaf** is the item before the last, whatever the control block says: also for a leaf
   version that is not defined, a malformed or an empty control block. A stack of fewer than
   two items has no leaf.
2. The leaf is read as a script from its first byte, pushes skipped with their data; opcodes
   are counted executed or not. No other opcode counts. **Reading stops at the first opcode
   that does not decode**; what was counted before it stays. `MAX_OPS_PER_SCRIPT` does not
   apply to the count.
3. Nothing is added for an input that spends any other output.

The second term charges the bytes of a witness one signature operation for each 100 virtual
bytes, half of what the limit gives a block (one for each 50 bytes of `S`), whatever the
discount. A block that is full of witnesses spends half of its signature operations on their
bytes; a payment with one ML-DSA-65 signature counts 4 and one with an SLH-DSA-SHA2-128s
signature 5. With fewer bytes to an operation the count, and not the block size, would limit
the number of post-quantum payments in a block.

The count does not hold the work of verifying a block to that of `S / 50` ECDSA checks. A leaf
has no loops and no multi-signature opcodes, and every post-quantum signature is longer than
the 520 bytes a stack copy allows, so each check needs a signature of its own in the witness
and the work of a witness is bounded by its bytes: SLH-DSA-SHA2-128s, the dearest per byte,
needs one ECDSA verification's work per about 400 bytes, ML-DSA-65 per 751. A block at the
limit whose witnesses are all SLH-DSA-SHA2-128s signatures therefore takes about twice the
work of a block of `S / 50` ECDSA checks, and about 2.4 times with the ECDSA checks that its
count still leaves room for.

## The witnesses of a block

The **witnesses of a block** are, for each of its transactions in block order, the witnesses of
that transaction's inputs. They are not in the block as it is sent and stored (see
[Blocks](#blocks)). The coinbase payload commits to them, so a node that has them can check
them without trusting where they came from.

### Messages for witnesses

Four messages, between peers of protocol version 70300 or later, on every chain:

| Message | Payload |
|---|---|
| `getwtxids` | The block hash, 32 bytes: which transactions of the block have a witness, and what are their wtxids? |
| `wtxids` | The indexes of the transactions of the block that have a witness, then the wtxid of each (32 bytes), in the same order |
| `getwitnesses` | The indexes of 1 to 500 transactions whose witnesses are asked for |
| `witnesses` | Indexes of transactions, then the entry of each, in the same order |

**Indexes** are serialized as in the `getblocktxn` message of BIP 152, but may be larger than
65,535:

| Field | Type | Size | Description |
|---|---|---|---|
| `blockHash` | `uint256` | 32 B | The block |
| `count` | compact size | 1 to 5 B | Number of indexes |
| `indexes` | `count` compact sizes | 1 to 5 B each | Ascending and below 2^32, coded by differences: the first index, then for each other one its difference from the index before it, less 1. The coinbase is 0 |

An **entry** is a compact size `n` followed by `n` witnesses, each serialized as in a
transaction. `n` is 0 for a transaction that has no witness. For a transaction that has one,
`n` is the number of its inputs, the witnesses are in the order of the inputs, and at least one
of them has an item. So the entry of a transaction with a witness is, after `n`, the bytes that
its extended form has between the outputs and the lock time. A `witnesses` message with an
entry whose `n` witnesses are all empty is treated as a message that does not decode.

- **Who answers.** A peer gives wtxids and entries only where it has the witnesses of the
  block, checked as [below](#the-check-of-the-witnesses), and would send the block itself.
  Where it does not (it does not have the block, never had its witnesses or has dropped them,
  or no transaction of the block has a witness) it answers with the block hash and no index.
- **What fits.** The entries of one message come to at most 4,000,000 bytes. A peer gives the
  entries that it was asked for in order, as many as fit and at least one, and leaves out
  transactions that have no witness. The requester asks for the rest with a new request. An
  entry always fits: the witnesses of a transaction come to less than its weight limit of
  1,600,000.
- **Bad requests.** A peer penalises a `getwitnesses` with no index or with more than 500, and,
  where it knows the number of the block's transactions, one with an index outside the block,
  as it does a `getblocktxn` with an index out of range.
- **Late answers.** Where a node has no open request to a peer for a block, an answer of that
  peer for the block is dropped unread and is not held against the peer: the answer to a
  request that the node gave up may still be on its way. What the answer to an open request
  holds is judged as described below, whether or not the request named it.

### The check of the witnesses

**The list of wtxids.** The leaves of the witness tree are 32 zero bytes for the coinbase and
the wtxid of every other transaction. The wtxid of a transaction without a witness is its txid,
or for an asset unlock its instance hash, which a node that has the block computes itself. A
`wtxids` message gives the others. The list is right if the root over the leaves is
`merkleRootWitnesses` of the block's coinbase payload. The block fixes the number of leaves,
and with it the shape of the tree, so no second list of leaves has the same root.

**An entry.** With the list a node checks each entry alone. It gives the transaction the
witnesses of the entry, and the entry is right if the wtxid is that of the list. It does not
matter who sent it. An entry whose `n` is neither 0 nor the number of the transaction's inputs
is wrong.

- A node has the witnesses of the block when every transaction has the wtxid of the list. They
  are the witnesses of the block, byte for byte. Whatever fails after that, the script of an
  input or a limit of [Block limits](#block-limits), is a property of the block hash and is the
  same on every node. The limits that need nothing but a transaction and its witnesses (its
  weight, the size of a witness and of an item) are checked at once.
- **A block above its limit is given up early.** The right entries of a part of the
  transactions can already bring the block above `F` times the limit of the size state that its
  coinbase payload names, or above the ceiling. The block is then invalid whatever the other
  entries are: a payload that names another state than the chain's is invalid as well. A node
  SHOULD mark it invalid without asking for the rest, so that a block cannot make it hold more
  than the witnesses of a block within its limit and the entries of one message. The peers that
  gave these entries are not penalised, since the entries are right.
- A wrong list or a wrong entry says nothing about the block, which is not marked invalid. The
  peer that sent it is penalised as for a block whose bytes do not match its header. Entries
  that were right are kept, whoever sent them.
- **Only the root of a block that passed the checks on a copy of a block counts** (see
  [Block commitment](#block-commitment)). The coinbase of a compact block is not shown to be
  the block's before the block is complete. A node may ask for witnesses because of it, and
  MUST NOT judge an answer by it.

**Where the witnesses come from.**

- **At hand.** A node looks for the transactions of the block among those that it holds with
  their witnesses: in its mempool, and among those kept for reconstruction. If the root over
  the wtxids of these copies is the block's, it has the witnesses and asks nobody. Otherwise it
  asks for the list, which tells what it lacks: it may hold no copy of a transaction, or one
  with another witness than the block's (see [Witness inputs](#witness-inputs)).
- **From peers.** The rest is asked of peers that have the block, each entry of any of them.
  The list and entries can be asked for in one round trip, since a peer answers requests in
  their order.
- **From several peers.** A node SHOULD ask another peer for what a peer does not answer within
  a few seconds, and still take what the first one sends later, so that a silent peer does not
  hold the block back. It SHOULD NOT ask a peer for more before that peer has answered, also not
  for another block, so that a silent peer does not delay every block of a sync. Dash Core
  schedules these requests as it does those for transactions: it waits 2 seconds, prefers
  outbound peers and asks two peers at once for different entries of a large block. It asks a
  peer that gave nothing of what is missing again after 10 seconds, and disconnects one that
  does not answer in the time that it allows for a block.
- A block none of whose transactions has a witness has the wtxids that the node computes
  itself. The root shows it, and nothing is asked.

So a node never keeps more than the witnesses of the block itself, and a peer can make it take
at most one message of wrong entries before it is penalised.

### A block with its witnesses, and without

A block is **checked with its witnesses** when a node has them, they passed the check
above, and every rule was checked: this is the validation of today. A block is **checked
without its witnesses** when everything is checked that the block as it is sent allows:

| Checked without witnesses | Not checked |
|---|---|
| proof of work, the header, the checks on a copy of a block | `merkleRootWitnesses` |
| that every input spends an output that exists and is unspent; amounts, fees and lock times | the spend of every `OP_2 <32 bytes>` output: its witness, its leaf script and its validation budget |
| the scripts of every other input, whose `scriptSig` is in the block | that no other input has a witness |
| special transactions and their payloads; the coinbase payload but for the two fields named at the right, with the block size state against the parent's payload | that `blockSizeCounted` is the sum of the virtual sizes |
| the base size of the block against `S`, the base size of each transaction, the signature operations outside witnesses against the limit | the weight of the block and of each transaction, the limits of a witness, the signature operations of witnesses |

The left column holds for a valid block and does not make one: the base size and the
signature operations outside witnesses are within their limits in every block whose weight
and whole count are. The block size state of the next block is computed from the
`blockSizeCounted` that the payload has, in both cases, so nodes agree on the limit whether
or not they checked that field.

### Who needs them

1. **A node connects a block for which `pqai` is in force only with its witnesses**, and
   checks every rule. Until it has them the block is, to that node, a block that has not
   arrived: the node does not connect it, does not build on it and does not announce it, and
   a block at the same height whose witnesses it has is connected first. A block whose
   witnesses no peer gives is never connected, on any such node. This is all that a miner gets
   that withholds them. Among blocks of equal work a node takes as received first the block
   whose witnesses passed the check first, and for a block that it connects without its witnesses,
   when the block was received: a miner that withholds a witness must not win a tie against a
   block that nodes have already connected. The blocks built on a block count as received
   when its witnesses passed the check too, in the order they had among themselves, so that a block
   built early on a withheld one does not win the tie in its place.
2. **Two exceptions.** A node connects a block checked without its witnesses, and asks for
   none, where it does not check the scripts of the block under `-assumevalid`, which already
   has it skip every script of such a block; and where the block has a ChainLock and the node
   uses the option of
   [Relying on ChainLocks instead of witnesses](#relying-on-chainlocks-instead-of-witnesses).
   A node that keeps the witnesses of a block of the first kind (see
   [Keeping witnesses](#keeping-witnesses)) asks for them all the same, and checks their wtxids and
   no further.
3. **Only where `pqai` is in force.** A node asks for, waits for and keeps witnesses only of a
   block for which `pqai` is in force: one whose parent it has connected and for which the
   deployment is active, or one that descends from such a block, since the deployment stays in
   force along a chain. The version of the block's coinbase payload does not decide it. A
   block with a payload of version 5 for which `pqai` is not in force is invalid
   (`bad-cbtx-version`); anyone can mine one, and a node of this or of an earlier version may
   have it stored and marked invalid. No node asks a peer, waits or stops on account of the
   witnesses of such a block, neither while it runs nor when it starts and goes through the
   blocks that it has stored. In the other direction, a block for which `pqai` is in force
   and whose payload has no `merkleRootWitnesses`, or does not read in full, is invalid without
   any witness (`bad-cbtx-version`, `bad-cbtx-payload`), and none is asked for.
4. **Masternodes.** A masternode signs a ChainLock only for a block that it connected with its
   witnesses, and an InstantSend lock only for a transaction that its mempool accepted with
   its witness or that is in such a block. This is how masternodes sign today, for their own
   chain and their own mempool. A masternode cannot use the option of exception 2, and keeps
   witnesses as [Keeping witnesses](#keeping-witnesses) says.
5. **Miners.** A node gives a block template only on a tip that it connected with its
   witnesses, so a miner builds only on what its node has checked.
6. **Initial sync** follows from 1 to 3: below the point from which a node checks scripts it
   takes blocks alone, and from there on a block and its witnesses, which may come from
   different peers.

### Keeping witnesses

- **Storage.** A node stores the witnesses of a block apart from the block, once they have
  passed the check. Dash Core writes them to files of their own beside the undo files, one
  record for a block. The header of a record has, for each transaction that has a witness, the
  wtxid and the size and a checksum of its entry. So the list of wtxids, or single entries, can
  be read without the rest and without the block. Stored witnesses that fail the check when
  a block is connected with them are damage to that file: the node drops the record and asks
  peers for the witnesses again. The block file is not involved. What it cannot read for a peer
  it answers as if it did not have it.
- **Dropping.** Witnesses are dropped on their own, by the depth of their block, and never
  those of the last 288 blocks of the node's chain. Dash Core keeps the witnesses of 288 blocks
  unless it is told to keep more, or all. Dropping the witnesses of a block does not touch the
  block: the node still checks and serves its header, its txids, Merkle proofs and the block
  itself. It cannot check the scripts of the block again, cannot give its witnesses to a peer,
  and cannot return its transactions to the mempool. `-prune` drops the witnesses of a block
  with the block.
- **Service bit** `NODE_WITNESS` (bit 3, `1 << 3`): the node gives the witnesses of at least
  the last 288 blocks of its chain. Every node that checks the witnesses of blocks sets it; a
  node that uses the option of
  [Relying on ChainLocks instead of witnesses](#relying-on-chainlocks-instead-of-witnesses)
  does not. Once `pqai` is in force for the block after its tip, a node that checks witnesses
  makes its outbound connections for blocks to peers that set the bit, so that it has peers
  to ask at the tip; before that it connects as today, since peers of earlier versions do not
  set it. The bit says nothing about deeper blocks.
- **Masternodes** keep the witnesses of every block above their **retention point**: the
  block that lies two weeks of work, as `-assumevalid` measures them, below the block that
  the major release before the one they run has as its default for `-assumevalid`. Where
  `pqai` came into force above that block, this is every block that has witnesses. By
  default a node checks scripts above the assumed-valid block of its release and, below it,
  for the blocks within two weeks of work of the best header that it knows. So a masternode
  has every witness that a node of its own major release or of the one before needs,
  whether that node starts from nothing or comes back after any time away, and each major
  release moves the point forward. The software's masternode mode enforces this, not
  consensus, and nothing checks it of a masternode from outside. A node that starts as a
  masternode without some of these witnesses asks peers for them. A node that needs
  witnesses of blocks deeper than 288 asks masternodes, which it knows from the masternode
  list; any other peer answers for the blocks whose witnesses it has.
- **Older witnesses.** The witnesses of a block below the retention point of the masternodes
  are kept only by nodes that choose to keep them. Masternodes therefore do not cover a node
  of a release older than the major release before theirs, nor a node that was told not to
  assume any block valid. Such a node needs a peer that keeps more, or has to be upgraded;
  where no peer gives the witnesses of a block, the block can be connected only without
  them.
- **Reorganisation.** The transactions of a block that is disconnected return to the mempool
  with their witnesses, which the node has for the last 288 blocks. Where it does not have the
  witnesses of a disconnected block (it connected the block without them), a transaction that
  needs one is not returned: a copy that lacks a witness is not valid. It reaches the node
  again from a peer or in a block.
- **`-reindex`** rebuilds the block index from the block files as today, and finds the stored
  witnesses again by the block hash of each record. `-reindex-chainstate` connects the blocks
  again and needs for each what rules 1 to 3 need: a node that has dropped the witnesses of a
  block whose scripts it checks asks peers for them again.

## Relying on ChainLocks instead of witnesses

A node may be set not to fetch the witnesses of blocks and to rely on ChainLocks for what the
witnesses would have shown. This is an option of a node, **off by default**. **A masternode
cannot use it**: Dash Core refuses to start as a masternode with the option set, as it does
with pruning. A node that does not use the option is not affected by the nodes that do: it
takes its blocks from peers that set `NODE_WITNESS`.

**What the node does.**

- It takes transactions with their witnesses and checks them for its mempool, as every node
  does.
- It asks for the witnesses of no block. It connects a block for which `pqai` is in force,
  checked without its witnesses, once the block has a ChainLock: one for the block itself or
  for a block that descends from it. Until then the block has not arrived to it, as under rule
  1 of [Who needs them](#who-needs-them), so its tip is the latest ChainLocked block.
- In initial sync, for the blocks whose scripts it would check, the ChainLock is the one that
  the coinbase payload of a later block carries, verified with the quorum that the chain up to
  the locked block gives.
- A block that gets no ChainLock, because ChainLocks are switched off or none forms, is
  connected as a node without the option connects it: the node asks for its witnesses and
  checks them. How long it waits before it does so is its own choice.
- It has no witnesses of blocks. It does not set `NODE_WITNESS`, gives no witnesses to peers,
  sends no compact block (see [Compact blocks](#compact-blocks)), gives no block template
  (rule 5), and announces a block only once it has connected it, which is after the ChainLock.

**What it relies on.** That the quorum which signs ChainLocks does not sign a block with an
invalid spend of a post-quantum output, and that a ChainLock cannot be forged. The members of
that quorum are masternodes, which sign only for a block that they connected with its
witnesses (rule 4). On mainnet the threshold is 240 of 400 members today and 67 of 100 after
the switch of the DIP *Long-Living Masternode Quorums on BLS24-509*.

**What an attacker needs.** A block with valid proof of work that spends a post-quantum output
with a witness that is not valid, and a ChainLock on it, by controlling the threshold of the
quorum or by forging its signature. A node that uses the option then shows the spend as
final. Everything in the left column of the table of
[A block with its witnesses, and without](#a-block-with-its-witnesses-and-without) is still
checked, so no coin is created and none is spent twice; any post-quantum output can be moved.

**After such a ChainLock.** Nodes that check witnesses, masternodes included, do what Dash
Core does today for a ChainLock on a block that is invalid: they give up every block that
conflicts with the lock and stop at the parent of the locked block, whether they find its
witness invalid or never get it. With the masternodes stopped, no ChainLock can form on the
valid chain. A node that uses the option shows the spend, and the chain that is built on it,
as final until the network is repaired by hand.

**Under the threat that this DIP answers.** Without the option a forged ChainLock makes no
invalid block final: it makes final a double spend of the forger's own coins, or stops the
nodes as above. With it a forged ChainLock moves anyone's post-quantum coins in the eyes of
the nodes that use it. ChainLocks
are signed on BLS12-381 and, after the switch, on BLS24-509. Both are pairing-based and neither
is post-quantum, and the coinbase payload has a place for those two schemes only. So the
option replaces the check of a post-quantum signature by the check of one that is not, for
exactly the nodes that use it. It is still more than a light client checks. A ChainLock scheme
that is post-quantum would change this; it is not part of this DIP and needs a later version
of the coinbase payload.

**No wait for work on top.** The option is not combined with a number of blocks on top of the
ChainLock. A node that waited for them would have to check the newest blocks with their
witnesses to have a tip at all, and would save nothing.

## Policy

- Fee rates and package limits use `vsize`; a transaction's size for fees is
  `max(vsize, 20 × sigops)`.
- A witness larger than 25,000 bytes is not relayed (`bad-witness-nonstandard`).
- An input with a witness is not relayed if its leaf verified more ECDSA signatures than one per
  168 units of `(300 + size of ser(w))`, the density of the densest standard input today.
- A transaction with more than 4,000 signature operations is not relayed, as today; those of
  its witnesses count.
- A transaction with a witness that arrives before witnesses are active for the block after
  the tip is refused (`no-witness-yet`): the sender's tip may be a block ahead.
- **Penalty.** A transaction that is refused for a mandatory script failure of its witness is
  held against the peer that sent it, as a transaction that is invalid by consensus is today:
  a node relays only what it accepted, and a witness that fails is the dearest thing that a
  peer can make a node check. A peer is not penalised for a copy that lacks a witness that an
  input needs, for a transaction that arrives before witnesses are active (`no-witness-yet`),
  for one that relay policy alone refuses (the size of a witness, the density of its checks,
  an upgrade hook), nor for a spend that the freeze ("Freeze of Large ECDSA-Only Coins",
  dashpay/dips#212) made invalid one block ago. In every other case a transaction with a witness is judged as one
  without a witness is today.
- **What is remembered of a refused copy.** A node remembers a copy that it refused by its
  wtxid, and does not fetch that copy again until its tip changes. It remembers the txid as well
  only where the refusal cannot depend on the witnesses: for a transaction without a witness
  (its wtxid is its txid, an asset unlock apart), where the outputs it spends are not standard,
  and where it conflicts with an InstantSend lock. Of a copy that lacks a witness that an input
  needs, nothing is remembered. So no copy that a peer sends keeps a node from taking the
  transaction from another peer.
- **What is given up with it.** A node that refuses a copy gives up its requests for the hash
  under which it remembers the refusal, and no others. A request that it made by txid, for the
  parent of an orphan or for the transaction of an InstantSend lock, stands while copies are
  refused that are remembered by wtxid alone.
- A copy of a transaction that is in the mempool with other witnesses is refused
  (`txn-same-nonwitness-data-in-mempool`) as soon as the node finds the transaction there,
  before it runs a script, and whatever the copy's witness is: nothing is checked of it and
  nobody is penalised. The copy in the mempool stays. The instances of an asset unlock
  replace each other as DIP-0027 says.
- Orphans and the transactions kept for compact block reconstruction are held by wtxid, with
  their witnesses; more than one copy of a txid may be held. The bounds on what a node keeps
  of them count serialized bytes, not virtual size: a virtual byte is up to 16 bytes of memory.

## Peer-to-peer

Everything in this section applies on every chain (see [Activation](#activation)).

- **Protocol version 70300** (`WITNESS_VERSION`). A peer of this version reads and sends
  transactions with witnesses, relays by wtxid and knows the four messages for witnesses.
- **`getdata` flag** `MSG_WITNESS_FLAG = 1 << 30`, as in BIP 144, on `MSG_TX` (1) and
  `MSG_DSTX` (16). A request with the flag is answered in the extended form; without it, in
  the base form. A node sets the flag towards every peer of version 70300 or later. From a
  peer below 70300, and on any other inventory type, a block's included, the flag makes an
  unknown inventory type, which is ignored: there is no extended form of a block to ask for.
- **A `dstx` message carries its transaction in the base form**, on every chain: a CoinJoin
  transaction spends and creates pay-to-public-key-hash outputs only, and one that has a
  witness is not a valid CoinJoin broadcast. `MSG_DSTX` with the flag is what the parent of an
  orphan is requested with; the answer is the `dstx` message where the parent is a CoinJoin
  broadcast, and a `tx` message in the extended form otherwise.
- **Blocks.** `block`, `cmpctblock`, `getblocktxn`, `blocktxn`, `headers` and `merkleblock`
  have the form that they have without this DIP, with every peer (see [Blocks](#blocks)). A
  block is asked of any peer that has it, whatever its protocol version.
- **Relay by wtxid** (BIP 339). A node sends `wtxidrelay` (no payload) after `version` and
  before `verack` to a peer whose version is 70300 or later. A `wtxidrelay` that arrives after
  `verack` disconnects the peer. Two peers that have both sent
  it announce transactions to each other with the inventory type `MSG_WTX` (5) and the wtxid,
  and request them the same way; a `getdata` for `MSG_WTX` is answered with a `tx` message in
  the extended form. From such a peer an announcement as `MSG_TX` is ignored, and from any
  other peer one as `MSG_WTX`. Two kinds of transaction keep their own inventory type between
  all peers, and announcements of these types are processed from every peer: a CoinJoin
  transaction is announced as `MSG_DSTX` (its txid is its wtxid), and an asset unlock of
  payload version 2 or later as `MSG_ASSET_UNLOCK` (34), whose hash is its wtxid. A peer that
  relays by wtxid still answers a `getdata` by txid (`MSG_TX` or `MSG_DSTX`, with the flag
  from a peer of 70300 or later): the parent of an orphan and the transaction of an
  InstantSend lock are known by their txid only.
- **Peers below 70300:** a transaction with a witness is neither announced nor sent to them
  (a request for it is answered `notfound`), unless the peer has loaded a bloom filter, in
  which case it gets the base form. Nothing about blocks differs for them.
- **Compact blocks** (BIP 152) keep their version, 1, with every peer: there is no version 2,
  and prefilled transactions and `blocktxn` are in the base form. Short ids are computed from
  wtxids (see [Compact blocks](#compact-blocks)).
- **`getwtxids`, `wtxids`, `getwitnesses` and `witnesses`** are the four new messages (see
  [The witnesses of a block](#the-witnesses-of-a-block)), and `NODE_WITNESS` the one new
  service bit (see [Keeping witnesses](#keeping-witnesses)).
- **Light clients.** `merkleblock` proves txids, and the transactions sent with it are in the
  base form. `mnlistdiff` carries the coinbase, which has no witness, with its proof against the
  header. A client that follows txids alone learns what a transaction spends and creates and
  that it is in a block, as today; it does not learn the witnesses, and cannot check them.
- **Message length.** The limit on the length of a message stays what it is (9 MiB), on every
  chain, and no message of this DIP comes near one packet of the v2 transport of BIP 324
  (16,777,215 bytes). The longest messages are a block (at most 8,000,000 bytes), a `wtxids`
  message (33 to 37 bytes for each transaction that has a witness, less than 5,000,000 bytes
  for a block at the ceiling), a `witnesses` message (less than 4,003,000 bytes) and a `tx`
  message (a transaction within the weight limit has less than 1,600,000 bytes).
- **Witness bytes of a message:** a node may stop reading a `tx` message once the witnesses in
  it come to more than `100,000 × F` bytes (1,600,000), which is more than a transaction within
  the weight limit has, and treat it as a message that does not decode. The
  count is of each input's serialized witness, without marker and flag, which is less than the
  rules above count, so nothing they allow is refused. It may stop reading a `witnesses`
  message once its entries come to more than 4,000,000 bytes. An item of a witness may be a
  single byte in a message and takes more than that in memory, which is what the limit of 100
  items bounds; a node may keep witnesses as the bytes that they arrived in until it checks
  scripts.

### Compact blocks

**The short id of a transaction is computed from its wtxid**, with the witness that the block
has for it. The messages and their version are those of BIP 152 as Dash uses it today.

- **Receiving.** A node looks for the short ids among the transactions that it holds with
  their witnesses, the mempool and those kept for reconstruction, by wtxid. A transaction that
  it finds is the block's copy, witness included: the block and its witnesses come from the
  mempool in one step. A copy that the node holds with another witness than the block's has
  another wtxid. It is not found, and the node treats the transaction as one that it lacks.
  The same holds, as today, for another instance of an asset unlock.
- **What is asked for.** For the transactions that it lacks the node sends `getblocktxn`, which
  is answered with `blocktxn` in the base form, and with it `getwtxids` and `getwitnesses` for
  the same transactions (at most 500 of them), all to the peer that sent the compact block. The
  answers come in this order, so that the block is complete when the list is checked, and the
  list when the entries are. The witnesses cost no round trip of their own. A prefilled
  transaction other than the coinbase arrives in the base form, and its witnesses are asked for
  once the list shows that they are missing. The copy with another witness stays in the mempool
  until the block is connected, and then leaves by its txid.
- **Checks.** The completed block is put to the checks on a copy of a block, as today; where it
  fails one, a short id has matched a wrong transaction, the block is requested whole and
  nobody is penalised. The witnesses are checked as those of any block, once the block is
  complete. Until then nothing that the compact block says, its coinbase included, is held
  against anybody.
- **Sending.** Only a node that knows the wtxids of a block can compute its short ids. A node
  sends `cmpctblock` for a block once it has the block's witnesses and they have passed the
  check; as today this may be before it has connected the block, and it then answers
  `getblocktxn`, `getwtxids` and `getwitnesses` for that block. A node that has a block without
  its witnesses (it connected the block under one of the two exceptions of
  [Who needs them](#who-needs-them), or has dropped them) announces the block by its header and
  answers a request for a compact block with the `block` message, as it does today for a block
  too deep for a compact block.
- **Before `pqai` is in force** no transaction has a witness, and the wtxid of every
  transaction is its txid, an asset unlock apart, whose wtxid is its instance hash. Short ids
  are then what they are without this DIP, and compact blocks are exchanged with peers below
  70300 as before. Nothing is negotiated.

**Why the wtxid.** Short ids from txids could be computed by every node that has the block.
They were not taken for what one signer can do with them. The signer of a post-quantum input
can make any number of valid witnesses for one transaction (see
[Witness inputs](#witness-inputs)), and can give one copy to a miner and another to the rest of
the network. With short ids from txids every node finds its own copy and takes it for the
block's, and learns only from the list, one round trip later, that it is not. With short ids
from wtxids the other copy is not found, and the block's is fetched together with the
transactions that are missing.

**The hash in Dash Core.** Dash Core computes short ids from the instance hash of a
transaction (DIP-0027), so that an instance of an asset unlock with another quorum signature is
not taken for the block's. With this DIP that hash is the wtxid: it covers the witnesses of a
transaction as it covers the signing fields of an asset unlock, and one rule serves both, that
a copy which is not byte for byte the block's is not found. The rules of DIP-0027 are
unchanged: an asset unlock has no witness, a `blocktxn` message gives it whole, and
`merkleRootAssetUnlocks` is checked on the copy of the block. What follows for an
implementation:

- The hash has to be computed from a transaction that has its witnesses, or taken from the
  checked list of wtxids: never from the block alone as a `block` message or a block file gives
  it, whose transactions hash to their txids.
- The transactions kept for reconstruction are held with their witnesses, by wtxid.
- The transactions of the latest block, kept for a peer that asks for one just after it left
  the mempool, are kept with their witnesses where the node has them, and are found by txid
  and by wtxid.
- The record of recently confirmed transactions takes the txid of every transaction of a
  connected block and, where the node has the block's witnesses, the wtxid as well. A node
  that connected a block without its witnesses does not know the wtxids of its transactions
  that have one. An announcement by wtxid of one of them is not recognised as confirmed; the
  transaction is fetched once more and refused as one that is already in a block.

## InstantSend and ChainLocks

An InstantSend lock names a txid and the outpoints it spends, as today, and nothing in the lock
or in how it is signed changes. It binds the transaction, that is, every copy of it: a copy
with other witnesses spends the same outpoints under the same txid and does not conflict with
the lock; a transaction with another txid that spends one of the outpoints does.

- A masternode signs for a transaction that its mempool accepted or that is in a block which
  it connected with its witnesses, so with its witnesses checked. A lock therefore shows that
  a valid copy exists; it does not say which.
- A node that has a lock and no valid copy of the transaction keeps the lock, as today, and
  asks for the transaction by its txid, with the flag: first of the peers that it knows to have
  the transaction, then of the peer that sent the lock and of up to four outbound peers that
  relay by wtxid. It asks the latter too where it knows of a peer that has the transaction,
  since that peer may have only a copy that the node refuses.
- A copy of a transaction for which a lock waits is taken although its wtxid was refused
  before: the refusal may have been a conflict in the mempool, which the lock settles.
- A copy that a node refused, for its witnesses or for lacking them, changes nothing about the
  lock, about what the node asks for by txid, or about what it keeps of the transaction in
  order to sign or apply a lock.
- A block may contain another copy than the one a node holds. The copy in the mempool is
  removed by its txid, the lock applies to the block, and the wallet keeps one record.
- A ChainLock names a block hash, which commits to the witnesses of the block. A transaction is
  final with the witnesses that a ChainLocked block has for it. A masternode signs one only
  for a block that it connected with its witnesses.
- A ChainLock for a block that a node has not connected, because it does not have the block or
  its witnesses yet, waits for them, as a ChainLock for a block that a node does not have
  waits today. The lock does not let the node connect the block without its witnesses, unless
  it uses the option of
  [Relying on ChainLocks instead of witnesses](#relying-on-chainlocks-instead-of-witnesses).

## RPC, REST and ZMQ

- Every interface that names a transaction names it by its txid, as today. Decoded
  transactions also show `hash` (the wtxid), `txinwitness` (hex items), `vsize` and `weight`,
  and their `size` is the total size; mempool entries show `wtxid`. `getblockstats` gives its
  fee rates by `vsize`. The ZMQ topics `hashtx` and `hashtxlock` carry txids. This is so on
  every chain; where no transaction has a witness the new fields say what the old ones do.
- **A serialized block is given with its witnesses**: the hex and the binary of RPC and REST, and the
  ZMQ topics `rawblock`, `rawchainlock` and `rawchainlocksig`. Each of its transactions is in the
  form that it has as a serialized transaction, so a block without witnesses is byte for byte what it
  is without this DIP. A block whose witnesses the node does not have is given in the base form. A
  parser of `rawchainlocksig` has to read the extended form to find the ChainLock that follows the
  block. Between nodes a `block` message stays in the base form.
- **A serialized transaction is given with its witnesses**: the hex and the binary of RPC and
  REST, and the ZMQ topics `rawtx`, `rawtxlock`, `rawtxlocksig` and
  `rawinstantsenddoublespend`. There is no option for the base form. A transaction without a
  witness is serialized as it always was, so nothing changes for it. A parser of
  `rawtxlocksig` has to read the extended form to find the lock that follows the transaction.
  A transaction in a block whose witnesses the node does not have is given in the base form;
  it is then a copy that lacks its witness (see [Witness inputs](#witness-inputs)).
  `rawinstantsenddoublespend` gives a locked transaction that is already in a block in the base
  form.
- **A decoded block** shows its transactions as decoded transactions, with `txinwitness`,
  `hash`, `vsize` and `weight` where the node has the block's witnesses, and as the block has
  them where it does not. `getblock` gives `strippedsize`, the size of the block as it is sent
  between nodes, and `size`, the size of the block as `getblock` serializes it, with the witnesses
  that the node has. It gives `weight` only where the node has the witnesses of the block; for a block
  without `weight`, `size` equals `strippedsize`. `getblockstats` needs the witnesses of the block for
  sizes and fee rates, and not for its other values.
- A caller gives a transaction with its witnesses. Hex is read as the extended form and as
  the base form, and a reading counts where it uses up the whole input. Where both count, the
  one is taken whose scripts pass a sanity check that needs no other data (every opcode
  decodes, and no script is longer than 10,000 bytes), and the extended form where both or
  neither pass.
- **`submitblock`** and a block proposal take a block with the witnesses of its transactions
  or without any. Witnesses that come with a block have to be the ones it commits to;
  otherwise the block is refused as `bad-witness-merkle-match`, which says nothing about the
  block itself. For a block without the witnesses it commits to, the node uses those of its
  mempool. Where it does not have them it answers `unknown-witnesses`, and the block is not
  connected before the node has them (rule 1 of [Who needs them](#who-needs-them)). A block
  that is larger with its witnesses than a request may be is submitted without them.
- **`getblocktemplate`** includes transactions with witnesses only for a client that sends the
  deployment's rule name. `data` has the witness and `txid` is the txid. `hash` is the wtxid for
  a client that sends the rule name, and the txid, as before, for any other, which builds the
  block's merkle root from it. Each transaction has its `weight`. A template that has a
  transaction with a witness lists the rule with a leading `!`, as one that a client
  has to know to use the template. The coinbase payload of the template has
  `merkleRootWitnesses` for the template's transactions; a client that changes the transactions
  computes it again from the wtxid of each, and `blockSizeCounted` from the `weight` of each.
  `sizelimit` bounds the virtual size of the block (`weightlimit / F`); `weightlimit` is given
  where witnesses are active for the block. A template is given only on a tip that the node
  connected with its witnesses (rule 5).
- The calls that sign or combine a transaction read the extended form. A combiner takes
  witnesses only from copies of the same unsigned transaction (equal txids once every scriptSig
  is emptied) and, for an input, keeps the witness of the first copy that has one. The txid
  covers the scriptSigs, so copies that are signed in part have different txids where an input
  is spent through its scriptSig.
- A PSBT carries the witness of a finalized input in `PSBT_IN_FINAL_SCRIPTWITNESS` (`0x08`), as
  in BIP 174; such an input has no final scriptSig, and an extractor puts the witness on the
  input. A PSBT may give the output that an input spends in `PSBT_IN_WITNESS_UTXO` (`0x01`)
  where that output is spent through a witness. A final witness is read with the limits of a
  witness in a transaction: at most 100 items, and at most 1,600,000 bytes over the final
  witnesses of all inputs; a combiner fails where two PSBTs have different final witnesses for
  an input or where its result would have more bytes. The unsigned transaction of a PSBT has
  empty scriptSigs and no witnesses. `PSBT_IN_NON_WITNESS_UTXO` may be given in either form;
  only its outputs and its txid are used.
- Dash Core's wallet stores a transaction in the extended form, one record for a txid. Where it
  has a copy without witnesses and sees one with them, it keeps that one. A wallet file that
  holds a transaction with a witness has the flag `witness_txs` (bit 48), which versions that
  cannot read such a transaction refuse to load. A wallet that holds such a transaction without
  the flag gets it when it is loaded.

## ML-DSA-65 and SLH-DSA-SHA2-128s in a witness

The post-quantum outputs DIP gives each scheme of a leaf its own opcodes on raw public keys:
`OP_CHECKSIG(VERIFY)` for secp256k1 ECDSA, `OP_CHECKMLDSA65SIG(VERIFY)` (`0xbc`, `0xbd`) for
ML-DSA-65 and `OP_CHECKSLHDSA128SSIG(VERIFY)` (`0xbe`, `0xbf`) for SLH-DSA-SHA2-128s. A witness
carries their keys and signatures:

| Scheme | Key in the leaf | Signature item | Cost of a check |
|---|---|---|---|
| ML-DSA-65 | 1,952 bytes | 3,309 bytes plus 1 hash-type byte | 400 |
| SLH-DSA-SHA2-128s | 32 bytes | 7,856 bytes plus 1 hash-type byte | 1,000 |

An ML-DSA-65 signature is verified with an empty context by FIPS 204 `ML-DSA.Verify`, strictly:
the hint decoded by `HintBitUnpack` (indices of each polynomial strictly increasing, unused index
bytes zero, running counts non-decreasing and at most ω = 55), `‖z‖∞ < γ1 − β` (524,092), and
exact lengths. Signers use 32 fresh random bytes (hedged signing). The cost against the validation
budget follows the work of a verification: 1.94 million instructions for ML-DSA-65 and about 8.6
million for SLH-DSA-SHA2-128s, against 0.44 million for an ECDSA check at 50.

A signature item of SLH-DSA-SHA2-128s has 7,857 bytes, within the 8,000 bytes of an element of a
leaf's initial stack; a spend through such a leaf has a witness of about 7.9 kB, within the relay
limit of 25,000 bytes, and a budget of about 7,950 against a check's 1,000.

Dash Core's wallet makes ML-DSA-65 keys: an address of one ML-DSA-65 leaf, or of an ML-DSA-65 leaf
and an SLH-DSA-SHA2-128s leaf, the second spent only when the owner chooses not to rely on
ML-DSA. Its ML-DSA-65 keys are key type 5 of the Dash hardened derivation tree, Dash Platform's
`ML_DSA_65`.

## Compatibility

- **Nodes that have not upgraded** follow the chain until the first block for which the
  deployment is active and stop there: they do not know version 5 of the coinbase payload
  (`bad-cbtx-version`). This DIP is a hard fork. Such a node is sent blocks as
  before and no transaction with a witness, and once it is upgraded it goes on from the blocks
  that it has (see [Activation](#activation)).
- **Signing devices, wallets and libraries.** The forms are those of BIP 141 and BIP 144: an
  input that spends a post-quantum output has an empty `scriptSig`, the txid is the hash of the
  base form, the witnesses follow the outputs, and the wtxid is the hash of the extended form.
  Code that signs a native witness input for Bitcoin serializes a Dash transaction the same
  way; it differs in the first four bytes (version and type), in the payload after the lock
  time, in the types that are never in the extended form (5, 6, 7 and 9; rust-dashcore already
  applies this exception) and in the signature itself, which the post-quantum outputs DIP
  defines. BIP 174's fields for a witness input apply unchanged.
- **Miners and pools** read `merkleRootWitnesses` in the coinbase payload of a template; no
  coinbase output carries a commitment, and there is no reserved value. A template gives
  transactions with their witnesses. A pool submits a block with them, or without, as today,
  to a node that has them in its mempool.
- **Light clients** ask without the flag and get the base form. A client that announces
  protocol version 70300 and does not send `wtxidrelay` is announced transactions by txid.
- **Software that reads RPC, REST or ZMQ** and parses serialized transactions or blocks has to read
  the extended form before the deployment is active on its network: a parser that does not know it
  takes the marker for an input count of zero and misreads what follows. Before that, and for
  transactions and blocks without witnesses after it, nothing changes. The decoded forms of RPC and
  REST need no parser; the `size` of a block includes its witnesses, and `strippedsize` is the size
  without them.
- **Platform** reads txids, outputs and asset lock proofs, none of which changes. The
  transaction of an asset lock proof may be given in the base form.

## Test vectors

Hashes are shown as RPC shows a txid, byte-reversed.

1. One legacy input and one witness input: txid
   `7c33fd164fb4fff5aee5c48cb4eeb778e85a85e429432bbde3641ca4bfbc3477`, wtxid
   `4f8ea74850915291eb9fe8217cde3d41323e582da7c29761d679acf4e970e18e`, base size 275, total
   size 917, weight 5,042, vsize 316.
   Version 3, type 0, lock time 0. Input 1 spends output 0 of the transaction whose hash is
   serialized as `SHA256("b")`, with a `scriptSig` of a push of 71 bytes `0x30` and a push of 33
   bytes `0x02`, and has no witness. Input 2 spends output 5 of `SHA256("c")` with an empty
   `scriptSig` and the witness (549 bytes `0x44`; `0x31 0x01`, 48 bytes `0x55`, `0xac`; `0xd1`,
   32 bytes `0x66`). Both sequences are `0xfffffffe`. Output 1 pays 1 duff to
   `76a914 000102…13 88ac`, output 2 pays 2 duffs to `OP_2 <SHA256("root")>`.
2. One witness input: txid
   `4c4033f16ce8bb93a5d9343a02e4c2f73827582b6fddcdfd9f05d958d3705ba5`, wtxid
   `cbd081c468cc5ce3450bd3f9a9414e5f77c8606a27014329e22649da5418eb3a`, base size 85, total
   size 5,923, weight 7,198, vsize 450.
   Version 3, type 0, lock time 777. The input spends output 1 of `SHA256("a")`, sequence
   `0xfffffffe`, with an empty `scriptSig` and the witness (5,778 bytes `0x11`; `0x21 0x01`,
   48 bytes `0x33`, `0xac`; `0xd1`). The output pays 12,345,678 duffs to the script of vector
   1's first output.
3. No witness: txid and wtxid
   `9edce9dc0565f98ba68092b92c653467431accbeca64bd9578f0eca60fbc81e5`, base size and total size
   191, weight 3,056, vsize 191. Version 3, type 0, lock time 0; one input that spends output 2 of
   `SHA256("d")` with the `scriptSig` of vector 1's first input and sequence `0xfffffffe`; one
   output of 3 duffs to the script of vector 1's first output.

   `merkleRootWitnesses` of a block of a coinbase followed by these transactions:

| Transactions after the coinbase | `merkleRootWitnesses` |
|---|---|
| none | `0000000000000000000000000000000000000000000000000000000000000000` |
| 1 | `d4fda21bf2f1bd3a8085c0f6984e792452e0958baa5a7a19afce07effc4f5d3f` |
| 1, 2 | `2c75d21e10fc86f6a319032813c7fca7a6ef770d75550129611de4003cae3e87` |
| 1, 2, 3 | `edded3c80db19305bc3d8f67fb565b904d9a88b337ab12a212f7859da1fdf232` |

   The bytes of the three transactions, in the base and in the extended form, and the roots are
   in [`dip-prunable-signatures/tx-vectors.json`](dip-prunable-signatures/tx-vectors.json), which
   [`dip-prunable-signatures/gen_tx_vectors.py`](dip-prunable-signatures/gen_tx_vectors.py) builds from the
   descriptions here.
4. Signature operations of a witness (items in hex, first to last):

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
| 1,591 zero bytes, `51`, `d1` | 1,599 | 0 | 0 |
| 1,592 zero bytes, `51`, `d1` | 1,600 | 0 | 1 |
| 3,191 zero bytes, `ac`, `d1` | 3,199 | 1 | 2 |
| 3,192 zero bytes, `ac`, `d1` | 3,200 | 1 | 3 |
| 396 bytes `ac` (one item) | 400 | 0 | 0 |
| 1,596 bytes `ac` (one item) | 1,600 | 0 | 1 |

   The same rows are in `tx-vectors.json`, from the same generator.

5. ML-DSA-65 strict verification. Key `ML-DSA.KeyGen_internal(00 01 … 1f)` (SHA-256 of the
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

   The last two are in [`dip-prunable-signatures/mldsa-z-vectors.json`](dip-prunable-signatures/mldsa-z-vectors.json).
   [`dip-prunable-signatures/gen_mldsa_vectors.py`](dip-prunable-signatures/gen_mldsa_vectors.py) makes all of them with
   the pure-Python FIPS 204 of `dilithium-py` 1.5.1. OpenSSL 3.5's ML-DSA-65 derives the same key and,
   signing deterministically, the same valid signature; it accepts that signature and refuses the
   six. NIST ACVP known answers: `src/test/data/mldsa65_acvp.json`.
6. A coinbase payload of version 5, 259 bytes: height 160, `merkleRootMNList` 32 bytes
   `0x11`, `merkleRootQuorums` 32 bytes `0x22`, `bestCLHeightDiff` 3, a `bestCLSignature` of 96
   zero bytes, `creditPoolBalance` 1,000, `merkleRootAssetUnlocks` 32 bytes `0x44`, the block
   size state `blockSizeControl` `0x0102030405060708`, `blockSizeBuffer` `0x1112131415161718`
   and `blockSizeCounted` `0x21222324`, and `merkleRootWitnesses` 32 bytes `0x55`. In hex,
   with a repeated byte written once and its count after it: `0500 a0000000 11`×32 `22`×32
   `03 00`×96 `e803000000000000 44`×32 `0807060504030201 1817161514131211 24232221 55`×32.
   The same bytes with one byte removed or added at the end do not read as a payload.
7. An exchange for the witnesses of a block of a coinbase and the transactions of vectors 1, 2
   and 3, at indexes 0 to 3. The block hash is serialized as `SHA256("block")`,
   `496aca80e4d8f29fb8e8cd816c3afb48d3f103970b3a2ee1600c08ca67326dee`, and the payload of the
   block's coinbase has the `merkleRootWitnesses` of the last row of the table under vector 3.
   The entries are, for vector 1, `02`, `00` (its first input has no witness) and the 639 bytes
   of the witness of its second input, 641 bytes; and for vector 2, `01` and the 5,836 bytes of
   its witness, 5,837 bytes. Vector 3 has no witness.

| Message | Payload | Size | SHA-256 of the payload |
|---|---|---|---|
| `getwtxids` | hash | 32 | `41c45a80cbf79b51e49210e7455df2ca50ddfd4ef77caf85136a6408d2a608ac` |
| `wtxids`, the answer | hash, `02 01 00`, the wtxids of vectors 1 and 2 | 99 | `4cd848efcf499cd3eb3f59a80a4b053b4920310c9aeadcbd748cd86426ac7e66` |
| `getwitnesses`, transactions 1 to 3 | hash, `03 01 00 00` | 36 | `50697d1d3454eee41cc757aab05062bc7e93472b133f2b99867cc0c302a9028c` |
| `witnesses`, the answer | hash, `02 01 00`, the entries of vectors 1 and 2 | 6,513 | `6fe2ee4e0073c4769243273e7cf7ac6434d2a54a383fb99537d672f53c8f89f3` |
| `getwitnesses`, transaction 2 alone | hash, `01 02` | 34 | `44ec6a059cce11c7b3e0166c20fc3de4addb9287b2af93690a39dd9580f86374` |
| `witnesses`, the answer | hash, `01 02`, the entry of vector 2 | 5,871 | `3a4de37b2ffeb8d6b85e621f5078f41b9fc2097a044f1f7ae685b0bde816a3e3` |
| `wtxids` or `witnesses` of a peer that does not have them | hash, `00` | 33 | `1a6641c21489774ad5506ae36a70151ddda8198d9995c861b80a67f9bb9c07c0` |

   The wtxids of the first answer, with the txid of vector 3 and the zero leaf of the coinbase,
   give the root `edded3c8…f232`: the list passes, and so do both entries. Three answers that
   an implementation has to refuse:

| Answer | Size | SHA-256 of the payload | Result |
|---|---|---|---|
| `wtxids` with the wtxid of vector 2 alone | 66 | `6c2413886bec94b0898cb8b2a76ade7d81cf8a764f694dc78f0189c5ba8ab602` | the root is `8aa41f72…9f22`, not the block's |
| `witnesses` where the last byte of the first item of vector 2's witness is `0x12` | 6,513 | `094b8ca98aa1eb90113180464632d68d111116e116dd31f4150596007e13e97c` | decodes; the entry of vector 1 is right, the wtxid of transaction 2 is `f7309574…736f`, not that of the list |
| `witnesses` with a third entry, `01 00` (one empty witness), for vector 3 | 6,516 | `a77afd446ad12838c78010c0f8b0b226908f943181c14aecce086b5702cd6ebc` | does not decode |

   The bytes of all payloads and the hashes in full are in `tx-vectors.json`, from the same
   generator. An implementation of the four messages has to produce the seven payloads of the
   first table from the three transactions, and to accept and refuse the answers as the tables
   say.

## Copyright

Copyright (c) 2026 The Dash Core developers. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
