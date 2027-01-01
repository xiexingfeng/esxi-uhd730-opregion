# VMware ESXi 8 核显直通 · Intel UHD 730 · Windows 11 代码 43 与 HDMI 音频修复

[English](docs/EN.md) · [实现原理](docs/DESIGN.md) · [构建与测试](docs/BUILD.md) · [故障恢复](docs/RECOVERY.md) · [HDMI 音频](docs/AUDIO.md) · [变更记录](CHANGELOG.md)

在我们的 i3-12100T 测试平台上，Windows 11 能识别通过 PCI 直通的 Intel UHD Graphics 730，但原厂驱动初始化失败，设备管理器显示 **代码 43（Code 43）**。

**OpRegion10 P2V** 是一个独立的 x64 UEFI 启动程序。它在 Windows 启动前为核显提供 Intel OpRegion 和显示配置表（VBT）。通过 ISO 或 VMDK 引导后，未修改的 Intel 31.0.101.5592 驱动成功加载，HDMI 1080p60 输出和 Intel Quick Sync Video（QSV）硬件编解码均通过 v1.0.0 测试。**v1.1.0 新增 HDMI 音频电源井预初始化，同一台华擎 H670M-ITX/ax、i3-12100T 实机已验证 Intel Display Audio 枚举和物理 HDMI 听音，仍使用原厂签名驱动。**

English guide — [Intel UHD 730 iGPU passthrough on VMware ESXi 8 with Windows 11](docs/EN.md)

**本版本只验证过一套硬件和内存布局。** 同为 UHD 730 也可能不兼容。不要在物理机或生产虚拟机上直接试用。先准备可恢复备份、备用控制台和磁盘加密恢复密钥。此前一次新虚拟机测试曾出现启动卡死，原因未确定。

## 下载

选一个 ZIP，解压后再上传到 ESXi。两种介质运行相同的 EFI 程序，均不含 Intel 驱动。首次建议试 ISO。

| 介质 | 文件 | 用途 |
|---|---|---|
| 光盘 | [OpRegion10-P2V-ISO.zip](https://github.com/xiexingfeng/esxi-uhd730-opregion/releases/download/v1.1.0/OpRegion10-P2V-ISO.zip) | 可快速断开，方便验证 |
| 虚拟硬盘 | [OpRegion10-P2V-VMDK.zip](https://github.com/xiexingfeng/esxi-uhd730-opregion/releases/download/v1.1.0/OpRegion10-P2V-VMDK.zip) | 附加 64 MiB 启动盘，保留虚拟光驱给其他用途 |

下载后用 PowerShell 运行 `Get-FileHash .\OpRegion10-P2V-*.zip`，对照 [SHA256SUMS.txt](https://github.com/xiexingfeng/esxi-uhd730-opregion/blob/v1.1.0/dist/SHA256SUMS.txt)。

## CPU 适用范围

**目前仅在 Core i3-12100T 平台实测通过。** 下列第 12 代桌面处理器均配备 UHD 730，型号链接指向 Intel 官方规格。P2V 按直通核显的 PCI 标识和内存布局判断能否加载，CPU 型号相同也不能保证兼容。

| CPU 型号 | Intel 列出的核显设备 ID | 硬件验证情况 |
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
| HDMI 音频（可选） | 同时直通 `8086:7AD0`，子系统 `1849:1897`、修订 11；核显及音频 BAR0 分别为 `0xEE000004`、`0xED100004`（高 DWORD 为 0），两设备 D0、PCI Command=0。仅在已验证初态下尝试音频预初始化；不匹配则保持原显示启动流程。详见 [音频文档](docs/AUDIO.md) |
| 显示 | 保留 VMware SVGA 和 ESXi 控制台。实测主板 HDMI 输出。DP、内屏、多台显示器及其他主板未验证 |

ASLS 可在同一台测试虚拟机的 Linux 中用 `lspci -nn` 找到核显，再用 `sudo setpci -s <核显地址> FC.L` 只读检查。也可以直接看 P2V 屏幕上的 ASLS。不要照抄别人的 PCI 插槽号或尝试强行写地址。

## 部署步骤

1. 先用正常的 Windows 安装介质完成系统安装。确认无 P2V 时也能从 VMware 控制台进入 Windows。保存备份。虚拟机关机后再分配直通核显，接好 HDMI，打开显示器。保留 VMware SVGA。
2. 如需 HDMI 音频，虚拟机关机时同时直通同一宿主的 Intel HDA 控制器 `8086:7AD0`。不要把配对设备分配给其他运行中的来宾。原 [v1.0.0](https://github.com/xiexingfeng/esxi-uhd730-opregion/releases/tag/v1.0.0) 可作为仅显示回退版本。

   **ISO 方式**：上传解压后的 ISO 到数据存储，编辑虚拟 CD/DVD，选择该 ISO 并勾选启动时连接。每次启动都需要它。
3. **VMDK 方式**：将 `OP10V.vmdk` 和 `OP10V-flat.vmdk` 上传到同一个新目录，保留文件名。编辑虚拟机，添加现有硬盘，选择小的 `OP10V.vmdk` 描述文件。不要替换 Windows 盘，不要选择 flat 文件。每台虚拟机单独复制，断开 P2V ISO。
4. 按下文[固定 EFI 启动顺序](#固定-efi-启动顺序)，让 P2V 先于 Windows Boot Manager 运行。
5. 观察以下两条消息。成功后程序会自动启动 Windows，无需在 Windows 中运行补丁。若返回 EFI 菜单，先看[恢复指南](docs/RECOVERY.md)。

```text
P2 PASS: 3 NVS pages + 8192 bytes retained
P2V OP10 SNAPSHOT OK / 8192 VERIFIED - starting Windows
```

6. 音频初始化成功时会出现 `OPA6 audio clock seeded / BIOS request held`；如 `OPA6 skipped/restored`，显示仍可启动，但音频未必可用。`A6 rollback failed` 时不要继续启动，请关机并从旧版介质恢复。

7. 如果还没装核显驱动，请从 Intel 或设备厂商取得合适的原厂驱动并正常安装。无需 Windows 测试签名或自签名证书。重启仍要经过 P2V。不要和旧版 OpRegion9 修改驱动混用。

## 固定 EFI 启动顺序

**已能断开 ISO、冷启动并自动经过 P2V 的虚拟机无需重设。** P2V 每次开机都要重新准备内存，再加载系统盘的 `\EFI\Microsoft\Boot\bootmgfw.efi`。在 EFI 首页直接选设备只影响当次启动。以下操作针对单台虚拟机，不涉及 ESXi 主机的虚拟机自动启动顺序。

### 1. 在 ESXi 中进入虚拟机固件

1. 确认已备份。若启用了 BitLocker 或设备加密，先确认能取到恢复密钥。更改引导设置可能触发恢复提示。
2. 正常关闭 Windows，等虚拟机显示已关机。进入 ESXi Host Client，选择 **虚拟机 → 目标虚拟机 → 编辑设置**。在“虚拟硬件”里记下新增 P2V 盘的控制器和设备号，或确认 P2V 光驱勾选了“启动时连接”。只保留一种 P2V 介质。
3. 进入 **虚拟机选项 → 引导选项（Boot Options）**。确认固件为 EFI。若系统原来使用传统 BIOS，请先停止，直接切换可能导致系统无法启动。
4. **v1.0.0 和 v1.1.0 两种介质均使用未签名的 BOOTX64.EFI**，默认安全引导策略不会信任它。仅在接受来宾启动链保护降低的前提下，取消该虚拟机的“启用 UEFI 安全引导”。此设置需持续保持关闭。若要求保留安全引导，请勿使用此版本。无需关闭宿主机安全引导、移除虚拟 TPM 或开启 Windows 测试签名。
5. 勾选“下次启动时强制进入固件设置”（可能显示 Force EFI Setup 或 Force BIOS Setup），保存。打开 VMware 控制台后开机。此选项只负责下次进入设置，固件仍保持 EFI。

### 2. 在 VMware EFI 控制台保存顺序

1. 点击控制台捕获键盘。若看到 Boot Manager，选 **Enter setup**。若已在 Boot Maintenance Manager，直接进入下一步。
2. 选 **Configure boot options → Change boot order**。部分版本显示 Boot Options。选中启动列表后再按一次 Enter 进入排序框。
3. 用 ↑ ↓ 选设备，按 `+` 上移、`-` 下移，以屏幕提示为准。把所选介质移到第一位，**Windows Boot Manager 放第二位**，其余磁盘和网络启动排在后面。保留原 Windows 启动项。

   | 介质 | 第一项怎么认 |
   |---|---|
   | VMDK | 按新增 64 MiB 盘的控制器和设备号匹配 VMware Virtual 硬盘项。通常不显示 OP10V 文件名。不要按硬盘序号猜测 |
   | ISO | 选择连接 P2V ISO 的 EFI VMware Virtual CDROM 项。保持挂载，避免日后换入其他可启动 ISO 时误启动 |

4. 按 Enter 确认列表，选择 **Commit changes and exit** 保存，再选 **Exit the Boot Maintenance Manager → Reset the system**。若界面不同，按屏幕提示保存并重启。只按 Esc 退出可能丢失更改。
5. 若无法区分同名硬盘，先在 Boot Manager 单次试启动，确认出现上文两条 P2V 消息后再固定。若只在 **Boot from a file** 中找得到 VMDK，可在该小盘查找 `\EFI\BOOT\BOOTX64.EFI`。若固件提供 **Add boot option**，可将该文件添加为 `OpRegion10 P2V`，保存后再排序。不要替换 Windows 盘上的 EFI 文件。

### 3. 验证和恢复

从 Windows 正常关机，再从 ESXi 开机，全程不按键。VMDK 方式应断开 ISO，ISO 方式应保持光驱连接。在 VMware 控制台确认先显示 P2V 成功消息，再进入 Windows。可运行 `python tools/verify.py` 确认本次引导的 OP10 快照。仅看到 Windows 桌面无法确认 P2V 已运行。

若直接进入 Windows，重新检查介质连接与已保存的顺序。若出现安全策略拒绝，检查来宾安全引导状态。若要恢复，关机后断开 P2V 介质，将 Windows Boot Manager 调回首位并保存，按原配置恢复来宾安全引导。遇到卡死请参阅[故障恢复](docs/RECOVERY.md) · [HDMI 音频](docs/AUDIO.md) · [变更记录](CHANGELOG.md)。

参考 [VMware 虚拟机安全引导说明](https://blogs.vmware.com/cloud-foundation/2026/10/29/vm-security-features/) · [VMware EFI 菜单图示（Workstation 示例，ESXi 菜单可能不同）](https://us.informatiweb-pro.net/virtualization/vmware/vmware-workstation-15-change-vm-bios-boot-order.html)

## 验证结果与边界

- 设备管理器应显示 Intel UHD Graphics 730，问题码为 0。用本地控制台选择扩展桌面并验证物理 HDMI，远程桌面会改变活动桌面。
- 可选检查：装有 Python 3 的 Windows 在源码目录运行 `python tools/verify.py`。它读取本次 EFI 提交的 ACPI 快照，不安装驱动。
- v1.0.0 的 ISO 和 VMDK 在同一平台分别验证。断开 ISO 后，VMDK 完整冷启动时 Windows 内核代码完整性开启、测试签名关闭，实际加载了微软签名的 Intel 驱动。D3D11 三色回读、5 秒计算测试和 120 帧 H.264 解码转 HEVC 编码通过，解码错误为 0。未验证所有 Windows 更新、睡眠恢复或长期稳定性。
- v1.1.0 的 ISO 已在同一硬件实机启动，Intel `8086:2815` codec、HDMI 端点和物理听音成功。新版 VMDK 使用字节相同的已验证 EFI，并通过 GPT/FAT32、文件链回读和 ZIP 校验；尚未在本机启动新版 VMDK。可选 `python tools/verify_audio.py` 读取 OPA6 诊断表。睡眠、多次冷/热启动及其他硬件仍未验证。
- 来宾 Secure Boot 与 Windows 测试签名是两个独立设置。若必须保留来宾 Secure Boot，请不要部署当前构建。此程序在操作系统之前执行，请仅使用可信来源并核验文件。

本项目由社区独立开发，与 Intel、VMware 或 Microsoft 无隶属关系。[MIT 许可证](LICENSE)仅覆盖本项目代码与文档，第三方软件按各自许可提供。
