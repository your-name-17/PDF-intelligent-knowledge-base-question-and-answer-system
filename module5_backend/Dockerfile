# 多阶段并非必须：教学上先掌握「镜像 = 代码 + 依赖 + 启动命令」
FROM python:3.11-slim

WORKDIR /app

# 系统依赖：chromadb 可能需要
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data ./data

# 运行时挂载或容器内创建
RUN mkdir -p /app/uploads /app/chroma_db /app/data

ENV PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    DB_PATH=/app/data/app.db \
    EMBEDDING_PROVIDER=local \
    REQUIRE_HUMAN_CONFIRM=false

EXPOSE 8000

# 密钥通过 -e / --env-file 注入，不要 COPY .env
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
