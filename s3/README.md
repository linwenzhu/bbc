# S3-R1 只读策略 JSON 检查器

`s3/strategy_check.py` 对用户明确给出的本地策略 JSON 做有限的只读结构检查。它不导入、执行或改写输入，不启动 BBchannel、模拟器或游戏，不接入 AI，也不实现战斗、选卡、策略生成或写回。

## 依赖与运行

只需 Python >= 3.10 标准库。不需要安装第三方包，不修改系统 Python，无网络调用。

在仓库根目录执行：

```sh
python3 s3/strategy_check.py path/to/a.json path/to/b.json
python3 s3/strategy_check.py --json path/to/a.json
python3 s3/strategy_check.py --help
python3 -m unittest discover -s s3/tests -v
```

也可以使用仓库中的原创样本：

```sh
python3 s3/strategy_check.py s3/tests/fixtures/valid_single.json
python3 s3/strategy_check.py --json s3/tests/fixtures/valid_multi.json s3/tests/fixtures/invalid_missing_card3.json
```

脚本不依赖当前工作目录；输入路径须由命令行显式给出，路径可包含空格和中文。目录不会被递归搜索。

## 输入规则

- 只读取命令行列出的显式文件。读取原始 bytes，按 UTF-8 严格解码；允许开头存在一个 UTF-8 BOM，并在测试中验证。BOM 之外的非法 UTF-8 会报 `ENCODING_ERROR`。
- 使用标准库 `json.loads`。拒绝重复键（`DUPLICATE_KEY`）以及 `NaN`、`Infinity`、`-Infinity` 和溢出为非有限数的数字（`NONFINITE_NUMBER`）。出现这些 JSON 层问题时，不再做结构检查。
- 解析后检查所有 JSON 字符串值和对象键。含未配对 Unicode 代理字符（U+D800 至 U+DFFF，例如 JSON 转义 `\ud800`）时拒绝，错误码为 `INVALID_UNICODE`。合法的中文及其他 Unicode 字符、正常配对的代理转义（例如常见表情符号）仍被接受。不删除、不替换、不改写输入文件。含此类字符的对象键会以安全转义形式出现在错误路径中，例如 `$[0].strategy.card1["bad\ud800key"]`。
- 不执行任何表达式，不使用 `eval`、`exec`、`pickle` 或动态导入。
- 根节点必须是数组；空数组允许，显示 0 项。
- 数组每一项必须是对象，包含字符串 `tag` 和对象 `strategy`。
- `strategy` 必须存在 `card1`、`card2`、`card3`、`breakpoint`、`colorFirst`。
- `card1`、`card2`、`card3` 必须是对象，且各包含 `type`、`cards`、`criticalStar`、`more_or_less`。
- 除上述结构外，不规定字段枚举、数值范围、战斗含义或业务必填值；不自动转换类型。`0`、`false`、`[]`、`""` 都不算字段缺失。`cards`、`type` 等未确认字段只报告 JSON 类型。
- 未知字段允许存在，不删除、不修改、不规范化。
- 父节点类型错误时跳过其子级检查，避免把父级错误扩大成大量虚假的缺字段错误；同一条记录中的独立错误会全部列出。
- 读取后、校验完成前再次读取同一路径并比较 SHA-256。内容非法也执行这一步；首次无法读取时明确标记哈希无法计算。第二次读取变化报 `INPUT_CHANGED`，第二次读取失败报 `RECHECK_ERROR`。
- 不创建、覆盖、重命名、删除或改写输入目录中的任何文件。

这些规则只来自此前静态观察。检查通过不代表能被 BBchannel 导入、能正确战斗或兼容其他版本。

## 输出

### 默认文本

逐文件输出路径、`PASS`/`FAIL`、记录数（无法解析或 JSON 层被拒绝时为 `unknown`）、每条记录的索引和 `tag`、三个卡位与 `breakpoint`/`colorFirst` 的存在性和 JSON 类型、错误路径、原因和稳定错误码，以及运行前后的 SHA-256、是否保持不变、两次读取校验结果。最后输出文件总数、通过数和失败数。若路径、键名或异常消息意外含未配对代理字符，文本输出会显示为 `\uXXXX` 转义，不产生编码错误。

### `--json`

stdout 只输出一个可被 `json.loads` 解析的 JSON 文档，没有日志或 ANSI 颜色。输出使用 ASCII 转义（`ensure_ascii=True`），以确保特殊路径、键名或代理字符不会导致编码失败。结构如下：

```json
{
  "files": [
    {
      "path": "path/to/a.json",
      "status": "PASS",
      "record_count": 1,
      "records": [
        {
          "index": 0,
          "tag": "\u539f\u521b\u6807\u7b7e",
          "fields": {
            "card1": {
              "present": true,
              "type": "object",
              "fields": {
                "type": {"present": true, "type": "string"},
                "cards": {"present": true, "type": "array"},
                "criticalStar": {"present": true, "type": "number"},
                "more_or_less": {"present": true, "type": "boolean"}
              }
            },
            "card2": {},
            "card3": {},
            "breakpoint": {"present": true, "type": "array"},
            "colorFirst": {"present": true, "type": "string"}
          }
        }
      ],
      "errors": [],
      "sha256_before": "64 位十六进制摘要",
      "sha256_after": "64 位十六进制摘要",
      "unchanged": true,
      "hash_check": "PASS"
    }
  ],
  "summary": {"files": 1, "passed": 1, "failed": 0}
}
```

失败时的错误对象形如：

```json
{"path": "$[0].strategy.card3", "code": "MISSING_FIELD", "message": "missing required field 'card3'"}
```

上面的 `card2`、`card3` 仅为压缩示例，实际会展开同样字段。`files` 顺序与命令行参数顺序一致。每个 file 固定包含 `path`、`status`、`record_count`、`records`、`errors`、`sha256_before`、`sha256_after`、`unchanged`；另有辅助字段 `hash_check`。

- `record_count`：根为数组时为数组长度；根不是数组、JSON 层被拒绝或首次读取失败时为 `null`。
- `records`：为数组根下的每个索引保留一项。父级不是对象时 `tag` 和 `fields` 为 `null`；`strategy` 缺失或不是对象时，卡位信息标记为 `present: null, type: "not_checked"`。
- `fields`：只给出存在性和 JSON 类型名，不复制字段值。
- `errors`：每个错误至少含 `path`、`code`、`message`。
- `sha256_before` / `sha256_after`：无法读取时为 `null`。
- `unchanged`：两次读取摘要一致为 `true`；不一致为 `false`；第二次读取失败或首次无法读取时为 `null`。
- `hash_check`：`PASS`、`FAIL` 或 `NOT_COMPUTED`。
- `status`：仅当没有错误且 `unchanged` 为 `true` 时为 `PASS`。

错误码：`READ_ERROR`、`ENCODING_ERROR`、`JSON_ERROR`、`DUPLICATE_KEY`、`NONFINITE_NUMBER`、`INVALID_UNICODE`、`INVALID_TYPE`、`MISSING_FIELD`、`INPUT_CHANGED`、`RECHECK_ERROR`、`INTERNAL_ERROR`。`INTERNAL_ERROR` 是防御性兜底，不用于替代已知输入错误的分类。

## 退出码

| 退出码 | 含义 |
|---:|---|
| 0 | 所有显式输入通过有限结构检查，且两次读取摘要一致 |
| 1 | 至少一个输入读取失败、解码失败、解析失败、结构失败、哈希变化或无法复核哈希 |
| 2 | 无输入路径或其他无效 CLI 参数 |

单个文件失败不会阻止后续文件继续检查。

## 测试

`s3/tests/test_strategy_check.py` 使用 `unittest`、`tempfile` 和 `subprocess` 覆盖：正常单条和多条、多个输入文件、未确认取值类型、未知字段、空数组、根和成员类型、所有必填字段缺失、错误路径、多错误与索引、损坏 JSON、非法 UTF-8、BOM、NaN/Infinity、重复键、缺失文件和目录、无效权限模拟、二次读取变化和失败、中文空格路径、`--help`、无参数、文本和 JSON 输出以及退出码。另有针对孤立高/低代理字符的反向测试：tag、嵌套值、对象键均拒绝为 `INVALID_UNICODE`；合法中文、实际 Unicode 字符和正常代理对仍通过；非法文件与合法文件在两种顺序和两种输出模式下都完整报告。所有样本和测试数据均为原创合成内容。
