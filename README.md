# DataPilot · 可复核的智能数据分析 Agent

Python 3.11　·　Streamlit　·　DuckDB　·　LangGraph　·　Codex CLI

> 先找净额最高的国家，再查该国销量前三的商品。

DataPilot 把自然语言问题拆成查询，用第一步的结果决定下一步筛选条件。你可以逐条检查 SQL、重算结果并导出图文报告。内置 42,481 条公开零售明细，支持 CSV 和 Excel。

[实验结果](evaluation/RESULTS.md) · [技术实现](docs/ENGINEERING.md) · [Codex Skill](integrations/codex/datapilot/SKILL.md) · [ChatGPT 插件](integrations/chatgpt/skills/datapilot/SKILL.md)

![DataPilot 主界面](docs/preview.png)

## 快速体验

Windows 双击 `start.bat`。其他环境在 Python 3.11 虚拟环境执行 `python -m pip install -r requirements.txt` 和 `python run.py`。首次安装需要联网。

**无需模型账号也可以演示。** 打开「评测回放」，保留默认 T04，点击「在公开样例上重新执行 SQL」。单次规划找到了净额最高的国家，接着请求用户提供国家名。多步分析把第一步查到的英国作为第二步的筛选条件，返回该国销量前三的商品。页面按留存的真实 SQL 在本机重算，不会发起新的模型请求。

[查看评测与失败案例](evaluation/RESULTS.md) · [查看技术实现](docs/ENGINEERING.md) · [早期验收记录](ACCEPTANCE.md)

## 三种使用方式

| 入口 | 适用场景 | 运行方式 |
|---|---|---|
| Web 工作台 | 上传、筛选、查询、绘图和离线回放 | 运行 `python run.py`。实时智能分析需要用户自己的 Codex 登录 |
| Codex Skill | 在当前对话里分析本地文件 | 由当前会话规划，Python 脚本计算，不再启动模型子进程 |
| ChatGPT 插件模板 | 在支持插件的 ChatGPT 客户端分析附件 | 使用当前对话的数据分析能力，具体可用性取决于账号和客户端 |

### 构建独立安装包

在仓库根目录运行 `python build_packages.py`。构建只用 Python 标准库，生成以下两个文件。构建时从仓库根目录加入共享模块和样例，请使用生成的包，不要直接安装 integrations 子目录。

- `dist/datapilot-skill.zip` 解压后，将 datapilot 文件夹放到个人技能目录，例如 `~/.codex/skills/`。用 Python 3.11 安装包内 scripts/requirements.txt 所列依赖，使用 `$datapilot` 提问。
- `dist/DataPilot-ChatGPT.zip` 在支持导入的 ChatGPT 网页版插件页添加 ZIP。它是独立模板，不连接作者的账号。参阅 [ChatGPT 插件说明](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)。

## Web 工作流程

```mermaid
flowchart TD
    A[CSV / Excel / 公开样例] --> B[Pandas 读取与筛选]
    B --> C[Streamlit 分析界面]
    C --> D[单次规划 · LangGraph]
    C --> E[多步分析 · Codex App Server]
    D --> F[JSON 计划]
    E --> G[七个原生工具]
    F --> H[SQLGlot 语法树校验]
    G --> H
    G --> I[统计与质量检查]
    H --> J[Arrow 注册 · DuckDB 内存查询]
    J -->|可选错误反馈| D
    J -->|有限结果预览| E
    J --> K[表格与图表]
    I --> K
    K --> L[离线 HTML / Markdown]
```

## 实验快照

| 策略 | 真实任务 | 产出查询表 | 最后一张表匹配 | 总耗时中位数 |
|---|---:|---:|---:|---:|
| 单次规划 | 4 | 4 | 3 | 6.06 秒 |
| 多步分析 | 4 | 4 | 3 | 22.61 秒 |

两组使用相同四题，不允许失败后重试。另有 3 个预设错误在一次修正后全部匹配。36 道参考题由 Pandas 和手写 SQL 交叉核对。真实请求只覆盖其中 4 个不同问题。结果用于发现流程差异，样本不足以估算实际业务准确率。

![按题回放](docs/replay.png)

## 智能分析

需要可在终端调用的 Codex CLI、有效登录和网络。本机验证版本为 0.178.0-alpha.5。运行 codex login status 检查登录。若 PyCharm 找不到 codex，请使用能执行 codex 的 PowerShell 启动 start.bat。命令行入口为 run.py。

选择「智能分析」，点击样例问题，再点击「开始分析」。默认单次规划。需要引用查询结果时，请先切换到「多步分析」。试问“先找净额最高的国家，再画该国销量前五商品柱状图”，随后追问“在刚才那个国家，排名第一的商品按日销量如何？画趋势图，说明峰值和范围。”。页面展示本地汇总、图表、执行步骤及 SQL。可下载带静态 SVG 图表的离线 HTML 或保留数据和 SQL 的 Markdown。表格至多 500 行，图形至多 50 行。

### 多步分析

- native.py 通过标准输入输出启动短期 codex app-server，使用实验性 dynamicTools 和 item/tool/call 协议。其他 CLI 版本可能存在兼容性差异。每个问题最多 10 次工具请求，限时 155 秒。一次用户提问可能包含多次模型推理，工具请求数不等于计费次数。
- analysis_tools.py 注册 query_data、quality、describe_data、detect_outliers、compare_groups、visualize_data、generate_report。模型逐步读取反馈并决定后续操作，可在错误后修正一次。失败 SQL 和成功步骤可在执行记录查看。多步分析默认允许纠错。
- 仅使用可向当前 Codex 服务分享的数据。多步模式会发送字段名与类型、问题、最近两轮成功问题和计划，以及各步统计结果的前 8 行 6 列，每格截取前 90 字。分组标签、极小分组及 SQL 可能暴露个人或商业信息。模型解读需核验。切回单次规划时不引用多步模式的上下文。

### 单次规划

- model.py 在临时工作目录用只读、短期的 codex exec 调用生成 JSON，运行状态库单独存放。登录仍由 CLI 处理。项目没有内置密钥，也不需要用户复制凭据。若在受限环境遇到错误 5，检查 CLI 对 .codex/installation_id 和临时目录的正常读写权限。此前开发沙箱权限仅在调试当轮有效。
- agent.py 通过 LangGraph 执行计划。每次最多 3 个独立步骤，可选择查询、质量检查、澄清。查询失败时可勾选额外一次调用重试。执行成功也应检查生成的 SQL 是否符合问题。摘要为本地统计模板，无法推断业务因果。
- panel.py 在当前页面保留最近 6 次请求。单次规划发送问题、字段名称与类型、同模式最近两轮成功问题及计划。重试还包括失败计划和简化错误类型。此模式不回传查询结果。用户输入和 SQL 中仍可能含敏感数据，请自行核对。更换数据或筛选范围会清空上下文。
- 手动分析、浏览、下载和运行单元测试不调用模型。智能分析及独立连通性测试使用当前登录账号的 Codex 额度。日常分析不依赖本地大语言模型。

## 运行

Windows 用户双击 start.bat。解压 ZIP 后，第一次运行需要 Python 3.11 和联网安装依赖，可能需要几分钟。启动后保持命令窗口打开，访问窗口打印的本机网址，按 Ctrl+C 停止服务。requirements.txt 固定核心依赖，requirements-lock.txt 记录本次 Windows 开发环境全部包版本，用于排查版本差异。

PyCharm 打开包含 app.py 的 DataPilot 文件夹，解释器选择项目下的 .venv/Scripts/python.exe，运行 run.py。若从源码新建环境，在项目目录执行以下 PowerShell 命令。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

## 三分钟演示

1. 进入图表分析，查看 42,481 条交易明细的每日净额。净额总计 £748,957.02。图表允许悬停、缩放和导出图片。
2. 把分组字段改成国家，选择柱状图、按结果降序，分组上限选 10。左侧选择国家筛选，观察指标和图表联动。筛选只提供含 2 至 100 个不同值的列。
3. 点击数据质量，查看客户编号缺失和重复行。重复按处理后的全行判断，保留首次出现的行，默认不对原始数据做去重。四分位距法仅提示离群候选。
4. 在 SQL 查询页运行默认示例。可将查询改为下方语句核对当前范围的净额。清空左侧筛选可恢复全表。
5. 上传自己的 CSV、XLS 或 XLSX。Excel 可切换工作表。移除上传文件即可回到样例。

```sql
SELECT COUNT(*) AS "明细数", ROUND(SUM("净额"), 2) AS "净额合计"
FROM data
```

## 使用范围

- 支持 UTF-8、GB18030 文本，识别逗号、分号和制表符。第一行是表头。空白视作缺失。每个文件最多 20 MB，单表最多 10 万行、300 列、200 万个单元格。工作簿解压上限 100 MB。金额、日期、编号等字段请核对自动识别结果。
- SQL 使用内存连接，仅接受针对 data 的单表 SELECT，设置了外部访问限制、超时中断及展示上限。仅供本地可信数据与查询，避免直接开放到公网或执行第三方提供的任意 SQL。导出的 CSV 保留原数据，打开外来文件时注意电子表格公式。
- 上传数据按会话保留在内存。只有提交智能分析问题才会通过 CLI 调用在线模型。
- check_codex.py 是单独的、可选的 CLI 连通性检查。在空临时目录向 Codex 发送一条固定短句，不带交易数据。可能消耗订阅额度。成功应输出 DATAPILOT_OK。登录状态和实际推理能力需分别验证。

## 验证

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe benchmark.py
.\.venv\Scripts\python.exe replay.py
```

engine.py 实现解析、质量统计、分组和查询。test_engine.py 覆盖 CSV 编码、空表、Excel 工作表、非数值列、查询限制和两种统计实现的一致性。

## 数据来源与变换

Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33). UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

sample/retail.csv 取自原始 Online Retail.xlsx 中 2010 年 12 月的明细，翻译列名，发票时间只保留日期，增加净额列（数量乘单价逐行保留两位小数）。保留负数量、原始缺失及重复记录。客户编号为源数据中的匿名标识。样例不代表全年经营情况，净额不等于利润。
