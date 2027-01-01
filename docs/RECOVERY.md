# 故障定位与回退

在测试前把本页保存到另一台能访问 ESXi 的机器上。确保有独立的 VMware 控制台、可用备份和必要的磁盘恢复密钥。不要仅依靠 RDP。

| 现象 | 检查和处理 |
|---|---|
| 没看到 P2V 标题 | 检查是否使用 EFI、介质是否已连接、启动顺序是否正确。验证 VMDK 时断开 ISO。不要覆盖微软 EFI 文件 |
| NO UHD730 | 确认直通的设备是 8086:4692，且没有分配给其他运行中的来宾 |
| INVALID、NOT ALL FREE、STOP 或 allocate failed | 记录 ASLS、SUB、REV 及各页类型。停止测试，不强行改地址或覆盖占用页 |
| REPORT FAILED 或 NVS recheck failed | 未完成固件交接。关机并检查 EFI 环境；不要据此安装或更换驱动 |
| No loadable Windows Boot Manager | 确认系统盘能独立以 UEFI 启动，只有一块 Windows 引导盘。P2V 不负责安装或修复 Windows |
| 有 GPU 加速但 HDMI 无画面 | 检查输入源、线缆和热插拔。曾出现线缆问题，系统仍显示 1080p。用本地控制台检查真实显示器的 EDID 和扩展模式 |
| 有画面但无 HDMI 音频 / OPA6 skipped/restored | 核对 7AD0 是否一起直通、源设备 PCI ID、BAR、D0 及 OPA6 状态。不要修改显卡驱动或强行绕过门禁。原 v1.0.0 可作为显示回退 |
| A6 rollback failed | 音频电源请求或 PCI MSE 无法确认恢复，程序不启动 Windows；关闭该 VM，断开 v1.1.0 介质，恢复原 P2V 或 Windows Boot Manager |
| 蓝屏或控制台无响应 | 先拍下停止码、启动画面和时间，等待转储。若控制台仍响应，正常关机。完全卡死时才考虑在 ESXi 强制关闭该来宾，可能丢失未保存的数据 |

## 恢复到原启动路径

1. 关闭虚拟机。断开 P2V ISO 或从配置中移除新增的 64 MiB 启动盘，保留磁盘文件。不要删除系统盘、数据盘或数据存储。
2. 如果怀疑直通导致卡死，先记下 PCI 项，再临时移除直通核显及配对音频功能。保留 VMware SVGA。
3. 从原 Windows Boot Manager 启动。没有 P2V 时核显可能重新出现代码 43。出现恢复密钥提示时使用自己的恢复密钥。
4. 若仍无法启动，使用 Windows 恢复环境或备份。不要套用其他机器的 OEM INF 编号、硬件 ID 或注册表备份。

反馈问题时请附 ESXi 版本、来宾内存、Windows 版本、显卡型号和驱动版本、P2V 最后一条消息。请遮盖账号、主机名、序列号、IP 地址。不要公开内存转储、密钥或完整系统日志。v1.1.0 音频问题可提供 `python tools/verify_audio.py` 的简短结果，注意不要公开设备路径中的独有识别信息。
