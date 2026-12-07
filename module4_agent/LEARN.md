# 模块 4 学习路线（边跑边学）

目标：能独立写出「会选工具、会循环、有状态、可人工确认」的单 Agent，并回答文末 7 个问题。

先把示例跑通，再按天读源码。每读完一天，合上电脑自测。

---

## 第 0 步：跑通验收闭环（30 分钟）

```powershell
cd D:\works_finding\module4_agent
.\.venv\Scripts\Activate.ps1
python -m app.cli tools-demo
python -m app.cli ask --mock
python -m app.cli graph-info
```

观察：

1. `tools-demo` 里 `save_favorite` 未确认时有没有 `pending_confirmation`？`data/favorites.json` 有没有被写入？
2. `--mock` 的 `trace` 是否出现 `search_news → search_knowledge → save_favorite`？
3. `graph-info` 里 Node / Conditional Edge / State 各指什么？

配好 `.env` 后再跑：

```powershell
python -m app.cli ask --mode react --yes
python -m app.cli ask --mode graph --yes
python -m app.cli favorites
```

---

## 第 13 天：Agent 核心原理

读：本文件本节 + `README.md`

普通 LLM 应用：

```
用户输入 → LLM → 答案
```

Agent：

```
用户输入 → LLM 分析 → 选工具 → 执行 → 观察结果 → 再判断 → … → 最终答案
```

**重点不是「让模型多想」，而是让模型能根据任务自主选择行动。**

自测：

- Agent 和 Chatbot 的本质差别是什么？（提示：有没有「行动闭环」）

---

## 第 14 天：Tool Calling

读：`app/tools.py`、`app/llm.py`

要理解执行链：

1. 应用把工具 **schema**（名称、描述、参数 JSON Schema）放进请求的 `tools`
2. 模型返回 `tool_calls`（函数名 + 参数字符串），**不是**直接终答
3. **你的代码**执行真实函数（模型碰不到磁盘/网络）
4. 以 `role=tool` 把结果回填
5. 模型决定继续调工具，或输出最终文本

实验：

```powershell
python -m app.cli tools-demo --query "Memory"
```

自测：

- 为什么「危险参数 confirmed」要从模型参数里 `pop` 掉？（见 `run_tool`）

---

## 第 15 天：ReAct 与 Agent Loop

读：`app/react_loop.py`

ReAct = **Reasoning + Acting**：思考（可内隐）→ 行动 → 观察 → 再思考。

本仓库的循环：

```
while step < max_steps:
    message = chat(..., tools=TOOL_SPECS)
    if tool_calls:
        执行工具，把结果塞回 messages
        continue
    else:
        输出最终答案，结束
若超步数 → 强制停止（防无限循环）
```

实验：

```powershell
python -m app.cli ask --mock
# 有密钥时：
python -m app.cli ask --mode react --yes
```

看返回 JSON 的 `trace` / `steps` / `stopped_reason`。

自测：

- 什么情况下会 `stopped_reason=max_steps`？

---

## 第 16 天：Memory / State / Workflow

读：`data/knowledge/agent_basics.md`、`langgraph_notes.md`

| 概念 | 在本项目中的落地 |
| --- | --- |
| 短期记忆 | `messages` 里本轮对话与工具结果 |
| 长期记忆 | `data/knowledge/`、`data/favorites.json` |
| State | LangGraph 的 `AgentState`（messages/step/trace/answer） |
| Workflow | 固定边 + 条件边组成的图；也可手写 while 循环 |

为什么需要 State？

多步任务里「搜到了什么、第几步、是否等人确认」必须显式共享；否则无法做条件分支，也无法以后做断点续跑/持久化。

自测：

- 短期记忆和长期记忆丢了会分别导致什么现象？

---

## 第 17 天：LangGraph

读：`app/graph_agent.py`

```powershell
python -m app.cli graph-info
python -m app.cli ask --mode graph --yes
```

| 概念 | 含义 |
| --- | --- |
| Node | 一步：`agent` 调模型 / `tools` 执行 / `finish`/`stop` 收尾 |
| Edge | 固定跳转，如 `finish → END` |
| Conditional Edge | 按 State 决定下一节点：有无 `tool_calls`、是否超 `max_steps` |
| recursion_limit | 图引擎层防爆；业务上还有 `AGENT_MAX_STEPS` |

对照：`react_loop.py` 与 `graph_agent.py` 做同一件事——前者 while，后者图。图更适合以后加分支、人工节点、持久化。

自测：

- Node 和 Edge 分别是什么？条件边读的是哪份 State 字段？

---

## 第 18 天：Human-in-the-loop 与安全

读：`tools.py` 的 `DANGEROUS_TOOLS` / `save_favorite`；`react_loop.py` 的确认逻辑；`config.py` 的 `REQUIRE_HUMAN_CONFIRM`、`AGENT_MAX_STEPS`

限制危险操作的常见手段：

1. **白名单工具**：模型只能调用你声明的函数
2. **写操作人工确认**：未确认不落盘
3. **最大步数 / recursion_limit**：防死循环
4. **参数消毒**：忽略模型传来的 `confirmed=true`
5. **最小权限**：工具本身不要给「删库、任意 shell」这类能力

实验（去掉 `--yes`，在终端输入 `y` 或 `N`）：

```powershell
python -m app.cli ask --mode react
```

自测：

- Agent 何时会无限循环？本项目用哪两个旋钮切断？

---

## 阶段验收清单

- [ ] `tools-demo` 三个工具行为符合预期
- [ ] `--mock` 轨迹完整
- [ ] `--mode react` 真实调用能汇总新闻 + 知识库，并处理收藏
- [ ] `--mode graph` 同样能跑通
- [ ] 能口头答出下面 7 题

### 验收问答（标准答法见下，先自己答）

1. Agent 和普通 Chatbot 有什么区别？
2. ReAct 是什么？
3. Tool Calling 的具体执行过程是什么？
4. 为什么需要 State？
5. LangGraph 的 Node 和 Edge 分别是什么？
6. Agent 什么时候会陷入无限循环？如何设置最大执行次数？
7. 如何限制 Agent 对外部系统的危险操作？

---

## 推荐外链（按优先级）

1. [Hugging Face Agents Course（中文）](https://huggingface.co/learn/agents-course/zh-CN/unit0/introduction) — Unit 1 + 框架部分
2. [LangGraph 101](https://github.com/langchain-ai/langgraph-101) — Notebook 优先 101
3. [DeepLearning.AI Agentic AI](https://www.deeplearning.ai/short-courses/) — 系统理解工作方式

**注意：** 一个月内不要追求 Multi-Agent。稳定的单 Agent ≫ 三个互相调用却失控的 Agent。

---

## 附录：七问参考答案（先自测再看）

1. **Agent vs Chatbot**  
   Chatbot 主要是对话生成；Agent 在对话之外还有「选工具 → 执行 → 观察 → 再决策」的闭环，能推动外部世界（搜、写、查库）。

2. **ReAct**  
   Reasoning + Acting：交替进行推理与行动，用观察结果指导下一步，而不是一次生成全部答案。

3. **Tool Calling 过程**  
   声明 schema → 模型返回 tool_calls → **应用侧**执行 → tool 消息回填 → 模型继续或终答。模型从不直接碰你的文件系统。

4. **为什么要 State**  
   多步工作流需要共享「历史消息、步数、中间结果、是否待确认」；有了 State 才能写条件边、做持久化与调试。

5. **Node / Edge**  
   Node = 图上的一步计算；Edge = 节点间跳转。Conditional Edge 根据 State（如有无 tool_calls、是否超步数）选择下一 Node。

6. **无限循环与上限**  
   模型一直认为「还要再搜/再试」或工具结果不稳定时会转圈。本项目用 `AGENT_MAX_STEPS`（业务）和 LangGraph `recursion_limit`（引擎）双保险。

7. **限制危险操作**  
   工具白名单、写操作 Human-in-the-loop、忽略模型伪造的确认参数、最大步数、不给高危能力（任意 shell/删库）。
