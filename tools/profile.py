"""Generate the synthetic, board-specific P2V profile without an Intel binary."""

from hashlib import sha256
from struct import pack_into

EXPECTED = "7840ad17679039cf2a846cbfe6890e3c5020615752d60a71b3cd1c6dd53d801b"


def make_profile():
    data = bytearray(8192)
    pack_into("<16sII", data, 0, b"IntelGraphicsMem", 8, 0x03000000)
    pack_into("<I", data, 88, 8)
    v = 0x400
    pack_into("<20sHH", data, v, b"$VBT ALD-S OP9", 217, 48)
    pack_into("<I", data, v + 28, 48)
    b = v + 48
    pack_into("<16sHH", data, b, b"BIOS_DATA_BLOCK ", 217, 22)
    pos = b + 22
    # Only block 2 has a populated payload. The others are experimental padding.
    sizes = {2: 44, 27: 896, 42: 1408, 46: 320, 57: 32}
    for block in (1, 2, 9, 12, 20, 27, 28, 40, 42, 43, 44, 46, 52, 53, 56, 57, 58):
        size = sizes.get(block, 256)
        pack_into("<BH", data, pos, block, size)
        if block == 2:
            data[pos + 7] = 39
            child = pos + 8
            pack_into("<H", data, child + 2, 0x10)  # External TMDS
            data[child + 16] = 1  # DVO
            data[child + 19] = 2  # DDC
        pos += 3 + size
    pack_into("<H", data, b + 20, pos - b)
    pack_into("<H", data, v + 24, pos - v)
    data[v + 26] = (-sum(data[v:pos])) & 255
    if sha256(data).hexdigest() != EXPECTED:
        raise ValueError("Profile mismatch")
    return bytes(data)
