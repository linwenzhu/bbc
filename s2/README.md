# S2-R1 运行与复核

本轮仅做静态分析。运行程序使用独立 CPython 3.11.16 环境和 CPython 3.6.15 编译器。分析器不会导入或运行目标代码。每个反编译任务单独启动，最多 5 秒。整个大模块的反编译不在本轮范围内。

## 依赖与输入

在仓库根目录执行。使用 uv 0.12.23，依赖见 [requirements.txt](requirements.txt)。CPython 3.6.15 可使用前一轮文档中的本地构建，或提供同版本解释器的完整路径。macOS 上的 python.exe 是本地 ARM64 Mach-O。原版源码包 SHA-256 为 `54570b7e339e2cfd72b29c7e2fdb47c0b7b18b7412e61de5b463fc087c13b043`。

```sh
uv venv --python 3.11.16 .venv
uv pip install --python .venv/bin/python -r s2/requirements.txt
```

**仅复现独立样本**，不需要 BBchannel 文件。替换解释器路径后运行一条命令。

```sh
.venv/bin/python s2/run.py --samples-only --py36 /path/to/python3.6
```

**完整本地复核**，在已完成第一轮的研究目录上运行。用 `--root` 指定研究目录，它可以与仓库目录分开。缺省为当前目录。完整模式用已有输入，不重新解包或改写配置。

```sh
.venv/bin/python s2/run.py --root /path/to/research > s2-local.jsonl
```

本地研究目录需要以下输入。

- `work/Python-3.6.15/python.exe`，可用 `--py36` 覆盖。
- `work/input/BBchannel/dist/BBchannel64/BBchannel.exe`，SHA-256 必须为 `9ae07a667eb3705a5775bef56c50f9d476aeb5ea5d856022d787d5ff7b20f102`。
- `work/extract/BBchannel.exe_extracted/` 中的 CArchive、PYZ 和 1004 个 .pyc，按[第一轮命令](../README.md#6-命令与复核)准备。
- `outputs/BBchannel-Python/verified/` 下原 8 个通过编译的 .py，及 `outputs/BBchannel-Python/partial/` 下 5 个 .py.txt。用本地第一轮交付文件复查历史结果。公开仓库只提供复核工具和证据。

需要补齐输入时，程序返回非零状态并在 stderr 给出 BLOCKED 和路径。单项失败或超时写入 JSONL，其他项目继续。退出 0 表示流程完成，验收须读逐项结果。对照 [results.jsonl](results.jsonl) 时，耗时、临时路径造成的样本输出字节数以及临界超时可能变化。

## 结果字段

- `tool` 是工具状态，`exit` 是进程退出码，`lines` 和 `bytes` 是工具标准输出大小。独立样本额外记录少量诊断标记；目标输出只在内存中比较。
- `compile` 是 Python 3.6.15 静态编译结果。失败行号对应反编译输出或带包装的函数体。
- `objects` 和 `restored` 含本次比较根对象，`match` 是逐对象完整字段匹配数，`jumps` 是跳转指令、偏移和目标一致数，包含无跳转对象。根代码对象另列 `root_match` 与 `differences`。
- `original` 为原 10 个函数，`extra` 为补充定位，`previous` 和 `signatures` 复核第一轮交付。详细结果见[报告](REPORT.md)。
