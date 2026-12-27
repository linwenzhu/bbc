# S3-R1 独立只读策略 JSON 检查器

2026-12-27 · [Issue #2](https://github.com/linwenzhu/bbc/issues/2) · 基线 `a1092406f2bc2c1e5bebedde1406d006bfba3bfc`

## 结论

**PASS** 新增独立、只读的命令行结构检查器，仅使用 Python 标准库。检查前读取原始字节，按严格 UTF-8 解码，解析后再次读取并比较 SHA-256。只验证此前静态观察到的有限结构，不推断游戏规则或字段含义。

**PASS** 自动化测试实际运行 **37 项，37 通过，0 失败，退出码 0**。测试覆盖正常/异常结构、CLI 合同、退出码、错误路径、只读不变性、二次读取变化/失败和权限错误模拟。

**PASS** 本机授权副本中的 **5/5** 策略 JSON 通过已观察结构检查，每份 1 条记录；程序内 `before`/`after` 摘要一致，外部运行前后的 5 份文件摘要也一致。报告不记录真实文件名、tag、原始内容或完整摘要。

**BLOCKED** 未验证 BBchannel 实际导入、启动、战斗、选卡、界面或跨版本兼容。这些都是本轮范围外事项；结构检查通过不代表可以导入或正确战斗。

## 环境与边界

- macOS 26.6.2 ARM64，CPython 3.15.2，只用标准库；未安装或变更第三方包。
- 基线：`a1092406f2bc2c1e5bebedde1406d006bfba3bfc`。
- 只在本机研究目录读取授权副本；未运行 BBchannel、模拟器或游戏，也未执行目标字节码或反编译代码。
- 未修改 `s2/`、原程序、原 ZIP、原配置或任何已有文件；未上传目标程序、真实策略样本或运行日志。
- 检查器不写文件，因此即使输入无效也不会在输入目录创建、覆盖、重命名或删除文件。

## 执行命令与结果

以下在实际研究目录或仓库根目录执行，退出码均为 0（负例命令按合同退出 1/2）。

```sh
python3 -m unittest discover -s s3/tests -v
python3 s3/strategy_check.py --help
python3 s3/strategy_check.py s3/tests/fixtures/valid_single.json
python3 s3/strategy_check.py --json s3/tests/fixtures/valid_multi.json s3/tests/fixtures/invalid_missing_card3.json
python3 s3/strategy_check.py --json <本地授权副本目录>/*.json
```

自动化测试原始结果的结尾为：

```text
Ran 37 tests in 0.469s

OK
```

负例实测：无参数退出 2；缺失文件、目录输入、损坏 JSON、非法 UTF-8、重复键、NaN/Infinity、结构错误和哈希变化均退出 1。默认文本与 `--json` 均按合同输出；`--json` 的 stdout 可被 `json.loads` 直接解析，无 ANSI 颜色或额外日志。

## 验收项

| 验收项 | 结果 | 证据 |
|---|---|---|
| 独立只读命令行工具 | PASS | `s3/strategy_check.py`，标准库，无网络调用 |
| 逐文件、逐记录、逐字段路径 | PASS | `$`、`$[i]`、`$[i].strategy.card3.cards` 等稳定路径 |
| 运行前后 SHA-256 一致 | PASS | 有效/无效文件均二次读取；变化和二次读取失败单独报错 |
| 完全原创样本与自动化测试 | PASS | 4 个 fixture 文件、37 个测试方法及参数化子用例 |
| 运行说明 | PASS | [README](README.md) |
| 验收报告 | PASS | 本文 |
| 5 份真实策略样本 | PASS | 均通过有限结构检查，摘要不变；未提交样本 |
| 实际导入/战斗/兼容 | BLOCKED | 不在本轮范围，未执行目标程序 |

## 测试矩阵覆盖

| 议题 | 覆盖内容 | 结果 |
|---|---|---|
| 正常输入 | 单项、多项、多个显式文件、空数组 | PASS |
| 未确认字段类型 | 数字、字符串、数组、对象、布尔、null、`0`、`false`、`[]`、`""` 不被当作缺失，不自动转换 | PASS |
| 未知与额外字段 | 顶层、strategy、卡位内额外字段允许 | PASS |
| 根与成员错误 | 根为对象/标量；数组成员非对象；tag 和 strategy 缺失或类型错误 | PASS |
| 必填字段缺失 | card1/card2/card3/breakpoint/colorFirst，以及三个卡位的每个必填字段逐项缺失 | PASS |
| 路径与多错误 | 同一条记录多个独立错误；只有第二/第三条出错时索引正确；混合文件继续处理 | PASS |
| JSON 层 | 损坏 JSON 含行列、非法 UTF-8、BOM、NaN/Infinity、溢出、重复键、缺失文件、目录输入 | PASS |
| CLI | 中文/空格路径、`--help`、无参数退出 2、无效参数退出 2、文本、`--json`、退出码 | PASS |
| 只读与哈希 | 有效/无效文件 bytes 和目录清单保持不变；二次读取变化/失败不会误报 `unchanged=true` | PASS |
| 权限异常 | 环境无法稳定复现不可读，使用 mock 注入 `PermissionError`，报告为 `READ_ERROR` | PASS |

父节点类型错误会跳过子级，避免产生大量虚假缺字段错误；同一记录中的独立错误会全部保留。`card` 的 `type`、`cards`、`criticalStar`、`more_or_less` 只检查存在性，并输出 JSON 类型，不规定类型枚举或取值。

## 本地真实样本脱敏汇总

本地授权副本共 5 份策略 JSON；未搜索无关用户目录，未上传样本。运行前后对 5 份文件分别做 SHA-256 校验并比较，全部一致。检查器结果均为 `PASS`、1 条记录、0 个错误、`unchanged=true`。

| 匿名样本 | 记录数 | 结构结果 | 运行前后 SHA-256 | 输出校验 |
|---|---:|---|---|---|
| A | 1 | PASS | 一致 | PASS |
| B | 1 | PASS | 一致 | PASS |
| C | 1 | PASS | 一致 | PASS |
| D | 1 | PASS | 一致 | PASS |
| E | 1 | PASS | 一致 | PASS |

真实样本的文件名、tag、字段内容和完整摘要均未写入公开仓库。检查器只读取，原始 ZIP 和提取副本均未被改写。

## 未解决与后续边界

- 结构通过只表示满足这份有限观察；不能据此声称 BBchannel 可导入、可正确战斗、可兼容其他版本或具备其他业务含义。
- 未测试真实设备、模拟器、战斗执行、图像识别或配置写入；这些不属于本轮。
- 若后续版本结构变化，需要重新基于证据确认规则；现有工具不会自动推断新规则。
- 权限错误通过 mock 覆盖；在真实无权限文件上仍由 `READ_ERROR` 处理，未依赖运行时用户权限变化制造通过。

## 本轮新增文件

```text
s3/
  .gitignore
  README.md
  REPORT.md
  strategy_check.py
  tests/
    test_strategy_check.py
    fixtures/
      empty_list.json
      invalid_missing_card3.json
      valid_multi.json
      valid_single.json
```

一次提交，提交 SHA 见 Issue #2 评论。
