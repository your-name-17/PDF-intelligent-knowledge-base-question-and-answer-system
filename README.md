# PDF 智能知识库问答系统

面向企业内部文档场景的 RAG + Agent 后端服务：上传 PDF / 文本后构建向量知识库，基于检索增强生成给出带原文引用的答案；并提供可自主调用工具的 Agent，完成「检索新闻 → 对照知识库 → 收藏要点」等任务编排。支持 FastAPI 对外暴露、SQLite 会话持久化、Docker 一键部署。

## 核心能力

- **文档入库**：支持 PDF / TXT / MD 上传，自动解析、切分、Embedding，写入 Chroma 向量库
- **可溯源问答**：基于 Top-K 检索 + LLM 生成，答案附带来源文件、页码与原文片段
- **Agent 任务编排**：ReAct / LangGraph 双模式，按需调用新闻检索、知识库检索、收藏写入等工具
- **会话与历史**：按 `session_id` 串联对话，问答与 Agent 轨迹落库可查
- **工程化交付**：Pydantic 入参校验、统一异常响应、环境变量管理密钥、Docker Compose 启动

## 技术栈

| 层级 | 选型 |
| --- | --- |
| API | FastAPI · Uvicorn · Pydantic v2 |
| RAG | pypdf · ChromaDB · 本地 / OpenAI 兼容 Embedding |
| Agent | 手写 ReAct Loop · LangGraph · Tool Calling |
| LLM | OpenAI 兼容 Chat Completions（DeepSeek / 通义 / OpenAI / Ollama 等） |
| 存储 | SQLite（历史与上传元数据）· 本地文件（uploads）· Chroma（向量） |
| 部署 | Docker · Docker Compose |
| 可选界面 | Streamlit（独立 RAG 演示） |

## 系统架构

```text
客户端 / Swagger UI
        │  HTTP
        ▼
   FastAPI Routers          ← 参数校验、状态码、OpenAPI
        │
   Services 编排层           ← 上传入库、RAG 问答、Agent 调度、写历史
        │
   ┌────┴────┐
   RAG 流水线   Agent 引擎
   解析→切分   ReAct / Graph
   Embedding   Tool Calling
   检索→生成   （新闻 / 知识库 / 收藏）
        │
   SQLite · Chroma · uploads/
```

密钥仅通过 `.env` / 运行时环境变量注入，不进入镜像层与源码。

## 仓库结构

```text
.
├── module5_backend/     # 主服务：HTTP API + Docker（推荐从此启动）
├── module3_rag/         # RAG 核心流水线（CLI / Streamlit 可独立运行）
├── module4_agent/       # Agent 引擎（ReAct / LangGraph CLI）
└── news_extract/        # 异步 LLM 结构化抽取（新闻标题 / 摘要 / 关键词）
```

面试与演示以 `module5_backend` 为主入口；其余目录为可独立复用的能力组件，并已集成进主服务。

## 快速开始（主服务）

### 本地运行

```powershell
cd module5_backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
```

编辑 `.env`：填入 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。Embedding 可先用 `EMBEDDING_PROVIDER=local` 免密钥跑通。

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

打开交互文档：[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

一键演示脚本：

```powershell
.\scripts\demo_requests.ps1
```

### Docker 运行

需已安装 Docker Desktop。

```powershell
cd module5_backend
copy .env.example .env
# 填好密钥后：
docker compose up --build
```

`data/`、`uploads/`、`chroma_db/` 通过 volume 挂载，容器重建后数据仍保留。

## API 一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/health` | 健康检查（不依赖模型与数据库可用性以外的重依赖） |
| `POST` | `/api/upload` | 上传文档并向量化入库 |
| `POST` | `/api/chat` | 知识库问答（返回 `citations`） |
| `POST` | `/api/agent` | 提交 Agent 任务（返回步骤轨迹 `trace`） |
| `GET` | `/api/history` | 按会话查询历史 |

示例：

```powershell
# 上传
curl.exe -X POST "http://127.0.0.1:8000/api/upload?reset=true" `
  -F "file=@data/sample_handbook.pdf"

# 问答
Invoke-RestMethod -Method POST http://127.0.0.1:8000/api/chat `
  -ContentType "application/json" `
  -Body '{"question":"年假最长可以一次请几天？"}'

# Agent
Invoke-RestMethod -Method POST http://127.0.0.1:8000/api/agent `
  -ContentType "application/json" `
  -Body '{"task":"总结最近 Agent 进展并收藏值得读的文章","mode":"react"}'
```

联调时可在请求体中加 `"mock": true`，走检索与接口结构、不消耗 LLM 额度。

## 配置说明

主服务环境变量见 `module5_backend/.env.example`，常用项：

| 变量 | 作用 |
| --- | --- |
| `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` | 对话与 Agent 所用模型 |
| `EMBEDDING_PROVIDER` | `local` 或 OpenAI 兼容接口 |
| `AGENT_MAX_STEPS` | Agent 最大推理步数 |
| `REQUIRE_HUMAN_CONFIRM` | 写操作是否需人工确认（HTTP 场景建议 `false`） |
| `DB_PATH` | SQLite 路径 |

## 设计要点

1. **分层清晰**：Router 只处理 HTTP；Service 负责编排；RAG / Agent 保持领域逻辑独立，便于单测与替换实现。
2. **答案可追溯**：检索结果结构化为 Citation（来源、页码、原文、分数），降低幻觉、便于业务审核。
3. **Agent 可控**：工具带 schema；危险写操作可接 Human-in-the-loop；同时提供手写 ReAct 与 LangGraph 版本，便于对照状态机与图执行差异。
4. **可运维**：统一异常 JSON、健康检查、Compose 健康探针、密钥运行时注入、持久化目录外挂。

## License

MIT
