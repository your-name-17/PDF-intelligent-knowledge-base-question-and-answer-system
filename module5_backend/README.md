# 模块 5：后端工程化与部署（第 19～23 天）

把模块 3 的 **RAG** 与模块 4 的 **Agent** 包装成可对外提供服务的 FastAPI 应用：能收 HTTP 请求、上传文件、落库历史、用 Docker 启动。密钥只走环境变量。

## 验收接口

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| `GET` | `/health` | 健康检查 |
| `POST` | `/api/upload` | 上传 PDF（也支持 txt/md）并入库 |
| `POST` | `/api/chat` | 知识库问答 |
| `POST` | `/api/agent` | 调用 Agent 执行任务 |
| `GET` | `/api/history` | 查询历史对话 |

交互文档：启动后打开 [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

## 目录

```text
module5_backend/
  app/
    main.py              # FastAPI 入口 + 路由挂载 + 生命周期
    config.py            # 环境变量配置（密钥不进代码）
    schemas.py           # Pydantic 请求/响应模型
    database.py          # SQLite：history / uploads
    exceptions.py        # 统一异常 → JSON
    routers/             # 按资源拆分路由
    services/            # 业务层（路由不写重逻辑）
    rag/                 # 来自模块 3 的流水线
    agent/               # 来自模块 4 的 Agent
  data/                  # 示例 PDF、知识库、SQLite
  uploads/               # 上传落盘目录
  Dockerfile
  docker-compose.yml
  LEARN.md               # 按天学习（先读这个）
```

## 本地启动

```powershell
cd D:\works_finding\module5_backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
# 编辑 .env：填入 LLM_API_KEY 等；先跑通可用 EMBEDDING_PROVIDER=local

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

另开一个终端演示：

```powershell
.\scripts\demo_requests.ps1
```

或手动：

```powershell
# 健康检查
Invoke-RestMethod http://127.0.0.1:8000/health

# 上传 PDF
curl.exe -X POST "http://127.0.0.1:8000/api/upload?reset=true" `
  -F "file=@data/sample_handbook.pdf"

# 问答（mock 不消耗额度）
Invoke-RestMethod -Method POST http://127.0.0.1:8000/api/chat `
  -ContentType "application/json" `
  -Body '{"question":"年假最长可以一次请几天？","mock":true}'

# Agent（mock）
Invoke-RestMethod -Method POST http://127.0.0.1:8000/api/agent `
  -ContentType "application/json" `
  -Body '{"task":"总结最近 Agent 进展并收藏值得读的文章","mock":true}'

# 历史
Invoke-RestMethod "http://127.0.0.1:8000/api/history"
```

## Docker 启动

需已安装 Docker Desktop。

```powershell
cd D:\works_finding\module5_backend
copy .env.example .env
# 填好密钥后：
docker compose up --build
```

浏览器打开 `http://127.0.0.1:8000/docs`。`data/`、`uploads/`、`chroma_db/` 通过 volume 挂到宿主机，容器重建数据仍在。

**不要把 `.env` COPY 进镜像**；本仓库 Dockerfile 也没有这么做。运行时用 `env_file: .env` 注入。

## 架构一句话

```text
客户端 HTTP
  → routers（参数校验 / 状态码）
  → services（编排 RAG / Agent）
  → SQLite（history）+ Chroma（向量）+ 文件（uploads）
```

学习路线与「为什么这样拆」见 **[LEARN.md](LEARN.md)**。
