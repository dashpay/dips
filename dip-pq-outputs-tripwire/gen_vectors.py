#!/usr/bin/env python3
# Copyright (c) 2026 The Dash Core developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Compute the fixed test vectors of the post-quantum outputs DIP and of the
addresses DIP from the text of the DIPs alone (Python standard library only).
"""

import hashlib
import struct

LEAF_VERSION = 0xd0
OP_CHECKSIG = 0xac
OP_CHECKMLDSA65SIG = 0xbc
OP_CHECKSLHDSA192SSIG = 0xbe
KEY_VERSION = {OP_CHECKSIG: 0x00, OP_CHECKMLDSA65SIG: 0x01, OP_CHECKSLHDSA192SSIG: 0x02}


def sha256(data):
    return hashlib.sha256(data).digest()


def tagged(tag, data):
    t = sha256(tag.encode())
    return sha256(t + t + data)


def compact_size(n):
    if n < 253:
        return bytes([n])
    if n <= 0xffff:
        return b"\xfd" + struct.pack("<H", n)
    return b"\xfe" + struct.pack("<I", n)


def ser_bytes(data):
    return compact_size(len(data)) + data


def push(data):
    if len(data) < 0x4c:
        return bytes([len(data)]) + data
    if len(data) <= 0xff:
        return b"\x4c" + bytes([len(data)]) + data
    return b"\x4d" + struct.pack("<H", len(data)) + data


def leaf_script(key, opcode):
    return push(key) + bytes([opcode])


def leaf_hash(script):
    return tagged("TapLeaf", bytes([LEAF_VERSION]) + ser_bytes(script))


def branch_hash(a, b):
    return tagged("TapBranch", a + b if a < b else b + a)


def output_script(root):
    return b"\x52\x20" + root


BECH32_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
BECH32M_CONST = 0x2bc830a3


def bech32_polymod(values):
    gen = [0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = (chk & 0x1ffffff) << 5 ^ v
        for i in range(5):
            chk ^= gen[i] if ((b >> i) & 1) else 0
    return chk


def bech32m_encode(hrp, payload):
    acc, bits, data = 0, 0, []
    for byte in payload:
        acc = (acc << 8) | byte
        bits += 8
        while bits >= 5:
            bits -= 5
            data.append((acc >> bits) & 31)
    if bits:
        data.append((acc << (5 - bits)) & 31)
    expanded = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    polymod = bech32_polymod(expanded + data + [0] * 6) ^ BECH32M_CONST
    checksum = [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(BECH32_CHARSET[d] for d in data + checksum)


def address(root, mainnet):
    return bech32m_encode("dash" if mainnet else "tdash", bytes([0x30]) + root)


def ser_output(amount, script):
    return struct.pack("<q", amount) + ser_bytes(script)


def ser_outpoint(txid, n):
    return txid + struct.pack("<I", n)


class Tx:
    def __init__(self, version, tx_type, locktime, inputs, outputs, payload, spent):
        self.version, self.tx_type, self.locktime = version, tx_type, locktime
        self.inputs, self.outputs, self.payload, self.spent = inputs, outputs, payload, spent


def signature_hash(tx, in_pos, hash_type, leaf, opcode):
    """BIP 341 SigMsg with the BIP 342 extension, then the payload hash."""
    output_type = hash_type & 0x7f
    anyone_can_pay = bool(hash_type & 0x80)
    assert output_type in (1, 2, 3)
    msg = bytes([0x00, hash_type])
    msg += struct.pack("<I", (tx.version & 0xffff) | (tx.tx_type << 16))
    msg += struct.pack("<I", tx.locktime)
    if not anyone_can_pay:
        msg += sha256(b"".join(ser_outpoint(txid, n) for txid, n, _ in tx.inputs))
        msg += sha256(b"".join(struct.pack("<q", amount) for amount, _ in tx.spent))
        msg += sha256(b"".join(ser_bytes(script) for _, script in tx.spent))
        msg += sha256(b"".join(struct.pack("<I", seq) for _, _, seq in tx.inputs))
    if output_type == 1:
        msg += sha256(b"".join(ser_output(amount, script) for amount, script in tx.outputs))
    msg += bytes([0x02])  # spend_type: ext_flag 1, no annex
    if anyone_can_pay:
        txid, n, seq = tx.inputs[in_pos]
        msg += ser_outpoint(txid, n) + ser_output(*tx.spent[in_pos]) + struct.pack("<I", seq)
    else:
        msg += struct.pack("<I", in_pos)
    if output_type == 3:
        msg += sha256(ser_output(*tx.outputs[in_pos]))
    msg += leaf + bytes([KEY_VERSION[opcode]]) + b"\xff\xff\xff\xff"
    msg += sha256(ser_bytes(tx.payload))
    return tagged("TapSighash", msg)


SLHDSA_KEY = bytes(range(1, 49))
MLDSA_KEY = bytes((i + 1) % 256 for i in range(1952))
ECDSA_KEY = bytes.fromhex("0279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798")


def vectors():
    out = {}
    counting = bytes(range(32))
    out["counting_script"] = output_script(counting).hex()
    leaves = {
        "a": (leaf_script(SLHDSA_KEY, OP_CHECKSLHDSA192SSIG), OP_CHECKSLHDSA192SSIG),
        "b": (leaf_script(MLDSA_KEY, OP_CHECKMLDSA65SIG), OP_CHECKMLDSA65SIG),
        "c": (leaf_script(ECDSA_KEY, OP_CHECKSIG), OP_CHECKSIG),
    }
    hashes = {}
    for name, (script, _) in leaves.items():
        hashes[name] = leaf_hash(script)
        out[f"leaf_{name}_script_sha256" if name == "b" else f"leaf_{name}_script"] = (
            sha256(script).hex() if name == "b" else script.hex())
        out[f"leaf_{name}_script_head"] = script[:5].hex()
        out[f"leaf_{name}_hash"] = hashes[name].hex()
    root_ab = branch_hash(hashes["a"], hashes["b"])
    out["root_ab"] = root_ab.hex()
    for label, root in (("one_leaf_a", hashes["a"]), ("tree_ab", root_ab)):
        out[f"{label}_main"] = address(root, True)
        out[f"{label}_test"] = address(root, False)
    for label, root in (("counting", counting), ("zeros", bytes(32)), ("ones", b"\xff" * 32)):
        out[f"addr_{label}_main"] = address(root, True)
        out[f"addr_{label}_test"] = address(root, False)

    spent = [(50 * 10**8, output_script(hashes["c"])), (30 * 10**8, output_script(root_ab))]
    inputs = [(bytes([1]) + bytes(31), 0, 0xfffffffe), (bytes([2]) + bytes(31), 1, 0xfffffffd)]
    outputs = [(40 * 10**8, bytes([0x51])), (2 * 10**8, bytes([0x52, 0x75, 0x51]))]
    plain = Tx(2, 0, 7, inputs, outputs, b"", spent)
    special = Tx(3, 8, 7, inputs, outputs, bytes(range(0xa0, 0xb0)), spent)
    cases = [(0, "c"), (1, "a"), (1, "b")]
    for label, tx in (("plain", plain), ("payload", special)):
        for in_pos, name in cases:
            out[f"sighash_{label}_in{in_pos}_leaf_{name}_01"] = signature_hash(
                tx, in_pos, 0x01, hashes[name], leaves[name][1]).hex()
    for hash_type in (0x02, 0x03, 0x81, 0x82, 0x83):
        out[f"sighash_plain_in1_leaf_b_{hash_type:02x}"] = signature_hash(
            plain, 1, hash_type, hashes["b"], OP_CHECKMLDSA65SIG).hex()
    return out, (plain, special, hashes, leaves)


def main():
    for name, value in vectors()[0].items():
        print(name, value)


if __name__ == "__main__":
    main()
