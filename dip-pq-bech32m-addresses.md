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
the post-quantum outputs DIP): BIP 350 (bech32m) over version 2 and the 32-byte program, under the
prefixes `ds` (mainnet), `tds` (testnet and devnets) and `dsrt` (regtest). It fixes one printed
form, the decoding rules and their errors, a governance rule that keeps one spelling per
proposal, and the records by which `-addressindex` and `-spentindex` answer for such addresses.
It changes no consensus rule and no network message.

## Motivation

A post-quantum output commits to a 32-byte root. Base58Check addresses carry 20-byte hashes and
one version byte per type; a 32-byte form in Base58 is 52 characters, has no error location and
no case-insensitive form. Bech32m is the format the rest of the industry already decodes: any
BIP 350 library given the prefix returns version 2 and the 32 bytes. It locates up to two
substituted characters and fits a QR code's alphanumeric mode in upper case (a `dash:` URI with
the address in upper case is a version 3 symbol, the same as for a P2PKH address today). Explorers need the node's address index to
answer for the new addresses, without changing what existing indexes hold.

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
address = hrp || "1" || base32(version || convertbits(program, 8, 5, pad)) || checksum
```

BIP 350 without change: `version` is 2 (the character `z`), `program` is the 32-byte root of the
output `OP_2 <root>`, `checksum` is bech32m (constant `0x2bc830a3`). An address is 62, 63 or 64
characters.

| Network | `hrp` | Begins | Length |
|---|---|---|---|
| Mainnet | `ds` | `ds1z` | 62 |
| Testnet, devnets | `tds` | `tds1z` | 63 |
| Regtest | `dsrt` | `dsrt1z` | 64 |

The prefix is a chain parameter (`Bech32HRP()`); devnets share testnet's, as they share its Base58
prefixes. Platform's DIP-18 addresses use `dash`/`tdash` with another layout; no string is valid
under both, and each decoder refuses the other's by the prefix.

### Which programs are addresses

Version 2 with a 32-byte program is the only address of this encoding. Every other version and
length is refused, and no node produces one. On Dash an `OP_n <program>` script of an undefined
version is spendable by anyone and non-standard to create, so an address for it would be a trap.
A later output type that commits to 32 bytes is one more row of this rule; one that commits to
more than 40 bytes cannot have an address of this form (BIP 173's limit).

### Decoding

A string is first tried as Base58Check, exactly as before this DIP; only a string that is not a
Base58 address reaches the rules below. They run in order, and the first that fails is the error
(`validateaddress` returns it, with `error_locations` where the checksum can locate them):

| # | Condition | Error |
|---|---|---|
| 1 | not a bech32/bech32m string (characters, mixed case, separator, over 90 characters, checksum) | the message of BIP 350's error location: "Invalid Bech32m checksum", "Invalid Bech32 checksum", "Invalid character or mixed case", "Invalid Base 32 character", "Bech32 string too long", "Invalid separator position", "Invalid checksum" |
| 2 | prefix other than the chain's (and other than Platform's) | "Invalid or unsupported prefix for Bech32m address (expected ds, got bc)." |
| 3 | empty data part | "Empty Bech32 data section" |
| 4 | version 0 | "Version 0 programs do not exist on Dash" |
| 5 | version 1 to 16 with the bech32 (BIP 173) checksum | "Dash Core addresses require the Bech32m checksum" |
| 6 | version above 16 | "Invalid Bech32m address program version" |
| 7 | padding of five bits or more, or not zero | "Invalid padding in Bech32m data section" |
| 8 | program outside 2 to 40 bytes | "Invalid Bech32m address program size (N bytes)" |
| 9 | version 1, or 3 to 16 | "Unsupported Bech32m address program version (N)" |
| 10 | version 2, program not 32 bytes | "Invalid program size for a version 2 address (N bytes, must be 32)" |
| 11 | version 2, 32 bytes, deployment never active on this chain | "Post-quantum addresses are not in use on this chain" |

Rules 1 to 8 take the prefix as an argument and are what BIP 350's own vectors run against. A
string under Platform's prefix keeps the error it had before this DIP.

### Case and the printed form

- A node prints lower case, always, through one function (`EncodeDestination`): RPC results,
  descriptors (`addr(ds1z…)`), the wallet's address book, the GUI, logs. There is no second form;
  the 52-character Base58 form of experimental builds is not decoded on any chain.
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

A post-quantum address takes 62 to 64 of a proposal's 512 bytes.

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
  messages for strings that both refuse: a string under the chain's own prefix gets the reason
  from the table above, and a valid bech32 string under another prefix gets rule 2's message,
  where a node without this DIP says "Invalid or unsupported Bech32m or Base58 encoding."
- **Existing indexes** keep working without a reindex, unless they were written past the
  activation by a node that did not index the outputs (above).
- **Wallets** keep labels, purposes, avoid-reuse marks, receive requests and `addr()` descriptors
  under the address text. A wallet file that names an address in the Base58 form of experimental
  builds is not loaded, with an error that names the cause, and is not changed.
- **When the form is final:** once a wallet or a governance object on a network that people
  share holds an address. Until then a prefix change is three strings.
- **Outside Core**, before a public network uses the form: libraries that decode under these
  prefixes MUST accept only version 2 with 32 bytes, and refuse in particular the strings in the
  last table below, each of which would build a script that anyone can spend. The prefixes are to
  be registered in SLIP-173.

## Test vectors

Valid (script `5220 || root`):

```
Root 000102…1f        mainnet  ds1zqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0sk4e462
                      testnet  tds1zqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0shvtjt9
                      regtest  dsrt1zqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0sc02u38
Root 00…00            mainnet  ds1zqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqlpjh6n
                      testnet  tds1zqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq7cqstu
                      regtest  dsrt1zqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq3mp737
Root ff…ff            mainnet  ds1zlllllllllllllllllllllllllllllllllllllllllllllllllllsal3xny
                      testnet  tds1zlllllllllllllllllllllllllllllllllllllllllllllllllllsuxrpzt
                      regtest  dsrt1zlllllllllllllllllllllllllllllllllllllllllllllllllllsn9z0cf
One-leaf tree of A    mainnet  ds1zg6gqtpsx8xmsufcde7dhv6gsx7e9aw7vrpjv02tfgp7srrrkg94qzzaasn
(root 4690…416a)      testnet  tds1zg6gqtpsx8xmsufcde7dhv6gsx7e9aw7vrpjv02tfgp7srrrkg94qrm06pu
                      regtest  dsrt1zg6gqtpsx8xmsufcde7dhv6gsx7e9aw7vrpjv02tfgp7srrrkg94qvcw5m7
Tree of A and B       mainnet  ds1zkhcafp8mhdf6lhk7jzqzgvk4r0cajvf33kvd63hh0y07xk3dn5esl6yz6r
(root b5f1…9d33)      testnet  tds1zkhcafp8mhdf6lhk7jzqzgvk4r0cajvf33kvd63hh0y07xk3dn5es7rk9tv
                      regtest  dsrt1zkhcafp8mhdf6lhk7jzqzgvk4r0cajvf33kvd63hh0y07xk3dn5es3qht3w
```

The trees of keys A and B are those of the post-quantum outputs DIP's vectors. Upper case of each
valid string decodes to the same script.

Invalid on mainnet (root `000102…1f` unless said):

| String | Error |
|---|---|
| `ds1qqqqsyqcyq5rqwzqfpg9scrgwpugpzysn5s2hmg` (version 0, 20 bytes) | Version 0 programs do not exist on Dash |
| `ds1qqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0s5lqnva` (version 0, 32 bytes) | Version 0 programs do not exist on Dash |
| `ds1pqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0s7gq65p` (version 1) | Unsupported Bech32m address program version (1) |
| `ds1zqqqsyqcyq5rqwzqfpg9scrgwpugpzysnheadyu` (version 2, 20 bytes) | Invalid program size for a version 2 address (20 bytes, must be 32) |
| `ds1zqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0srffelg` (BIP 173 checksum) | Dash Core addresses require the Bech32m checksum |
| `ds1rqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0sf7fs85` (version 3) | Unsupported Bech32m address program version (3) |
| `ds1sqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0sah2aun` (version 16) | Unsupported Bech32m address program version (16) |
| `ds1zqqqsyqCyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0sk4e462` (mixed case) | Invalid character or mixed case, at 10 |
| `ds1zqqqsyqcyq5rqwzqfpg9scrgwpuqpzysnzs23v9ccrydpk8qarc0sk4e462` (one substitution) | Invalid Bech32m checksum, at 30 |
| `tds1zqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0shvtjt9` (testnet's) | Invalid or unsupported prefix for Bech32m address (expected ds, got tds). |
| `ds1zqqqsyqcyq5rqwzqfpg9scrgwpugpzysnzs23v9ccrydpk8qarc0sk4e462` on a chain where the deployment is never active | Post-quantum addresses are not in use on this chain |

The first seven are accepted today by libraries that implement BIP 350 for every version
(rust-dashcore among them) and must not be.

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
