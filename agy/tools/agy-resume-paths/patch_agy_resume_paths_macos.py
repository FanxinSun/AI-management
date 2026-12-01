#!/usr/bin/env python3
"""Make agy's /resume group headers show folder paths ("~/AI-management", "~", "/private/tmp/...")
instead of the last folder name on macOS arm64.

How: agy (Mach-O arm64 Go binary, build go1.28-20261102-RC01, v1.5.21) names a /resume group
with model.baseWorkspaceLabel (basename). This script rewrites that one function to return the
full path, with a leading $HOME shown as "~" (runtime.concatstring2("~", rest)), then applies an
ad-hoc codesign signature.

Usage:  patch_agy_resume_paths_macos.py [--src agy] [--dst out]
        (default: patch ~/.local/bin/agy in place, keeping ~/.local/bin/agy.orig)
Safe by design: refuses unless the build string and every original byte it touches match; writes
a new file, ad-hoc codesigns it, and renames it (running agy sessions keep the old inode).
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys

BUILD = b'go1.28-20261102-RC01'
VM_BASE = 0x100000000
FUNC_VADDR = 0x103532c80
PATCH_VADDR = 0x103532c98   # right after prologue (str x30; stur x29; sub x29)
END_VADDR = 0x103532d58     # morestack stub
CS2_VADDR = 0x10006c170     # runtime.concatstring2
TILDE_VADDR = 0x103bdd4ee   # '~' in __rodata


def _encode_adrp(rd, pc, target):
    imm = ((target & ~0xfff) - (pc & ~0xfff)) >> 12
    immlo = imm & 0x3
    immhi = (imm >> 2) & 0x7ffff
    return (1 << 31) | (immlo << 29) | (0x10 << 24) | (immhi << 5) | rd


def _encode_add_imm(rd, rn, imm12):
    return (1 << 31) | (0x11 << 24) | ((imm12 & 0xfff) << 10) | (rn << 5) | rd


def _encode_sub_imm(rd, rn, imm12):
    return (1 << 31) | (0x51 << 24) | ((imm12 & 0xfff) << 10) | (rn << 5) | rd


def _encode_b_cond(cond, offset_bytes):
    imm19 = (offset_bytes >> 2) & 0x7ffff
    return (0x54 << 24) | (imm19 << 5) | cond


def _encode_bl(pc, target):
    imm26 = ((target - pc) >> 2) & 0x3ffffff
    return (0x94 << 24) | imm26


def _encode_movz64(rd, imm16, shift=0):
    hw = shift // 16
    return (1 << 31) | (0x294 << 21) | (hw << 21) | (imm16 << 5) | rd


def _encode_movk64(rd, imm16, shift):
    hw = shift // 16
    return (1 << 31) | (0x394 << 21) | (hw << 21) | (imm16 << 5) | rd


def _load_u64(rd, val):
    return [
        _encode_movz64(rd, val & 0xffff, 0),
        _encode_movk64(rd, (val >> 16) & 0xffff, 16),
        _encode_movk64(rd, (val >> 32) & 0xffff, 32),
        _encode_movk64(rd, (val >> 48) & 0xffff, 48),
    ]


def _load_u32(rd, val):
    return [
        (0x294 << 21) | ((val & 0xffff) << 5) | rd,
        (0x394 << 21) | (1 << 21) | (((val >> 16) & 0xffff) << 5) | rd,
    ]


def build_code(home_prefix: bytes) -> bytes:
    """Build arm64 machine code for baseWorkspaceLabel with $HOME -> '~'."""
    hlen = len(home_prefix)
    assert 1 <= hlen <= 64
    insns = []
    ne_branches = []

    # cmp x1, #hlen; b.lo ret_orig
    insns.append(0xf100003f | (hlen << 10))
    b_lo = len(insns)
    insns.append(0)

    off = 0
    while off + 8 <= hlen:
        val = struct.unpack_from('<Q', home_prefix, off)[0]
        assert off % 8 == 0
        insns.append(0xf9400009 | ((off // 8) << 10))  # ldr x9, [x0, #off]
        insns.extend(_load_u64(10, val))
        insns.append(0xeb0a013f)  # cmp x9, x10
        ne_branches.append(len(insns))
        insns.append(0)
        off += 8

    while off + 4 <= hlen:
        val = struct.unpack_from('<I', home_prefix, off)[0]
        assert off % 4 == 0
        insns.append(0xb9400009 | ((off // 4) << 10))  # ldr w9, [x0, #off]
        insns.extend(_load_u32(10, val))
        insns.append(0x6b0a013f)  # cmp w9, w10
        ne_branches.append(len(insns))
        insns.append(0)
        off += 4

    while off < hlen:
        b = home_prefix[off]
        insns.append(0x39400009 | (off << 10))  # ldrb w9, [x0, #off]
        insns.append(0x7100013f | (b << 10))    # cmp w9, #b
        ne_branches.append(len(insns))
        insns.append(0)
        off += 1

    # If len == hlen -> do_concat; else check s[hlen] == '/' (0x2f)
    insns.append(0xf100003f | (hlen << 10))
    b_eq = len(insns)
    insns.append(0)
    insns.append(0x39400009 | (hlen << 10))  # ldrb w9, [x0, #hlen]
    insns.append(0x7100bd3f)                 # cmp w9, #0x2f
    ne_branches.append(len(insns))
    insns.append(0)

    do_concat = len(insns)
    # Zero stack slots [sp, #0x08]..[sp, #0x48] for GC stack-map safety
    insns.append(0xa900ffff)  # stp xzr, xzr, [sp, #0x08]
    insns.append(0xa901ffff)  # stp xzr, xzr, [sp, #0x18]
    insns.append(0xa902ffff)  # stp xzr, xzr, [sp, #0x28]
    insns.append(0xa903ffff)  # stp xzr, xzr, [sp, #0x38]
    insns.append(0xf90027ff)  # str xzr, [sp, #0x48]

    # runtime.concatstring2(buf=nil, "~", rest)
    insns.append(_encode_add_imm(3, 0, hlen))
    insns.append(_encode_sub_imm(4, 1, hlen))
    insns.append(0xaa1f03e0)  # mov x0, xzr
    adrp_idx = len(insns)
    insns.append(_encode_adrp(1, PATCH_VADDR + adrp_idx * 4, TILDE_VADDR))
    insns.append(_encode_add_imm(1, 1, TILDE_VADDR & 0xfff))
    insns.append(_encode_movz64(2, 1, 0))  # mov x2, #1
    bl_idx = len(insns)
    insns.append(_encode_bl(PATCH_VADDR + bl_idx * 4, CS2_VADDR))

    ret_orig = len(insns)
    insns.append(0xf85f83fd)  # ldur x29, [sp, #-0x8]
    insns.append(0xf84507fe)  # ldr x30, [sp], #0x50
    insns.append(0xd65f03c0)  # ret

    insns[b_lo] = _encode_b_cond(3, (ret_orig - b_lo) * 4)
    for idx in ne_branches:
        insns[idx] = _encode_b_cond(1, (ret_orig - idx) * 4)
    insns[b_eq] = _encode_b_cond(0, (do_concat - b_eq) * 4)

    code = b''.join(struct.pack('<I', x) for x in insns)
    assert PATCH_VADDR + len(code) <= END_VADDR, (
        f'code too large ({len(code)} > {END_VADDR - PATCH_VADDR})'
    )
    return code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.expanduser('~/.local/bin/agy'))
    ap.add_argument('--dst')
    a = ap.parse_args()

    with open(a.src, 'rb') as f:
        d = bytearray(f.read())

    if BUILD not in d:
        sys.exit('refused: not agy build %s (agy was updated); nothing changed' % BUILD.decode())

    func_off = FUNC_VADDR - VM_BASE
    patch_off = PATCH_VADDR - VM_BASE
    end_off = END_VADDR - VM_BASE
    cs2_off = CS2_VADDR - VM_BASE
    tilde_off = TILDE_VADDR - VM_BASE

    if (
        d[func_off:func_off + 4] != bytes.fromhex('900b40f9')
        or d[patch_off:patch_off + 4] != bytes.fromhex('e08705a9')
        or d[end_off:end_off + 4] != bytes.fromhex('e08700a9')
        or d[cs2_off:cs2_off + 4] != bytes.fromhex('900b40f9')
        or d[tilde_off:tilde_off + 1] != b'~'
    ):
        sys.exit('refused: original bytes differ (already patched or other build); nothing changed')

    home_prefix = os.path.expanduser('~').encode('utf-8')
    code = build_code(home_prefix)
    d[patch_off:patch_off + len(code)] = code
    for p in range(patch_off + len(code), end_off, 4):
        d[p:p + 4] = struct.pack('<I', 0xd4200000)  # brk #0

    in_place = a.dst is None
    dst = a.src if in_place else a.dst
    if in_place and not os.path.exists(a.src + '.orig'):
        shutil.copy2(a.src, a.src + '.orig')

    tmp = dst + '.new'
    with open(tmp, 'wb') as f:
        f.write(d)
    os.chmod(tmp, 0o755)
    subprocess.check_call(['codesign', '--force', '--sign', '-', tmp],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.replace(tmp, dst)
    print('patched %s (%d code bytes, ad-hoc signed)%s' % (
        dst, len(code), '; original kept as ' + a.src + '.orig' if in_place else ''
    ))


if __name__ == '__main__':
    main()
