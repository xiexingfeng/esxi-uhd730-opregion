"""Build and exercise both boot media in an isolated output directory."""

import os
import sys
import subprocess
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
from tools.profile import make_profile

root = Path(__file__).resolve().parent
os.chdir(root)
if not __debug__:
    raise RuntimeError("Checks require Python without -O")
out = root / "build"
out.mkdir(exist_ok=True)


def run(*args):
    subprocess.run(args, check=True, cwd=out)


zig = os.getenv("ZIG", "zig")
data = make_profile()
(out / "opregion.bin").write_bytes(data)
(out / "profile.inc").write_text(",".join(map(str, data)), encoding="ascii")
run(
    zig,
    "cc",
    "-target",
    "x86_64-windows-gnu",
    "-ffreestanding",
    "-fshort-wchar",
    "-fno-stack-protector",
    "-mno-red-zone",
    "-nostdlib",
    "-Oz",
    "-I.",
    "-c",
    "../src/p2v.c",
    "-o",
    "p2v.obj",
)
run(
    zig,
    "lld-link",
    "/subsystem:efi_application",
    "/entry:efi_main",
    "/nodefaultlib",
    "/machine:x64",
    "/timestamp:0",  # Preserve the hardware-tested A6 PE timestamp.
    "/out:BOOTX64.EFI",
    "p2v.obj",
)
for script in ("test_efi", "make_iso", "make_disk"):
    run(sys.executable, "../tools/" + script + ".py")
run(sys.executable, "../tools/verify.py", "--mock")
run(sys.executable, "../tools/verify_audio.py", "--mock")
for kind, files in [
    ("ISO", ["OpRegion10-P2V.iso"]),
    ("VMDK", ["ESXi-P2V/OP10V.vmdk", "ESXi-P2V/OP10V-flat.vmdk"]),
]:
    file = out / f"OpRegion10-P2V-{kind}.zip"
    with ZipFile(file, "w", ZIP_DEFLATED) as z:
        for f in files + ["LICENSE", "README.md", "docs/RECOVERY.md", "docs/DESIGN.md", "docs/EN.md", "docs/BUILD.md", "docs/AUDIO.md", "CHANGELOG.md"]:
            path = (out if f in files else root) / f
            z.write(path, path.name if f in files else f)
    with ZipFile(file) as z:
        assert z.testzip() is None
run(sys.executable, "../tools/verify_media.py")
(out / "SHA256SUMS.txt").write_text(
    "".join(
        sha256(f.read_bytes()).hexdigest() + "  " + f.name + "\n"
        for f in sorted(out.glob("OpRegion10-P2V-*.zip"))
    )
)
print("PASS", out)
