# 从源码构建

在项目根目录运行。已在 Windows x64、Python 3.12 和 Zig 0.13.0 验证。需要能在 PATH 找到 zig，或将环境变量 ZIG 指向其可执行文件。依赖见 [requirements.txt](../requirements.txt)。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
```

构建会覆盖 build 目录下同名生成物。无需管理员权限，不要使用 python -O。构建步骤如下。

1. tools/profile.py 生成并校验 8192 字节合成数据，输出到 build/profile.inc 和 build/opregion.bin。
2. Zig 编译 src/p2v.c，lld-link 生成 x64 EFI 应用。v1.1.0 链接时间戳固定为 0，与实机通过的 A6 一致。
3. tools/test_efi.py 使用 Unicorn 执行编译后的机器码，模拟 PCI、页分配、ACPI 及引导服务。30 个用例（含实机 BIOS 状态位回读的模拟对照）包括原显示门禁、音频设备/状态不匹配、模拟电源井超时、时钟已标称、写入失败、反序回退及回退失败停机。通过模拟 UEFI PCI I/O 及指定寄存器读写执行实际 EFI 机器码，不模拟真实芯片电气行为，不运行 Windows。
4. tools/make_iso.py 生成 FAT12 El Torito EFI 光盘。tools/make_disk.py 生成带 GPT 和 FAT32 系统分区的 64 MiB VMDK。每次新建磁盘 GUID，ZIP 和 ISO 也可能包含不同时间戳。请比较 EFI 和配置哈希。
5. build 下生成两个 ZIP 和 SHA256SUMS.txt；verify_media.py 独立校验 ZIP、El Torito 以及 GPT/FAT32 文件链，读出两份 EFI 并与构建结果比较。dist 目录为已验证的发布介质，构建不会覆盖它。

| 对象 | SHA-256 |
|---|---|
| BOOTX64.EFI | `c065867c13c273c4b82f8ec4cf4e70cc2a2e6f0eeec125c99d54238da3eee6dc` |
| opregion.bin | `7840ad17679039cf2a846cbfe6890e3c5020615752d60a71b3cd1c6dd53d801b` |

在以 P2V 启动的 Windows 中，可另行运行 `python tools/verify.py` 读取真实的 OP10 表。不要加 --mock。可运行 `python tools/verify_audio.py` 读取本次 OPA6 快照。测试用模拟快照不代表硬件验证。v1.1.0 ISO 实机通过；新版 VMDK 验证的是结构及与 ISO 相同的 EFI，不宣称已独立实机启动。

[返回首页](../README.md)
