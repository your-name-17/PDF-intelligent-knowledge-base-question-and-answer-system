# 模块 4：Agent 开发（第 13～18 天）

把 **Tool Calling + ReAct Loop + State + LangGraph + Human-in-the-loop** 做成一个可运行的单 Agent。

验收任务：

> 帮我找最近关于 Agent 的技术进展，结合我知识库里的资料进行总结，并保存值得阅读的文章。

Agent 需自行决定是否/按何顺序调用：

| 工具 | 功能 |
| --- | --- |
| `search_news` | 搜最新 AI 新闻（本地缓存模拟） |
| `search_knowledge` | 检索 `data/knowledge/*.md` |
| `save_favorite` | 收藏文章（写操作，默认可人工确认） |

## 快速开始

```powershell
cd D:\works_finding\module4_agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# 不调模型，先看工具与轨迹形状
python -m app.cli tools-demo
python -m app.cli ask --mock

# 配置密钥后跑真实 Agent
copy .env.example .env
# 编辑 .env：LLM_API_KEY / LLM_BASE_URL / LLM_MODEL

python -m app.cli ask --mode react --yes
python -m app.cli ask --mode graph --yes
python -m app.cli graph-info
python -m app.cli favorites
```

`--yes`：自动确认 `save_favorite`（演示用）。去掉后会在终端询问，这就是 Human-in-the-loop。

## 目录

| 路径 | 作用 |
| --- | --- |
| `app/tools.py` | 三个工具 + schema + 危险操作护栏 |
| `app/react_loop.py` | 手写 Agent Loop（理解核心） |
| `app/graph_agent.py` | 同一逻辑的 LangGraph 版（Node/Edge/State） |
| `app/llm.py` | OpenAI 兼容 Chat Completions + tools |
| `app/cli.py` | 命令行入口 |
| `data/news_cache.json` | 模拟新闻源 |
| `data/knowledge/` | 本地知识库笔记 |
| `LEARN.md` | 按天学习路线 + 验收问答 |

学习请打开 **[LEARN.md](LEARN.md)**。一个月内先把单 Agent 做稳，不要急着上 Multi-Agent。
