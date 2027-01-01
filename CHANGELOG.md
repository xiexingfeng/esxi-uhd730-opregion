# Changelog / 变更记录

## v1.1.0 — 2027-01-01

- Added the hardware-tested A6 audio power-well preparation for the specific Alder Lake-S UHD 730 + 7AD0 HDA platform. Guard mismatch skips safely; bounded attempts restore temporary PCI MSE and fail closed if rollback cannot be verified.
- Preserved the original 8 KiB OP10/VBT and stock signed Intel graphics driver. Real ISO boot restored `8086:2815`, HDMI playback endpoint and audible output; no forced frequency write was required on the successful boot.
- Rebuilt x64 UEFI El Torito ISO and 64 MiB GPT/FAT32 ESXi `vmfs` VMDK with the identical hardware-tested EFI. Updated checksums and all user/build/design/recovery docs. VMDK structure/EFI extraction validated, new VMDK physical boot not yet tested.
- 新增 OPA6 只读验证工具、音频初始化与回退模拟用例。A6 成功实测仅限已列出的硬件；未验证长期稳定性、多次冷/热启动、睡眠及其他平台。保留 v1.0.0 显示回退版本。

## v1.0.0 — 2027-01-01

- Initial OpRegion10 P2V release: synthetic Intel OpRegion and VBT; guarded ACPI NVS allocation and Windows Boot Manager chainload.
- ISO and VMDK verified for stock signed Intel 5592 display driver, HDMI 1080p60, D3D11 and QSV. HDMI audio was not restored by that version.
