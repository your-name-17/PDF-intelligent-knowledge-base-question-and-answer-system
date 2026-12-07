# 模块 5 学习路线（边跑边学）

目标：能独立把 RAG / Agent **包装成 HTTP 服务**，用环境变量管密钥，用 SQLite 存历史，用 Docker 启动，并向别人讲清每一层在干什么。

先把示例跑通，再按天读源码。每读完一天，合上电脑自测。

---

## 第 0 步：跑通验收闭环（40 分钟）

```powershell
cd D:\works_finding\module5_backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
# EMBEDDING_PROVIDER=local 即可先不配 Embedding 密钥

uvicorn app.main:app --reload --port 8000
```

另开终端：

```powershell
cd D:\works_finding\module5_backend
.\scripts\demo_requests.ps1
```

观察：

1. `/health` 是否立刻返回 `status: ok`？（不依赖模型）
2. `/api/upload` 后 `chunks` 是否 > 0？
3. `/api/chat` 带 `"mock": true` 是否仍有 `citations`？
4. `/api/history?session_id=demo-session` 是否能看到刚才的 chat + agent？

打开 [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)，在 Swagger 里点 Try it out——这就是「可提供服务」和 Notebook Demo 的差别。

配好 `LLM_*` 后把 `mock` 改成 `false` 再试真实调用。

---

## 第 19 天：FastAPI 路由与请求形状

读：`app/main.py`、`app/routers/*.py`、`app/schemas.py`

要理解：

| 概念 | 在本项目里的位置 |
| --- | --- |
| 路由 | `@router.get/post(...)` |
| 路径参数 / 查询参数 | 如 `upload?reset=true` 的 `Query` |
| 请求体 JSON | `ChatRequest` / `AgentRequest` |
| 文件上传 | `UploadFile` + `File(...)`，依赖 `python-multipart` |
| 响应模型 | `response_model=ChatResponse` → 自动过滤多余字段、生成 OpenAPI |

**REST 习惯（本模块用到的）：**

- `GET`：读资源（history、health）——幂等、无副作用
- `POST`：创建 / 触发动作（upload、chat、agent）——可有副作用

自测：

- 为什么聊天用 `POST` 而不是 `GET`？提示：请求体长度、是否应被缓存、是否有写库副作用。
- 打开 `/docs`，找 `POST /api/chat`，看 Schema 是否来自 `schemas.py`。

---

## 第 20 天：Pydantic 校验 + 异常处理

读：`app/schemas.py`、`app/exceptions.py`、`app/services/rag_service.py`

实验：

```powershell
# 故意传空问题 → 应 422
Invoke-RestMethod -Method POST http://127.0.0.1:8000/api/chat `
  -ContentType "application/json" -Body '{"question":""}'
```

要理解：

1. `Field(..., min_length=1)` 在**进入业务代码前**就拦下非法输入
2. 业务错误用 `AppError` / `ValidationAppError`，由 `register_exception_handlers` 统一成 JSON：`{detail, error_type}`
3. 客户端永远不该看到裸 Python traceback（500 也返回结构化 `detail`）

自测：

- 422 和 400 在本项目里分别通常对应什么？
- 若把密钥写进 `schemas.py` 默认值，会有什么问题？（对照验收：API Key 不进源代码）

---

## 第 21 天：SQL 与 SQLite 持久化

读：`app/database.py`

表设计（刻意简单）：

```text
history(id, session_id, kind, question, answer, meta_json, created_at)
uploads(id, filename, stored_path, pages, chunks, created_at)
```

要理解：

- **增** `INSERT` → `add_history` / `add_upload`
- **查** `SELECT ... WHERE ... ORDER BY ... LIMIT` → `list_history`
- `meta_json` 存 citations / agent trace：结构化扩展字段不必一上来就拆很多表
- `session_id`：把多次请求串成「同一会话」；客户端可自己生成 UUID，也可让服务端生成

换 PostgreSQL 时：SQL 几乎一样，主要换连接串与驱动（`psycopg` / SQLAlchemy）。本阶段先把 CRUD 与表设计直觉练熟即可。

自测：

- 为什么历史接口是 `GET`，但每次 chat 会 `INSERT`？谁在写库？
- `kind` 字段为什么用 `CHECK (kind IN ('chat','agent'))`？

---

## 第 22 天：把 RAG / Agent「服务化」

读：`app/services/rag_service.py`、`app/services/agent_service.py`  
对照：`app/rag/pipeline.py`、`app/agent/react_loop.py`

分层：

```text
routers   → 只负责 HTTP：参数、状态码、response_model
services  → 编排：存文件、调 pipeline、写 history
rag/agent → 领域逻辑：与模块 3/4 相同
```

要点：

1. **Upload**：`UploadFile` 读字节 → 落盘 `uploads/` → `ingest_file` → Chroma
2. **Chat**：`ask(...)` → 把 `Answer` 转成响应 → `add_history(kind="chat")`
3. **Agent**：HTTP 没有交互终端，默认 `auto_confirm=True` / `REQUIRE_HUMAN_CONFIRM=false`；CLI 里的 Human-in-the-loop 要改成「审批 API」才适合网页
4. `mock=true`：不调 LLM，方便联调接口与写测试

自测：

- 若路由里直接写 100 行 Chroma 代码，维护时难在哪？
- Agent 在 API 里若仍 `input("确认？")` 会发生什么？

---

## 第 23 天：Docker、Linux 常识与环境变量

读：`Dockerfile`、`docker-compose.yml`、`.env.example`、`app/config.py`

概念对照：

| 词 | 含义 | 本仓库 |
| --- | --- | --- |
| 镜像 | 只读模板（代码+依赖+CMD） | `docker build` / compose `build` |
| 容器 | 镜像跑起来的进程 | `docker compose up` |
| 端口映射 | 宿主机 8000 → 容器 8000 | `ports: "8000:8000"` |
| 数据卷 | 把目录挂进容器，数据可持久 | `./data`、`./uploads`、`./chroma_db` |
| 环境变量 | 运行时配置 | `LLM_API_KEY` 等，`Settings.from_env` |

常用 Linux / 容器命令（在容器里或远程机器上）：

```bash
ps aux | head          # 看进程
tail -f /var/log/...   # 跟日志（本服务用 uvicorn 打 stdout）
echo $LLM_BASE_URL     # 环境变量
curl -s localhost:8000/health
```

安全底线：

- `.env` 进 `.gitignore` / `.dockerignore`
- 镜像里 **不 COPY `.env`**
- `docker compose` 用 `env_file: .env` 在**运行时**注入

```powershell
docker compose up --build
curl.exe http://127.0.0.1:8000/health
```

自测：

- 镜像和容器差在哪？删容器、删镜像分别丢什么？
- 为什么 volume 要挂 `chroma_db`？不挂会怎样？

---

## 阶段验收清单

对照课程要求：

- [ ] 可通过 HTTP 访问全部 5 个接口
- [ ] `/api/upload` 支持文件上传
- [ ] 有基本异常处理（空参数 422、业务错误结构化 JSON）
- [ ] API Key 只在 `.env` / 环境变量，不在源码
- [ ] `docker compose up --build` 能启动
- [ ] README 有启动说明（已有）；你能向别人口述架构分层

加分：把 `DB_PATH` 指到 PostgreSQL（需自行加驱动），或给 `/api/agent` 增加「待确认写操作」回调接口。

---

## 合上电脑：7 个问题

1. FastAPI 的 `response_model` 解决了什么问题？
2. 为什么企业不要「只在 Jupyter 里能跑」的 Demo？
3. Pydantic 校验发生在业务代码之前还是之后？
4. `history` 表为什么同时服务 chat 和 agent？`kind` 如何区分？
5. 路由和 service 拆开的好处是什么？
6. Docker 里密钥应该 COPY 进镜像，还是运行时注入？
7. `/health` 为什么通常不依赖数据库和 LLM？

答不上来就回到对应天的文件再读一遍。答得上，你就已经跨过「会调 API」到「能交付后端服务」这条线了。
