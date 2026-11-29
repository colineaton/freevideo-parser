FROM python:3.11-slim

WORKDIR /app

# 复制服务器脚本
COPY server.py /app/server.py

EXPOSE 8080

CMD ["python", "server.py"]
