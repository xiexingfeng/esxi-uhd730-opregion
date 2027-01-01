from pathlib import Path
from struct import pack_into as put, unpack_from
from uuid import uuid4, UUID
from zlib import crc32

p = Path("ESXi-P2V")
p.mkdir(exist_ok=True)
efi = Path("BOOTX64.EFI").read_bytes()
n = 131072
start = 2048
size = 126976
b = bytearray(n * 512)
put("<B3sB3sII", b, 446, 0, b"\0\2\0", 238, b"\xff" * 3, 1, n - 1)
b[510:512] = b"\x55\xaa"
a = bytearray(16384)
put(
    "<16s16sQQQ72s",
    a,
    0,
    UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b").bytes_le,
    uuid4().bytes_le,
    start,
    start + size - 1,
    0,
    "OpRegion10".encode("utf-16le"),
)
uid = uuid4().bytes_le
for header_lba, r, t in [(1, n - 1, 2), (n - 1, 1, n - 33)]:
    b[t * 512 : t * 512 + len(a)] = a
    i = header_lba * 512
    put(
        "<8sIIIIQQQQ16sQIII",
        b,
        i,
        b"EFI PART",
        65536,
        92,
        0,
        0,
        header_lba,
        r,
        34,
        n - 34,
        uid,
        t,
        128,
        128,
        crc32(a),
    )
    put("<I", b, i + 16, crc32(b[i : i + 92]))
v = memoryview(b)[start * 512 : (start + size) * 512]
v[:11] = b"\xeb\x58\x90MSWIN4.1"
put(
    "<HBHBHHBHHHIIIHHIHH",
    v,
    11,
    512,
    1,
    32,
    2,
    0,
    0,
    248,
    0,
    63,
    255,
    start,
    size,
    1024,
    0,
    0,
    2,
    1,
    6,
)
put("<BBBI11s8s", v, 64, 128, 0, 41, 0x10AA22, b"OPREGION10 ", b"FAT32   ")
v[510:512] = b"\x55\xaa"
put("<I", v, 512, 0x41615252)
put("<III", v, 996, 0x61417272, 0xFFFFFFFF, 0xFFFFFFFF)
put("<I", v, 1020, 0xAA550000)
v[3072:4096] = v[:1024]
last = 4 + (len(efi) + 511) // 512
for f in [32, 1056]:
    for c in range(last + 1):
        put(
            "<I",
            v,
            f * 512 + 4 * c,
            0xFFFFFF8 if c == 0 else 0xFFFFFFF if c <= 4 or c == last else c + 1,
        )


def off(c):
    return (2080 + c - 2) * 512


def entry(c, j, name, k, attr=16, s=0):
    put(
        "<11sB10xHHHI",
        v,
        off(c) + 32 * j,
        name.ljust(11).encode(),
        attr,
        0,
        0x5C21,
        k,
        s,
    )


entry(2, 0, "OPREGION10", 0, 8)
entry(2, 1, "EFI", 3)
for c, parent in [(3, 0), (4, 3)]:
    entry(c, 0, ".", c)
    entry(c, 1, "..", parent)
entry(3, 2, "BOOT", 4)
entry(4, 2, "BOOTX64 EFI", 5, 32, len(efi))
v[off(5) : off(5) + len(efi)] = efi
(p / "OP10V-flat.vmdk").write_bytes(b)
(p / "OP10V.vmdk").write_text(
    """# Disk DescriptorFile
version=1
encoding="UTF-8"
CID=7ac93105
parentCID=ffffffff
createType="vmfs"

# Extent description
RW 131072 VMFS "OP10V-flat.vmdk"

# The Disk Data Base
#DDB
ddb.adapterType = "lsilogic"
ddb.geometry.cylinders = "8"
ddb.geometry.heads = "255"
ddb.geometry.sectors = "63"
""",
    encoding="ascii",
)
for header_lba in [1, n - 1]:
    h = b[header_lba * 512 : header_lba * 512 + 92]
    x = unpack_from("<I", h, 16)[0]
    h[16:20] = bytes(4)
    assert crc32(h) == x
    t = unpack_from("<Q", h, 72)[0] * 512
    assert crc32(b[t : t + 16384]) == unpack_from("<I", h, 88)[0]
