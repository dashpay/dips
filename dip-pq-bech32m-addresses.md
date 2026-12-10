<pre>
  DIP: XXXX
  Title: Bech32m Addresses for Post-Quantum Outputs
  Author(s): Dash Core developers
  Comments-Summary: No comments yet.
  Status: Draft
  Type: Standard
  Layer: Applications (address format, RPC, local indexes)
  Created: 2026-12-06
  License: MIT License
</pre>


## Abstract

This DIP defines the address of a post-quantum output (`OP_2 <32-byte root>`, the output type of
the post-quantum outputs DIP) in the Bech32m layout of DIP-0018, under the same human-readable
part as Dash Platform addresses: `dash` on mainnet and `tdash` on testnet, devnets and regtest.
The payload is the type byte `0x30` followed by the root. It fixes Dash Core's range of DIP-0018
type bytes, one printed form, the decoding rules and their errors, a governance rule that keeps
one spelling per proposal, and the records by which `-addressindex` and `-spentindex` answer for
such addresses. It changes no consensus rule and no network message.

## Motivation

A post-quantum output commits to a 32-byte root. Base58Check addresses carry 20-byte hashes and
one version byte per type; a 32-byte form in Base58 is 52 characters, has no error location and
no case-insensitive form. Bech32m locates up to two substituted characters and fits a QR code's
alphanumeric mode in upper case. Dash already has a Bech32m address format: DIP-0018's, with one
human-readable part per network and a type byte that says what the payload is. Using it for Core
outputs too gives users one prefix per network, and wallets one decoder that tells a Platform
address from a Core address by the type byte. Explorers need the node's address index to answer
for the new addresses, without changing what existing indexes hold.

## Activation

This DIP has no deployment of its own. Its rules follow the deployment that defines post-quantum
outputs (the v25.1 deployment, `DEPLOYMENT_PQAI2`):

- **On a chain where that deployment is never active** (`NEVER_ACTIVE`; mainnet and testnet until
  a release schedules it), no string decodes to a post-quantum destination, every RPC answers as
  before this DIP, and the indexes read and write exactly the records they did.
- **On a chain where it is scheduled** (devnets and regtest), the address form is defined from the
  start, so that it can be described and refused with a reason before activation.
- **Indexes** file an output under its address only from the first block for which the
  deployment is active (below).

## Specification

### Encoding

```
address = hrp || "1" || base32(convertbits(type_byte || data, 8, 5, pad)) || checksum
```

DIP-0018's layout: `checksum` is bech32m (constant `0x2bc830a3`), and the 8-bit payload is the
type byte followed by its data. For a post-quantum output the type byte is `0x30` and the data is
the 32-byte root of the output `OP_2 <root>`: a 33-byte payload, 53 characters of data.

| Network | `hrp` | Begins | Length |
|---|---|---|---|
| Mainnet | `dash` | `dash1x` | 64 |
| Testnet, devnets, regtest | `tdash` | `tdash1x` | 65 |

The human-readable part is DIP-0018's (`Bech32PlatformHRP()` in Dash Core). Platform addresses
and post-quantum addresses share it and are told apart by the type byte alone.

### Type bytes

DIP-0018 assigns type bytes in a registry. This DIP uses the following; Dash Core's ranges are
reserved in that registry by a separate amendment to DIP-0018:

| Type byte | Characters | Owner | Meaning |
|---|---|---|---|
| `0x00`, `0x10`, `0x80`, `0xb0`, `0xd8` | `q`, `z`, `s`, `k`, `m` | Platform | DIP-0018 |
| `0x30` | `x` | Core | post-quantum output: the 32-byte root |
| `0x31` to `0x7f` | | Core | reserved for later Core output types |
| `0xc0` to `0xc7` | `c` | Core | reserved for a Bech32m form of Core's ECDSA outputs |

A Core decoder turns `0x30` with exactly 32 bytes of data into `OP_2 <root>`, and nothing else
into a Core script: every other byte of Core's ranges is refused, so that a string of a type that
no rule defines yet can never build a script that anyone can spend. A later Core output type is
one more row here, with its own length. A string whose type byte is not Core's is handled as a
Platform address, as before this DIP.

### Decoding

A string under the network's human-readable part is not tried as Base58; any other string is
first tried as Base58Check, exactly as before this DIP. The rules below run in order, and the
first that fails is the error (`validateaddress` returns it, with `error_locations` where the
checksum can locate them):

| # | Condition | Error |
|---|---|---|
| 1 | not a bech32/bech32m string (characters, mixed case, separator, over 90 characters, checksum) | the message of the error location: "Invalid Bech32m checksum", "Invalid Bech32 checksum", "Invalid character or mixed case", "Invalid Base 32 character", "Bech32 string too long", "Invalid separator position", "Invalid checksum" |
| 2 | prefix other than the network's | "Invalid or unsupported prefix for Bech32m address (expected dash, got ds)." |
| 3 | type byte not Core's | the Platform address handling of DIP-0018, unchanged: a valid Platform address is "This is a Dash Platform address, not a Dash Core address"; otherwise its error, such as "Invalid Platform address payload length" or "Unknown DIP-18 type byte" |
| 4 | Core type byte, bech32 (BIP 173) checksum | "Dash Bech32m addresses require the Bech32m checksum" |
| 5 | Core type byte, padding of five bits or more, or not zero | "Invalid padding in Bech32m data section" |
| 6 | Core type byte other than `0x30` | "Reserved Dash Core address type (0x31)" |
| 7 | `0x30`, payload not 33 bytes | "Invalid payload length for a post-quantum address (N bytes, must be 33)" |
| 8 | `0x30`, 33 bytes, deployment never active on this network | "Post-quantum addresses are not in use on this chain" |

The type byte is the first eight bits of the data part, so rule 3 is decided before the payload
is checked.

### Case and the printed form

- A node prints lower case, always, through one function (`EncodeDestination`): RPC results,
  descriptors (`addr(dash1x…)`), the wallet's address book, the GUI, logs. There is no second form;
  the forms of experimental builds (Base58, and BIP 350 under `ds`, `tds` and `dsrt`) are not
  decoded on any network.
- A decoder accepts all lower case or all upper case and refuses mixed case.
- A `dash:` URI written for a QR code holds the address in upper case; URIs are parsed in either
  case.

### Governance

A proposal's hash covers its text. A proposal whose `payment_address` decodes to a post-quantum
destination MUST spell it as the node prints it (lower case), or it is invalid: "post-quantum
payment_address must be in lower case". Every node applies the rule in proposal validation, so
`gobject check`, `prepare` and `submit` refuse such a proposal and no node relays one. A wallet
that makes a proposal writes the address in lower case before anything commits to it. Superblock
triggers are written by masternodes with the printed form; payments are compared as scripts.

A post-quantum address takes 64 or 65 of a proposal's 512 bytes.

### Before activation, on a chain that schedules the outputs

`validateaddress` reports the address as valid and describes it. Every RPC that pays or mines
refuses it ("Post-quantum outputs are not active on this chain"): until activation such an output
can be spent by anyone. `createrawtransaction` builds what it is asked to; the mempool refuses
the output as non-standard.

### Address index and spent index

`-addressindex` and `-spentindex` keep records keyed by an address type and the address's bytes.
This DIP adds type 3, whose records hold 32 bytes where the existing types hold 20:

| Type | Script | Bytes |
|---|---|---|
| 0 | anything else (spent index only) | 20, zero |
| 1 | P2PKH; P2PK (the key's HASH160) | 20 |
| 2 | P2SH | 20 |
| **3** | **`OP_2 <32 bytes>`, from the activation height** | **32: the root** |

| Record | Key | Value |
|---|---|---|
| history (`'a'`) | type (1), bytes (20 or 32), height (4, big-endian), position in block (4, big-endian), txid (32), input or output index (4, little-endian), spent (1) | amount (8) |
| unspent (`'u'`) | type (1), bytes (20 or 32), txid (32), output index (4) | amount, script, height |
| spent (`'p'`, spent index) | txid (32), output index (4) | spending txid (32), input index (4), height (4), amount (8), type (1), bytes (20 or 32) |
| `'Q'` (both, scheduled chains only) | `'Q'` | hash (32) and height (4) of the block the records end at; the height the outputs are active from on its chain, or -1, and -1 for the genesis block (4); the schedule (32: SHA256 of the deployment's bit, start, timeout, minimum activation height, window, thresholds, fall-off and EHF flag) |

A record of type 0, 1 or 2 is byte for byte what it was before this DIP. Type 3 keys sort after
all type 1 and 2 keys; a reader that knows only 20-byte types stops at them.

**Which outputs are type 3.** An `OP_2 <32 bytes>` output is filed under its address when the
block that holds it is one for which post-quantum outputs are active. A spend is filed under the
address when the coin it spends is from such a block (its height, from the undo data, is at or
above the activation height). An output of that form in an earlier block is under no address,
and so is its spend. What an index holds is thus a function of the chain alone, however and
whenever it is built. The mempool's copy applies the rule for the next block when a transaction
enters; a spend of a coin of the mempool is filed under the address exactly when that coin's
output was. So the mempool never lists a spend without its payment, but a payment that entered
before activation and is still waiting when the outputs become active is listed by neither the
mempool nor, until it is mined, a block (only reachable where non-standard transactions are
relayed, as on regtest).

**An existing index.**

- On a chain where the deployment is never active, nothing is written or read that was not before:
  no `'Q'` record, no new work per block or transaction.
- On a chain that schedules it, the index records `'Q'` with every block it adds or takes back.
  Only code that files type 3 writes it, so it says where the entries really end. At start, with
  `R` the block the index resumes from (its locator) and `Q` the recorded block:
  1. No `'Q'` record: the index is kept if the outputs are not active at `R` (a node upgraded
     before activation needs no reindex), and refused otherwise.
  2. The filing differs: with `Q` in the block index, the activation height the node computes at
     `Q` is not the recorded one (along one chain the outputs stay active once they are, so the
     same height means the same filing of every block up to `Q`); without it, the recorded schedule
     is not the node's. Refused if the outputs were active at `Q` as recorded, or are active at `R`
     or `Q` now.
  3. `Q` is `R` or above it on its chain: the node takes the blocks from `Q` down to `R` back with
     this rule before it syncs. That covers entries that a kill left above the locator and type 3
     records that a start which does not file them left when it took blocks back; taking back what
     was taken back already changes nothing. If one of those blocks is in the block index without
     its data, it was connected after the block index was last written and lost in a kill, and no
     start can have taken it back: the index is kept as it is. If one is pruned, refused.
  4. `Q` is not in the block index and is higher than `R`: it was lost in a kill before the block
     index was written; kept.
  5. Otherwise something that does not file type 3 added blocks: refused if the outputs are active
     at `R` or `Q`, or were at `Q` under the recorded schedule.

  Where the deployment activates by EHF signals, the activation at a block reads the signals the
  node kept for its parent, and it keeps none for a block connected after the chain state was last
  written and lost in a kill. Where it cannot tell at `Q`, the index is refused if the recorded
  schedule is not the node's, and otherwise the record stands for `Q` in rules 2 and 5, and for the
  blocks of `Q`'s chain that rule 3 takes back; where it cannot tell at `R`, the outputs count as
  active there.

  Not seen: a start that does not file type 3 and, after a kill, connects blocks below `Q` again
  (other blocks: their type 3 records are missing; the same blocks: the spent index's values for
  them lack the address).

  A refused index stops the node with: "`<index>`: this index was written, for blocks in which
  post-quantum outputs are active, by a version that does not index them, or on a start without
  their schedule or with another. What it holds for post-quantum addresses is not right. Rebuild
  it: delete the directory `<datadir>/indexes/<index>` and start again."

Reorganisations remove and restore type 3 records with the same rule. `-reindex` rebuilds the
indexes. Neither index runs on a pruned node, as before.

### RPC

| RPC | With this DIP |
|---|---|
| `getaddressbalance`, `getaddressutxos`, `getaddresstxids`, `getaddressdeltas`, `getaddressmempool` | accept a post-quantum address, alone or with others in `addresses`, in either case; `address` in results is lower case |
| `getrawtransaction` (verbose), `getrawtransactionmulti` (verbose), `getspecialtxes` (verbosity 2), with `-spentindex` | `vin[].address` is the post-quantum address of a spent type 3 output. (`getblock` reads no index; at verbosity 3 it gives `vin[].prevout.scriptPubKey.address` from undo data) |
| `getspentinfo`, `getblockhashes`, `-txindex` | unchanged |
| `validateaddress`, `getaddressinfo`, every RPC that takes an address | the decoding rules above |

## Compatibility

- **Consensus, P2P, block and transaction formats:** unchanged. An address is a spelling of a
  script. Nodes with and without this DIP share a network.
- **Nodes where the deployment is never active:** every answer to these RPCs, and every record of
  both indexes, is what a node without this DIP gives and writes. The only differences are error
  messages for strings that both refuse: a string with a Core type byte gets the reason from the
  table above, and a valid bech32 string under another prefix gets rule 2's message, where a node
  without this DIP says "Invalid or unsupported Bech32m or Base58 encoding." Platform addresses
  get the messages they got.
- **Existing indexes** keep working without a reindex, unless they were written past the
  activation by a node that did not index the outputs (above).
- **Wallets** keep labels, purposes, avoid-reuse marks, receive requests and `addr()` descriptors
  under the address text. A wallet file that names an address in a form of experimental builds
  (Base58, or BIP 350 under `ds`, `tds` or `dsrt`) is not loaded, with an error that names the
  cause, and is not changed.
- **Platform software** that decodes DIP-0018 addresses already refuses type `0x30`, which it does
  not know. Software that reads both kinds dispatches on the type byte.
- **Outside Core**, before a public network uses the form: a library that turns these strings into
  scripts MUST accept only type `0x30` with 32 bytes of data, and refuse the other Core type bytes
  and lengths in the last table below: a script built from them could be spent by anyone.

## Test vectors

Valid (script `5220 || root`):

```
Root 000102…1f        mainnet  dash1xqqqzqsrqszsvpcgpy9qkrqdpc83qygjzv2p29shrqv35xcur50p735sl35
                      test     tdash1xqqqzqsrqszsvpcgpy9qkrqdpc83qygjzv2p29shrqv35xcur50p7w4yukl
Root 00…00            mainnet  dash1xqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqslvm72
                      test     tdash1xqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq07ccep
Root ff…ff            mainnet  dash1xrllllllllllllllllllllllllllllllllllllllllllllllllll7y4cvuf
                      test     tdash1xrllllllllllllllllllllllllllllllllllllllllllllllllll7m5v0mz
One-leaf tree of A    mainnet  dash1xpa05yyvaw5fvs4mkq8elr33v3gfv6lgez5yxpajq306zq42zl62uzzrs6t
(root 7afa…f4ae)      test     tdash1xpa05yyvaw5fvs4mkq8elr33v3gfv6lgez5yxpajq306zq42zl62uarhnaq
Tree of A and B       mainnet  dash1xq64xcm06zwlaqmsnwmqll05ep8hrccc2vt0e6js7gjl8rnky72f6jahy8c
(root 3553…949d)      test     tdash1xq64xcm06zwlaqmsnwmqll05ep8hrccc2vt0e6js7gjl8rnky72f6dur8qn
```

"test" is testnet, devnets and regtest. The trees of leaves A and B are those of the post-quantum
outputs DIP's vectors (TapLeaf and TapBranch tags, leaf version `0xd0`). Upper case of each valid string decodes to the same script.

Invalid on mainnet (root `000102…1f` unless said):

| String | Error |
|---|---|
| `dash1xyqqzqsrqszsvpcgpy9qkrqdpc83qygjzv2p29shrqv35xcur50p7tt9qjr` (type `0x31`) | Reserved Dash Core address type (0x31) |
| `dash1cqqqzqsrqszsvpcgpy9qkrqdpc83qygjzv2p29shrqv35xcur50p7neuzxg` (type `0xc0`) | Reserved Dash Core address type (0xc0) |
| `dash1xqqqzqsrqszsvpcgpy9qkrqdpc83qygjzv7d864u` (type `0x30`, 20 bytes) | Invalid payload length for a post-quantum address (21 bytes, must be 33) |
| `dash1xqqqzqsrqszsvpcgpy9qkrqdpc83qygjzv2p29shrqv35xcur50p7ygqn5k` (BIP 173 checksum) | Dash Bech32m addresses require the Bech32m checksum |
| `dash1kqqqzqsrqszsvpcgpy9qkrqdpc83qygjzv2p29shrqv35xcur50p7dq2ayc` (type `0xb0`, 32 bytes) | Invalid Platform address payload length |
| `dash1xqqqzQsrqszsvpcgpy9qkrqdpc83qygjzv2p29shrqv35xcur50p735sl35` (mixed case) | Invalid character or mixed case, at 10 |
| `dash1xqqqzqsrqszsvpcgpy9qkrqdpq83qygjzv2p29shrqv35xcur50p735sl35` (one substitution) | Invalid Bech32m checksum, at 30 |
| `tdash1xqqqzqsrqszsvpcgpy9qkrqdpc83qygjzv2p29shrqv35xcur50p7w4yukl` (the test networks') | Invalid or unsupported prefix for Bech32m address (expected dash, got tdash). |
| `ds1zqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0sk4e462` (BIP 350 form of experimental builds) | Invalid or unsupported prefix for Bech32m address (expected dash, got ds). |
| `dash1xqqqzqsrqszsvpcgpy9qkrqdpc83qygjzv2p29shrqv35xcur50p735sl35` on a network where the deployment is never active | Post-quantum addresses are not in use on this chain |

Address index, the history key of a type 3 output (root `a0a1…bf`, height `0x01020304`, position
`0x0a0b0c0d`, txid `4041…5f`, output 7, not spent):

```
03 a0a1a2a3a4a5a6a7a8a9aaabacadaeafb0b1b2b3b4b5b6b7b8b9babbbcbdbebf 01020304 0a0b0c0d
   404142434445464748494a4b4c4d4e4f505152535455565758595a5b5c5d5e5f 07000000 00
```

preceded by `'a'` on disk; with type 1 or 2 and the 20-byte hash `000102…13` in place of the
root, the same key is the 66 bytes it was before this DIP.

## Copyright

Copyright (c) 2026 Dash Core Group, Inc. [Licensed under the MIT License](https://opensource.org/licenses/MIT)
