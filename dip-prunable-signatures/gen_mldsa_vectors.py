#!/usr/bin/env python3
# Copyright (c) 2026 The Dash Core developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""ML-DSA-65 signatures that separate a strict verifier from a loose one.

Needs dilithium-py 1.5.1 (pure Python FIPS 204). Prints the SHA-256 of each signature and,
with --json, the JSON file of the two signatures whose z is out of bound.
"""

import hashlib
import json
import sys

from dilithium_py.ml_dsa import ML_DSA_65 as M

SEED = bytes(range(32))
MESSAGE = b"\x00" + b"\x5a" * 31
RND = bytes(32)
C_TILDE, Z_BYTES, OMEGA, K = 48, 5 * 640, 55, 6
HINT = C_TILDE + Z_BYTES
BOUND = M.gamma_1 - M.beta


def sha(b):
    return hashlib.sha256(b).hexdigest()


def max_abs(vector):
    q = 8380417
    return max(abs(c if c <= q // 2 else c - q) for row in vector._data for poly in row for c in poly.coeffs)


def sign(sk, m_prime, accept_z):
    """FIPS 204 ML-DSA.Sign_internal with the rejection on z replaced by accept_z."""
    rho, k, tr, s1, s2, t0 = M._unpack_sk(sk)
    s1_hat, s2_hat, t0_hat = s1.to_ntt(), s2.to_ntt(), t0.to_ntt()
    a_hat = M._expand_matrix_from_seed(rho)
    mu = M._h(tr + m_prime, 64)
    rho_prime = M._h(k + RND + mu, 64)
    kappa, alpha = 0, M.gamma_2 << 1
    while True:
        y = M._expand_mask_vector(rho_prime, kappa)
        w = (a_hat @ y.to_ntt()).from_ntt()
        kappa += M.l
        w1 = w.high_bits(alpha)
        c_tilde = M._h(mu + w1.bit_pack_w(M.gamma_2), M.c_tilde_bytes)
        c_hat = M.R.sample_in_ball(c_tilde, M.tau).to_ntt()
        z = y + s1_hat.scale(c_hat).from_ntt()
        if not accept_z(max_abs(z)):
            continue
        c_s2 = s2_hat.scale(c_hat).from_ntt()
        if (w - c_s2).low_bits(alpha).check_norm_bound(M.gamma_2 - M.beta):
            continue
        c_t0 = t0_hat.scale(c_hat).from_ntt()
        if c_t0.check_norm_bound(M.gamma_2):
            continue
        h = (-c_t0).make_hint(w - c_s2 + c_t0, alpha)
        if h.sum_hint() > OMEGA:
            continue
        return M._pack_sig(c_tilde, z, h), max_abs(z)


def main():
    pk, sk = M._keygen_internal(SEED)
    m_prime = b"\x00\x00" + MESSAGE
    valid, _ = sign(sk, m_prime, lambda n: n < BOUND)
    assert valid == M._sign_internal(sk, m_prime, RND)
    counts = list(valid[HINT + OMEGA:HINT + OMEGA + K])
    assert counts[0] >= 2 and counts[-1] < OMEGA

    out = {"public_key_sha256": sha(pk), "valid": sha(valid)}
    swapped = bytearray(valid)
    swapped[HINT], swapped[HINT + 1] = swapped[HINT + 1], swapped[HINT]
    unused = bytearray(valid)
    unused[HINT + counts[-1]] = 1
    last_count = bytearray(valid)
    last_count[HINT + OMEGA + K - 1] = OMEGA + 1
    second_count = bytearray(valid)
    second_count[HINT + OMEGA + 1] = counts[0] - 1
    at_bound, n_at = sign(sk, m_prime, lambda n: n == BOUND)
    above_bound, n_above = sign(sk, m_prime, lambda n: BOUND < n <= M.gamma_1)
    cases = {
        "swapped": (bytes(swapped), f"bytes {HINT:,} and {HINT + 1:,} swapped"),
        "unused": (bytes(unused), f"first unused hint byte (byte {HINT + counts[-1]:,}) set to 1"),
        "last_count": (bytes(last_count), f"last count (byte {HINT + OMEGA + K - 1:,}) set to {OMEGA + 1}"),
        "second_count": (bytes(second_count), "second count set to the first less one"),
        "z_at_bound": (at_bound, f"signed with |z|inf = {n_at:,}"),
        "z_above_bound": (above_bound, f"signed with |z|inf = {n_above:,}"),
    }
    for name, (sig, what) in cases.items():
        out[name] = sha(sig)
        out[name + "_what"] = what
    if "--json" in sys.argv:
        print(json.dumps({
            "note": ("ML-DSA-65 signatures that separate a strict verifier from a loose one on the size of z. "
                     "Key: ML-DSA.KeyGen_internal of the seed 00 01 .. 1f. Message: 00 followed by 31 bytes 5a, "
                     "empty context (M' = 00 00 || message). Made by FIPS 204 signing (rnd = 32 zero bytes) with the "
                     "rejection on the size of z replaced by the condition named; everything else as the standard. "
                     "A conforming verifier refuses both."),
            "public_key": pk.hex(),
            "message": MESSAGE.hex(),
            "z_at_bound": {"largest_coefficient_of_z": n_at, "sha256": sha(at_bound), "signature": at_bound.hex(),
                           "taken_by": "a verifier that checks |z| <= gamma1 - beta, and one that does not check"},
            "z_above_bound": {"largest_coefficient_of_z": n_above, "sha256": sha(above_bound), "signature": above_bound.hex(),
                              "taken_by": "a verifier that does not check the size of z"},
        }, indent=1))
        return
    for key, value in out.items():
        print(key, value)
    if "--dump" in sys.argv:
        d = sys.argv[sys.argv.index("--dump") + 1]
        open(f"{d}/pk.bin", "wb").write(pk)
        open(f"{d}/msg.bin", "wb").write(MESSAGE)
        open(f"{d}/valid.bin", "wb").write(valid)
        for name, (sig, _) in cases.items():
            open(f"{d}/{name}.bin", "wb").write(sig)


if __name__ == "__main__":
    main()
