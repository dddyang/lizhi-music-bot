# 李志全系音乐电报机器人 - 极简轻量化容器镜像
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

COPY bot/ ./bot/

CMD ["python", "-u", "bot/bot.py"]
