# SeaChatInterview（可视化验证台：访谈聊天 + 本地知识库 + 数据库查询）

这是一个可本地运行的“访谈/咨询”后端服务，并配套了一个浏览器可操作的验证页面，用来演示完整链路：

- 用户输入 → 意图识别 → 本地向量库检索（RAG）→ 生成回答 → 写入聊天历史（SQLite）
- SQL Agent：将自然语言问题转为只读 SQL，并用 function calling 执行查询（默认走 DeepSeek）
- 管理能力：一键初始化示例数据、查看某手机号聊天历史、导出向量库条目

<br />

## 快速开始（建议）

1. 准备环境变量

把 `.env.example` 复制为 `.env`：

```bash
copy .env.example .env
```

1. 安装依赖（Windows PowerShell）

```bash
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

1. 初始化演示数据（二选一）

- 方式 A：命令行脚本

```bash
.\.venv\Scripts\python.exe scripts\init_sample_data.py
```

- 方式 B：启动服务后在页面点“一键初始化示例数据”

1. 启动服务

```bash
.\.venv\Scripts\python.exe app.py
```

1. 打开页面验证

- 验证页：`http://127.0.0.1:5000/`
- 健康检查：`http://127.0.0.1:5000/health`

## 页面怎么用

打开 `http://127.0.0.1:5000/` 后：

1. 点击“一键初始化示例数据”
2. 在“聊天验证”里输入手机号和问题，点击“发送”
3. 在“查看聊天历史”里输入同一个手机号，点击“拉取历史”
4. 在“向量库更新”里写入一条新知识，然后再次提问验证是否能检索到
5. 在“导出向量库条目”里下载 JSON，确认知识库数据是否已更新

## 接口一览

**业务接口**

- POST `/chat`：主聊天接口（NDJSON 流式输出）
- POST `/sql/ask`：SQL Agent（基于 function calling 执行只读查询）

**知识库接口**

- POST `/vector/upsert`：向量库增量更新（collection\_name=market/course）
- GET `/vector/export`：导出向量库条目（用于验收、迁移、排查）

**管理接口**

- GET `/chat/history`：查看某手机号的聊天历史
- POST `/admin/init_sample_data`：一键写入演示数据（SQLite + Chroma）

## API 示例（复制就能跑）

### 1) 发送聊天（流式 NDJSON）

```bash
curl -X POST http://127.0.0.1:5000/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"phone_number\":\"13800000000\",\"query\":\"我想转行做AI，怎么准备？\"}"
```

### 2) 写入向量库（upsert）

```bash
curl -X POST http://127.0.0.1:5000/vector/upsert ^
  -H "Content-Type: application/json" ^
  -d "{\"collection_name\":\"market\",\"documents\":[{\"id\":\"market-101\",\"text\":\"简历建议：用项目-指标-技术栈结构，突出可验证成果。\",\"metadata\":{\"title\":\"简历建议\"}}]}"
```

### 3) 导出向量库条目

```bash
curl "http://127.0.0.1:5000/vector/export?collection_name=market&limit=200&offset=0"
```

### 4) 查看聊天历史

```bash
curl "http://127.0.0.1:5000/chat/history?phone_number=13800000000&limit=50"
```

### 5) SQL Agent（自然语言查询数据库）

```bash
curl -X POST http://127.0.0.1:5000/sql/ask ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"查询 13800000000 的最近 5 条消息\"}"
```

## 配置说明（重要）

项目启动时会自动读取 `.env`。主要配置项如下（见 `.env.example`）：

**基础配置**

- `SEACHAT_DB_PATH`：SQLite 文件路径（默认 `./data/seachat.sqlite3`）
- `SEACHAT_CHROMA_DIR`：Chroma 向量库持久化目录（默认 `./data/chroma`）

**默认 LLM（优先 DeepSeek，其次 OpenAI）**

- `DEEPSEEK_API_KEY`：DeepSeek API Key（填了就启用 DeepSeek）
- `DEEPSEEK_BASE_URL`：DeepSeek API Base URL（默认 `https://api.deepseek.com`）
- `DEEPSEEK_MODEL`：模型名（默认 `deepseek-v4-pro`）
- `DEEPSEEK_REASONING_EFFORT`：推理强度（例如 `high`）
- `DEEPSEEK_THINKING_ENABLED`：是否启用 thinking（`true/false`）
- `OPENAI_API_KEY` / `OPENAI_MODEL`：备用 OpenAI 配置（不填 DeepSeek 时才使用）

## 如何调整行为（开发者指南）

**1) 意图识别规则**

- 位置：[intents.py](file:///e:/ProgramData/AI-CRM/seachat/intents.py)
- 说明：当前是关键词规则（职业咨询=1，课程咨询=2）。你可以把它替换为 LLM 识别或更细粒度的意图库。

**2) RAG 检索与回答方式**

- 位置：[interview.py](file:///e:/ProgramData/AI-CRM/seachat/interview.py)
- 说明：根据 intent 选择 `market/course` 向量库检索，再用 LLM 或回退逻辑组织回答。

**3) SQL Agent 的 function calling 工具**

- 位置：[sql\_agent.py](file:///e:/ProgramData/AI-CRM/seachat/sql_agent.py)
- 工具定义：`get_db_schema`、`run_sql_query`（只允许 SELECT）

**4) LLM 客户端（DeepSeek/OpenAI 兼容层）**

- 位置：[llm.py](file:///e:/ProgramData/AI-CRM/seachat/llm.py) + [config.py](file:///e:/ProgramData/AI-CRM/seachat/config.py)
- 说明：DeepSeek 使用 OpenAI SDK，并通过 `base_url` 指向 `https://api.deepseek.com`，支持 `reasoning_effort` 与 `extra_body.thinking`。

## 常见问题（FAQ）

**Q1：打开** **`http://127.0.0.1:5000/`** **以前是 404？**

现在已经提供可视化验证页，不再 404。

**Q2：为什么聊天有时看起来不像“模型回答”？**

如果你没配置任何 LLM key，系统会用“无模型回退”输出检索到的资料片段并提示补充信息。

**Q3：数据存在哪里？**

- 聊天历史：`SEACHAT_DB_PATH` 指向的 SQLite 文件
- 向量库：`SEACHAT_CHROMA_DIR` 指向的目录（Chroma Persistent）

