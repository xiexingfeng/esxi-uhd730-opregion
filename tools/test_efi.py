"""Run the actual x64 EFI image against mocked UEFI protocols, not a physical GPU."""

from pathlib import Path
from struct import pack, unpack_from
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_R8,
    UC_X86_REG_R9,
    UC_X86_REG_RAX,
    UC_X86_REG_RCX,
    UC_X86_REG_RDX,
    UC_X86_REG_RIP,
    UC_X86_REG_RSP,
)

raw = Path("BOOTX64.EFI").read_bytes()


def at(fmt, p):
    return unpack_from("<" + fmt, raw, p)[0]


pe = at("I", 60)
base = at("Q", pe + 48)


def test(addr, typ, want, device=0x46928086):
    u = Uc(UC_ARCH_X86, UC_MODE_64)
    u.mem_map(base, 0x100000)
    u.mem_map(0x100000, 0x100000)
    for i in range(at("H", pe + 6)):
        h = pe + 24 + at("H", pe + 20) + i * 40
        start = at("I", h + 20)
        u.mem_write(base + at("I", h + 12), raw[start : start + at("I", h + 16)])

    def w(a, v):
        u.mem_write(a, pack("<Q", v))

    def q(a):
        return unpack_from("<Q", u.mem_read(a, 8))[0]

    st, bs, con, io, ls, inp = range(0x101000, 0x107000, 4096)
    w(st + 96, bs)
    w(st + 64, con)
    w(st + 48, inp)
    w(ls, 1)
    out = []
    calls = []
    allocated = []
    started = []

    def hook(u, pc, size, data):
        k = pc - 0x110000
        a, b, c, d = [
            u.reg_read(i)
            for i in [UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9]
        ]
        sp = u.reg_read(UC_X86_REG_RSP)
        assert sp % 16 == 8
        if k == 0:
            while u.mem_read(b, 2) != b"\0\0":
                out.append(chr(u.mem_read(b, 1)[0]))
                b += 2
        elif k == 1:
            if allocated:
                assert u.mem_read(b, 4).hex() == "225b4e96"
                w(ls, 2)
            else:
                assert (
                    a == 2
                    and u.mem_read(b, 16).hex() == "00b2f54cb868a54c9eecb23e3f50029a"
                )
            w(d, 1)
            w(q(sp + 40), ls)
        elif k == 2:
            if a == 2:
                w(c, 0x120000)
                u.mem_write(0x120000, bytes.fromhex("040104007fff0400"))
            else:
                w(c, io)
        elif k == 3:
            assert b == 2 and d == 1
            calls.append(c)
            u.mem_write(
                q(sp + 40), pack("<I", {0: device, 44: 0x46921849, 8: 12, 252: addr}[c])
            )
        elif k == 4:
            for x, v in zip([b, c, d, q(sp + 40)], [0, 34, 4, 0]):
                w(x, v)
        elif k == 5:
            w(a, 144)
            w(d, 48)
            for i in range(3):
                u.mem_write(
                    b + i * 48,
                    pack(
                        "<QQQQQ",
                        10 if allocated and mode != "bad" else typ[i],
                        0x654D5000 + 4096 * i,
                        0,
                        1,
                        0,
                    ),
                )
        elif k == 6:
            assert a == ls
        elif k == 7:
            w(c, 0)
        elif k == 8:
            u.mem_write(b, pack("<HH", 0, 13))
        elif k == 9:
            assert (a, b, c, q(d)) == (2, 10, 3, 0x654D5000)
            if fail:
                u.reg_write(UC_X86_REG_RAX, 0x800000000000000E)
                return
            allocated.append(1)
            u.mem_map(0x654D5000, 12288)
        elif k == 10:
            assert a == 0x654D5000 and b == 3 and not any(u.mem_read(a, 12288))
            u.mem_unmap(a, 12288)
        elif k == 11:
            name = "\\EFI\\Microsoft\\Boot\\bootmgfw.efi\0".encode("utf-16le")
            assert u.mem_read(c + 8, len(name)) == name
            w(q(sp + 48), 0x1234)
            if mode == "missing":
                u.reg_write(UC_X86_REG_RAX, 0x800000000000000E)
                return
            if mode == "changed":
                u.mem_write(0x654D5018, b"X")
        elif k == 12:
            assert a == 0x1234 and mode == "ok"
            assert u.mem_read(0x654D5018, 8192) == Path("opregion.bin").read_bytes()
            started.append(1)
        elif k == 13:
            if mode == "noacpi":
                u.reg_write(UC_X86_REG_RAX, 1)
                return
            w(c, 0x130000)
            w(0x130000, 0x11000E)
        elif k == 14:
            data = u.mem_read(b, c)
            assert c == 8232 and data[:4] == b"OP10" and sum(data) % 256 == 0
            assert data[40:] == u.mem_read(0x654D5018, 8192)
            Path("mock.bin").write_bytes(data)
        else:
            raise AssertionError(k)
        u.reg_write(UC_X86_REG_RAX, 0)

    for k, slot in enumerate(
        [
            con + 8,
            bs + 312,
            bs + 152,
            io + 48,
            io + 112,
            bs + 56,
            bs + 72,
            bs + 96,
            inp + 8,
            bs + 40,
            bs + 48,
            bs + 200,
            bs + 208,
            bs + 320,
            0x130000,
        ]
    ):
        w(slot, 0x110000 + k)
        u.mem_write(0x110000 + k, b"\xc3")
    u.hook_add(UC_HOOK_CODE, hook, begin=0x110000, end=0x11000E)
    sp = 0x1FF008
    w(sp, 0x180000)
    u.reg_write(UC_X86_REG_RSP, sp)
    u.reg_write(UC_X86_REG_RDX, st)
    u.emu_start(base + at("I", pe + 40), 0x180000, count=3000000)
    text = "".join(out)
    assert u.reg_read(UC_X86_REG_RIP) == 0x180000 and want in text, text
    assert calls in (
        [0, 44, 8, 252, 252],
        ([0, 44, 8, 252] if device == 0x46928086 else [0]),
    )
    print("PASS", hex(addr), typ, want)
    if addr == 0x654D5018 and typ == [7] * 3:
        print(text.strip())


fail = False
for mode, msg in [
    ("ok", "Windows returned"),
    ("noacpi", "REPORT FAILED"),
    ("missing", "No loadable"),
    ("bad", "P2 FAIL"),
    ("changed", "NVS recheck failed"),
]:
    test(0x654D5018, [7] * 3, msg)
fail = True
test(0x654D5018, [7] * 3, "allocate failed")
test(0x654D5018, [7, 7, 4], "NOT ALL FREE")
test(0x654D5000, [7, 7, 4], "ALL CONVENTIONAL")
test(0x50000000, [7] * 3, "absent")
test(0, [7] * 3, "INVALID")
test(0xFFFFF000, [7] * 3, "INVALID")
test(0, [7] * 3, "NO UHD730", 0x40515AD)
