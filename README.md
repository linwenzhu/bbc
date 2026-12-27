# BBchannel 3.95 静态分析与反编译验证

2026-12-27 · macOS 26.6.2 · Apple Silicon ARM64

## 结论

**PASS** 下载包的版本标记、64 位主程序大小、归档条目数和 10 个核心模块的代码对象数均与 Windows 记录吻合。1004 个提取文件逐项比对通过，CPython 3.6.15 全部可读。此前记录未提供 Windows SHA-256，跨机器逐字节同一性为 **BLOCKED**。

**FAIL** 整体反编译。按完整输出、Python 3.6 静态编译及函数签名一致三项判据，uncompyle6 通过 7/13（53.85%），其中核心模块 6/10（60%）。备选 pycdc 另通过 errors，合计 8/13（61.54%）。样本按业务用途选取，比例只适用于本次测试。

**PASS** 静态定位了程序入口、战斗启动、策略导入与使用、截图与识别链路。外部工具可以围绕现有 JSON 文件开展离线检查。战斗选卡和界面模块的完整还原仍有障碍。

本次只读原始 ZIP，在独立 work 目录解包。仅使用已安装工具和本地编译的 CPython 处理字节码。没有启动 BBchannel、执行目标字节码或反编译结果，也没有修改原程序、绕过授权或发布修改版。报告中的函数名和偏移均来自静态检查。

## 交付文件复核

**PASS** 8 个模块通过静态编译和签名检查。重新编译后，307 个代码对象中有 248 个匹配指令、常量表、参数、标志、名称和闭包。5 个模块编译失败。详见[复核记录](verification.txt)。

**FAIL** 完整源码恢复。另有 14 个带相同作者标记的模块尚未反编译。战斗模块超时输出主要是解析器诊断，不能用作完整战斗代码。

本仓库提供报告、复核记录和自编脚本。运行脚本需要在本地准备研究目录及相应输入。原始程序、数据、提取文件及反编译结果均在本地保留。

## 1. 文件与环境

| 状态 | 项目 | 实测 |
|---|---|---|
| PASS | 原始包 | ~/Downloads/BBchannel.zip，1,522,701,746 字节 |
| PASS | ZIP SHA-256 | `0fe8720bec585954de2bb69c96302b2af6d97d36fa661d4dd72b067408cb0947` |
| PASS | 目标 | BBchannel/dist/BBchannel64/BBchannel.exe，6,349,523 字节，PE32+ GUI x86-64 |
| PASS | EXE SHA-256 | `9ae07a667eb3705a5775bef56c50f9d476aeb5ea5d856022d787d5ff7b20f102` |
| PASS | 包内 updateInfo.txt | `base_version = 3.62`，`this_version = 3.95` |
| PASS | 选取文件解压 | 7-Zip 返回 Everything is Ok。另有 32 位和 debug 版本，本次选普通 64 位版 |
| PASS | 主机工具 | Homebrew 7.0.22，uv 0.12.23，7-Zip 26.06，默认 Python 3.15.2 |
| FAIL | 初次环境 | uv 默认缓存写入被拒，首次 PyPI 访问被沙箱拦截。改用 work/cache，获准访问后安装成功 |
| FAIL | 混装环境 | pyinstxtractor-ng 2026.7.3 固定 xdis 6.3.0，解析出的 uncompyle6 2.9.3 导入失败，报 `No module named 'xdis.code'` |
| PASS | 独立环境 | work/venv 用于提取，work/decomp 使用 uncompyle6 3.9.3、xdis 6.1.8、spark-parser 1.9.0。均为 CPython 3.11.16 |
| FAIL → PASS | 原生 3.6 | CPython 3.6.15 的 configure 首次拒绝 arm64。仅在本地源码副本补充 arm64 分支，按 Makefile 的 python.exe 目标编译。该文件是 ARM64 Mach-O，使用 -S 运行，启动时提示缺少平台库目录，实际 marshal、ast、compile 均可用 |

## 2. 归档及完整性

| 状态 | 检查 | 结果 |
|---|---|---|
| PASS | PyInstaller CArchive | 提取器识别为 PyInstaller 2.1+。MEI 签名偏移 6,349,435，88 字节尾部结构，包长 6,044,883，目录偏移 6,044,171（包内），目录长 624。Python 标志 36，python36.dll |
| PASS | 14 个条目 | 4 个内置模块、9 个脚本、1 个 PYZ-00.pyz。PYZ 长 5,908,718 字节 |
| PASS | PYZ | 头部 `50 59 5a 00 33 0d 0d 0a`，magic 3379，目录 991 个唯一条目。全部可直接 zlib 解压 |
| PASS | 文件对照 | 13 + 991 = 1004 个 .pyc。校验目录边界、长度、文件集合及内容。按归档中已有文件头原样比较，裸 marshal 数据补 12 字节 Python 3.6 头后比较。首次误按全部裸数据比较，struct.pyc 断言失败，修正后全通过 |
| PASS | 归档保护检查 | 未见 crypto_key 条目或需要解密的 PYZ 数据。只覆盖已检查的归档层 |
| BLOCKED | 运行时权限 | 未进入授权流程，未验证程序运行时访问控制 |

**FAIL** xdis 6.3.0 读取 998/1004。_pydecimal、plistlib、uuid、numpy/testing/_private/utils 出现 `struct.error: unpack requires a buffer of 2 bytes`。另有两个 future 模块报 UnicodeDecodeError。

**FAIL** xdis 6.1.8 读取 1002/1004。仅 future/backports/email/utils 和 future/utils/surrogateescape 仍报 UTF-8 解码错误，涉及字节 0xed。

**PASS** CPython 3.6.15 对全部 1004 个文件核对 magic、跳过 12 字节头，marshal.load 得到代码对象且无尾随数据。两版 xdis 的失败可定位到解析器兼容性，提取数据比对无差异。未执行这些对象。

## 3. 反编译验证

**PASS** 独立样本由本地 CPython 3.6.15 的 py_compile 生成，含默认参数、列表推导、类方法和 try/except。uncompyle6 输出与原始样本的 AST 完全一致，5 个代码对象的指令和名称表也一致。

测试按模块计数。首先检查进程状态、完成标记和错误信息，随后用 CPython 3.6.15 的 ast.parse 和 compile 检查输出，最后核对嵌套路径、函数名、参数名、位置参数、仅关键字参数和可变参数标志。compile 仅生成内存中的代码对象。代码对象数排除模块根，包含类、推导式、匿名函数等。签名数只计有名函数和方法。

| 模块 | 代码对象 | 函数签名 | uncompyle6 | 证据 |
|---|---:|---:|---|---|
| BBchannelUI | 666 | 519 | FAIL | 退出 0，输出 11,147 行，解析诊断混入第 6 行。servantSkillPop、masterSkillPop 的 LOAD_DEREF 及 setAssistMode 的 LOAD_FAST 报错 |
| FGObattle | 520 | 157 | FAIL | 初测 90 秒超时，复测 240 秒仍超时。保留 172,743 字节、2,623 行解析器诊断。未找到 Battle 类或其方法定义 |
| advancedSetting | 208 | 151 | FAIL | 第 867 行列表推导式残缺，括号不匹配 |
| unlimitedPool | 122 | 46 | FAIL | 第 34 行 DrawFinish 类体出现非法 return |
| device | 101 | 85 | PASS | 85/85 签名，76/102 指令及名称表匹配 |
| servantSelector | 65 | 43 | PASS | 43/43，61/66 |
| imageRecognition | 50 | 31 | PASS | 31/31，36/51 |
| mumudevice | 28 | 26 | PASS | 26/26，19/29 |
| gameCrushRestart | 20 | 10 | PASS | 10/10，19/21 |
| mumuApi | 13 | 12 | PASS | 12/12，13/14 |
| consts | 6 | 4 | FAIL | 第 142 行模块顶层 return |
| errors | 20 | 0 | FAIL | 第 8 行 UserStop 类体 return，多个空异常类同样出错 |
| bbcmd | 2 | 2 | PASS | 2/2，3/3 |

**FAIL** 严格比对中，7 个通过模块共有 227/286 个代码对象匹配，分母含模块根。比较项为嵌套路径、co_code、co_names、co_varnames、co_freevars、co_cellvars。其余 59 个存在差异。该指标未比较常量值，也未验证行为。不能把签名匹配或指令匹配当作原始源码或功能等价证明。

**FAIL** 仅检查 AST 会误判。errors、consts、unlimitedPool 均能构建 AST，但编译时报 `return outside function`。原始空类尾部是 LOAD_CONST None 和 RETURN_VALUE，反编译器将隐式结束错误地输出为显式 return。

### 独立函数测试

对 10 个指定代码对象调用 uncompyle6.main.decompile，使用原参数名包装函数体再静态编译。此项只验证局部输出可编译，不计入模块成功率。原文误记为 9 个，实际为 6 个通过、4 个失败。详见 [S2-R1 复核](s2/REPORT.md)。

| 状态 | 对象 | 结果 |
|---|---|---|
| PASS | BBchannelWindow.startBB、Start.startScript.run、OperateSettingBtn.saveOperateOrder | 3 个界面相关函数体通过 |
| PASS | Battle.run、Battle.argsInit | 2 个战斗函数体通过 |
| PASS | LoadStrategy.load.load | 导入选中方案的内部回调通过 |
| FAIL | Battle.pickCardsByStrategy | ParserError，LOAD_CODE，偏移 0 |
| FAIL | Battle.fight | SourceWalkerError，解析中止 |
| FAIL | LoadStrategy.load、LoadStrategy.load.window | 两者均在列表推导回调处产生括号错误。原字节码有两个 <listcomp>，分别调用 set 和 get/set，后者含 UNARY_NOT |

### 备选工具

| 状态 | 工具及范围 | 结果 |
|---|---|---|
| FAIL | decompyle3 3.9.3，advancedSetting | 返回 0，但明确报告 Unsupported Python version, 3.6 |
| PASS | pycdc，errors | 输出 20 个异常类，编译通过，21/21 个对象的指令及名称表匹配 |
| FAIL | pycdc，独立样本 | 退出 1，Unexpected end of stream |
| FAIL | pycdc，consts | 退出 0，栈未清空警告，输出第 118 行语法错误 |
| FAIL | pycdc，unlimitedPool、advancedSetting、FGObattle | 三者均被 SIGSEGV 终止，返回 -11。FGObattle 另报 MAP_ADD 不支持 |
| FAIL | pycdc，BBchannelUI | 退出 1，Unsupported Node type: 12、std::bad_cast |

pycdc 使用 GitHub zrax/pycdc 的 master 源码快照，包 SHA-256 为 `7fa8ac83b02260988d7fdfd76e9d98b4461d76ab464d9a39052f0ec67d59639a`。本机没有 cmake，按 CMakeLists.txt 的源文件清单直接用 clang++ 编译。

## 4. 架构与接口

以下偏移是各代码对象内的字节偏移。均可用 xdis 对原始 .pyc 复查。

| 状态 | 路径 | 静态依据 |
|---|---|---|
| PASS | 应用入口 | CArchive 中 BBchannelUI 是最后一个 s 条目。模块偏移 1896–1916 检查 __main__，实例化 BBchannelWindow 并调用 startBB。startBB 偏移 88 加载 mainloop |
| PASS | 界面启动战斗 | BBchannelUI 偏移 654–658 从 FGObattle 导入 Battle。Start.startScript.run 偏移 56–74 创建 Battle，传入 master、次数、assistNPcolor 和 battleType，随后调用 run |
| PASS | 文件定位 | BBchannelUI 偏移 138 调用 chdir(basedir)。consts 模块偏移 42–46 获取当前目录，Consts 偏移 466–472 拼接 strategy 目录 |
| PASS | 策略导入 | LoadStrategy.load 偏移 54–60 使用 askopenfilename，初始目录 CT.StrategyPath，筛选 JSON。偏移 80–102 以 UTF-8 打开并调用 json.load。内部回调通过 tag、strategy 和 copyStrategySettings 复制选中条目 |
| PASS | 策略保存 | AdvancedST.saveStrategy.save 将策略放进 strategyTmp 或 extraStrategyTmp。OperateSettingBtn.saveOperateOrder 偏移 622–640 写入 master.SS，键形如 `round{轮次}_turn{回合}_strategy`，另有偏移 352–362 的 `round{轮次}_extraStrategy`。BBchannelWindow.saveJsons 将页面设置写入 scripts_settings.json |
| PASS | 战斗读取 | Battle.fight 偏移 564–600 从 self.SS.get 读取同形键，条件满足时调用 pickCardsByStrategy。后者使用 card2、card3、colorFirst 等字段。导入文件经界面设置进入战斗，尚无证据表明战斗每回合重新读取 JSON |
| PASS | 截图和操作 | PageFrame.__init__ 关联 FGOdevice。FGOdevice.snapshot 偏移 2–4 调用 snapshotDevice.snapshot，touch 偏移 48–50 调用 operateDevice.touch。device 引用 Android、Windows、LDdevice 和 Mumudevice 后端 |
| PASS | 图像识别 | imageRecognition.exist 偏移 54 在缺少截图时调用 device.updateScreen，偏移 72 调用 findBest。Template.findBest 调用 match 和 cv2.minMaxLoc，Template.match 偏移 160、394 调用 cv2.matchTemplate。截屏路径也调用 exist 检测连接状态 |
| PASS | MuMu | Mumudevice.snapshot → capture → nemu_capture_display。mumuApi.Mumuapi.__init__ 使用 ctypes.CDLL 并声明接口参数与返回类型 |
| PASS | 其他模块 | unlimitedPool 引用 servantSelector、imageRecognition、gameCrushRestart。gameCrushRestart 引用识别模块。主界面还引用 win32gui、win32con、pywintypes 等 Windows 依赖 |
| BLOCKED | 运行时行为 | 未测试真实设备、模拟器、战斗执行、图像识别准确率或配置写入效果 |

### 外部数据

**PASS** 17 个已提取 JSON 均能解析。5 个 strategy 样本各含一个对象，外层为数组，条目有 tag 和 strategy。5 个样本都具备 card1、card2、card3、breakpoint、colorFirst。每个卡位均含 type、cards、criticalStar、more_or_less。cards 样本中有数字、字符串和空数组。该检查只覆盖样本字段，尚未穷举取值约束。

**PASS** 另外有 3 个 settings 方案、UIsettings.json、scripts_settings.json、master_info.json、material_info.json、material_quality.json、3 份分区从者数据和 oldstrategys.json。旧策略文件有 7 条记录，AdvancedST.load_old 引用该文件。ExportStrategy.export.export 使用保存对话框和 json.dump。

**BLOCKED** 未确认稳定的插件协议、对外服务接口或正式配置规范。MuMu 原生接口属于设备适配路径。现有证据支持通过文件交换方案。

## 5. 二次开发评估与下一阶段

1. **优先做离线文件工具。** 以导入导出的 JSON 副本为输入，可以检查字段、比较方案、生成差异报告和整理备份。保留未知字段和原始类型，先用 5 个样本及旧格式验证。策略文本输入路径有 eval 引用，外部工具宜按数据解析，避免执行输入内容。
2. **继续静态验证核心逻辑。** 优先逐段核对 Battle.fight、pickCardsByStrategy 和高级设置回调的跳转、闭包与异常处理。对 59 个指令或名称表不一致的对象做差异定位，再用独立样本复现反编译器问题。
3. **需要作者配合的改动。** 修改内部战斗算法、界面、设备后端或移植 macOS，建议先取得对应源码、依赖清单和维护授权。若要验证真实导入或设备控制，需另行安排获授权的隔离 Windows 测试。当前任务止于静态研究。

## 6. 命令与复核

以下为实际使用的主要命令，工作目录为本次研究根目录。提取工具在 work/extract 内运行，编译分别在相应源码目录内运行。随附脚本只含研究代码及独立样本，不含目标程序、提取字节码或反编译输出。

```sh
rg --files --hidden -i ~/Downloads | rg -i 'bbchannel|fgo|\.(rar|7z|zip|exe)$'
uname -m
sw_vers
brew --version
uv --version
python3 -V
uv --cache-dir work/cache python list --only-installed
7zz l ~/Downloads/BBchannel.zip
shasum -a 256 ~/Downloads/BBchannel.zip
7zz x -so ~/Downloads/BBchannel.zip BBchannel/updateInfo.txt | xxd
7zz x ~/Downloads/BBchannel.zip -owork/input BBchannel/dist/BBchannel64/BBchannel.exe BBchannel/dist/BBchannel64/python36.dll "BBchannel/strategy/*" "BBchannel/settings/*" "BBchannel/*.json"
file work/input/BBchannel/dist/BBchannel64/BBchannel.exe
shasum -a 256 work/input/BBchannel/dist/BBchannel64/BBchannel.exe
uv --cache-dir work/cache venv --python 3.11 work/venv
uv --cache-dir work/cache pip install --python work/venv/bin/python pyinstxtractor-ng uncompyle6 xdis
work/venv/bin/uncompyle6 --version
uv --cache-dir work/cache venv --python 3.11 work/decomp
uv --cache-dir work/cache pip install --python work/decomp/bin/python "uncompyle6>=3.9.2"
work/decomp/bin/uncompyle6 --version
mkdir -p work/extract
(cd work/extract && ../venv/bin/pyinstxtractor-ng ../input/BBchannel/dist/BBchannel64/BBchannel.exe)
work/venv/bin/python work/check.py
work/decomp/bin/python work/check.py
work/decomp/bin/python work/arch.py > work/arch.log
work/decomp/bin/python work/evidence.py > work/evidence.log
curl -fLsS https://www.python.org/ftp/python/3.6.15/Python-3.6.15.tgz -o work/Python-3.6.15.tgz
tar -xzf work/Python-3.6.15.tgz -C work
```

在 CPython 的 configure 中为两处 `case /usr/bin/arch` 分支增加 `arm64) MACOSX_DEFAULT_ARCH="arm64" ;;`。第一次 make python 命中了同名目录，实际构建命令如下。

```sh
cd work/Python-3.6.15
CC="clang -Wno-error=implicit-function-declaration -Wno-error=incompatible-function-pointer-types" ./configure --without-ensurepip > ../configure.log 2>&1
make -j6 python.exe > ../build.log 2>&1
```

回到研究根目录。首次批量测试时限 90 秒，后续修改为 240 秒，分别复测两个大模块。脚本中 PASS 表示初筛，最终判定以 compare.py 及工具错误记录为准。

```sh
mkdir -p work/results
work/Python-3.6.15/python.exe -S work/native.py
work/decomp/bin/python work/test_decomp.py sample consts errors bbcmd mumuApi gameCrushRestart mumudevice imageRecognition servantSelector device unlimitedPool advancedSetting > work/short.log
work/decomp/bin/python work/test_decomp.py FGObattle > work/FGObattle.log
work/decomp/bin/python work/test_decomp.py BBchannelUI > work/BBchannelUI.log
work/decomp/bin/python work/functions.py > work/functions.log
work/Python-3.6.15/python.exe -S work/compare.py
uv --cache-dir work/cache venv --python 3.11 work/alt
uv --cache-dir work/cache pip install --python work/alt/bin/python decompyle3
work/alt/bin/decompyle3 work/extract/BBchannel.exe_extracted/PYZ-00.pyz_extracted/advancedSetting.pyc > work/alt.py
curl -fLsS https://codeload.github.com/zrax/pycdc/tar.gz/refs/heads/master -o work/pycdc.tar.gz
tar -xzf work/pycdc.tar.gz -C work
(cd work/pycdc-master && clang++ -std=c++11 -I. -O1 -o ../pycdc pycdc.cpp ASTree.cpp ASTNode.cpp bytecode.cpp data.cpp pyc_code.cpp pyc_module.cpp pyc_numeric.cpp pyc_object.cpp pyc_sequence.cpp pyc_string.cpp bytes/python_*.cpp)
work/decomp/bin/python work/backup.py
work/Python-3.6.15/python.exe -S work/compare.py work/backup
```

本地 CPython 源码包 SHA-256 为 `54570b7e339e2cfd72b29c7e2fdb47c0b7b18b7412e61de5b463fc087c13b043`。复核时使用仓库中的 work 目录。额外的 work/verify_delivery.py 需要本地 outputs/BBchannel-Python 下的 verified 和 partial 两组输出。
