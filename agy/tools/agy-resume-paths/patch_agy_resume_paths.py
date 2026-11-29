#!/usr/bin/env python3
"""Make agy's /resume group headers show folder paths ("/mnt/c/Users/ROG", "~", "~/Papers")
instead of the last folder name ("ROG", "rog", "Papers").

How: agy (Go binary, build go1.28-20261102-RC01) names a /resume group with
model.baseWorkspaceLabel (basename). This script rewrites that one function to return the full
path, with a leading "/home/rog" shown as "~" (concatstring2("~", rest)). The same function feeds
the workspace column of the flat view.

Usage:  patch_agy_resume_paths.py [--src agy] [--dst out]     (default: patch ~/.local/bin/agy in place,
                                                              keeping ~/.local/bin/agy.orig)
Safe by design: refuses unless the build string and every original byte it touches match; writes a
new file and renames it (running agy sessions keep the old inode). An agy update replaces the
binary: re-run this script then (it refuses on a different build rather than guess).
"""
import argparse, os, shutil, struct, sys

BUILD = b'go1.28-20261102-RC01'
FUNC, A, END = 0xb3defa0, 0xb3defb2, 0xb3df06e   # baseWorkspaceLabel, body start, morestack stub
CS2, TILDE = 0x76ae880, 0x200011                 # runtime.concatstring2, a '~' byte in the image
HOME_PREFIX = b'/home/ro'                        # + 'g' checked separately: "/home/rog"


def build_code():
    c = bytearray()
    c += bytes.fromhex('4883fb09')                          # cmp rbx,9
    c += b'\x72\x00'                                        # jb ret
    c += bytes.fromhex('48b9') + HOME_PREFIX                # mov rcx,"/home/ro"
    c += bytes.fromhex('483908')                            # cmp [rax],rcx
    c += b'\x75\x00'                                        # jne ret
    c += bytes.fromhex('80780867')                          # cmp byte [rax+8],'g'
    c += b'\x75\x00'                                        # jne ret
    c += bytes.fromhex('4883fb09')                          # cmp rbx,9
    c += b'\x74\x00'                                        # je build
    c += bytes.fromhex('8078092f')                          # cmp byte [rax+9],'/'
    c += b'\x75\x00'                                        # jne ret
    build = len(c)
    c += bytes.fromhex('488d7809')                          # lea rdi,[rax+9]   rest.ptr
    c += bytes.fromhex('488d73f7')                          # lea rsi,[rbx-9]   rest.len
    c += bytes.fromhex('31c0')                              # xor eax,eax       buf=nil
    lea_at = len(c); c += bytes.fromhex('488d1d') + b'\0\0\0\0'   # lea rbx,[rip+'~']
    c += bytes.fromhex('b901000000')                        # mov ecx,1
    for off in (0x08, 0x10, 0x18, 0x20, 0x28, 0x30):        # zero stack slots (GC stack-map safety)
        c += bytes.fromhex('48894424') + bytes([off])
    call_at = len(c); c += b'\xe8\0\0\0\0'                  # call runtime.concatstring2
    ret = len(c); c += bytes.fromhex('c9c3')                # leave; ret
    for p in (4, 19, 25, 37):
        assert 0 <= ret - (p + 2) < 128; c[p + 1] = ret - (p + 2)
    assert 0 <= build - 33 < 128; c[31 + 1] = build - 33
    c[lea_at + 3:lea_at + 7] = struct.pack('<i', TILDE - (A + lea_at + 7))
    c[call_at + 1:call_at + 5] = struct.pack('<i', CS2 - (A + call_at + 5))
    assert A + len(c) <= END
    return bytes(c)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.expanduser('~/.local/bin/agy'))
    ap.add_argument('--dst')
    a = ap.parse_args()
    d = bytearray(open(a.src, 'rb').read())
    if BUILD not in d:
        sys.exit('refused: not agy build %s (agy was updated); nothing changed' % BUILD.decode())
    if d[FUNC:FUNC + 4] != bytes.fromhex('493b6610') or d[END:END + 5] != bytes.fromhex('4889442408') \
            or d[A:A + 5] != bytes.fromhex('48895c2450') or d[TILDE:TILDE + 1] != b'~':
        sys.exit('refused: original bytes differ (already patched or other build); nothing changed')
    code = build_code()
    d[A:A + len(code)] = code
    d[A + len(code):END] = b'\xcc' * (END - A - len(code))
    in_place = a.dst is None
    dst = a.src if in_place else a.dst
    if in_place:
        shutil.copy2(a.src, a.src + '.orig')
    tmp = dst + '.new'
    open(tmp, 'wb').write(d)
    os.chmod(tmp, 0o755)
    os.replace(tmp, dst)
    print('patched %s (%d code bytes)%s' % (dst, len(code), '; original kept as ' + a.src + '.orig' if in_place else ''))


main()
