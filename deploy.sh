#!/bin/bash
set -e

echo "FreeVideo 解析服务部署脚本"

if ! command -v docker &> /dev/null; then
    echo "Docker 未安装，请先安装 Docker"
    echo "安装指南: https://docs.docker.com/get-docker/"
    exit 1
fi

mkdir -p data

echo "启动解析服务..."
docker compose up -d --build

echo "等待服务启动..."
sleep 10

if curl -s http://localhost:8080/health > /dev/null 2>&1; then
    echo "解析服务已启动"
    echo ""
    echo "接口地址: http://localhost:8080/parse?url=视频链接"
    echo "测试: curl 'http://localhost:8080/parse?url=https://v.qq.com/x/cover/mzc00200fca7946/q4101tkrmk8.html'"
    echo ""
    echo "将接口地址填入 FreeVideo 网站的「自定义接口」中即可使用"
else
    echo "服务可能未完全启动"
    docker compose logs
fi
