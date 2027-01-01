# HDMI 音频恢复（v1.1.0 / A6）

[首页](../README.md) · [English guide](EN.md) · [Build](BUILD.md) · [Recovery](RECOVERY.md)

## 适用范围与实测

同一台 ESXi 8 Windows 11 x64 虚拟机，Core i3-12100T、ASRock H670M-ITX/ax，UHD 730 `8086:4692` / `1849:4692` / rev `0C`，同时直通 Intel HDA `8086:7AD0` / `1849:1897` / rev `11`。两块 PCI BAR0 的低 DWORD 分别为 `0xEE000004`、`0xED100004`，高 DWORD 为 0；PCI Command 为 0、设备 D0。仍需原项目的 ASLS 及 ACPI NVS 三页检查。没有 HDA 或不同硬件/初始状态时不强行启用音频。虚拟机来宾 Secure Boot 要关闭，Windows 测试签名无须开启；保留 VMware SVGA 和恢复密钥。不要用于物理机。

| 对照 | 实际观察 |
|---|---|
| 原 v1.0.0、Windows | HDMI 显示正常，HDA 仅 Realtek，Intel 地址2两次探测各约0.5秒无响应，图形共享电源接口注册成功 |
| Ubuntu，同一宿主硬件 | i915 + snd_hda_intel 枚举 Intel `8086:2815` 地址2，HDMI 可播放 |
| A5，预启动关闭 HDA 时钟门控一位 | 回读 `0xFB09FF → 0xFB09BF`，Windows 仍未枚举 HDMI codec |
| A6，准备 PW1/2/3 | 预启动 BIOS 请求掩码 `0x2A`，实际读回含状态位 `0x3F`，Driver 状态 `0x15`，fuse `0x88000000 → 0x8F000000`；时钟 `0x8010 → 0x8010`，未写时钟 |
| A6，Windows 2027-01-01 | Intel `8086:2815` SGPC 及子功能、HDMI 端点正常，原厂 5592 显卡驱动和签名 Display Audio 驱动正常；实际播放三秒 48 kHz 双声道测试音，操作者确认听到 |

**结论边界：** 原厂显示驱动的运行态音频对象缓存曾为 0，且平台条件未进入标称频率初始化分支；A6 先让电源井准备完成，硬件频率即可读到标称值，Windows 正常枚举并播放。证据支持固件交接前的音频供电/时钟初始化不足，并不证明所有 Intel 平台或 BIOS 有相同成因。无需改原合成 VBT、Windows 核显驱动、安全配置，也不直接修改 codec wake 或 pin buffer。实测 A6 未执行频率写入。仅首次成功的 ISO 启动得到物理听音证明；同一 EFI 的新版 VMDK 结构和内容验证通过，独立实机引导、多次冷/热重启、睡眠、拔插和跨平台仍待验证。

## 实现与门禁

源码 [src/audio_init.inc](../src/audio_init.inc) 只在原 OP10 核验、Windows Boot Manager 加载且两个 PCI 设备严格匹配时尝试。临时启用核显 MSE（不启用总线主控），要求各 power request 初态与本机一致；仅在 BIOS 请求允许时依次准备 PW1、PW2、PW3，逐级等待状态与 fuse 掩码（每井最大 1 ms）。检查全部井就绪后，已有 `0x8010` 就保留；只有频率读取为 0 时才写 `0x8010` 并回读。保留 BIOS 请求至 Windows 接手，恢复原 PCI Command。Windows 可能自行改变请求，额外用电及休眠行为未作长期测量。

错误路径先恢复频率，再逆序撤销已经尝试的请求。子井无法恢复时不撤父井，无法确认恢复时绝不链式启动；关机、移除新介质，恢复 v1.0.0 P2V 或正常 Windows Boot Manager。如果 Windows 启动器异常返回，不猜测其已经修改的寄存器，提示关闭 VM。原盘不覆盖，不改主机设置。

## 检查

进入 Windows 后运行 `python tools/verify.py` 检查 OP10 原数据，`python tools/verify_audio.py` 读取本次 OPA6。`CLOCK_VERIFIED_HANDOFF` 代表预启动时钟/电源井条件通过，不等于 Windows 枚举或实际播放通过；`SKIPPED` 代表未执行，`FAILED_RESTORED` 代表尝试失败但撤回。然后检查设备管理器 Intel Display Audio 与 HDMI 输出，并实际播放。`A6 rollback failed` 时不要继续引导，使用独立 ESXi 控制台恢复。

## English summary

Version 1.1.0 adds a strictly guarded, optional pre-OS audio power-well initialization on the above tested hardware. The prior Windows setup detected HDA but not Intel display codec address 2; the stock driver's cached audio frequency was zero. The A6 EFI requested PW1/2/3 through the BIOS request register, checked status/fuse bits, and restored PCI MSE before handing control to Windows. The real hardware returned the nominal clock `0x8010` after power-up, so no frequency write occurred. The original OpRegion data and unmodified signed Intel 31.0.101.5592 display driver were retained. The v1.1.0 ISO restored the actual `8086:2815` codec, HDMI endpoint and audible HDMI output. The VMDK has the identical tested EFI and structural validation, not an independent v1.1.0 physical boot test. See the compatibility table above. No proprietary driver, BIOS dump, memory dump, or user-instance identifiers are shipped. Test on a backed-up VM; do not use on bare metal. If guards fail safely, display-only boot may continue. Rollback failure stops chainloading; power off and revert to the original media.

## 参考 / References

- [Linux v6.8 power-well map (ADL-S)](https://github.com/torvalds/linux/blob/v6.8/drivers/gpu/drm/i915/display/intel_display_power_map.c)
- [Linux v6.8 power-well control and BIOS handover](https://github.com/torvalds/linux/blob/v6.8/drivers/gpu/drm/i915/display/intel_display_power_well.c)
- [Linux v6.8 audio power and frequency selection](https://github.com/torvalds/linux/blob/v6.8/drivers/gpu/drm/i915/display/intel_audio.c)
- [Linux v6.8 display registers](https://github.com/torvalds/linux/blob/v6.8/drivers/gpu/drm/i915/i915_reg.h)
- [UEFI PCI I/O protocol](https://github.com/tianocore/edk2/blob/master/MdePkg/Include/Protocol/PciIo.h)
