# 从源码构建

在项目根目录运行。已在 Windows x64、Python 3.12 和 Zig 0.13.0 验证。需要能在 PATH 找到 zig，或将环境变量 ZIG 指向其可执行文件。依赖见 [requirements.txt](../requirements.txt)。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
```

构建会覆盖 build 目录下同名生成物。无需管理员权限，不要使用 python -O。构建步骤如下。

1. tools/profile.py 生成并校验 8192 字节合成数据，输出到 build/profile.inc 和 build/opregion.bin。
2. Zig 编译 src/p2v.c，lld-link 生成 x64 EFI 应用。链接时间戳固定为实测样本的 PE 时间戳，方便比对。
3. tools/test_efi.py 使用 Unicorn 执行编译后的机器码，模拟 PCI、页分配、ACPI 及引导服务。12 个用例包括地址无效、第三页被占用、分配失败、交接前内容变化及缺少 Windows 引导。模拟不运行真实 Windows，也不模拟 GPU 寄存器。
4. tools/make_iso.py 生成 FAT12 El Torito EFI 光盘。tools/make_disk.py 生成带 GPT 和 FAT32 系统分区的 64 MiB VMDK。每次新建磁盘 GUID，ZIP 和 ISO 也可能包含不同时间戳。请比较 EFI 和配置哈希。
5. build 下生成两个 ZIP 和 SHA256SUMS.txt。dist 目录为已验证的发布介质，构建不会覆盖它。

| 对象 | SHA-256 |
|---|---|
| BOOTX64.EFI | `a70eed10cf1ac749f2c6a3105e053096892c9ae2e4bf13a1bf64d95e131f5a9b` |
| opregion.bin | `7840ad17679039cf2a846cbfe6890e3c5020615752d60a71b3cd1c6dd53d801b` |

在以 P2V 启动的 Windows 中，可另行运行 `python tools/verify.py` 读取真实的 OP10 表。不要加 --mock。测试用模拟快照不代表硬件验证。

[返回首页](../README.md)
