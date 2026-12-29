## Registered Features

Here is a table of current feature paths and any associated DIP. Future DIPs may introduce more types.

| Feature Index * | Feature | DIP Number and Name | Note |
| ------------------ | ------------ | ------------------- | ---- |
| `3'` | Masternode Keys | [DIP 0003: Deterministic Masternode List](https://github.com/dashpay/dips/blob/master/dip-0003.md) | The masternode related keys are located in the following sub-paths:  <br>`0'/*` - _Reserved_<br>`1'/*` - Voting Key<br>`2'/*` - Owner Key<br>`3'/*` - Operator Key<br>`4'/*` - [Platform P2P Key](../dip-0028.md#calculating-the-platform-node-id) (ED25519)<br><br>For example, the first voting key for Dash would be at `m/9'/5'/3'/1'/0` |
| `4'` | CoinJoin Keys | CoinJoin | The masternode related keys are located in the following sub-paths:  <br>`0'/0/*` - Account 0 (external)<br>`0'/1/*` - Account 0 (change, not typically used)<br><br>For example, the first key of Account 0 for CoinJoin would be at `m/9'/5'/4'/0'/0/0`.<br><br>The main purpose of this using this path is to segregate CoinJoin-related keys from the BIP44 paths that are used to receive coins and change.  CoinJoin derivation paths may require different lookup or gap values than the BIP44 paths that have much less transaction activity.  Additionally, it may be possible to prune used keys from the BIP37 bloom filters used by mobile apps.|
| `5'` | Identity Keys | [DIP 0013: Identities in Hierarchical Deterministic wallets](../dip-0013.md) | The related keys are located in the following sub-paths: <br>`0'/key type'/identity index'/key index'` - Identity Authentication ([details](../dip-0013.md#identity-authentication-keys))<br>&nbsp;&nbsp;&nbsp;&nbsp;Key types:<br>&nbsp;&nbsp;&nbsp;&nbsp;`0'` - ECDSA (secp256k1)<br>&nbsp;&nbsp;&nbsp;&nbsp;`1'` - BLS (bls12381)<br>`1'/*` - Identity Registration Asset Lock Funding ([details](../dip-0013.md#identity-registration-funding-keys))<br>`2'/*` - Identity Top up Asset Lock Funding ([details](../dip-0013.md#identity-top-up-funding-keys))<br>&nbsp;&nbsp;&nbsp;&nbsp;`2'/funding index` - Not bound to a specific identity<br>&nbsp;&nbsp;&nbsp;&nbsp;`2'/registration index'/top up index` - Bound to a specific identity<br>`3'/*` - Identity Invitation Asset Lock Funding ([details](../dip-0013.md#identity-invitation-funding-keys))<br>`4'/*` - Asset Lock Address Top up Funding<br>`5'/*` - Asset Lock Shielded Address Top up Funding<br>`6'/0'/identity id'/request id'` - Application Session Authentication ([details](../dip-0013.md#application-session-authentication-keys))<br>&nbsp;&nbsp;&nbsp;&nbsp;`0'` is the ECDSA key type (`1'` BLS is reserved); `identity id'` and `request id'` are 256-bit hardened children ([DIP 0014](../dip-0014.md))<br>`7'/0'/identity id'/contract id'/key purpose'/rotation'` - Application Encryption ([details](../dip-0013.md#application-encryption-keys))<br>&nbsp;&nbsp;&nbsp;&nbsp;`0'` is the ECDSA key type (`1'` BLS is reserved); `identity id'` and `contract id'` are 256-bit hardened children ([DIP 0014](../dip-0014.md))<br>&nbsp;&nbsp;&nbsp;&nbsp;Key purposes:<br>&nbsp;&nbsp;&nbsp;&nbsp;`1'` - ENCRYPTION<br>&nbsp;&nbsp;&nbsp;&nbsp;`2'` - DECRYPTION<br>`8'/identity index'` - Key Exchange Sender Recovery secret ([details](../dip-0013.md#key-exchange-sender-recovery-secret))<br><br>For example, the first ECDSA authentication key for the first identity on Dash would be at `m/9'/5'/5'/0'/0'/0'/0'`<br>The first Identity Registration Asset Lock Funding key for Dash would be at `m/9'/5'/5'/1'/0` |
| `15'` | DashPay - Incoming Funds | [DIP 0015: DashPay](../dip-0015.md#dashpay-incoming-funds-derivation-path) | The related keys are located in the following sub-paths: `/0'/account'/*`<br><br>For example, incoming funds for the first identity would be at `m/9'/5'/15'/0'/*` |
| `16'` | DashPay - Auto Accept Proof | [DIP 0015: DashPay](../dip-0015.md#auto-accept-proof-autoacceptproof) | The related keys are located in the following sub-paths: `16'/expiration timestamp'`<br><br>For example, the key for a proof expiring at a Unix epoch time of `1605927033` would be at `m/9'/5'/16'/1605927033'` |
| `17'` | Platform Payment Addresses | [DIP 0017: Dash Platform Payment Addresses and HD Derivation](../dip-0017.md) | The related keys are located in the following sub-paths: `17'/key_class'/index` (default key_class' = `0'`) |

Note: all DIP 0009 paths are of the format: `m / 9' / coin_type' / feature' / *`

\* Where applicable, the feature index matches the number of the DIP that defines the feature(s)

## Registered Key Types

Some features have a hardened key type level. Its value is the key type number of Dash Platform. The tree is the derivation tree the key type uses, as defined in [Derivation of Post-Quantum and P-384 Keys in Hierarchical Deterministic Wallets](../dip-quantumexplorer-pq-key-derivation.md). A path in the hardened tree or in the P-384 tree does not name a BIP32 node.

| Key Type | Scheme | Tree |
| -------- | ------ | ---- |
| `0'` | ECDSA (secp256k1) | BIP32 |
| `1'` | BLS (bls12381) | See [DIP 0013](../dip-0013.md) |
| `5'` | ML-DSA-65 | Hardened tree |
| `6'` | ML-KEM-768 | Hardened tree |
| `7'` | ML-KEM-1024 | Hardened tree |
| `8'` | SLH-DSA-SHA2-128s | Hardened tree |
| `9'` | ML-DSA-65, public key stored as a hash | Hardened tree |
| `10'` | ECDSA (NIST P-384) | P-384 tree |
| `11'` | ML-DSA-65 with ECDSA (NIST P-384), composite | Hardened tree |
| `12'` | ML-DSA-44 | Hardened tree |
| `13'` | ML-KEM-768 with ECDH (NIST P-384), composite | Hardened tree |
| `14'` | ML-DSA-65 with ECDSA (NIST P-384), composite, public key stored as a hash | Hardened tree |

The key types `5'` to `14'` are located in the following sub-paths:

| Feature Index | Tree | Sub-path |
| ------------- | ---- | -------- |
| `5'` | Hardened tree | `0'/key type'/identity index'/key index'` - Identity Authentication<br>`6'/key type'/identity id'/request id'` - Application Session Authentication<br>`7'/key type'/identity id'/contract id'/key purpose'/rotation'` - Application Encryption |
| `5'` | P-384 tree | `0'/10'/identity index'/key index'` - Identity Authentication |
| `15'` | Hardened tree | `account'/key type'/user id'/friend id'/index'` - DashPay Receiving Keys |
| `15'` | P-384 tree | `account'/10'/user id/friend id/index` - DashPay Incoming Funds |
| `17'` | Hardened tree | `account'/key_class'/key type'/index'` - Platform Payment Addresses |
| `17'` | P-384 tree | `account'/key_class'/10'/index` - Platform Payment Addresses |
