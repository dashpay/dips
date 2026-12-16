#!/usr/bin/env python3
"""Transaction and witness Merkle root test vectors of the DIP "Witnesses for Post-Quantum Spends".

Builds the transactions from their description with nothing but hashlib and prints
tx-vectors.json.
"""
import hashlib
import json
import struct

# The witness discount: a byte of a witness counts 1 / F of a byte.
F = 16
# Witness bytes that count as one signature operation.
WITNESS_BYTES_PER_SIGOP = 100 * F


def sha256(b):
    return hashlib.sha256(b).digest()


def sha256d(b):
    return sha256(sha256(b))


def compact_size(n):
    if n < 253:
        return bytes([n])
    if n <= 0xffff:
        return b"\xfd" + struct.pack("<H", n)
    if n <= 0xffffffff:
        return b"\xfe" + struct.pack("<I", n)
    return b"\xff" + struct.pack("<Q", n)


def var_bytes(b):
    return compact_size(len(b)) + b


def push(b):
    assert len(b) <= 75
    return bytes([len(b)]) + b


def ser_witness(stack):
    return compact_size(len(stack)) + b"".join(var_bytes(item) for item in stack)


def serialize(tx, with_witness):
    extended = with_witness and any(w for _, _, _, w in tx["vin"])
    out = struct.pack("<hH", tx["version"], tx["type"])
    if extended:
        out += b"\x00\x01"
    out += compact_size(len(tx["vin"]))
    for prev_hash, prev_n, script_sig, _ in tx["vin"]:
        out += prev_hash + struct.pack("<I", prev_n) + var_bytes(script_sig) + struct.pack("<I", 0xfffffffe)
    out += compact_size(len(tx["vout"]))
    for value, script in tx["vout"]:
        out += struct.pack("<q", value) + var_bytes(script)
    if extended:
        for _, _, _, witness in tx["vin"]:
            out += ser_witness(witness)
    return out + struct.pack("<I", tx["locktime"])


def txid(tx):
    return sha256d(serialize(tx, False))


def wtxid(tx):
    return sha256d(serialize(tx, True))


def merkle_root(leaves):
    """The Merkle root of block headers: pairs hashed with SHA256d, an odd last node paired with itself."""
    level = list(leaves)
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [sha256d(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


def witness_merkle_root(txs):
    """Over the wtxids of a block's transactions; txs are those after the coinbase, whose leaf is zero."""
    return merkle_root([bytes(32)] + [wtxid(tx) for tx in txs])


def leaf_sig_checks(stack):
    """Signature-check opcodes of the leaf, the item before the last; reading stops at an opcode that does not decode."""
    if len(stack) < 2:
        return 0
    leaf, pos, checks = stack[-2], 0, 0
    while pos < len(leaf):
        opcode = leaf[pos]
        pos += 1
        if opcode <= 0x4e:
            if opcode < 0x4c:
                size = opcode
            else:
                width = {0x4c: 1, 0x4d: 2, 0x4e: 4}[opcode]
                if pos + width > len(leaf):
                    break
                size = int.from_bytes(leaf[pos:pos + width], "little")
                pos += width
            if pos + size > len(leaf):
                break
            pos += size
        elif opcode in (0xac, 0xad) or 0xbc <= opcode <= 0xbf:
            checks += 1
    return checks


def witness_sigops(stack):
    return leaf_sig_checks(stack) + len(ser_witness(stack)) // WITNESS_BYTES_PER_SIGOP


def sigop_rows():
    h = bytes.fromhex
    stacks = [
        [],
        [h("acacac")],
        [h("acacad"), h("d1")],
        [h("acacad"), h("c1")],
        [h("acacad"), b""],
        [h("00"), h("ac4c05acac"), h("d1")],
        [h("02acadac"), h("d1")],
        [h("63ac67ad68"), h("d1")],
        [h("aeafbabb"), h("d1")],
        [h("bcbdbebf"), h("d1")],
        [h("c0ac"), h("d1")],
        [bytes(1591), h("51"), h("d1")],
        [bytes(1592), h("51"), h("d1")],
        [bytes(3191), h("ac"), h("d1")],
        [bytes(3192), h("ac"), h("d1")],
        [h("ac") * 396],
        [h("ac") * 1596],
    ]
    return [{
        "stack": [item.hex() for item in stack],
        "size": len(ser_witness(stack)),
        "opcodes": leaf_sig_checks(stack),
        "sigops": witness_sigops(stack),
    } for stack in stacks]


P2PKH = b"\x76\xa9" + push(bytes(range(20))) + b"\x88\xac"


def vector_1():
    witness = [b"\x44" * 549, b"\x31\x01" + b"\x55" * 48 + b"\xac", b"\xd1" + b"\x66" * 32]
    return {
        "version": 3, "type": 0, "locktime": 0,
        "vin": [
            (sha256(b"b"), 0, push(b"\x30" * 71) + push(b"\x02" * 33), []),
            (sha256(b"c"), 5, b"", witness),
        ],
        "vout": [(1, P2PKH), (2, b"\x52" + push(sha256(b"root")))],
    }


def vector_2():
    witness = [b"\x11" * 5778, b"\x21\x01" + b"\x33" * 48 + b"\xac", b"\xd1"]
    return {
        "version": 3, "type": 0, "locktime": 777,
        "vin": [(sha256(b"a"), 1, b"", witness)],
        "vout": [(12345678, P2PKH)],
    }


def vector_3():
    return {
        "version": 3, "type": 0, "locktime": 0,
        "vin": [(sha256(b"d"), 2, push(b"\x30" * 71) + push(b"\x02" * 33), [])],
        "vout": [(3, P2PKH)],
    }


def describe(name, tx):
    base = serialize(tx, False)
    extended = serialize(tx, True)
    weight = (F - 1) * len(base) + len(extended)
    return {
        "name": name,
        "txid": txid(tx)[::-1].hex(),
        "wtxid": wtxid(tx)[::-1].hex(),
        "base_size": len(base),
        "total_size": len(extended),
        "weight": weight,
        "vsize": (weight + F - 1) // F,
        "base_hex": base.hex(),
        "extended_hex": extended.hex(),
    }


if __name__ == "__main__":
    txs = [vector_1(), vector_2(), vector_3()]
    vectors = {
        "transactions": [
            describe("one legacy input and one witness input", txs[0]),
            describe("one witness input", txs[1]),
            describe("no witness", txs[2]),
        ],
        "witness_merkle_roots": [
            {"name": "coinbase alone", "root": witness_merkle_root([])[::-1].hex()},
            {"name": "coinbase and transaction 1", "root": witness_merkle_root(txs[:1])[::-1].hex()},
            {"name": "coinbase and transactions 1 and 2", "root": witness_merkle_root(txs[:2])[::-1].hex()},
            {"name": "coinbase and transactions 1, 2 and 3", "root": witness_merkle_root(txs)[::-1].hex()},
        ],
        "witness_sigops": sigop_rows(),
    }
    print(json.dumps(vectors, indent=1))
