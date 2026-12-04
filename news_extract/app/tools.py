"""模块 2：应用侧真正执行的工具。

注意：模型只会「提出要调哪个工具、传什么参数」。
真正跑这些函数的是你的程序，不是模型自己。
"""

from __future__ import annotations

# 假装本地新闻库：用关键词命中几条「库内」记录
FAKE_DB: list[dict] = [
    {
        "id": "db-1",
        "title": "大模型推理成本持续下降",
        "tags": ["大模型", "推理", "成本", "AI"],
        "snippet": "开源与专用芯片推动单 token 成本下降，企业侧部署门槛降低。",
    },
    {
        "id": "db-2",
        "title": "多智能体协作进入产品化试点",
        "tags": ["Agent", "多智能体", "工具调用", "AI"],
        "snippet": "客服、研发助手开始用工具调用串联搜索、工单与代码仓库。",
    },
    {
        "id": "db-3",
        "title": "新能源车渗透率再创新高",
        "tags": ["新能源", "汽车", "渗透率"],
        "snippet": "部分一线城市新能源车零售占比超过燃油车。",
    },
]


# OpenAI / DeepSeek 兼容的 tools 声明：告诉模型「你可以调用什么」
TOOL_SPECS = [
    {
        "type": "function",
        "function": {
            "name": "search_web",
            "description": (
                "当需要补充外部最新信息、背景资料或相关报道时调用。"
                "适合关键词偏时事、技术热点、需要外部佐证的场景。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词，尽量短而具体",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回条数，默认 3",
                        "default": 3,
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_news_db",
            "description": (
                "在本地新闻数据库中按关键词检索相关条目。"
                "适合已经沉淀在库内的主题，或需要对照历史稿件时调用。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "keywords": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "检索用的关键词列表",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回条数，默认 3",
                        "default": 3,
                    },
                },
                "required": ["keywords"],
            },
        },
    },
]


def search_web(query: str, limit: int = 3) -> list[dict]:
    """模拟搜索引擎。正式项目里这里会调 Bing / SerpAPI / Tavily 等。"""
    query = (query or "").strip()
    if not query:
        return []
    # 固定可复现的假结果，方便本地学习和验收
    results = [
        {
            "title": f"[搜索结果] 关于「{query}」的最新综述",
            "url": f"https://example.com/search?q={query.replace(' ', '+')}",
            "snippet": f"汇总了与「{query}」相关的近期报道与讨论要点。",
        },
        {
            "title": f"[背景] {query} 的产业影响",
            "url": f"https://example.com/background/{hash(query) % 10000}",
            "snippet": "分析该主题对研发、产品和合规的常见影响。",
        },
        {
            "title": f"[观点] 业内如何看待 {query}",
            "url": f"https://example.com/opinion/{hash(query) % 10000}",
            "snippet": "整理了三家机构的公开评论摘要。",
        },
    ]
    return results[: max(1, min(limit, 5))]


def query_news_db(keywords: list[str], limit: int = 3) -> list[dict]:
    """模拟数据库查询：关键词与 tags 有交集则命中。"""
    keys = {str(k).strip().lower() for k in keywords if str(k).strip()}
    if not keys:
        return []

    scored: list[tuple[int, dict]] = []
    for row in FAKE_DB:
        tags = {t.lower() for t in row["tags"]}
        hit = len(keys & tags)
        # 正文标题里也算弱匹配
        blob = f"{row['title']} {row['snippet']}".lower()
        hit += sum(1 for k in keys if k in blob)
        if hit:
            scored.append((hit, row))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [row for _, row in scored[: max(1, min(limit, 5))]]


TOOL_IMPL = {
    "search_web": search_web,
    "query_news_db": query_news_db,
}


def run_tool(name: str, arguments: dict) -> object:
    """根据模型给出的函数名和参数，在应用侧执行工具。"""
    func = TOOL_IMPL.get(name)
    if func is None:
        return {"error": f"未知工具: {name}"}
    try:
        return func(**arguments)
    except TypeError as exc:
        return {"error": f"参数错误: {exc}"}
