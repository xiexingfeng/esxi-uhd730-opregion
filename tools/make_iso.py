from pathlib import Path
from struct import pack_into, unpack_from
from io import BytesIO
import pycdlib

p = Path.cwd()
efi = (p / "BOOTX64.EFI").read_bytes()
pe = unpack_from("<I", efi, 60)[0]
assert (
    efi[pe : pe + 6] == b"PE\0\0\x64\x86"
    and unpack_from("<H", efi, pe + 24 + 68)[0] == 10
)
img = bytearray(2880 * 512)
img[:11] = b"\xeb\x3c\x90OP20P2  "
pack_into("<HBHBHHBHHHII", img, 11, 512, 1, 1, 2, 224, 2880, 240, 9, 18, 2, 0, 0)
pack_into(
    "<BBBI11s8s", img, 36, 0, 0, 41, 0x109, "OP20P2".ljust(11).encode(), b"FAT12   "
)
img[510:512] = b"\x55\xaa"
fat = bytearray(4608)


def link(c, n):
    i = c * 3 // 2
    x = unpack_from("<H", fat, i)[0]
    pack_into("<H", fat, i, (x & 15) | (n << 4) if c & 1 else (x & 0xF000) | n)


link(0, 0xFF0)
for c in [1, 2, 3]:
    link(c, 4095)
end = 4 + (len(efi) + 511) // 512
assert end < 2849
for c in range(4, end):
    link(c, c + 1 if c + 1 < end else 4095)
img[512 : 19 * 512] = fat * 2


def entry(sector, i, name, cluster, length=0):
    pack_into(
        "<11sB10xHHHI",
        img,
        sector * 512 + i * 32,
        name.ljust(11).encode(),
        32 if length else 16,
        0,
        0x5C21,
        cluster,
        length,
    )


entry(19, 0, "EFI", 2)
for sec, parent in [(33, 0), (34, 2)]:
    entry(sec, 0, ".", sec - 31)
    entry(sec, 1, "..", parent)
entry(33, 2, "BOOT", 3)
entry(34, 2, "BOOTX64 EFI", 4, len(efi))
img[35 * 512 : 35 * 512 + len(efi)] = efi
iso = pycdlib.PyCdlib()
iso.new(vol_ident="OP20P2")
iso.add_fp(BytesIO(img), len(img), iso_path="/EFI.IMG;1")
iso.add_eltorito("/EFI.IMG;1", platform_id=0xEF, efi=True, boot_load_size=2880)
out = p / "OpRegion10-P2V.iso"
iso.write(str(out))
iso.close()
iso.open(str(out))
raw = BytesIO()
iso.get_file_from_iso_fp(raw, iso_path="/EFI.IMG;1")
assert raw.getvalue() == img
iso.close()
data = out.read_bytes()
cat = unpack_from("<I", data, 17 * 2048 + 71)[0] * 2048
assert data[cat + 1] == 239 and data[cat + 32] == 136
off = unpack_from("<I", data, cat + 40)[0] * 2048
assert data[off : off + len(img)] == img
print("PASS: x64 EFI, El Torito EF, extracted image and boot extent", len(data))
