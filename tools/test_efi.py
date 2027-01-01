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
    cmd=0; bios=0; freq=0x8010 if mode in ("nominal_clock","nominal_real") else 0; writes=[]; handoff=[]; reports=[]; stalls=0
    allocated = []
    started = []

    def hook(u, pc, size, data):
        nonlocal cmd,bios,freq,stalls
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
            if not allocated:w(ls+8,3);w(ls+16,4)
            w(d, 1 if allocated or mode=="no_hda" else 3 if mode=="dup_hda" else 2)
            w(q(sp + 40), ls)
        elif k == 2:
            if a == 2:
                w(c, 0x120000)
                u.mem_write(0x120000, bytes.fromhex("040104007fff0400"))
            else:
                w(c,io if a==1 else io+512)
        elif k == 3:
            assert b == 2 and d == 1
            if a==io+512 or c in (4,16,20,52,64,68) or (allocated and c in (0,44,8)):
                vals={0:device if a==io else 0x7ad08086,44:0x46921849 if a==io else 0x18971849,8:12 if a==io else 17,4:0x100000|(cmd if a==io else 0),16:0xee000004 if a==io else 0xed100004,20:0,52:64,64:1,68:0 if a==io else 8}
                if mode=="d3":vals[68]=3
                if mode=="wrongbar":vals[16]=0xf0000004
                if mode=="busy":vals[4]|=4
                u.mem_write(q(sp+40),pack("<I",vals[c]));u.reg_write(UC_X86_REG_RAX,0);return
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
            assert a==0x1234 and mode in ("ok","no_hda","dup_hda","d3","wrongbar","busy","bad_fuse","preexisting","mse_fail","timeout","write_fail","clock_fail","clock_nonzero","publish_fail","read_fail","nominal_clock","nominal_real")
            handoff.append((cmd,bios,freq))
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
            if data[:4]==b"OPA6":
                assert c==96 and sum(data)%256==0
                status,stage,reason,cb,ca,bb,db,fb,dc,ba,da,fa,fc,fa2,rb=unpack_from("<15I",data,36)
                if mode=="publish_fail" and status==2:u.reg_write(UC_X86_REG_RAX,1);return
                reports.append((status,reason,rb))
                if mode=="ok":assert (status,stage,ba,da,fa2,ca)==(2,8,0x2a,0x15,0x8010,0);Path("opa6.bin").write_bytes(data)
                u.reg_write(UC_X86_REG_RAX,0);return
            assert c == 8232 and data[:4] == b"OP10" and sum(data) % 256 == 0
            assert data[40:] == u.mem_read(0x654D5018, 8192)
            Path("mock.bin").write_bytes(data)
        else:
            if k==15: # mem read
                assert a==io and cmd==2 and b==2 and c==0 and q(sp+40)==1
                if mode=="read_fail":u.reg_write(UC_X86_REG_RAX,1);return
                state=(bios>>1)&0x15
                if mode=="timeout":state&=~4
                fuse=0x88000000|sum((1<<(26-i)) for i in range(3) if state&(1<<(i*2)))
                vals={0x45400:(bios|state if mode=="nominal_real" else bios),0x45404:state,0x42000:fuse,0x45504:0,0x45408:0,0x4540c:0,0x65900:freq,0x48414:0}
                if mode=="bad_fuse":vals[0x42000]=0
                if mode=="preexisting":vals[0x45408]=2
                if mode=="clock_nonzero" and not writes.count((0x65900,0)):vals[0x65900]=0x9010
                u.mem_write(q(sp+48),pack("<I",vals[d]));u.reg_write(UC_X86_REG_RAX,0);return
            if k==16: # PCI write command
                assert a==io and b==1 and c==4 and d==1
                value=int.from_bytes(u.mem_read(q(sp+40),2),"little");assert value in (0,2)
                if mode=="mse_fail" and value==2:pass
                elif mode=="mse_stuck" and value==0:pass
                else:cmd=value
                u.reg_write(UC_X86_REG_RAX,0);return
            if k==17: # GPU MMIO write only the two approved registers
                assert a==io and cmd==2 and b==2 and c==0 and q(sp+40)==1 and d in (0x45400,0x65900)
                value=int.from_bytes(u.mem_read(q(sp+48),4),"little")
                writes.append((d,value))
                if d==0x45400:
                    assert value in ((0,2,11,47) if mode=="nominal_real" else (0,2,10,42))
                    if mode=="write_fail" and value==10:u.reg_write(UC_X86_REG_RAX,1);return
                    if mode=="rollback_fail" and value in (0,2,10) and freq==0x8010:u.reg_write(UC_X86_REG_RAX,1);return
                    bios=value&0xaaaaaaaa
                else:
                    assert bios==42 and value in (0,0x8010)
                    if mode=="clock_fail" and value==0x8010:u.reg_write(UC_X86_REG_RAX,1);return
                    if mode=="rollback_fail" and value==0:u.reg_write(UC_X86_REG_RAX,1);return
                    freq=value
                    if mode=="rollback_fail" and value==0x8010:u.reg_write(UC_X86_REG_RAX,1);return
                u.reg_write(UC_X86_REG_RAX,0);return
            if k==18:assert a==10;stalls+=1;u.reg_write(UC_X86_REG_RAX,0);return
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
            0x130000,io+16,io+56,io+24,bs+248,
        ]
    ):
        w(slot, 0x110000 + k)
        u.mem_write(0x110000 + k, b"\xc3")
    u.hook_add(UC_HOOK_CODE, hook, begin=0x110000, end=0x110012)
    for i in (16,24,48,56,112):w(io+512+i,q(io+i))
    sp = 0x1FF008
    w(sp, 0x180000)
    u.reg_write(UC_X86_REG_RSP, sp)
    u.reg_write(UC_X86_REG_RDX, st)
    u.emu_start(base + at("I", pe + 40), 0x180000, count=3000000)
    if mode=="ok":assert handoff==[(0,42,0x8010)] and writes==[(0x45400,2),(0x45400,10),(0x45400,42),(0x65900,0x8010)]
    elif mode=="nominal_clock":assert handoff==[(0,42,0x8010)] and writes==[(0x45400,2),(0x45400,10),(0x45400,42)]
    elif mode=="nominal_real":assert handoff==[(0,42,0x8010)] and writes==[(0x45400,2),(0x45400,11),(0x45400,47)] and reports==[(2,12,0)]
    elif mode=="mse_stuck":assert not handoff and cmd==2
    elif mode=="rollback_fail":assert not handoff
    elif handoff:assert handoff==[(0,0,0)],(mode,handoff)
    if mode=="timeout":assert stalls==100 and reports==[(3,6,1)]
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
    ("ok","Windows returned"),("no_hda","Windows returned"),("dup_hda","Windows returned"),("d3","Windows returned"),("wrongbar","Windows returned"),("busy","Windows returned"),("bad_fuse","Windows returned"),("preexisting","Windows returned"),("mse_fail","Windows returned"),("timeout","Windows returned"),("write_fail","Windows returned"),("clock_fail","Windows returned"),("clock_nonzero","Windows returned"),("publish_fail","Windows returned"),("read_fail","Windows returned"),("mse_stuck","A6 rollback failed"),("rollback_fail","A6 rollback failed"),("nominal_clock","Windows returned"),("nominal_real","Windows returned"),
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
