# S2-R1 反编译验证与阻塞定位

2026-12-27 · [Issue #1](https://github.com/linwenzhu/bbc/issues/1) · 基线 71d615c

**结论** 暂停完整工程恢复，优先评估外部离线扩展。战斗选卡和战斗主流程仍无法通过解析。能编译的局部输出也存在指令和常量差异，无法据此确认战斗行为。

| 验收项 | 结果 | 证据 |
|---|---|---|
| 一键复核与缺失输入 | PASS | 完整模式退出 0。缺少 EXE 和缺少解释器的两次负向测试均退出 1，给出 BLOCKED 和缺失路径 |
| 独立样本 | PASS | 9 个样本全部完成，6 个结构匹配，3 个稳定复现编译失败 |
| 核心模块定位 | PASS | 原 10 个函数和补充 14 个对象逐项验证，含 2 个限时阻塞 |
| 统计校对 | PASS | 纠正原文的 9 个为 10 个。复核原始 13 个模块的对象和签名 |
| 完整反编译 | FAIL | 原工具通过 7/13，另有 1 个模块由 pycdc 通过。核心模块仅 6/10 通过编译和签名检查 |
| 功能等价及实际运行 | BLOCKED | 本轮只做静态比较，未执行任何目标代码或反编译代码 |
| 外部备选方案 | PASS | 完成最小验证设计，未开发功能 |

## 环境和命令

macOS 26.6.2 ARM64，uv 0.12.23，CPython 3.11.16 驱动，CPython 3.6.15 编译，uncompyle6 3.9.3，xdis 6.1.8，spark-parser 1.9.0，click 8.5.1，six 1.17.0。依赖见 [requirements.txt](requirements.txt)。实际从本地研究目录运行以下命令。完整模式复用了上轮环境和文件。

```sh
work/decomp/bin/python work/github-check/s2/run.py > work/s2-run.jsonl
work/decomp/bin/python work/github-check/s2/run.py --root work/github-check --py36 work/Python-3.6.15/python.exe
work/decomp/bin/python work/github-check/s2/run.py --py36 work/missing-python
```

首次运行时本地精简版 CPython 缺少 _sysconfigdata_m_darwin_darwin，加载 site 失败。改用 -S 后，独立样本编译和原生比较通过。复现方法见[运行说明](README.md)，逐项结果见[测量记录](results.jsonl)。

**PASS** 输入 EXE 哈希一致，归档核对耗时 1.779 秒，14 个 CArchive 条目、991 个 PYZ 条目、1004 个 .pyc 内容一致。xdis 6.1.8 单独解析 1002/1004，两个 future 模块的 UnicodeDecodeError 仍为 **FAIL**。上轮 CPython 3.6.15 的 marshal 复核通过全部文件。

## 统计定义与修正

13 个选测模块共有 1834 个代码对象，含 13 个模块根。排除根后为 1821 个。10 个核心模块为 1803 个含根、1793 个不含根。代码对象可包含类体、推导式、匿名函数和生成器。1086 个有名函数或方法签名中，286 个带 CO_NESTED 标志。签名统计按 CO_OPTIMIZED 且名称不以尖括号开始计数，保留嵌套路径、参数名和类别。

**PASS** 原先 8 个通过的模块重新编译后，签名总计 209/209 一致，含根的 307 个对象有 248 个匹配，274 个跳转序列一致，306 个常量表一致。原 7 个 uncompyle6 模块的 227/286 使用较少字段，另加 pycdc 的 errors 后为 248/307。其余 5 个交付文件仍不能编译。此处复查既有输出，没有重新运行大模块反编译。

完整字段匹配包括参数计数、标志、指令字节、名称、局部变量、自由变量、闭包变量和带类型的常量。子代码对象单独计数，父对象仅保留子对象名称。忽略行号与文件路径。跳转匹配包括无跳转的对象。函数级测试按原参数名和闭包关系构造最小包装，仅检查函数体，不检查默认值和装饰器。根匹配与子对象匹配分开记录。

## 独立 Python 3.6 样本

原始样本通过 py_compile 编译，使用 uncompyle6 命令行读取，输出交给 CPython 3.6.15 compile 及静态比较。9 个样本耗时合计 0.740 秒。工具 PASS 表示退出 0 且有完成标记，编译和结构另判。失败后无法比较的字段标记 BLOCKED。

| 样本或对象 | 秒 | 工具 / 退出码 / 行数 | 编译 | 根匹配 | 匹配数 | 错误或差异字段 |
|---|---:|---|---|---|---:|---|
| baseline | 0.103 | PASS 0 / 12 | PASS | PASS | 3/3 | 一致 |
| branch | 0.085 | PASS 0 / 17 | PASS | PASS | 2/2 | 一致 |
| closure | 0.075 | PASS 0 / 16 | PASS | PASS | 3/3 | 一致 |
| closure_flow | 0.086 | PASS 0 / 26 | PASS | PASS | 3/3 | 一致 |
| empty_class | 0.074 | PASS 0 / 12 | FAIL L10 | BLOCKED | — | 'return' outside function |
| empty_module | 0.075 | PASS 0 / 17 | FAIL L15 | BLOCKED | — | 'return' outside function |
| flow | 0.084 | PASS 0 / 31 | PASS | PASS | 2/2 | 一致 |
| lambda_list | 0.079 | PASS 0 / 12 | FAIL L10 | BLOCKED | — | invalid syntax |
| nested | 0.079 | PASS 0 / 16 | PASS | PASS | 5/5 | 一致 |

**FAIL** 普通列表推导通过，但匿名回调中的列表推导输出了残缺的 `lambda: [)`。空异常类和含主入口判断的模块均产生非法独立 return。三者均返回成功状态，说明只看退出码会产生误判。

**PASS** 普通闭包、带 nonlocal 和循环的闭包、分支、嵌套推导及带 try/except/finally 的循环都匹配。不能把目标中的解析失败概括为所有闭包或复杂控制流均不支持。

## 函数级复测

每个对象单独调用 uncompyle6.main.decompile，工具时限 5 秒。原表列出 3 个界面、4 个战斗和 3 个高级设置对象，总计 **10 个**。原文误写 9 个，已修正。6 个可编译，仅 3 个根对象完全匹配。通过编译的子树中有 21/29 个对象匹配。耗时合计 4.962 秒。

| 样本或对象 | 秒 | 工具 / 退出码 / 行数 | 编译 | 根匹配 | 匹配数 | 错误或差异字段 |
|---|---:|---|---|---|---:|---|
| BBchannelUI · BBchannelWindow.startBB | 0.107 | PASS 0 / 12 | PASS | PASS | 1/1 | 一致 |
| BBchannelUI · Start.startScript.run | 0.122 | PASS 0 / 20 | PASS | PASS | 1/1 | 一致 |
| BBchannelUI · OperateSettingBtn.saveOperateOrder | 2.220 | PASS 0 / 302 | PASS | FAIL | 5/9 | instructions, constants |
| FGObattle · Battle.run | 0.363 | PASS 0 / 118 | PASS | FAIL | 2/5 | constants |
| FGObattle · Battle.fight | 1.136 | FAIL 1 / 0 | BLOCKED | BLOCKED | — | SourceWalkerError |
| FGObattle · Battle.pickCardsByStrategy | 0.218 | FAIL 1 / 0 | BLOCKED | BLOCKED | — | ParserError |
| FGObattle · Battle.argsInit | 0.421 | PASS 0 / 487 | PASS | FAIL | 11/12 | instructions, constants |
| advancedSetting · LoadStrategy.load | 0.154 | PASS 0 / 78 | FAIL L37 | BLOCKED | — | invalid syntax |
| advancedSetting · LoadStrategy.load.load | 0.109 | PASS 0 / 21 | PASS | PASS | 1/1 | 一致 |
| advancedSetting · LoadStrategy.load.window | 0.112 | PASS 0 / 40 | FAIL L33 | BLOCKED | — | invalid syntax |

### 补充定位

新增 14 项含 11 个函数、2 个类体和 1 个模块根，耗时合计 14.870 秒。7 个可编译，只有 Template.findBest 根对象完全匹配。子树内 2/8 个对象匹配。两个超时对象按 BLOCKED 处理。

| 样本或对象 | 秒 | 工具 / 退出码 / 行数 | 编译 | 根匹配 | 匹配数 | 错误或差异字段 |
|---|---:|---|---|---|---:|---|
| BBchannelUI · Skill.click.servantSkillPop | 5.004 | BLOCKED 超时 | BLOCKED | BLOCKED | — | 5 s timeout |
| BBchannelUI · Skill.click.masterSkillPop | 0.783 | FAIL 1 / 0 | BLOCKED | BLOCKED | — | ParserError |
| BBchannelUI · Servant.setAssistMode | 0.137 | FAIL 1 / 0 | BLOCKED | BLOCKED | — | ParserError |
| unlimitedPool · DrawFinish | 0.086 | PASS 0 / 7 | FAIL L8 | BLOCKED | — | 'return' outside function |
| errors · UserStop | 0.081 | PASS 0 / 7 | FAIL L8 | BLOCKED | — | 'return' outside function |
| consts · <module> | 0.137 | PASS 0 / 142 | FAIL L142 | BLOCKED | — | 'return' outside function |
| device · FGOdevice.getOffset.calc | 1.216 | PASS 0 / 77 | PASS | FAIL | 0/1 | instructions, constants |
| device · FGOdevice.snapshot | 1.423 | PASS 0 / 83 | PASS | FAIL | 0/1 | instructions |
| imageRecognition · Template.match | 0.348 | PASS 0 / 63 | PASS | FAIL | 0/1 | instructions |
| imageRecognition · Template.findBest | 0.099 | PASS 0 / 22 | PASS | PASS | 1/1 | 一致 |
| imageRecognition · exist | 0.170 | PASS 0 / 30 | PASS | FAIL | 0/1 | instructions |
| imageRecognition · wait | 0.178 | PASS 0 / 34 | PASS | FAIL | 0/1 | instructions |
| FGObattle · Battle.useSkill | 5.004 | BLOCKED 超时 | BLOCKED | BLOCKED | — | 5 s timeout |
| FGObattle · Battle.useSkill.checkCondition | 0.204 | PASS 0 / 41 | PASS | FAIL | 1/2 | instructions, constants |

**FAIL** Battle.pickCardsByStrategy 的 12 个对象子树及 Battle.fight 的 17 个对象子树在反编译阶段中断，之前的错误分别为 LOAD_CODE 和解析中止。不能把整个子树都判为独立失败。Battle.run 仅根常量有差异，子对象另有差异。Battle.argsInit 为 11/12，根指令和常量有差异。

**FAIL** LoadStrategy.load.window 的 6 个对象包含匿名回调与列表推导。其外层导入函数也受影响，内部实际复制设置的回调单独通过。两个空异常类及 consts 模块根的非法 return 可在独立样本复现。单独复测类体时用类语境编译。

**BLOCKED** Skill.click.servantSkillPop 和 Battle.useSkill 超时。另两个 UI 对象报 ParserError。上一轮完整 UI 输出已记录 LOAD_DEREF 和 LOAD_FAST 相关诊断，本轮没有推断具体修复。device 的坐标计算、截图及 imageRecognition 的 match、exist、wait 仍有指令差异，不能由模块编译成功推断这些路径等价。

## 最小外部验证设计

仅设计一个离线策略文件检查器。输入为用户授权的 5 份策略 JSON 副本及一份手工创建的缺字段样本。只读解析 UTF-8 JSON，逐条列出 tag、三个卡位、breakpoint 和 colorFirst，保留数字、字符串及空数组类型，报告缺字段的记录索引。验收预期是 5 份有效样本全部可读，缺字段样本准确定位，输入哈希不变。无需启动游戏、写入原配置或执行表达式。此项尚未开发或运行。

本轮只提交原创样本、检查代码、环境说明和测量结果。原程序、字节码、反编译输出和用户数据保留在本地。
