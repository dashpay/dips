#!/usr/bin/env python3
"""Computes the test vectors of dip-pq-masternode-keys.md from its text, with the Python standard library alone.

Hashes and identifiers are printed in their serialized byte order. The BLS24-509 key and its proof are
the frozen vector of the library: only the key's identifier is computed here.
"""
import hashlib
import hmac


def sha256d(b):
    return hashlib.sha256(hashlib.sha256(b).digest()).digest()


def var(b):
    """A byte string behind its CompactSize"""
    n = len(b)
    assert n < 0x10000
    return (bytes([n]) if n < 253 else b"\xfd" + n.to_bytes(2, "little")) + b


def le(value, size):
    return value.to_bytes(size, "little")


def seq(first, size=32):
    return bytes(range(first, first + size))


# Key identifiers and messages

ML_DSA_65 = 1
BLS24_509 = 5

BLS24_KEY = bytes.fromhex(
    "a50ce576c31a4350aee4f7127a74762f5dfb38856dc4be7d09dea7bf69c37553b2654cf17bc33d9769c54c8cd0186cd5"
    "92479e25ea984976b40fd93e500779af0411ff2128c01174db8aa7da79cc39a57f32c321f48621c96a0d294076cf2a08"
    "8cb46dcba8c561f8bf36f9e60025be79ee11544e6143f4154f6a1e46f10a7dbf0dcc58b7ab7c1dfd780e6b85084ec5cf"
    "f69d8399e170cc4f35831c21d256fa8f320cf7bf47f62569923a7f4c3a96f0a247132d7ee4681aa3883f59ea480c9e6d"
    "0de9f2f64d5a44ea6d26d04f06ebbd5dff93232df122c0c57f33bad16360eba47eb064a992509621b159c75765150404"
    "238c064803bb900a6e8f1a1f2cfc8250")


def key_id(algorithm, public_key):
    return sha256d(bytes([algorithm]) + var(public_key))


def message(purpose, chain_id, role, body):
    return sha256d(var(purpose.encode()) + chain_id + bytes([role]) + body)


# Payloads of version 4, each as what is signed and the signatures behind it

def entry(role, fill):
    key_size, proof_size = (256, 64) if role == 4 else (1952, 3309)
    return bytes([role]) + var(bytes([fill]) * key_size) + var(bytes([fill]) * proof_size)


ALL_KEYS = [entry(1, 1), entry(2, 2), entry(3, 3), entry(4, 0x44)]
SIGNATURE = var(bytes([7]) * 1952) + var(bytes([7]) * 3309)
NO_SIGNATURE = var(b"") + var(b"")
PRO_TX_HASH = le(1, 32)
INPUTS_HASH = le(2, 32)


def key_list(entries):
    return bytes([len(entries)]) + b"".join(entries)


def pro_up_reg_tx(entries, withdrawal_script, collateral_sig, pq_sig):
    signed = le(4, 2) + PRO_TX_HASH + le(0, 2)  # nVersion, proTxHash, nMode
    signed += bytes(48) + bytes(20) + bytes([0]) + INPUTS_HASH  # pubKeyOperator, keyIDVoting, no payouts, inputsHash
    signed += key_list(entries) + var(withdrawal_script) + var(collateral_sig)
    return signed, var(b"") + pq_sig


def pro_up_rev_tx(pq_sig):
    signed = le(4, 2) + PRO_TX_HASH + le(0, 2) + INPUTS_HASH  # nVersion, proTxHash, nReason, inputsHash
    return signed, bytes(96) + pq_sig


# Consent signatures: RFC 6979 over secp256k1, with the message prefix of signmessage

P = 2**256 - 2**32 - 977
N = 0xfffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364141
G = (0x79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798,
     0x483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8)


def list_entry(ext_flags):
    address = bytes(10) + b"\xff\xff" + bytes([1, 2, 3, 4]) + (9999).to_bytes(2, "big")
    fields = seq(0x01) + seq(0x21) + address + bytes([0x44]) * 48 + bytes([0x33]) * 20 + b"\x01" + le(0, 2)
    if ext_flags:
        fields += le(ext_flags, 1)
    if ext_flags & 2:
        fields += bytes([0x55]) * 32
    if ext_flags & 4:
        fields += bytes([0x66]) * 32
    return fields


def add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0]:
        if (a[1] + b[1]) % P == 0:
            return None
        slope = 3 * a[0] * a[0] * pow(2 * a[1], -1, P) % P
    else:
        slope = (b[1] - a[1]) * pow(b[0] - a[0], -1, P) % P
    x = (slope * slope - a[0] - b[0]) % P
    return x, (slope * (a[0] - x) - a[1]) % P


def mul(k, point):
    result = None
    while k:
        if k & 1:
            result = add(result, point)
        point = add(point, point)
        k >>= 1
    return result


def sign_message(secret, text):
    digest = sha256d(var(b"DarkCoin Signed Message:\n") + var(text.encode()))
    x = secret.to_bytes(32, "big")
    v, k = b"\x01" * 32, b"\x00" * 32
    for separator in (b"\x00", b"\x01"):
        k = hmac.new(k, v + separator + x + digest, "sha256").digest()
        v = hmac.new(k, v, "sha256").digest()
    while True:
        v = hmac.new(k, v, "sha256").digest()
        nonce = int.from_bytes(v, "big")
        if 0 < nonce < N:
            break
        k = hmac.new(k, v + b"\x00", "sha256").digest()
        v = hmac.new(k, v, "sha256").digest()
    point = mul(nonce, G)
    r = point[0] % N
    s = pow(nonce, -1, N) * (int.from_bytes(digest, "big") + r * secret) % N
    recid = (point[1] & 1) | (2 if point[0] >= N else 0)
    if s > N // 2:
        s, recid = N - s, recid ^ 1
    return bytes([27 + recid + 4]) + r.to_bytes(32, "big") + s.to_bytes(32, "big")


def bech32m(hrp, data):
    def polymod(values):
        check = 1
        for value in values:
            top = check >> 25
            check = (check & 0x1ffffff) << 5 ^ value
            for i, generator in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)):
                check ^= generator if (top >> i) & 1 else 0
        return check
    pad = -len(data) * 8 % 5
    bits = len(data) * 8 + pad
    number = int.from_bytes(data, "big") << pad
    digits = [(number >> (bits - 5 * (i + 1))) & 31 for i in range(bits // 5)]
    expanded = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    check = polymod(expanded + digits + [0] * 6) ^ 0x2bc830a3
    digits += [(check >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join("qpzry9x8gf2tvdw0s3jn54khce6mua7l"[d] for d in digits)


CONSENT = ("%s is the withdrawal address of Dash masternode " + seq(1).hex() +
           " (collateral " + seq(0x21).hex() + ":1)")


def main():
    print("Key identifiers")
    print("  ML-DSA-65, 1952 bytes 0x11:", key_id(ML_DSA_65, bytes([0x11]) * 1952).hex())
    print("  BLS24-509, prove_possession/01:", key_id(BLS24_509, BLS24_KEY).hex())

    chain_id, anchor = seq(0x80), seq(0x40)
    print("Messages")
    print("  pop, role 3, anchor type 1:",
          message("DashPQMN/pop/v1", chain_id, 3, bytes([1]) + anchor + seq(0xc0)).hex())
    print("  protx, role 1, ProUpRegTx:",
          message("DashPQMN/protx/v1", chain_id, 1, le(3, 2) + anchor + seq(0x20)).hex())
    print("  registration anchor:", sha256d(bytes([0x11]) * 20 + bytes([0x22]) * 48 + bytes([0x33]) * 20).hex())

    script = bytes([0x52, 0x20]) + bytes([0x55]) * 32
    print("Payloads")
    for name, (signed, signatures) in (
        ("ProUpRegTx, every field", pro_up_reg_tx(ALL_KEYS, script, bytes([0x66]) * 65, SIGNATURE)),
        ("ProUpRegTx, no key", pro_up_reg_tx([], b"", b"", NO_SIGNATURE)),
        ("ProUpRevTx, signed", pro_up_rev_tx(SIGNATURE)),
    ):
        print(f"  {name}: {len(signed + signatures)} bytes, hash {sha256d(signed + signatures).hex()}, "
              f"sigHash {sha256d(signed).hex()}")

    print("Sizes")
    print("  MnKeyEntry:", len(ALL_KEYS[0]), "and", len(ALL_KEYS[3]))
    print("  MnKeySignature:", len(SIGNATURE), "and", len(NO_SIGNATURE))
    all_keys = len(key_list(ALL_KEYS))
    print("  new fields of the largest ProUpRegTx:", all_keys + len(var(script)) + len(var(bytes(65))) + len(SIGNATURE))
    print("  new fields of the largest ProRegTx:", all_keys + len(SIGNATURE))
    print("  new fields of the largest ProUpServTx:", len(key_list(ALL_KEYS[2:])) + len(NO_SIGNATURE))
    print("  new field of the largest ProUpRevTx:", len(SIGNATURE))
    print("  pq of a state without an address or a role 4 key:", 3 * 32 + 1 + 4 + 1 + 1 + 4)

    print("Entries of the simplified masternode list")
    for ext_flags in (0, 2, 4, 6):
        print(f"  extFlags {ext_flags}:", sha256d(list_entry(ext_flags)).hex())
    print()

    print("Consent signatures")
    root = seq(0x40)
    for address in ("yhozmHU7FQB5jjRzpHw2erMSpDUmQgQNo6", bech32m("tdash", b"\x30" + root)):
        print(" ", CONSENT % address)
        print(" ", sign_message(int.from_bytes(b"\x01" * 32, "big"), CONSENT % address).hex())


if __name__ == "__main__":
    main()
