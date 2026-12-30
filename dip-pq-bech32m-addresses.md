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
The payload is the type byte `0x30` followed by the root. The address is defined on every network.
This DIP fixes Dash Core's range of DIP-0018 type bytes, one printed form, the decoding rules and
their errors, and the records by which `-addressindex` and `-spentindex` answer for such
addresses. Governance objects do not accept the address. It changes no consensus rule and no
network message.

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

This DIP has no deployment of its own. The deployment that defines post-quantum outputs
(`DEPLOYMENT_PQAI`) decides what may be paid to the address, not whether the address
exists:

- **The address is defined on every network**, whether or not it schedules the deployment: a
  string decodes to its script, and RPC shows the address of an output `OP_2 <32 bytes>`. Nothing
  about the validity or relay of such outputs follows from that.
- **A wallet does not pay to the address** until the deployment is active for the next block
  (below); on a network that does not schedule it, never.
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

DIP-0018 assigns type bytes in a registry and reserves Dash Core's ranges in it. This DIP uses
the following:

| Type byte | Characters | Owner | Meaning |
|---|---|---|---|
| `0x00`, `0x10`, `0x80`, `0xb0`, `0xd8` | `q`, `z`, `s`, `k`, `m` | Platform | DIP-0018 |
| `0x30` | `x` | Core | post-quantum output: the 32-byte root |
| `0x31` to `0x37` | `x` | Core | reserved for later post-quantum output types |
| `0x38` to `0x7f` | | Core | reserved for later Core output types |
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
| 2 | prefix other than the network's | "Invalid or unsupported prefix for Bech32m address (expected dash, got bc)." |
| 3 | type byte not Core's | the Platform address handling of DIP-0018, unchanged: a valid Platform address is "This is a Dash Platform address, not a Dash Core address"; otherwise its error, such as "Invalid Platform address payload length" or "Unknown DIP-18 type byte" |
| 4 | Core type byte, bech32 (BIP 173) checksum | "Dash Bech32m addresses require the Bech32m checksum" |
| 5 | Core type byte, padding of five bits or more, or not zero | "Invalid padding in Bech32m data section" |
| 6 | Core type byte other than `0x30` | "Reserved Dash Core address type (0x31)" |
| 7 | `0x30`, payload not 33 bytes | "Invalid payload length for a post-quantum address (N bytes, must be 33)" |

The type byte is the first eight bits of the data part, so rule 3 is decided before the payload
is checked.

### Case and the printed form

- A node prints lower case, always, through one function (`EncodeDestination`): RPC results,
  descriptors (`addr(dash1x…)`), the wallet's address book, the GUI, logs. There is no second form.
- A decoder accepts all lower case or all upper case and refuses mixed case. This holds for
  addresses in `dash:` URIs too.

### Governance

Governance objects do not accept a post-quantum address. A proposal whose `payment_address`
decodes to one is invalid ("payment_address must be a P2PKH or P2SH address"), so `gobject check`,
`prepare` and `submit` refuse it and no node relays it; a superblock trigger that names one in
`payment_addresses` is invalid as well. Superblock validity is thus what it is without this DIP.
Paying the budget to post-quantum outputs changes the superblock rules and is left to a separate
change.

### Before activation

`validateaddress` reports the address as valid and describes it, on every network. A wallet
refuses to pay to it, as a recipient or as change, until post-quantum outputs are active for the
next block ("Post-quantum outputs are not active on this chain"): until then such an output can be
spent by anyone. On a network that does not schedule the deployment, the wallet never pays to it.
`createrawtransaction` and `createpsbt` build what they are asked to; the mempool refuses the
output as non-standard until activation.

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
| marker (`'Q'`, both indexes, scheduled chains only) | `'Q'` | `01` |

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
  no marker, no new work per block or transaction.
- On a chain that schedules it, a start that files type 3 records writes the marker, before the
  index syncs, unless it is there already. A start without the marker resumes the index only if
  post-quantum outputs are not active for the block the index resumes from (its last block), or
  where the index is new: an index kept from a node that did not file type 3 holds every record
  it needs if it ends before activation, so a node upgraded before activation needs no rebuild.
  Otherwise, and where the node cannot tell whether they are active there, the node stops with
  "`<index>`: this index lacks the post-quantum addresses of blocks it holds. Please restart with
  -reindex to rebuild it."
- The marker says only that a node which files type 3 records kept the index from then on. An
  index that a node without this DIP advances or takes back past activation after the marker was
  written (a downgrade) can lack type 3 records, or hold some for blocks no longer in the chain,
  without notice; rebuild it after such a downgrade.

Taking a block back removes its records by the rule that filed them, so reorganisations remove
and restore type 3 records alike. Where the deployment activates by masternode signals, filing or
taking back a block reads the signals the node kept for its parent; a node that lacks them stops
the index with an error, and a rebuild is needed. `-reindex` rebuilds the indexes. Neither index
runs on a pruned node, as before.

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
- **Nodes where the deployment is never active:** RPC results show the address of an output
  `OP_2 <32 bytes>`, and `validateaddress` and the other RPCs that take an address accept the
  string; a wallet does not pay to it, and the indexes read and write exactly the records they
  did. Other strings that a node without this DIP refuses are still refused, some with a more
  specific error: a string with a Core type byte gets the reason from the table above, and a valid
  bech32 string under another prefix gets rule 2's message, where a node without this DIP says
  "Invalid or unsupported Bech32m or Base58 encoding." Platform addresses get the messages they
  got.
- **Existing indexes** keep working without a reindex, unless they were written past the
  activation by a node that did not index the outputs (above).
- **Wallets** keep labels, purposes, avoid-reuse marks, receive requests and `addr()` descriptors
  under the address text. A version without this DIP decodes none of them: it loads a legacy
  wallet that names the address in its address book, with an entry that has no address, and
  refuses to load a descriptor wallet that holds an `addr()` descriptor of it.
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
One-leaf tree of A    mainnet  dash1xqlcrqxu9rdlerlen9dcq546szxr4pdelr3s20acuqg6c0yr9yr5jj0jd38
(root 3f81…0749)      test     tdash1xqlcrqxu9rdlerlen9dcq546szxr4pdelr3s20acuqg6c0yr9yr5jdwxwkv
Tree of A and B       mainnet  dash1xr34ndwe9xgt99gq2uk2mxmc2sgxfd96v4kgjeeaw2x8hzuvjz06qzed3gd
(root e359…9fa0)      test     tdash1xr34ndwe9xgt99gq2uk2mxmc2sgxfd96v4kgjeeaw2x8hzuvjz06qacej0x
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
| `bc1p0xlxvlhemja6c4dqv22uapctqupfhlxm9h8z3k2e72q4k9hcz7vqzk5jj0` (another prefix) | Invalid or unsupported prefix for Bech32m address (expected dash, got bc). |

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
