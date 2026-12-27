# S3 只读策略 JSON 检查器验收报告

## S3-R2：修复 Unicode 输出崩溃及回归测试

2026-12-27 · [Issue #3](https://github.com/linwenzhu/bbc/issues/3) · 基线 `5c724baf8aac81e7836f5804dd9b1da7c61253cb`

### 结论

**PASS** 已修复审核发现的两项缺陷：孤立 Unicode 代理字符导致的输出崩溃，以及 README 示例自相矛盾。本次只修改 `s3/strategy_check.py`、`s3/tests/test_strategy_check.py`、`s3/README.md` 和 `s3/REPORT.md`，未增加依赖、功能阶段或模拟器/游戏调用。

**PASS** 解析后检查全部 JSON 字符串值和对象键。含未配对代理字符（U+D800 至 U+DFFF）的输入以 `INVALID_UNICODE` 拒绝，路径安全可显示。合法中文、其他 Unicode 字符和正常配对的代理转义仍通过；输入文件不被改写。

**PASS** 默认文本和 `--json` 两种输出在首文件失败、后续文件失败两种顺序下都继续检查全部显式输入，完整输出摘要。机器输出使用 ASCII 转义，始终可编码且可由 `json.loads` 解析；默认文本中的意外代理字符显示为 `\uXXXX`，不产生 traceback。

**PASS** 对非法 Unicode 输入仍执行第二次读取和 SHA-256 核对。非法文件和合法文件的 `unchanged` 均为 `true`，`hash_check` 为 `PASS`。

**PASS** 自动化测试实际运行 **44 项，44 通过，0 失败，退出码 0**。既有 37 项全部回归通过，新增 7 项覆盖本次要求。

**PASS** 本地授权副本中的 5/5 策略 JSON 重跑通过，每份 1 条记录，运行前后 SHA-256 一致。未上传真实样本、真实 tag、原始内容或完整摘要。

**BLOCKED** 仍未验证 BBchannel 实际导入、启动、战斗、选卡、界面或跨版本兼容；这些继续属于范围外事项。

### 环境与执行命令

- macOS 26.6.2 ARM64，CPython 3.15.2，仅标准库。
- 基线：`5c724baf8aac81e7836f5804dd9b1da7c61253cb`（S3-R1）。
- 以下在仓库根目录执行：

```sh
python3 -m unittest discover -s s3/tests -v
python3 s3/strategy_check.py --json <非法文件> <合法文件>
python3 s3/strategy_check.py <非法文件> <合法文件>
python3 s3/strategy_check.py --json <本地授权副本目录>/*.json
```

最近一次完整测试输出（耗时随机器变化）：

```text
Ran 44 tests in 0.962s

OK
```

测试命令退出码 0。混合输入负例命令按合同退出 1；无参数/无效参数仍退出 2。

### Unicode 策略与修复

- 解析后遍历所有字符串值、对象键及数组元素。任何 U+D800 至 U+DFFF 的孤立代理字符都报告 `INVALID_UNICODE`，不做替换、删除或修复，也不把文件报为 `PASS`。
- 错误路径中的特殊对象键使用安全转义，例如 `$[0].strategy.card1["bad\ud800key"]`。默认文本在最终输出前把任何意外代理字符转成 `\uXXXX`；`--json` 使用 `ensure_ascii=True`。
- `\ud83d\ude00` 这类合法代理对会被 JSON 解析器组成合法 Unicode 字符，因此通过；中文及一般非 ASCII 字符不会被误拒。
- 文件仍先读原始 bytes 并严格 UTF-8 解码，完成校验后再次读取比较 SHA-256。JSON 层错误（包括 `INVALID_UNICODE`）不会跳过二次读取。
- 单文件异常不终止后续文件；所有显式输入始终进入报告和摘要。
- 模块 docstring 的退出码 1 描述已改为“读取、解析、校验失败或 SHA-256 变化/无法复核”，不再把“保持不变”写成失败。

### 两种输出模式与两种文件顺序的脱敏结果

使用原创合成样本：非法文件在 tag 中放 JSON 转义 `\ud800` 的孤立高代理字符，合法文件为仓库内原创 `valid_single.json`。两种模式、两种顺序均退出 1，stderr 无 traceback，stdout 有完整报告。

| 输出 | 顺序 | 退出码 | summary | 非法文件 | 合法文件 |
|---|---|---:|---|---|---|
| `--json` | 非法→合法 | 1 | `files=2, passed=1, failed=1` | `FAIL`；`$[0].tag` / `INVALID_UNICODE`；`unchanged=true` | `PASS`；`errors=[]`；`unchanged=true` |
| `--json` | 合法→非法 | 1 | `files=2, passed=1, failed=1` | `FAIL`；`$[0].tag` / `INVALID_UNICODE`；`unchanged=true` | `PASS`；`errors=[]`；`unchanged=true` |
| 默认文本 | 非法→合法 | 1 | `files=2, passed=1, failed=1` | `Status: FAIL`；`$[0].tag: INVALID_UNICODE`；`Hash unchanged: true` | `Status: PASS` |
| 默认文本 | 合法→非法 | 1 | `files=2, passed=1, failed=1` | `Status: FAIL`；`$[0].tag: INVALID_UNICODE`；`Hash unchanged: true` | `Status: PASS` |

两种模式下输出均含 2 个文件报告；`--json` 可被 `json.loads` 直接解析，且无 ANSI 颜色或额外日志。上述为合成样本，不涉及真实文件名或 tag。

### 新增回归测试

现有 37 项继续全部通过；新增 7 项位于 `UnicodeTests`：

1. tag 中分别为孤立高代理和孤立低代理：默认文本与 `--json` 均完整报告、退出 1、stderr 无 traceback、路径准确、`unchanged=true`。
2. 嵌套字段值中的孤立代理字符：报 `$[0].strategy.card2.cards` / `INVALID_UNICODE`。
3. 对象键中的孤立代理字符：JSON 和文本均以安全路径 `$[0].strategy.card1["bad\ud800key"]` 报告。
4. 合法中文、实际 Unicode 表情符号及正常代理对通过，不误拒整个非 ASCII 范围。
5. 非法 Unicode 内容在二次读取发生变化时同时报告 `INVALID_UNICODE` 与 `INPUT_CHANGED`，证明仍执行二次读取。
6. 非法/合法文件在两种顺序、两种输出模式下均报告两文件，摘要为 `files=2, passed=1, failed=1`。
7. 文件路径和错误消息中意外出现代理字符时，文本与 JSON 输出均安全转义、可解析。

只读检查仍在测试中验证：合法和非法文件的 bytes 及目录清单在运行前后保持不变。测试样本均为原创合成内容。

### 真实样本重跑

本机授权副本中的 5 份策略 JSON 重新运行检查器：5/5 通过，每份 1 条记录、0 个错误、`unchanged=true`、`hash_check=PASS`；运行前后外部 SHA-256 对照一致。报告不记录真实文件名、tag、原始内容或完整摘要。

### 与 Issue #2 的关联结论

S3-R1 的独立只读工具、37 项既有测试和 5/5 真实样本正常功能结论不变；本次只修复 #2 审核指出的 Unicode 输出缺陷和 README 示例问题。S3-R1 的完整验收仍以独立审核为准，不自行关闭 #2 或 #3；两个 Issue 均保持 open 等待复核。

## S3-R1 基线记录（Issue #2）

2026-12-27 · [Issue #2](https://github.com/linwenzhu/bbc/issues/2) · 基线 `a1092406f2bc2c1e5bebedde1406d006bfba3bfc` · 提交 `5c724baf8aac81e7836f5804dd9b1da7c61253cb`

- 新增只读命令行结构检查器，仅使用 Python 标准库；支持默认文本和 `--json`，退出码 0/1/2；覆盖根数组、tag、strategy、三个卡位及必填字段的存在性与类型，不规定未确认字段的取值规则。
- 拒绝重复键与 NaN/Infinity；读取前后二次校验 SHA-256；对无效内容也执行哈希核对；父节点错误跳过子级，独立错误全部保留。
- 当时实际运行 37 项测试，37 通过，0 失败；本地授权副本 5/5 通过，摘要不变。
- 未修改 `s2/`、原程序、原 ZIP、原配置；未运行 BBchannel、模拟器或游戏，未验证实际导入、战斗或跨版本兼容。

## 测试矩阵覆盖（累计）

| 议题 | 覆盖内容 | 结果 |
|---|---|---|
| 正常输入 | 单项、多项、多个显式文件、空数组 | PASS |
| 未确认字段类型 | 数字、字符串、数组、对象、布尔、null、`0`、`false`、`[]`、`""` 不被当作缺失，不自动转换 | PASS |
| 未知与额外字段 | 顶层、strategy、卡位内额外字段允许 | PASS |
| 根与成员错误 | 根为对象/标量；数组成员非对象；tag 和 strategy 缺失或类型错误 | PASS |
| 必填字段缺失 | card1/card2/card3/breakpoint/colorFirst，以及三个卡位的每个必填字段逐项缺失 | PASS |
| 路径与多错误 | 同一条记录多个独立错误；只有第二/第三条出错时索引正确；混合文件继续处理 | PASS |
| JSON 层 | 损坏 JSON 含行列、非法 UTF-8、BOM、NaN/Infinity、溢出、重复键、缺失文件、目录输入 | PASS |
| Unicode | 孤立高/低代理字符、嵌套值、对象键、合法中文/表情符号、正常代理对、混合顺序与模式、文本与 JSON 安全输出 | PASS |
| CLI | 中文/空格路径、`--help`、无参数退出 2、无效参数退出 2、文本、`--json`、退出码 | PASS |
| 只读与哈希 | 有效/无效文件 bytes 和目录清单保持不变；二次读取变化/失败不会误报 `unchanged=true` | PASS |
| 权限异常 | 使用 mock 注入 `PermissionError`，报告为 `READ_ERROR` | PASS |

错误码：`READ_ERROR`、`ENCODING_ERROR`、`JSON_ERROR`、`DUPLICATE_KEY`、`NONFINITE_NUMBER`、`INVALID_UNICODE`、`INVALID_TYPE`、`MISSING_FIELD`、`INPUT_CHANGED`、`RECHECK_ERROR`、`INTERNAL_ERROR`。`INTERNAL_ERROR` 仅作防御性兜底。

## 边界

- 结构通过只表示满足这份有限观察；不能据此声称 BBchannel 可导入、可正确战斗、可兼容其他版本或具备其他业务含义。
- 未测试真实设备、模拟器、战斗执行、图像识别或配置写入；这些不属于本轮。
- 若后续版本结构变化，需要重新基于证据确认规则；现有工具不会自动推断新规则。
- 权限错误通过 mock 覆盖；真实无权限文件仍由 `READ_ERROR` 处理。
