# P2V 的实现原理

[返回项目首页](../README.md)

## 从代码 43 到固件输入

直通让 Windows 看见 PCI 设备，并不保证平台固件也向来宾提供主板布线数据。在这套硬件上，Linux i915 日志报告找不到 VBT，却仍能以默认配置驱动 HDMI。Windows 原厂驱动初始化失败。早期实验曾在单独的驱动副本里向解析器提供合成表，证明这组输入能让初始化继续。P2V 将数据放在原厂驱动期望的来宾物理地址，保留原始的映射、解析及释放流程。代码 43 有多种成因，这个结果仅适用于本机。

```mermaid
flowchart TD
 A[来宾 UEFI 启动 P2V] --> B[读取核显 PCI 标识与 ASLS]
 B --> C{标识匹配且三页可用}
 C -- 否 --> X[显示诊断，等待返回固件]
 C -- 是 --> D[申请 ACPI NVS 并回读数据]
 D --> E[查找并加载 Windows Boot Manager]
 E --> F[发布 OP10 快照并再次验证]
 F --> I{可选 HDMI 音频预初始化}
 I -- 成功或安全跳过 --> G[StartImage 启动 Windows]
 I -- 回退失败 --> X
 G --> H[Intel 驱动按 ASLS 映射 OpRegion]
```

## 三页内存如何容纳 8 KiB

[UEFI 入口](../src/p2v.c)通过 PCI I/O 协议枚举设备，不固定来宾 BDF。Windows 5592 的离线分析显示驱动读取偏移 0xFC 的 32 位 ASLS 值，随后请求 0x2000 字节的映射。这里的地址属于来宾物理空间，不能用于直接访问宿主机。

| 区间，右端不含 | 用途 |
|---|---|
| 0x654D5000 至 0x654D5018 | 页内前缀，24 字节 |
| 0x654D5018 至 0x654D7018 | 8192 字节 OpRegion |
| 0x654D7018 至 0x654D8000 | 末页剩余空间 |

只有满足本机标识、固定 ASLS 和三页均为 EfiConventionalMemory 时，才尝试 AllocatePages(AllocateAddress, EfiACPIMemoryNVS, 3)。再次确认实际分配地址及 ASLS 后清零分配区并填入数据。申请失败不会直接覆盖目标页。验证阶段要求三页类型为 10 且每个字节一致。v1.0.0 的显示初始化不写 PCI 配置、磁盘或永久启动变量。v1.1.0 在通过严格音频门禁后，会临时启用核显 PCI MSE 并在交接前还原，同时按有界时序准备音频电源井。未写磁盘或永久启动变量。保留区仅对本次启动有效。某些后续失败发生在预留成功之后，建议完全关机再重试。

## 显示配置

[配置生成器](../tools/profile.py)从全零数组生成固定数据，不需要主板固件转储或 Intel 二进制。OpRegion 签名为 IntelGraphicsMem，邮箱位图为 8。VBT 位于 +0x400，长度 5893 字节，校验和模 256 为 0。BDB 在 +0x430，版本 217，包含 17 个块。

块 2 只有一条 39 字节设备记录。设备类型 0x10 对应外接 TMDS，DVO 为 1，DDC 为 2，基于本机 HDMI 通路和 i915 的 ADL-S 端口映射。其余 16 块载荷为零填充。早期高版本 BDB 样本在模拟中触发了块 57 零维度除法，因此选用 217。它没有复原完整的主板电气配置，不要仅修改硬件 ID 或地址限制就用于另一台机器。

## 交接与验证

程序查找带硬盘分区节点的文件系统，加载首个可用的 Windows EFI 引导文件。自定义 ACPI 表 OP10 共 8232 字节，包含 36 字节表头、4 字节 ASLS 和 8192 字节回读副本。它用于诊断。Intel 驱动通过 ASLS 找到实际内存。验证脚本只能证明启动前的内容，无法证明运行期间内存从未发生变化。

## v1.1.0：音频电源井交接

Windows 在原 P2V 方案下能识别 7AD0 HDA 控制器并注册共享图形电源接口，但地址 2 的 Intel HDMI codec 请求失败。实机快照还显示原厂 5592 音频时钟缓存为零。对照 Linux i915 电源井和时钟初始化，本版本在满足精确设备/初态门禁后通过 BIOS 请求逐级准备 PW1、PW2、PW3，验证状态和 fuse 位；频率读取为零时才写标称值 0x8010，若已为该值则不写。实机通过分支为后者，说明开启相关电源井即能读到标称频率。保留 BIOS 请求至 Windows 接手。失败反序恢复，无法恢复时停止链式启动。见 [AUDIO.md](AUDIO.md) 的证据、限制与回退。

## 参考

- [UEFI Boot Services 和内存类型](https://uefi.org/specs/UEFI/2.10/07_Services_Boot_Services.html)
- [EDK II PCI I/O 接口](https://github.com/tianocore/edk2/blob/master/MdePkg/Include/Protocol/PciIo.h)
- [i915 OpRegion](https://github.com/torvalds/linux/blob/v6.8/drivers/gpu/drm/i915/display/intel_opregion.c) 和 [VBT 端口解析](https://github.com/torvalds/linux/blob/v6.8/drivers/gpu/drm/i915/display/intel_bios.c)
- [QEMU IGD 分配设计](https://github.com/qemu/qemu/blob/master/docs/igd-assign.txt)，用于理解固件交接，不代表 ESXi 提供相同配置项。
