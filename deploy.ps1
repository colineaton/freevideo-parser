# FreeVideo 解析服务 Windows 部署脚本
param(
    [string]$Port = "8080"
)

$ErrorActionPreference = "Stop"

Write-Host "🚀 FreeVideo 解析服务部署脚本" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan

# 检查 Docker
try {
    $dockerVersion = docker --version
    Write-Host "✅ Docker: $dockerVersion" -ForegroundColor Green
} catch {
    Write-Host "❌ Docker 未安装" -ForegroundColor Red
    Write-Host "   下载: https://www.docker.com/products/docker-desktop" -ForegroundColor Yellow
    Write-Host "   或使用 WSL2 + Docker Engine" -ForegroundColor Yellow
    exit 1
}

# 创建数据目录
New-Item -ItemType Directory -Force -Path "data" | Out-Null

# 启动服务
Write-Host "📦 启动解析服务..." -ForegroundColor Yellow
docker compose up -d

# 等待服务就绪
Write-Host "⏳ 等待服务启动..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# 健康检查
try {
    $response = Invoke-WebRequest -Uri "http://localhost:$Port" -UseBasicParsing -TimeoutSec 10
    Write-Host "✅ 解析服务已启动" -ForegroundColor Green
    Write-Host ""
    Write-Host "📡 接口地址: http://localhost:$Port/api.php?url=" -ForegroundColor Cyan
    Write-Host "   或:        http://localhost:$Port/?url=" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "💡 将接口地址填入 FreeVideo 网站的「自定义接口」中即可使用" -ForegroundColor Green
} catch {
    Write-Host "⚠️ 服务可能未完全启动" -ForegroundColor Yellow
    docker compose logs
}
