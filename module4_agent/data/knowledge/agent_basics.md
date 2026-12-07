# Agent 基础笔记（本地知识库）

## Agent 与 Chatbot

- Chatbot：用户问 → 模型答，一次或多次对话，通常不主动调用外部系统。
- Agent：用户给目标 → 模型规划 → 选工具 → 执行 → 观察结果 → 再决策，直到完成或放弃。

## ReAct

ReAct = Reasoning + Acting。模型先写出（或内隐）思考，再选择行动（工具），拿到观察结果后继续循环。

## Tool Calling 执行链

1. 应用把工具 schema（名称、描述、参数 JSON Schema）发给模型。
2. 模型返回 `tool_calls`（函数名 + 参数），而不是直接终答。
3. **应用侧**执行真实函数，把结果以 `role=tool` 消息回填。
4. 模型根据工具结果决定继续调用或输出最终答案。

## 为什么需要 State

多步工作流里，搜索结果、是否已检索知识库、待保存文章、执行步数等，必须显式放进状态，否则节点之间无法可靠共享信息，也无法做条件分支与持久化。

## LangGraph 要点

- Node：执行一步（调模型、跑工具、等人确认）。
- Edge：固定跳转；Conditional Edge：按状态决定下一节点。
- recursion_limit / max_steps：防止无限循环。
