# 劳法智答（Labor Law Agent）

## 一、项目简介

劳法智答是一个面向企业 HR 与普通劳动者的劳动法合规问答助手。用户用大白话提问，系统先检索本地劳动法知识库，再依据检索到的条文作答，并在每条结论后标注《法律名称》第X条；涉及离职补偿、加班费时，系统会调用计算工具给出公式与金额。

它解决的核心问题是：通用大模型回答法律问题时容易「编条文、编条号、编金额」，普通用户又很难核对。本项目把「检索」和「计算」从模型手里拿走，做成可检查的工具，模型只负责组织语言。检索不到依据时，系统会明确说「知识库未收录」，而不是硬编一个答案。

项目基于 ModelScope-Agent（ms-agent 1.x）开发，前端使用 Streamlit，模型通过阿里云百炼 DashScope 调用。

---

## 二、功能列表

### 必做功能

- [x] 法规问答：用户输入劳动法问题 → 智能体调用 `search_labor_law` 检索本地条文 → 模型基于条文生成带《法律名称》第X条标注的回答。
- [x] 引用展示：前端展示本次回答实际检索到的条文全文，用户可逐条核对。
- [x] 离职补偿测算：用户提供月工资、工作年限、解除类型 → 调用 `calculate_severance` 给出 N / N+1 / 2N 的公式、月数、金额与适用前提。
- [x] 加班费测算：用户提供月工资与三类加班工时 → 调用 `calculate_overtime_pay` 按 21.75 天/月、8 小时/天折算。
- [x] 无依据拒答：检索结果为空时，明确提示知识库未收录，不编造法条。
- [x] 工具轨迹：前端可展开查看智能体调用了哪些工具、传了什么参数、返回了什么。
- [x] 知识库浏览：按法律分组查看全部条文，支持关键词过滤。
- [x] 双后端：`ms_agent`（主实现）与 `openai_compat`（备用/排障）共用同一套工具与提示词。

### 可选 / 加分功能

- [x] 本地 BM25 检索 + 中文二元组 + 同义词扩展，零额外依赖，检索结果可解释。
- [x] 检索调试：在知识库页签输入自然语言问题，直接查看 BM25 召回结果、匹配度与原文。
- [x] 富界面与主题：深青主题、Hero、能力卡片、引用卡片、工具轨迹；仓库已附带一套 `assets/` 图片，缺失时自动回退 CSS。
- [x] 端到端自动化测试：用本地模拟 OpenAI 兼容服务验证两个后端的完整工具调用链路，无需真实 Key。
- [x] 三倍社平工资封顶与十二年年限上限的补偿测算。
- [ ] 多轮追问中的指代消解（当前已带历史消息，但未做专门的指代改写）。
- [ ] 地方法规与判例库扩展。

> 演示时建议按「法规问答 → 引用核对 → 补偿测算 → 无依据拒答 → 工具轨迹」的顺序讲。

---

## 三、技术栈

| 层次 | 选型 | 版本 | 为什么选它 |
|---|---|---|---|
| 模型 | qwen-max（默认；演示实测 qwen4-35b-a3b） | 以百炼控制台为准 | 中文法律文本理解与指令遵循较强，OpenAI 兼容端点接入成本低 |
| 智能体框架 | ModelScope-Agent（ms-agent `LLMAgent`） | 1.7.0 | 课程指定框架，天然支持工具编排、多轮循环与配置驱动 |
| 工具适配 | 自定义 `ToolBase` 本地工具服务 | — | ms-agent 只识别 `ToolBase`/MCP，本地适配器可复用同一套工具 |
| 知识库 / 检索 | 纯 Python BM25 + 中文二元组 + 同义词扩展 | — | 语料 113 条、术语密集，BM25 足够且零依赖、启动快、可解释 |
| 前端 | Streamlit | 1.67.x / 1.68.x | Python 单文件即可做聊天界面，适合课程演示 |
| 测试 | pytest | 9.x | 覆盖检索、计算、配置与双后端端到端链路 |
| 运行环境 | Python | Python 3（实测 3.11 / 3.13） | 不限制具体小版本，两个版本均已跑通测试 |

---

## 四、环境准备与运行（最重要的一节）

### 4.1 环境要求

| 项目 | 要求 |
|---|---|
| Python | Python 3 即可（实测 3.11 / 3.13；其他版本也可直接运行，若依赖不兼容可换 3.11 / 3.13） |
| 系统 | Windows / macOS / Linux |
| 网络 | 需要联网调用阿里云百炼 DashScope |
| 其他 | 无需 GPU；无需本地向量库 |

### 4.2 一键启动（推荐，换电脑第一步）

目标电脑先安装任意 **Python 3**（实测 3.11 / 3.13），安装时勾选 `Add python.exe to PATH`。然后：

- Windows：双击 `start.bat`
- macOS / Linux：在项目目录执行 `bash start.sh`

首次运行会自动完成四件事：

1. 创建项目内的 `.venv` 虚拟环境；
2. 安装 `requirements.txt` 中的依赖（完整依赖约 5–15 分钟，视网络而定；轻量模式约 1–3 分钟）；
3. 从 `.env.example` 生成 `.env`；
4. 启动 Streamlit 并打开浏览器。

> `.venv` 与当前电脑和路径绑定，换电脑时不要复制；让 `start.bat` / `start.sh` 重新创建即可。
> `.env` 也不要复制，目标电脑填自己的 Key。

首次启动会提示缺少 `DASHSCOPE_API_KEY`。用记事本打开项目根目录的 `.env`，
把 `DASHSCOPE_API_KEY=在这里填你的_API_Key` 改成你的百炼 Key，保存后重新运行
`start.bat` 即可。只想先看界面和知识库时，不填 Key 也能启动，问答区会提示未配置。

如果完整依赖太大、校园网较慢，或目标电脑磁盘空间紧张，使用轻量模式：

```powershell
start.bat --lite
```

轻量模式只安装 `requirements-lite.txt`，跳过 `ms-agent` 及其大依赖，自动切换为
`openai_compat` 后端；工具调用、RAG 检索和金额计算功能保持一致，只是不经过
ModelScope-Agent 主后端。需要演示主后端时，再执行默认的 `start.bat` 安装完整依赖。

已有 conda 环境、不想再建 `.venv` 时，可以指定 Python：

```powershell
# Windows PowerShell
$env:LABOR_AGENT_PYTHON="D:\miniconda\envs\ms_agent\python.exe"
.\start.bat
```

```bash
# macOS / Linux
LABOR_AGENT_PYTHON=/path/to/python3 bash start.sh
```

只检查环境、不安装也不启动：

```bash
python run.py --check
# 或
start.bat --check
```

**后台启动（可选）**：

```powershell
# Windows
start.bat --background
# 或 .\start.bat -b；轻量模式可写 start.bat --lite --background
```

```bash
# macOS / Linux
bash start.sh --background
```

依赖安装和首次配置仍在当前终端完成；Streamlit 启动后转入后台，关闭终端窗口服务也会继续运行。默认地址仍是 http://localhost:8501，日志写入 `.runtime/streamlit.log`，运行记录在 `.runtime/streamlit.pid`。再次执行 `--background` 若检测到服务已在运行，会提示 PID 而不会重复启动。

停止后台服务：

```powershell
start.bat --stop
# 或
python run.py --stop
```

**制作换机压缩包**（可选）：

```bash
python scripts/build_portable_zip.py
```

生成在外层目录的 `labor_law_agent_portable.zip`（不会放进项目里），会自动排除
`.env`、`.venv`、`.runtime`、缓存和日志。不要把自己的真实 API Key 打进压缩包发给别人；
到新电脑解压后，按上面的步骤重新填写 `.env` 即可。

> **提交前注意**：不要直接压缩整个 `labor_law_agent/` 目录，因为本机 `.env` 里有真实
> Key。提交或发给别人时请使用上面生成的换机压缩包，或手动排除 `.env`、`.venv`、
> `.runtime`、缓存和日志。

### 4.3 手动安装

```bash
# 1. 克隆仓库
git clone https://github.com/zws2005/labor-law-agent.git
cd labor_law_agent

# 2. 创建虚拟环境
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 3. 安装依赖
pip install -r requirements.txt
```

> 如果 `ms-agent` 安装较慢，可直接执行 `pip install -r requirements-lite.txt`，并在 `.env` 中设置 `AGENT_BACKEND=openai_compat`，先用轻量后端跑通。

### 4.4 配置

```bash
# Windows
copy .env.example .env
# macOS / Linux
cp .env.example .env
```

然后编辑 `.env`，至少填写：

```
DASHSCOPE_API_KEY=你的百炼_API_Key
MODEL_NAME=qwen-max
AGENT_BACKEND=ms_agent
```

`.env.example` 中每个变量都有注释说明。真实 Key 只写在 `.env`，该文件已在 `.gitignore` 中，仓库里只有占位符。

> 百炼 API Key 获取：登录 https://bailian.console.aliyun.com/ → API-KEY → 创建。

### 4.5 运行

```bash
streamlit run app.py
```

浏览器会自动打开（默认 http://localhost:8501）。没有自动打开时手动访问该地址。

侧边栏「页面背景」可随时在「浅色 / 深色」之间切换，切换只更新样式、不刷新页面，文字与卡片颜色会平滑过渡。

### 4.6 验证是否跑通

**第一步：不消耗 API 配额的最小验证**

```bash
python scripts/smoke_test.py
```

实际输出（2026-12-15 在本机 Python 3.13.2 环境运行）：

```text
============================================================
知识库：113 条条文，12 部法规
  - 中华人民共和国劳动合同法：41 条
  - 中华人民共和国劳动合同法实施条例：8 条
  - 中华人民共和国劳动法：10 条
  - 职工带薪年休假条例：4 条
  - 企业职工带薪年休假实施办法：5 条
  - 女职工劳动保护特别规定：5 条
  - 工资支付暂行规定：5 条
  - 最低工资规定：3 条
  - 中华人民共和国社会保险法：11 条
  - 工伤保险条例：8 条
  - 劳务派遣暂行规定：5 条
  - 中华人民共和国劳动争议调解仲裁法：8 条
文档对象：113 个
============================================================
检索示例：公司没签劳动合同，可以主张二倍工资吗？
  [34.45] 《中华人民共和国劳动合同法实施条例》第六条 未及时订立书面劳动合同的二倍工资与补订
  [32.3246] 《中华人民共和国劳动合同法》第八十二条 未订立书面劳动合同的二倍工资
  [30.688] 《中华人民共和国劳动合同法》第十条 建立劳动关系应当订立书面劳动合同
============================================================
补偿测算示例：月薪 10000，工作 2.5 年，违法解除
  公式：2 × 10000.00 × 3 = 60000.00
  金额：60000.0 元
加班费测算示例：月薪 21750，工作日 8 小时 + 法定节假日 3 小时
  公式：时薪 = 21750.00 ÷ 21.75 ÷ 8 = 125.00 元；合计 = 1.5×8h + 2×0h + 3×3h = 2625.00 元
  合计：2625.0 元
============================================================
最小验证通过。下一步：配置 .env 后运行 streamlit run app.py
```

**第二步：运行测试**

```bash
pytest -q
```

预期结果：`61 passed`。

**第三步：完整界面验证**

1. 打开 http://localhost:8501，侧边栏应显示「API Key 已配置」；
2. 点击示例问题「公司没和我签书面劳动合同，可以主张二倍工资吗？」；
3. 应看到回答中出现《中华人民共和国劳动合同法》第八十二条、第十条或《中华人民共和国劳动合同法实施条例》第六条；
4. 展开「查看引用原文」能看到条文原文，展开「工具调用轨迹」能看到 `search_labor_law` 的参数与返回；
5. 再问「今天天气怎么样？」，系统应说明只处理劳动法问题；
6. 问「工作 2 年半、月薪 10000 元，公司违法辞退，赔偿金怎么算？」，应给出 2N = 60000 元及公式。

**真实模型实测（2026-12-14，`qwen4-35b-a3b`）**：`ms_agent` 检索问答约 7.75 s；`openai_compat` 检索问答约 4.39 s、检索 + 补偿计算约 8.72 s。两条链路分别调用了 `search_labor_law` 与 `search_labor_law + calculate_severance`，补偿结果为 2N = 60000 元。

### 4.7 常见调用错误

| 错误 | 原因 | 处理 |
|---|---|---|
| 403 `AllocationQuota.FreeTierOnly` | 百炼账户免费额度已用完 | 在百炼控制台充值，或关闭「仅使用免费额度」模式 |
| 429 `limit_requests` | 请求过于频繁或额度受限 | 稍等后重试，或在 `.env` 中换用其他模型 |
| 401 | API Key 无效 | 检查 `.env` 中的 `DASHSCOPE_API_KEY` |
| 404 `model_not_found` | 模型名不存在或未开通 | 检查 `.env` 中的 `MODEL_NAME` |
| `Invalid timeout ... httpx.Timeout` | 手动升级了不兼容的 `httpx2` | 重新执行 `pip install -r requirements.txt`，会装回 `httpx2==2.12.0` |
| `'streamlit' 不是内部或外部命令` | 没有激活 `.venv` 或依赖未安装 | 直接双击 `start.bat`，或先运行 `.venv\Scripts\activate` |

---

## 五、目录结构

```
labor_law_agent/
├── app.py                       # Streamlit 入口：问答、知识库、使用说明三个页签
├── run.py                       # 一键创建 .venv、检查配置并启动（支持 --background / --stop）
├── start.bat                    # Windows 双击启动
├── start.sh                     # macOS / Linux 启动
├── .streamlit/
│   └── config.toml              # 深青主题色，统一滑杆与输入框强调色
├── assets/                      # 界面素材（Hero、Logo、空状态、能力图标、头像、favicon）
│   └── README.md                # 素材命名与替换说明
├── agents/
│   ├── __init__.py
│   ├── core.py                  # 双后端智能体（ms_agent / openai_compat）
│   ├── prompts.py               # 系统提示词、拒答话术、免责声明
│   └── agent.yaml               # ms-agent 任务配置
├── knowledge_base/
│   ├── __init__.py              # 加载文档、缓存检索器、知识库概览
│   ├── retriever.py             # BM25 检索、中文二元组、同义词扩展
│   └── data/
│       └── labor_law.json       # 113 条劳动法条文（含来源、关键词）
├── tools/
│   ├── __init__.py              # 工具注册表 + 4 个业务工具的 schema
│   ├── registry.py              # Tool / ToolRegistry / 调用日志
│   ├── legal_tools.py           # 检索、补偿测算、加班费测算、范围查询
│   └── ms_agent_adapter.py      # 把本地工具包装成 ms-agent ToolBase
├── tests/
│   ├── conftest.py
│   ├── test_retriever.py        # 检索召回与边界
│   ├── test_tools.py            # 工具参数校验与金额计算
│   ├── test_agent_core.py       # 配置、缺 Key、工具适配
│   └── test_agent_e2e_mock.py   # 本地模拟 LLM，验证双后端完整链路
├── scripts/
│   ├── smoke_test.py            # 无需 Key 的最小验证脚本
│   └── build_portable_zip.py    # 生成不含密钥的换机压缩包
├── docs/
│   ├── 立项提案.md               # 提交物：选题与分工
│   ├── 架构设计.md               # 提交物 2
│   ├── AI协作披露.md             # 提交物 5
│   ├── 演示答辩大纲.md           # 提交物 4 的准备材料
│   ├── 提交前自检清单.md         # 提交前逐项核对
│   └── UI素材清单.md             # 可选图片的尺寸、提示词与放置路径
├── .env.example                 # 只含变量名与说明，不含真实 Key
├── .gitignore
├── requirements.txt             # 完整依赖（含 ms-agent）
├── requirements-lite.txt        # 轻量依赖（openai_compat）
└── README.md
```

---

## 六、使用指南（给用户看）

### 6.1 怎么用

1. 启动应用，确认侧边栏显示「API Key 已配置」；
2. 在「智能问答」页签底部输入问题，或直接点击示例问题；
3. 阅读回答后，查看「本次引用」，展开「查看引用原文」核对条文原文；
4. 如需看智能体如何工作，展开「工具调用轨迹」；
5. 点击「清空对话」可重新开始；切换后端或模型后会自动重建智能体。

### 6.2 输入输出示例

| 输入 | 输出 | 备注 |
|---|---|---|
| 公司没签书面劳动合同，可以主张二倍工资吗？ | 结论 + 《劳动合同法》第八十二条原文 + 适用前提（用工之日起超过一个月不满一年）+ 引用原文 | 检索命中实施条例第六条、第八十二条、第十条 |
| 试用期最长可以约定多久？ | 按合同期限分档说明一个月/二个月/六个月，并提示同一单位只能约定一次 | 检索命中第十九条 |
| 工作 2 年半、月薪 10000 元，公司违法辞退，赔偿金怎么算？ | 2N = 2 × 10000 × 3 = 60000 元，并说明 2N 与 N、N+1 互斥 | 调用检索 + 补偿测算 |
| 月薪 21750 元，工作日加班 8 小时、法定节假日加班 3 小时，加班费多少？ | 时薪 125 元；工作日 1500 元 + 法定节假日 1125 元，合计 2625 元 | 调用检索 + 加班费测算 |
| 今天天气怎么样？ | 说明本助手只处理劳动法相关咨询 | 无工具调用或检索为空 |
| 你能回答哪些问题？ | 列出知识库覆盖的 12 部法规与条文范围 | 调用 `list_law_topics` |

> 以上为输入输出示例，实际回答措辞以模型返回为准；金额测算结果由工具计算，不依赖模型心算。

### 6.3 已知限制

- 知识库当前 113 条精选条文，覆盖劳动合同法及实施条例、劳动法、职工带薪年休假条例及实施办法、女职工劳动保护特别规定、工资支付暂行规定、最低工资规定、社会保险法、工伤保险条例、劳务派遣暂行规定、劳动争议调解仲裁法 12 部法律法规，不包含地方法规、司法解释、判例与具体工伤赔偿标准；
- 检索采用关键词/BM25，不做语义向量检索，同义表达覆盖有限，复杂长问题可能召回不全；
- 金额测算只按用户输入套法定公式，不判断证据、事实与个案适用，不能替代律师意见；
- 未做用户登录、权限与多租户隔离，Session 数据只存在浏览器会话中；
- ms-agent 每次问答会重建智能体实例，首轮响应包含框架初始化耗时；
- 模型仍可能在组织语言时出错，回答中的条号需以「查看引用原文」中的原文为准。

---

## 七、二次开发指南

### 7.1 新增法规条文

编辑 `knowledge_base/data/labor_law.json`，追加一条：

```json
{
  "id": "lcl-xxx",
  "law": "中华人民共和国劳动合同法",
  "article": "第X条",
  "title": "条文主题",
  "category": "分类",
  "keywords": ["关键词1", "关键词2"],
  "text": "条文原文"
}
```

重启应用即可重建索引。`keywords` 会影响检索排序，建议补充用户口语说法（如「辞退」「N+1」「双倍工资」）。

### 7.2 新增工具

1. 在 `tools/legal_tools.py` 写函数，第一个参数是 `args: dict`，返回可 JSON 序列化的 dict；
2. 在 `tools/__init__.py` 的 `build_default_registry()` 中注册，并写清 `description` 与 `parameters`；
3. 重启应用。`description` 决定模型什么时候调用它，比实现更重要。

```python
def my_tool(args: Dict[str, Any]) -> Dict[str, Any]:
    """一句话说明这个工具做什么、什么时候该调用。"""
    value = str(args.get("value", "")).strip()
    if not value:
        raise ToolError("value 不能为空")
    return {"result": value}
```

### 7.3 切换智能体后端

侧边栏「智能体后端」可直接切换：

- `ms_agent`：ModelScope-Agent 主实现，使用 `agents/agent.yaml` 配置；
- `openai_compat`：DashScope 兼容端点 + 自管 function calling 循环，用于排障与对比。

两个后端共用 `tools/`、`knowledge_base/` 与系统提示词，业务代码无需修改。

### 7.4 关键配置项

| 配置项 | 说明 | 默认值 |
|---|---|---|
| `DASHSCOPE_API_KEY` | 百炼 API Key（必填） | 无 |
| `AGENT_BACKEND` | 默认后端 | `ms_agent` |
| `MODEL_NAME` | 模型名，默认 qwen-max，可按账号可用模型改为 qwen4-35b-a3b 等 | `qwen-max` |
| `DASHSCOPE_BASE_URL` | OpenAI 兼容端点 | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| `TEMPERATURE` | 生成温度 | `0.2` |
| `MAX_TOOL_ROUNDS` | 单次问答最多工具轮数 | `6` |
| `MAX_HISTORY_MESSAGES` | 带给模型的历史消息条数 | `12` |
| `RETRIEVAL_TOP_K` | 默认检索条数 | `4` |
| `MS_AGENT_CONFIG` | ms-agent 配置文件路径 | `agents/agent.yaml` |

### 7.5 依赖说明

- `ms-agent`：主框架，必需；
- `openai`：调用 DashScope 兼容端点，`openai_compat` 后端与 ms-agent 内部都会用到；
- `streamlit`：前端，必需；
- `dashscope`：保留用于后续直接调用 DashScope 原生 SDK；
- `python-dotenv`：可选，`agents/core.py` 已内置极简 `.env` 解析；
- `pytest`：测试，仅开发时需要。

### 7.6 界面素材

仓库已在 `assets/` 中附带一套统一风格的透明 PNG：`logo.png`、`hero.png`、
`empty_state.png`、三张能力图标、`avatar-assistant.png` 和 `favicon.png`，
启动后自动加载。替换同名文件并刷新页面即可更换；删除图片时会自动回退到
CSS 占位，不会报错，也不影响问答与测试。

尺寸、风格、给其他文生图模型的提示词、验收标准见
[docs/UI素材清单.md](docs/UI素材清单.md)。图片中不要生成中文文字，界面文字全部由 HTML/CSS 渲染。

---

## 八、测试

```bash
pytest -q
```

当前共 61 个测试，覆盖：

| 测试文件 | 覆盖内容 |
|---|---|
| `tests/test_retriever.py` | 知识库加载、试用期/二倍工资/违法解除/加班费/年假与折算/最低工资构成/工伤认定与停工留薪/产假/社保与失业金/非全日制/劳务派遣/仲裁期限与举证等召回、法规覆盖数、无关问题返回空、top_k 限制 |
| `tests/test_tools.py` | 工具注册、未知工具兜底、参数校验、补偿 N/N+1/2N、半年折算、三倍封顶、加班费分项计算、调用日志 |
| `tests/test_agent_core.py` | 缺 Key 提示、未知后端、工具 schema、提示词约束、历史裁剪、ms-agent ToolBase 适配、ms-agent 配置构建 |
| `tests/test_agent_e2e_mock.py` | 本地模拟 OpenAI 兼容服务，验证 `openai_compat` 与 `ms_agent` 两个后端的「模型 → 工具 → 模型」完整闭环 |

端到端测试不访问外网、不需要真实 Key，可在提交前反复运行。

---

## 九、AI 协作披露（摘要）

本项目使用 Claude Code 作为主要 AI 编程助手，辅助完成项目骨架改造、BM25 检索实现、工具层与测试用例初稿，以及新版界面 UI；团队成员负责选题确认、法条语料校对、提示词调整、测试补充、界面验收与现场演示。初版代码中约 88% 由 AI 生成，团队在此基础上做了事实核对、边界条件修正与文档整理。

完整披露（含 3 个代表性交互案例、AI 出错记录与成员签名）见 [docs/AI协作披露.md](docs/AI协作披露.md)。

---

## 十、参考与致谢

| 来源 | 用途 | 许可证 / 出处 |
|---|---|---|
| ModelScope-Agent / ms-agent 官方文档与源码 | 智能体框架、工具协议、配置格式 | ModelScope 开源项目，Apache-2.0 |
| 阿里云百炼 DashScope 文档 | 模型调用与 OpenAI 兼容端点 | 阿里云 |
| 《中华人民共和国劳动合同法》《中华人民共和国劳动法》等 | 知识库条文 | 国家法律法规数据库公布文本 |
| Streamlit 官方文档 | 前端组件与部署 | Streamlit, Apache-2.0 |
| 课程《大模型应用开发》第 07–08 讲 | 智能体与工具调用设计参考 | 课程资料 |

> 知识库条文为教学演示用的精选摘录，条文以国家法律法规数据库最新公布文本为准。

---

**项目成员**：郑文燊、梁智乐、朱豪钦、刘涛
**版本**：v1.0 **更新日期**：2026-12-06
