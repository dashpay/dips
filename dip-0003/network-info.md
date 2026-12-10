# Appendix C: Network Information

## Legacy Format

### Masternode Information

The fields below are represented as `networkInfo` and are applicable to all masternodes types as defined in
[Appendix B](masternode-types.md)

| Field     | Type    | Size | Description                                                                |
| --------- | ------- | ---- | -------------------------------------------------------------------------- |
| ipAddress | byte[]  | 16   | IPv6 address in network byte order. Only IPv4 mapped addresses are allowed |
| port      | uint_16 | 2    | Port (network byte order)                                                  |

#### <a name="mninfo_rules">Validation Rules</a>

* `ipAddress` MUST be a valid IPv4 address that is routable on the global internet
* The combination of `ipAddress` and `port` MUST NOT already be used in the registered masternodes set
* `port` MUST be within the valid port range [1, 65535]
* `port` MUST be `9999` on mainnet and MUST NOT be `9999` on any other network

### Platform Information

The fields below are represented as `platformNetInfo` and are only applicable for evonodes as defined in
[Appendix B](masternode-types.md)

| Field            | Type    | Size   | Description                                                         |
| ---------------- | ------- | ------ | ------------------------------------------------------------------- |
| platformP2PPort  | uint_16 | 0 or 2 | TCP port of Dash Platform peer-to-peer communication between nodes. |
| platformHTTPPort | uint_16 | 0 or 2 | TCP port of Platform HTTP/API interface.                            |

#### <a name="plinfo_rules">Validation Rules</a>

* `platformP2PPort` and `platformHTTPPort` MUST be within the valid port range [1, 65535]
* `platformP2PPort`, `platformHTTPPort`, and [`port`](#masternode-information) from `networkInfo` MUST be distinct
* `platformP2PPort` and `platformHTTPPort` MUST NOT be `9999` on any network
* On mainnet, `platformP2PPort` and `platformHTTPPort` MUST be set to the following values

  | Field              | Value  |
  | ------------------ | ------ |
  | platformP2PPort    | 26656  |
  | platformHTTPPort   | 443    |

## Extended Format

The fields below are represented as `networkInfo` and subsume the responsibility of `platformNetInfo`.
Applicability of fields based on masternode type will be defined by the field individually.

| Field | Type | Size | Description |
| --- | --- | --- | --- |
| version | uint_8 | 1 | Version of the extended format |
| p_count | compactSize uint | 1-9 | Number of purposes for which addresses are defined |
| p_entries | byte[] | variable | Array of pairings between purpose codes and arrays of addresses containing network information |

### `version` field

* The value of this field MUST be `1`.

### `p_count` field

* The value of this field MUST correspond to the number of [`p_entries`](#p_entries-field)
* The value of this field MAY be `0` only in a ProRegTx, which registers a masternode without addresses.

### `p_entries` field

This field is an array of [`p_count`](#p_count-field) elements of type [`p_entry`](#p_entry-type), sorted by
[`purpose`](#p_entrypurpose-field) code in strictly ascending order, where:

* `p_entries[0]`
  * MUST have [`purpose`](#p_entrypurpose-field) code `CORE_P2P`
  * MUST be registered regardless of masternode type (as defined in [Appendix B](masternode-types.md)).
  * [`entries[0]`](#p_entryentries-field):
    * MUST be an IPv4 address ([`type`](#entrytype-field) `0x01` with network ID `0x01`)<sup>[1](#ipv4-note)</sup>.
    * On mainnet, MUST use [`port`](#entryport-field) of `9999`.
  * [`entries`](#p_entryentries-field) MUST NOT have a [`type`](#entrytype-field) of `0x02` (domain name).
* `p_entries[1]`
  * MUST have [`purpose`](#p_entrypurpose-field) code `PLATFORM_P2P`.
  * MUST be registered for evonodes (type 1).
  * MUST NOT be registered for regular masternodes (type 0).
  * [`entries[0]`](#p_entryentries-field):
    * MUST be an IPv4 address with the same [`address`](#entryaddress-field) as
      `p_entries[0][0]`<sup>[1](#ipv4-note)</sup>.
    * On mainnet, MUST use [`port`](#entryport-field) of `26656`.
  * [`entries`](#p_entryentries-field) MUST NOT have a [`type`](#entrytype-field) of `0x02` (domain name).
* `p_entries[2]`
  * MUST have [`purpose`](#p_entrypurpose-field) code `PLATFORM_HTTPS`.
  * MUST be registered for evonodes (type 1).
  * MUST NOT be registered for regular masternodes (type 0).
  * [`entries[0]`](#p_entryentries-field):
    * MUST be an IPv4 address with the same [`address`](#entryaddress-field) as
      `p_entries[0][0]`<sup>[1](#ipv4-note)</sup>.
    * On mainnet, MUST use [`port`](#entryport-field) of `443`.
  * [`entries`](#p_entryentries-field) MAY have a [`type`](#entrytype-field) of `0x02` (domain name).
    * Clients SHOULD check that the domain name resolves to an IPv4 or IPv6 [`address`](#entryaddress-field) in
      `p_entries[1]` before connecting to it. This is not verified by consensus or PoSe.

<a name="ipv4-note">1</a>: Not required on networks where masternodes may operate without IPv4. Mainnet requires it.

### `p_entry` type

| Field | Type | Size | Description |
| --- | --- | --- | --- |
| purpose | uint_8 | 1 | Network activity associated with address information |
| count | compactSize uint | 1-9 | Number of addresses through which the masternode is accessible |
| entries | byte[] | variable | Array of length `count` containing network information used to connect to the node |

#### `p_entry.purpose` field

The value of this field MUST be set to one of the values given below

| Purpose Code | Name | Description |
| --- | --- | --- |
| `0x00` | `CORE_P2P` | A node running Dash Core, exposing P2P functionality |
| `0x01` | `PLATFORM_P2P` | A node running Dash Platform, exposing P2P functionality |
| `0x02` | `PLATFORM_HTTPS` | A node running Dash Platform HTTPS API endpoints |

#### `p_entry.count` field

* The value of this field MUST correspond to the number of [`entry`](#entry-type) elements in the
  [`entries`](#p_entryentries-field) field.

#### `p_entry.entries` field

This field is an array of [`p_entry.count`](#p_entrycount-field) elements of type [`entry`](#entry-type) where:

* There MUST be at least one element and at most four elements.

* Elements in `entries` MUST allow duplicate [`type`](#entrytype-field)s but MUST NOT allow duplicate
  [`address`](#entryaddress-field)es irrespective of associated [`type`](#entrytype-field) or [`port`](#entryport-field).

* Elements across all [`p_entries`](#p_entries-field) MUST NOT share both [`address`](#entryaddress-field) and
  [`port`](#entryport-field).

* The [`address`](#entryaddress-field) and [`port`](#entryport-field) of an element MUST NOT be used by any other
  masternode in the registered masternodes set.

#### `entry` type

| Field | Type | Size | Description |
| --- | --- | --- | --- |
| type | uint_8 | 1 | Entry type, determines the encoding of `address` |
| address | byte[] | variable | Address of `type` that can be used to connect to the masternode |
| port | uint_16 | 2 | Port (network byte order) |

##### `entry.type` field

The value of this field MUST be set to one of the values given below

| Type | Description |
| --- | --- |
| `0x01` | BIP 155 address: network ID (`uint_8`), address length (compactSize uint), address bytes |
| `0x02` | [Internet domain name](#extension-a-internet-domain-names) |

The network ID of a type `0x01` entry MUST comply with the following table of BIP 155 [network IDs](https://github.com/bitcoin/bips/blob/17c04f9fa1ecae173d6864b65717e13dfc1880af/bip-0155.mediawiki#specification):

| Network ID | Address Length (bytes) | Description | Support |
| --- | --- | --- | --- |
| `0x01` | 4 | IPv4 address (globally routed internet) | Yes |
| `0x02` | 16 | IPv6 address (globally routed internet) | Yes |
| `0x03` | 10 | Tor v2 hidden service address | No |
| `0x04` | 32 | Tor v3 hidden service address | Yes |
| `0x05` | 32 | I2P overlay network address | Yes |
| `0x06` | 16 | CJDNS overlay network address | Yes |
| `0x07` | 16 | Yggdrasil overlay network address | No |

* Types and network IDs not enumerated in the above tables MUST NOT be permitted

##### `entry.address` field

* [`address`](#entryaddress-field) of [`type`](#entrytype-field)s originating from BIP 155 MUST be compliant with
  encoding standards as defined by BIP 155 (e.g.
  [TorV3](https://github.com/bitcoin/bips/blob/17c04f9fa1ecae173d6864b65717e13dfc1880af/bip-0155.mediawiki#appendix-b-tor-v3-address-encoding),
  [I2P](https://github.com/bitcoin/bips/blob/17c04f9fa1ecae173d6864b65717e13dfc1880af/bip-0155.mediawiki#appendix-c-i2p-address-encoding),
  [CJDNS](https://github.com/bitcoin/bips/blob/17c04f9fa1ecae173d6864b65717e13dfc1880af/bip-0155.mediawiki#appendix-d-cjdns-address-encoding)).
* `address` of [`type`](#entrytype-field)s defined as [extensions](#extensions) MUST be compliant with the
  specification as defined (e.g. [Internet domain names](#extension-a-internet-domain-names))

##### `entry.port` field

* Unless the port number is immaterial (see below), this field MUST be any integer between 1024 and 65535. If the
  [`purpose`](#p_entrypurpose-field) is `PLATFORM_HTTPS`, the following ports are also permitted.

  | Port Number | Description |
  | --- | --- |
  | 443 | HTTP over TLS |

* This field MUST NOT permit a value considered "prohibited" (see below)

  <details>

  <summary>Prohibited ports:</summary>

  | Port Number | Description |
  | --- | --- |
  | 1719 | H.323 registration |
  | 1720 | H.323 call signaling |
  | 1723 | Point-to-Point Tunneling Protocol |
  | 2049 | Network File System |
  | 3659 | Apple SASL |
  | 4045 | NFS lock daemon |
  | 5060 | Session Initiation Protocol (SIP) |
  | 5061 | SIP over TLS |
  | 6000 | X11 |
  | 6566 | Scanner Access Now Easy (SANE) daemon |
  | 6665-6666 | Internet Relay Chat (Unofficial) |
  | 6667 | IRC (Official) |
  | 6668-6669 | IRC (Unofficial) |
  | 6697 | IRC over TLS (Official) |
  | 8332 | Bitcoin JSON-RPC server |
  | 8333 | Bitcoin P2P |
  | 10080 | Amanda |
  | 18332 | Bitcoin JSON-RPC server (Testnet) |
  | 18333 | Bitcoin P2P (Testnet) |

  </details>

* This field MUST be set to `0` if the port number is immaterial for the [`type`](#entrytype-field) of [`address`](#entryaddress-field)
  and MUST be ignored when attempting to make a connection. Listed are the [`type`](#entrytype-field)s where the port number is immaterial.

  | Network ID | Description |
  | --- | --- |
  | `0x05` | I2P overlay network address |

## Extensions

Extensions are supported types of addresses that are beyond the types enumerated in BIP 155. Each extension has its own
[`entry.type`](#entrytype-field) code.

### Extension A: Internet domain names

Domain names resolved by DNS on the globally routed internet have the following [`entry.address`](#entryaddress-field) structure

| Field | Type | Size | Description |
| --- | --- | --- | --- |
| size | compactSize uint | 1 or 3 | Length of the domain name in bytes |
| name | byte[] | variable | Domain name encoded in US-ASCII |

DNS records for a domain name SHOULD have a valid `A` or `AAAA` entry. This is not verified by consensus.

#### `size` field

* This field MUST hold a value of at least 3
* This field MUST NOT hold a value greater than 253 pursuant to [RFC 1035](https://datatracker.ietf.org/doc/html/rfc1035#section-2.3.4),
  taking into consideration the leading and trailing bytes as specified in [Section 3.1](https://datatracker.ietf.org/doc/html/rfc1035#section-3.1)

#### `name` field

* This field MUST only permit letters, digits and a hyphen (`-`) in each label pursuant to
  [RFC 1035](https://datatracker.ietf.org/doc/html/rfc1035#section-2.3.1).
  * A label is defined as a string of 1 to 63 characters, separated by the period (`.`) delimiter, that does not begin
    or end with a hyphen.
* This field MUST NOT permit upper-case letters despite being permitted by RFC 1035 in light of its case-insensitivity.
* This field MUST have a string containing at least two labels separated by the specified delimiter.
  * "Dotless domains" (as described by [RFC 7085](https://datatracker.ietf.org/doc/html/rfc7085#section-2)) MUST NOT be
    permitted.
* The last label, the top level domain (TLD), MUST only contain letters.
* This field MUST NOT permit TLDs associated with private, internal or special-use networks, namely:
  * `.local`, assigned by [RFC 6762](https://datatracker.ietf.org/doc/html/rfc6762#section-3) for multicast DNS, and the
    alternatives to it enumerated in [Appendix G](https://datatracker.ietf.org/doc/html/rfc6762#appendix-G) (`.corp`,
    `.home`, `.internal`, `.intranet`, `.lan`, `.private`)
  * `.example`, `.invalid`, `.localhost` and `.test`, reserved by [RFC 6761](https://datatracker.ietf.org/doc/html/rfc6761#section-6)
  * `.arpa`, which includes the special-use domain `home.arpa` assigned by [RFC 8375](https://datatracker.ietf.org/doc/html/rfc8375)
  * `.mail`, reserved by ICANN
* This field MUST NOT permit the `.onion` and `.i2p` TLDs. Tor v3 and I2P addresses are type `0x01` entries.

## References

* [BIP 0155: addrv2 message](https://github.com/bitcoin/bips/blob/17c04f9fa1ecae173d6864b65717e13dfc1880af/bip-0155.mediawiki)
* [RFC 1035: Domain Names - Implementation and Specification](https://datatracker.ietf.org/doc/html/rfc1035)
* [RFC 6761: Special-Use Domain Names](https://datatracker.ietf.org/doc/html/rfc6761)
* [RFC 6762: Multicast DNS](https://datatracker.ietf.org/doc/html/rfc6762)
* [RFC 7085: Top-Level Domains That Are Already Dotless](https://datatracker.ietf.org/doc/html/rfc7085)
* [RFC 8375: Special-Use Domain 'home.arpa.'](https://datatracker.ietf.org/doc/html/rfc8375)
