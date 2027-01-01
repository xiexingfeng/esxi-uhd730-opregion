from pathlib import Path
from profile import make_profile
import ctypes as c
import hashlib
import sys
import struct

p = Path.cwd()
if sys.argv[1:] == ["--mock"]:
    data = (p / "mock.bin").read_bytes()
    print("MOCK ONLY")
else:
    get = c.windll.kernel32.GetSystemFirmwareTable
    a = (int.from_bytes(b"ACPI", "big"), int.from_bytes(b"OP10", "little"))
    size = get(*a, None, 0)
    if size != 8232:
        sys.exit("STOP: OP10 absent or unexpected length " + str(size))
    b = c.create_string_buffer(size)
    if get(*a, b, size) != size:
        sys.exit("STOP: read failed")
    data = b.raw


orig = make_profile()
x = data[40:]
digest = hashlib.sha256(x).hexdigest()
if not (
    len(data) == 8232
    and data[:4] == b"OP10"
    and sum(data) % 256 == 0
    and data[36:40] == bytes.fromhex("18504d65")
    and x == orig
    and digest == "7840ad17679039cf2a846cbfe6890e3c5020615752d60a71b3cd1c6dd53d801b"
    and x[:16] == b"IntelGraphicsMem"
    and x[1024:1028] == b"$VBT"
    and sum(x[1024 : 1024 + 5893]) % 256 == 0
    and x[1072:1088] == b"BIOS_DATA_BLOCK "
    and struct.unpack_from("<H", x, 1088)[0] == 217
):
    sys.exit("STOP: snapshot differs")

print("PASS pre-StartImage snapshot", digest)
