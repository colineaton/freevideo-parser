#!/bin/bash
set -e

echo "🚀 FreeVideo 解析服务部署脚本"
echo "================================"

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker 未安装，请先安装 Docker"
    echo "   安装指南: https://docs.docker.com/get-docker/"
    exit 1
fi

# 检查 Docker Compose
if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo "❌ Docker Compose 未安装"
    exit 1
fi

echo "✅ Docker 环境检查通过"

# 创建数据目录
mkdir -p data

# 启动服务
echo "📦 启动解析服务..."
docker compose up -d

# 等待服务就绪
echo "⏳ 等待服务启动..."
sleep 5

# 健康检查
if curl -s http://localhost:8080/health > /dev/null 2>&1 || curl -s http://localhost:8080/ > /dev/null 2>&1; then
    echo "✅ 解析服务已启动"
    echo ""
    echo "📡 接口地址: http://localhost:8080/api.php?url="
    echo "   或:        http://localhost:8080/?url="
    echo ""
    echo "🔗 测试: http://localhost:8080/?url=https://v.qq.com/x/cover/mzc00200fca7946/q4101tkrmk8.html"
    echo ""
    echo "💡 将接口地址填入 FreeVideo 网站的「自定义接口」中即可使用"
else
    echo "⚠️ 服务可能未完全启动，请稍后检查"
    docker compose logs
fi
