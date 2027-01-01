# Intel UHD 730 iGPU passthrough on VMware ESXi 8 with Windows 11

[中文](../README.md) · [Design](DESIGN.md) · [Build](BUILD.md) · [Recovery](RECOVERY.md)

On our Core i3-12100T test system, Windows 11 detected the Intel UHD Graphics 730 after PCI passthrough, but Device Manager reported **Code 43**. Code 43 has many possible causes.

**OpRegion10 P2V** is a standalone x64 UEFI loader that supplies a synthetic 8 KiB Intel OpRegion and Video BIOS Table (VBT) before launching Windows Boot Manager. With either the ISO or VMDK boot image, the unmodified Intel 31.0.101.5592 driver loaded with Windows test signing off. We verified HDMI 1080p60, D3D11 and Intel Quick Sync Video (QSV) decoding and encoding.

**Compatibility is deliberately narrow.** ESXi 8, Windows 11 x64, 16 GiB guest RAM, PCI 8086:4692, subsystem 1849:4692, revision 0C, ASLS 0x654D5018. The loader requires three free pages starting at 0x654D5000. Other boards, ports, builds and resume paths are untested. A separate VM previously hung during boot. Use a disposable VM with a backup, VMware SVGA console and recovery keys. Do not run on bare metal. The loader is unsigned and requires guest Secure Boot off. Leave host security settings alone.

Only the Core i3-12100T configuration above was tested. See the [CPU list](../README.md#cpu-适用范围) for other untested models. The i5-12400 variant with GPU ID 0x4682 is unsupported.

## Install

1. Start with a working UEFI Windows installation and one Windows boot disk. Shut down the VM and configure IGD passthrough. Keep the virtual display. Connect HDMI.
2. Choose [ISO](https://github.com/xiexingfeng/esxi-uhd730-opregion/releases/download/v1.0.0/OpRegion10-P2V-ISO.zip) or [VMDK](https://github.com/xiexingfeng/esxi-uhd730-opregion/releases/download/v1.0.0/OpRegion10-P2V-VMDK.zip), verify the [ZIP digest](https://github.com/xiexingfeng/esxi-uhd730-opregion/blob/v1.0.0/dist/SHA256SUMS.txt) and extract. For ISO, connect the image at power on. For VMDK, upload both files together, attach OP10V.vmdk as an additional disk, and disconnect the ISO.
3. Select that medium in the guest EFI boot menu. Keep it first for subsequent boots. Look for P2V OP10 SNAPSHOT OK before Windows starts. The application allocates ACPI NVS and copies a synthetic VBT profile into guest memory on every boot. The OP10 diagnostic table contains a snapshot taken before handing control to Windows.
4. Install the stock Intel display driver separately if needed. No Windows patch or custom certificate is required. Check the physical monitor and Device Manager. Optionally run `python tools/verify.py` in the source tree.
5. To recover, power off, detach the added boot medium and select the original Windows Boot Manager. If boot hangs, first detach the passed-through GPU and associated audio from the VM configuration. Keep VMware SVGA and all original OS and data disks.

Build with Zig 0.13.0 and Python 3.12 using `python -m pip install -r requirements.txt` then `python build.py`. The build runs mocked UEFI tests. Boot media contain no proprietary graphics driver. MIT licensed. Independent project, unaffiliated with the vendors.
