# OpRegion10 P2V · ESXi UHD 730 直通

[English](docs/EN.md) · [实现原理](docs/DESIGN.md) · [构建与测试](docs/BUILD.md) · [故障恢复](docs/RECOVERY.md)

在一台 ESXi 8 虚拟机上，Windows 能枚举直通的 UHD 730，但 Intel 显示驱动初始化失败，设备管理器报告代码 43。本项目提供一个独立的 x64 UEFI 启动程序，在 Windows 启动前为核显准备显示配置。实测使用未修改的 Intel 31.0.101.5592 驱动，实现 HDMI 1080p60 输出及 Quick Sync 硬件编解码。

**本版本只验证过一套硬件和内存布局。** 同为 UHD 730 也可能不兼容。不要在物理机或生产虚拟机上直接试用。先准备可恢复备份、备用控制台和磁盘加密恢复密钥。此前一次新虚拟机测试曾出现启动卡死，原因未确定。

## 下载

选一个 ZIP，解压后再上传到 ESXi。两种介质运行相同的 EFI 程序，均不含 Intel 驱动。首次建议试 ISO。

| 介质 | 文件 | 用途 |
|---|---|---|
| 光盘 | [OpRegion10-P2V-ISO.zip](https://github.com/xiexingfeng/esxi-uhd730-opregion/releases/download/v1.0.0/OpRegion10-P2V-ISO.zip) | 可快速断开，方便验证 |
| 虚拟硬盘 | [OpRegion10-P2V-VMDK.zip](https://github.com/xiexingfeng/esxi-uhd730-opregion/releases/download/v1.0.0/OpRegion10-P2V-VMDK.zip) | 附加 64 MiB 启动盘，保留虚拟光驱给其他用途 |

下载后用 PowerShell 运行 `Get-FileHash .\OpRegion10-P2V-*.zip`，对照 [SHA256SUMS.txt](https://github.com/xiexingfeng/esxi-uhd730-opregion/blob/v1.0.0/dist/SHA256SUMS.txt)。

## CPU 适用范围

**目前仅在 Core i3-12100T 平台实测通过。** 下列第 12 代桌面处理器均配备 UHD 730，型号链接指向 Intel 官方规格。P2V 按直通核显的 PCI 标识和内存布局判断能否加载，CPU 型号相同也不能保证兼容。

| CPU 型号 | Intel 列出的核显设备 ID | v1.0.0 验证情况 |
|---|---|---|
| [Core i3-12100T](https://www.intel.com/content/www/us/en/products/sku/223097/intel-core-i312100t-processor-12m-cache-up-to-4-10-ghz/specifications.html) | `0x4692` | **已实测**，仅限下表所列配置 |
| [Core i3-12100](https://www.intel.com/content/www/us/en/products/sku/134584/intel-core-i312100-processor-12m-cache-up-to-4-30-ghz/specifications.html) | `0x4692` | 未实测，需核对下表全部条件 |
| [Core i3-12300](https://www.intel.com/content/www/us/en/products/sku/223095/intel-core-i312300-processor-12m-cache-up-to-4-40-ghz/specifications.html) | `0x4692` | 未实测，需核对下表全部条件 |
| [Core i3-12300T](https://www.intel.com/content/www/us/en/products/sku/223096/intel-core-i312300t-processor-12m-cache-up-to-4-20-ghz/specifications.html) | `0x4692` | 未实测，需核对下表全部条件 |
| [Core i5-12400T](https://www.intel.com/content/www/us/en/products/sku/223094/intel-core-i512400t-processor-18m-cache-up-to-4-20-ghz/specifications.html) | `0x4692` | 未实测，需核对下表全部条件 |
| [Core i5-12400](https://www.intel.com/content/www/us/en/products/sku/134586/intel-core-i512400-processor-18m-cache-up-to-4-40-ghz/specifications.html) | `0x4692` 或 `0x4682` | 未实测，仅 `0x4692` 可继续核对，`0x4682` 不支持 |

在虚拟机的 Linux 中运行 `lspci -nn | grep -Ei 'VGA|3D|Display'`，查看 Intel 核显所在行。只有出现 `[8086:4692]` 才继续核对下表。Windows 用户可在设备管理器中打开核显的“属性 → 详细信息 → 硬件 ID”，检查是否包含 `VEN_8086&DEV_4692`。

## 先核对适用条件

| 项目 | 实测配置或要求 |
|---|---|
| 宿主机 | ESXi 8，直通已正常配置。核显只分配给一台运行中的虚拟机 |
| 核显 | Alder Lake-S GT1，PCI `8086:4692`，子系统 `1849:4692`，修订 `0C` |
| 固件 | 来宾 x64 EFI。启动程序未签名，要求来宾 Secure Boot 关闭。不要改宿主机安全设置 |
| 内存 | 实测 16 GiB，按直通要求预留。PCI 配置偏移 0xFC 的值必须是 `0x654D5018`，对应三页必须都空闲 |
| Windows | 已有可用的 GPT/UEFI Windows 11 x64 系统盘，实测 Build 22621。只接一块包含 Windows 引导的盘 |
| 显示 | 保留 VMware SVGA 和 ESXi 控制台。实测主板 HDMI 输出。DP、内屏、多台显示器及其他主板未验证 |

ASLS 可在同一台测试虚拟机的 Linux 中用 `lspci -nn` 找到核显，再用 `sudo setpci -s <核显地址> FC.L` 只读检查。也可以直接看 P2V 屏幕上的 ASLS。不要照抄别人的 PCI 插槽号或尝试强行写地址。

## 部署步骤

1. 先用正常的 Windows 安装介质完成系统安装。确认无 P2V 时也能从 VMware 控制台进入 Windows。保存备份。虚拟机关机后再分配直通核显，接好 HDMI，打开显示器。保留 VMware SVGA。
2. **ISO 方式**：上传解压后的 ISO 到数据存储，编辑虚拟 CD/DVD，选择该 ISO 并勾选启动时连接。每次启动都需要它。
3. **VMDK 方式**：将 `OP10V.vmdk` 和 `OP10V-flat.vmdk` 上传到同一个新目录，保留文件名。编辑虚拟机，添加现有硬盘，选择小的 `OP10V.vmdk` 描述文件。不要替换 Windows 盘，不要选择 flat 文件。每台虚拟机单独复制，断开 P2V ISO。
4. 在虚拟机引导选项中选择下次启动进入 EFI 设置。从控制台手动选择目标光驱或新增硬盘。若固件支持从文件启动，硬盘上的路径为 `\EFI\BOOT\BOOTX64.EFI`。成功后把该介质排在 Windows Boot Manager 前面，保留原启动项作为回退。菜单因 ESXi 和虚拟硬件版本而异。
5. 观察以下两条消息。成功后程序会自动启动 Windows，无需在 Windows 中运行补丁。若返回 EFI 菜单，先看[恢复指南](docs/RECOVERY.md)。

```text
P2 PASS: 3 NVS pages + 8192 bytes retained
P2V OP10 SNAPSHOT OK / 8192 VERIFIED - starting Windows
```

6. 如果还没装核显驱动，请从 Intel 或设备厂商取得合适的原厂驱动并正常安装。无需 Windows 测试签名或自签名证书。重启仍要经过 P2V。不要和旧版 OpRegion9 修改驱动混用。

## 验证结果与边界

- 设备管理器应显示 Intel UHD Graphics 730，问题码为 0。用本地控制台选择扩展桌面并验证物理 HDMI，远程桌面会改变活动桌面。
- 可选检查：装有 Python 3 的 Windows 在源码目录运行 `python tools/verify.py`。它读取本次 EFI 提交的 ACPI 快照，不安装驱动。
- ISO 和 VMDK 在同一平台分别验证。断开 ISO 后，VMDK 完整冷启动时 Windows 内核代码完整性开启、测试签名关闭，实际加载了微软签名的 Intel 驱动。D3D11 三色回读、5 秒计算测试和 120 帧 H.264 解码转 HEVC 编码通过，解码错误为 0。未验证所有 Windows 更新、睡眠恢复或长期稳定性。
- 来宾 Secure Boot 与 Windows 测试签名是两个独立设置。若必须保留来宾 Secure Boot，请不要部署当前构建。此程序在操作系统之前执行，请仅使用可信来源并核验文件。

本项目由社区独立开发，与 Intel、VMware 或 Microsoft 无隶属关系。[MIT 许可证](LICENSE)仅覆盖本项目代码与文档，第三方软件按各自许可提供。
