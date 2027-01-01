#!/usr/bin/env python3
"""Computes the share encryption vectors of dip-bls24-509-quorums.md from its text, with the Python standard library alone.

Run it to print the vectors, or with --check FILE to compare them with those of the DIP.
"""
import hashlib
import hmac
import sys

# The curve

X = -(2**51) - 2**28 + 2**11 - 1
R = X**8 - X**4 + 1
P = (X - 1)**2 * R // 3 + X

G2 = (
    (0x123CC561D1499DAE80798048D9F46FDBFCBCD51C4508D60A0C46179BCBFF78F80D597747C6B5B97953E9D62586992E2C2A1FC5462C47AE295C72638E85273F8F,
     0x0F97C7E528532CF37F3B8A21FDC07F53F2260D16BB6FA7AECFBCE145377167600553784FE96252EFECBB3720D2F07BC6F33DFD5AA25DBFFD4510405463FFC9F3,
     0x03DE8A4C14160D408A6BEA37BA5D3444ACD95078ECA5A76CA38EFAF845F4138540B701BB015B5A69CE63D0C815B94D4A566E0860E776B2910BE8FC05926FD0F6,
     0x086C71F1C9A51AE6AEEC302981522C554F80479568FBD94CC88F13507A9DFB996EEDBB728F17104AA0B8BDC129EF769A644F991180ED0EA144B6B335EA6C48A5),
    (0x0C7953C751A321FCEE30FCFD7897B5E6FE2DF1EED13ECBD99584F6F4A915EED9D0DE0C254568D8FFABA5431CD61879148038C4B420FF7DEC044B3322655C91EB,
     0x0EE4DF146811C6677452772FF571BA3A4084EF493A598035ED97041E0D0B794DD61BBE5FBF6DE8B4ACD3784108E7D4D297183A0F5B3819C78A58DE40BCC3741D,
     0x06ED0EC4A37BB33E3F404CCA5BC93BA0B9AE66357692A40B396AD84023F6D0244A000978E5F4F4C8B5CF43961466BA245B4ED05C6F61A6720780929174ABF85A,
     0x05F972BEAE3500743C88DED72B744EF5DF15E4C28A008F896251220977348789BCB8CD7A867094DFF1CF084A41197D3E144237174C32B167A48C2E0B453CC933))


# An element of F_p2 is a pair, one of F_p4 is the tuple (c0, c1, c2, c3) for (c0 + c1*u) + (c2 + c3*u)*v

def mul2(a, b):
    return ((a[0] * b[0] - a[1] * b[1]) % P, (a[0] * b[1] + a[1] * b[0]) % P)


def add(a, b):
    return tuple((x + y) % P for x, y in zip(a, b))


def sub(a, b):
    return tuple((x - y) % P for x, y in zip(a, b))


def times_v2(a):
    """v^2 = 1 + u"""
    return ((a[0] - a[1]) % P, (a[0] + a[1]) % P)


def mul(a, b):
    a0, a1, b0, b1 = a[:2], a[2:], b[:2], b[2:]
    return add(mul2(a0, b0), times_v2(mul2(a1, b1))) + add(mul2(a0, b1), mul2(a1, b0))


def inv(a):
    a0, a1 = a[:2], a[2:]
    n = sub(mul2(a0, a0), times_v2(mul2(a1, a1)))
    d = pow(n[0] * n[0] + n[1] * n[1], -1, P)
    n = (n[0] * d % P, -n[1] * d % P)
    return mul2(a0, n) + mul2(sub((0, 0), a1), n)


def add_points(a, b):
    if a is None or b is None:
        return a or b
    if a[0] == b[0]:
        if a[1] != b[1]:
            return None
        square = mul(a[0], a[0])
        slope = mul(add(add(square, square), square), inv(add(a[1], a[1])))
    else:
        slope = mul(sub(b[1], a[1]), inv(sub(b[0], a[0])))
    x = sub(sub(mul(slope, slope), a[0]), b[0])
    return x, sub(mul(slope, sub(a[0], x)), a[1])


def mul_point(point, k):
    out = None
    for bit in bin(k)[2:]:
        out = add_points(out, out)
        if bit == "1":
            out = add_points(out, point)
    return out


def encode(point):
    x, y = point
    out = bytearray(b"".join(c.to_bytes(64, "big") for c in reversed(x)))
    top = next(c for c in reversed(y) if c)
    out[0] |= 0x80 | (0x20 if top > (P - 1) // 2 else 0)
    return bytes(out)


TWIST_B = (0, 0, (P + 1) // 2, (P - 1) // 2)
assert mul(G2[1], G2[1]) == add(mul(mul(G2[0], G2[0]), G2[0]), TWIST_B)
assert mul_point(G2, R) is None


# AES-256-GCM and HKDF-SHA256

def xtime(a):
    return ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else a << 1


def aes_sbox():
    exp, a = [], 1
    for _ in range(255):
        exp.append(a)
        a ^= xtime(a)
    log = {value: i for i, value in enumerate(exp)}
    box = []
    for a in range(256):
        b = exp[-log[a] % 255] if a else 0
        box.append(b ^ 0x63)
        for i in range(1, 5):
            box[-1] ^= (b << i | b >> (8 - i)) & 0xff
    return box


SBOX = aes_sbox()


def aes256(key, block):
    words, rcon = [list(key[i:i + 4]) for i in range(0, 32, 4)], 1
    for i in range(8, 60):
        w = words[-1]
        if i % 8 == 0:
            w = [SBOX[b] for b in w[1:] + w[:1]]
            w[0] ^= rcon
            rcon = xtime(rcon)
        elif i % 8 == 4:
            w = [SBOX[b] for b in w]
        words.append([a ^ b for a, b in zip(words[i - 8], w)])
    keys = [sum(words[4 * r:4 * r + 4], []) for r in range(15)]
    state = [a ^ b for a, b in zip(block, keys[0])]
    for r in range(1, 15):
        state = [SBOX[state[(i + 4 * (i % 4)) % 16]] for i in range(16)]
        if r < 14:
            for c in range(0, 16, 4):
                a = state[c:c + 4]
                total = a[0] ^ a[1] ^ a[2] ^ a[3]
                state[c:c + 4] = [a[i] ^ total ^ xtime(a[i] ^ a[(i + 1) % 4]) for i in range(4)]
        state = [a ^ b for a, b in zip(state, keys[r])]
    return bytes(state)


def ghash(h, data):
    h, y = int.from_bytes(h, "big"), 0
    for i in range(0, len(data), 16):
        y ^= int.from_bytes(data[i:i + 16], "big")
        z, v = 0, h
        for bit in range(127, -1, -1):
            if y >> bit & 1:
                z ^= v
            v = v >> 1 ^ (0xe1 << 120 if v & 1 else 0)
        y = z
    return y.to_bytes(16, "big")


def pad16(data):
    return data + bytes(-len(data) % 16)


def aes256_gcm(key, nonce, plaintext, aad):
    """The ciphertext followed by its tag"""
    def xor_stream(data, counter):
        out = b""
        for i in range(0, len(data), 16):
            stream = aes256(key, nonce + (counter + i // 16).to_bytes(4, "big"))
            out += bytes(a ^ b for a, b in zip(data[i:i + 16], stream))
        return out

    ciphertext = xor_stream(plaintext, 2)
    lengths = (8 * len(aad)).to_bytes(8, "big") + (8 * len(ciphertext)).to_bytes(8, "big")
    return ciphertext + xor_stream(ghash(aes256(key, bytes(16)), pad16(aad) + pad16(ciphertext) + lengths), 1)


def hkdf_sha256(ikm, info, length):
    """RFC 5869 without a salt"""
    prk = hmac.new(bytes(32), ikm, hashlib.sha256).digest()
    out, block, counter = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([counter]), hashlib.sha256).digest()
        out, counter = out + block, counter + 1
    return out[:length]


# FIPS 197, C.3; the GCM specification, test case 16; RFC 5869, A.3
assert aes256(bytes(range(32)), bytes.fromhex("00112233445566778899aabbccddeeff")).hex() == "8ea2b7ca516745bfeafc49904b496089"
assert aes256_gcm(
    bytes.fromhex("feffe9928665731c6d6a8f9467308308" * 2), bytes.fromhex("cafebabefacedbaddecaf888"),
    bytes.fromhex("d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a721c3c0c95956809532fcf0e2449a6b525"
                  "b16aedf5aa0de657ba637b39"),
    bytes.fromhex("feedfacedeadbeeffeedfacedeadbeefabaddad2")).hex()[-32:] == "76fc6ece0f4e1768cddf8853bb2d551b"
assert hkdf_sha256(b"\x0b" * 22, b"", 42).hex() == (
    "8da4e775a563c18f715f802a063c5a31b8a11f5c5ee1879ec3454e5f3c738d2d9d201395faa4b61a96c8")


# Share encryption

LABEL = b"BLS24-509-envelope/aes256gcm/v1"


def seal(ephemeral_secret, recipient_key, index, plaintext, aad):
    ephemeral = encode(mul_point(G2, ephemeral_secret))
    shared = encode(mul_point(recipient_key, ephemeral_secret))
    okm = hkdf_sha256(shared, LABEL + index.to_bytes(4, "big") + ephemeral + encode(recipient_key), 44)
    return shared, okm[:32], okm[32:], aes256_gcm(okm[:32], okm[32:], plaintext, aad)


def scalar(text):
    return int.from_bytes(hashlib.sha512(text).digest(), "big") % R


def vectors():
    llmq_type, quorum_hash, sender = 118, bytes(range(32)), bytes(range(32, 64))
    ephemeral_secret = scalar(b"dips#201 ephemeral key")
    aad = bytes([llmq_type]) + quorum_hash + sender
    yield "llmqType", str(llmq_type)
    yield "quorumHash", quorum_hash.hex()
    yield "proTxHash of the sender", sender.hex()
    yield "associated data", aad.hex()
    yield "ephemeral secret key", ephemeral_secret.to_bytes(52, "big").hex()
    yield "ephemeral public key", encode(mul_point(G2, ephemeral_secret)).hex()
    ciphertexts = []
    for index in range(2):
        secret, share = scalar(b"dips#201 operator key %d" % index), scalar(b"dips#201 share %d" % index)
        key = mul_point(G2, secret)
        plaintext = share.to_bytes(52, "big")
        shared, aes_key, nonce, ciphertext = seal(ephemeral_secret, key, index, plaintext, aad)
        ciphertexts.append(ciphertext)
        for name, value in (("operator secret key", secret.to_bytes(52, "big")), ("operator public key", encode(key)),
                            ("shared point", shared), ("AES-256 key", aes_key), ("nonce", nonce),
                            ("share", plaintext), ("ciphertext", ciphertext)):
            yield f"{name} {index}", value.hex()
    message = encode(mul_point(G2, ephemeral_secret)) + bytes([len(ciphertexts)]) + b"".join(
        bytes([len(c)]) + c for c in ciphertexts)
    yield "SHA-256 of the encoded contributions", hashlib.sha256(message).hexdigest()


def text():
    lines = []
    for name, value in vectors():
        lines.append(f"{name}:")
        lines += ["  " + value[i:i + 96] for i in range(0, len(value), 96)]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        with open(sys.argv[2], encoding="utf-8") as dip:
            sys.exit("the vectors differ" if text() not in dip.read() else 0)
    print(text(), end="")
