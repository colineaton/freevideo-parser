#!/bin/bash
set -e

echo "FreeVideo 解析后端部署脚本"

if ! command -v docker >/dev/null 2>&1; then
  echo "未检测到 Docker，请先安装：https://docs.docker.com/get-docker/"
  exit 1
fi

docker compose up -d --build
sleep 8

if curl -fsS "http://localhost:8080/health" >/dev/null 2>&1; then
  echo "服务已启动：http://localhost:8080"
  echo "探测示例：http://localhost:8080/test?url=视频链接"
else
  echo "服务可能未就绪，查看日志："
  docker compose logs
fi
