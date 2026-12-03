# 新闻抽取：三天 Python 工程练习

从 `data/news.json` 读取 10 条新闻，调用大模型抽出标题、摘要、关键词，写入 `output/results.json`。

## 第一天：环境和数据

在项目根目录打开终端：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m app.main --mock
```

`--mock` 不访问网络。打开 `output/results.json`，确认 10 条都在。然后读 `app/news.py`：`News` 是数据类，`load_news` 负责读 JSON 并在格式不对时抛出 `NewsFileError`。

今天要能回答：一条新闻在内存里是什么类型？读文件失败和 JSON 解析失败分别会变成什么异常？

## 第二天：真实 API 和异步

```powershell
copy .env.example .env
```

编辑 `.env`，填入 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。然后：

```powershell
python -m app.main
```

请求从 `app/llm.py` 的 `extract_one` 发出：`POST {BASE_URL}/chat/completions`，请求体是 `messages`。10 条新闻由 `asyncio.gather` 一起等待，`Semaphore(3)` 保证最多 3 个请求同时在飞。单条失败会记入该条的 `error` 字段，其余继续。

今天要能回答：为什么这里用异步，而不是开 10 个线程？`await client.post` 等待的时候，事件循环在做什么？

## 第三天：版本管理

```powershell
git init
git add .
git status
git commit -m "用异步请求抽取新闻结构化结果"
```

确认 `git status` 里没有 `.env`。到 GitHub 新建空仓库后：

```powershell
git branch -M main
git remote add origin https://github.com/你的用户名/仓库名.git
git push -u origin main
```

分支练习不必在这个仓库里做破坏性操作。交互式练习用 [Learn Git Branching](https://learngitbranching.js.org/?locale=zh_CN) 的「主干」部分即可。

## 目录

| 文件 | 作用 |
| --- | --- |
| `data/news.json` | 输入，10 条原文 |
| `app/news.py` | 读入、校验、写出 |
| `app/llm.py` | HTTP 调用与 JSON 解析 |
| `app/main.py` | 命令行入口，启动事件循环 |
| `.env` | 密钥，只留在本机 |

## 验收

`output/results.json` 中成功的每条都有 `id`、`title`、`summary`、`keywords`。失败的条目带 `error`，退出码为 1。
