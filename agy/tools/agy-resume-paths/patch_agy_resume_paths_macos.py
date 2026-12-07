#!/usr/bin/env python3
"""Make agy's /resume group headers show folder paths ("~/AI-management", "~", "/private/tmp/...")
instead of the last folder name on macOS arm64.

How: agy (Mach-O arm64 Go binary, tested on v1.5.21 and v1.5.25) resolves model.baseWorkspaceLabel
and runtime.concatstring2 dynamically from __lrodata_gopcln / __gopclntab, verifies the exact
prologue and morestack bytes, rewrites baseWorkspaceLabel to return the full path with a leading
$HOME shown as "~" (runtime.concatstring2("~", rest)), then applies an ad-hoc codesign signature.

Usage:  patch_agy_resume_paths_macos.py [--src agy] [--dst out]
        (default: patch ~/.local/bin/agy in place, keeping ~/.local/bin/agy.orig)
Safe by design: refuses unless the Mach-O header, Go pclntab symbols, and every original byte it
touches match; writes a new file, ad-hoc codesigns it with /usr/bin/codesign, and renames it
(running agy sessions keep the old inode).
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys

BUILD = b'go1.28-'


def resolve_targets(d: bytes):
    """Resolve Mach-O segments, Go symbols, '~' literal, and verify unpatched instructions."""
    if len(d) < 32:
        sys.exit('refused: file too small to be Mach-O arm64; nothing changed')
    magic, cputype, _cpusubtype, _filetype, ncmds, _sizeofcmds, _flags, _res = struct.unpack_from(
        '<IIIIIIII', d, 0
    )
    if magic != 0xfeedfacf or cputype != 0x0100000c:
        sys.exit('refused: not a 64-bit arm64 Mach-O binary; nothing changed')
    if BUILD not in d:
        sys.exit('refused: unsupported Go runtime build string; nothing changed')

    off = 32
    text_seg = None
    sections = {}
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', d, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            segname = d[off + 8:off + 24].split(b'\0', 1)[0].decode('ascii', 'replace')
            vmaddr, _vmsize, fileoff, _filesize, _maxprot, _initprot, nsects, _segflags = struct.unpack_from(
                '<QQQQIIII', d, off + 24
            )
            if segname == '__TEXT':
                text_seg = (vmaddr, fileoff)
            soff = off + 72
            for _ in range(nsects):
                sectname = d[soff:soff + 16].split(b'\0', 1)[0].decode('ascii', 'replace')
                ssegname = d[soff + 16:soff + 32].split(b'\0', 1)[0].decode('ascii', 'replace')
                addr, size, foff = struct.unpack_from('<QQI', d, soff + 32)
                sections[(ssegname, sectname)] = (addr, size, foff)
                soff += 80
        off += cmdsize

    if text_seg is None or ('__TEXT', '__text') not in sections or ('__TEXT', '__rodata') not in sections:
        sys.exit('refused: missing __TEXT/__text/__rodata Mach-O sections; nothing changed')
    text_vmaddr, text_foff = text_seg
    text_sect_addr, _text_sect_size, _text_sect_off = sections[('__TEXT', '__text')]
    ro_addr, ro_size, ro_off = sections[('__TEXT', '__rodata')]

    pcln_sect = None
    for key in (('__TEXT', '__lrodata_gopcln'), ('__DATA_CONST', '__gopclntab'), ('__TEXT', '__gopclntab')):
        if key in sections:
            pcln_sect = sections[key]
            break
    if pcln_sect is None:
        sys.exit('refused: Go pclntab section not found; nothing changed')

    _pc_addr, pc_size, pc_off = pcln_sect
    pcln = d[pc_off:pc_off + pc_size]
    pmagic, _pad1, _pad2, min_lc, ptr_size = struct.unpack_from('<IBBBB', pcln, 0)
    if pmagic != 0xfffffff1 or min_lc != 4 or ptr_size != 8:
        sys.exit('refused: unexpected Go pclntab header (magic=%#x minLC=%d ptr=%d); nothing changed'
                 % (pmagic, min_lc, ptr_size))

    nfunc, _nfiles, text_start, funcname_off, _cu_off, _ftab_off, _pctab_off, pcln_off = struct.unpack_from(
        '<QQQQQQQQ', pcln, 8
    )
    base_text = text_start if text_start else text_sect_addr

    cs2_vaddr = None
    bwl_matches = []
    for i in range(nfunc):
        entry_off, func_info_off = struct.unpack_from('<II', pcln, pcln_off + i * 8)
        name_off = struct.unpack_from('<i', pcln, pcln_off + func_info_off + 4)[0]
        end_nul = pcln.index(b'\0', funcname_off + name_off)
        name = pcln[funcname_off + name_off:end_nul].decode('utf-8', 'replace')
        if name == 'runtime.concatstring2':
            cs2_vaddr = base_text + entry_off
        elif name.endswith('.baseWorkspaceLabel'):
            next_entry_off = struct.unpack_from('<I', pcln, pcln_off + (i + 1) * 8)[0]
            bwl_matches.append((base_text + entry_off, base_text + next_entry_off))

    if cs2_vaddr is None or len(bwl_matches) != 1:
        sys.exit('refused: symbols not resolved uniquely (cs2=%r bwl=%d); nothing changed'
                 % (cs2_vaddr, len(bwl_matches)))
    func_vaddr, func_end_vaddr = bwl_matches[0]

    try:
        t_idx = d.index(b'~', ro_off, ro_off + ro_size)
    except ValueError:
        sys.exit("refused: '~' literal not found in __TEXT,__rodata; nothing changed")
    tilde_vaddr = ro_addr + (t_idx - ro_off)

    def vaddr_to_text_off(vaddr: int) -> int:
        return text_foff + (vaddr - text_vmaddr)

    func_off = vaddr_to_text_off(func_vaddr)
    insns = struct.unpack_from('<6I', d, func_off)
    if (
        insns[0] != 0xf9400b90
        or insns[1] != 0xeb3063ff
        or (insns[2] & 0xff00001f) != 0x54000009
        or insns[3] != 0xf81b0ffe
        or insns[4] != 0xf81f83fd
        or insns[5] != 0xd10023fd
    ):
        sys.exit('refused: baseWorkspaceLabel prologue differs (already patched or other build); nothing changed')

    imm19 = (insns[2] >> 5) & 0x7ffff
    if imm19 & (1 << 18):
        imm19 -= 1 << 19
    end_vaddr = (func_vaddr + 8) + (imm19 << 2)
    patch_vaddr = func_vaddr + 0x18
    if not (patch_vaddr < end_vaddr < func_end_vaddr):
        sys.exit('refused: unexpected morestack target %#x; nothing changed' % end_vaddr)

    patch_off = vaddr_to_text_off(patch_vaddr)
    end_off = vaddr_to_text_off(end_vaddr)
    cs2_off = vaddr_to_text_off(cs2_vaddr)
    if (
        d[patch_off:patch_off + 4] != bytes.fromhex('e08705a9')
        or d[end_off:end_off + 4] != bytes.fromhex('e08700a9')
        or d[cs2_off:cs2_off + 4] != bytes.fromhex('900b40f9')
        or d[t_idx:t_idx + 1] != b'~'
    ):
        sys.exit('refused: original bytes differ (already patched or other build); nothing changed')

    return text_vmaddr, text_foff, func_vaddr, patch_vaddr, end_vaddr, cs2_vaddr, tilde_vaddr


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


def build_code(home_prefix: bytes, patch_vaddr: int, end_vaddr: int,
               cs2_vaddr: int, tilde_vaddr: int) -> bytes:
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
    adrp_pc = patch_vaddr + adrp_idx * 4
    page_delta = ((tilde_vaddr & ~0xfff) - (adrp_pc & ~0xfff)) >> 12
    assert -(1 << 20) <= page_delta < (1 << 20), f'adrp out of range ({page_delta})'
    insns.append(_encode_adrp(1, adrp_pc, tilde_vaddr))
    insns.append(_encode_add_imm(1, 1, tilde_vaddr & 0xfff))
    insns.append(_encode_movz64(2, 1, 0))  # mov x2, #1
    bl_idx = len(insns)
    bl_pc = patch_vaddr + bl_idx * 4
    assert -0x8000000 <= cs2_vaddr - bl_pc < 0x8000000, f'bl out of range ({cs2_vaddr - bl_pc})'
    insns.append(_encode_bl(bl_pc, cs2_vaddr))

    ret_orig = len(insns)
    insns.append(0xf85f83fd)  # ldur x29, [sp, #-0x8]
    insns.append(0xf84507fe)  # ldr x30, [sp], #0x50
    insns.append(0xd65f03c0)  # ret

    insns[b_lo] = _encode_b_cond(3, (ret_orig - b_lo) * 4)
    for idx in ne_branches:
        insns[idx] = _encode_b_cond(1, (ret_orig - idx) * 4)
    insns[b_eq] = _encode_b_cond(0, (do_concat - b_eq) * 4)

    code = b''.join(struct.pack('<I', x) for x in insns)
    assert patch_vaddr + len(code) <= end_vaddr, (
        f'code too large ({len(code)} > {end_vaddr - patch_vaddr})'
    )
    return code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.expanduser('~/.local/bin/agy'))
    ap.add_argument('--dst')
    a = ap.parse_args()

    with open(a.src, 'rb') as f:
        d = bytearray(f.read())

    text_vmaddr, text_foff, _func_vaddr, patch_vaddr, end_vaddr, cs2_vaddr, tilde_vaddr = resolve_targets(d)
    patch_off = text_foff + (patch_vaddr - text_vmaddr)
    end_off = text_foff + (end_vaddr - text_vmaddr)

    home_prefix = os.path.expanduser('~').encode('utf-8')
    code = build_code(home_prefix, patch_vaddr, end_vaddr, cs2_vaddr, tilde_vaddr)
    d[patch_off:patch_off + len(code)] = code
    for p in range(patch_off + len(code), end_off, 4):
        d[p:p + 4] = struct.pack('<I', 0xd4200000)  # brk #0

    in_place = a.dst is None
    dst = a.src if in_place else a.dst
    if in_place:
        shutil.copy2(a.src, a.src + '.orig')

    tmp = dst + '.new'
    with open(tmp, 'wb') as f:
        f.write(d)
    os.chmod(tmp, 0o755)
    codesign = '/usr/bin/codesign' if os.path.exists('/usr/bin/codesign') else 'codesign'
    subprocess.check_call([codesign, '--force', '--sign', '-', tmp],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.replace(tmp, dst)
    print('patched %s (%d code bytes, ad-hoc signed)%s' % (
        dst, len(code), '; original kept as ' + a.src + '.orig' if in_place else ''
    ))


if __name__ == '__main__':
    main()
