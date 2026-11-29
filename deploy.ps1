# FreeVideo 解析后端 —— Windows 本机部署
param([int]$Port = 8080)

$ErrorActionPreference = "Stop"
Write-Host "FreeVideo 解析后端部署脚本" -ForegroundColor Cyan

try {
    docker --version | Out-Null
} catch {
    Write-Host "未检测到 Docker，请先安装 Docker Desktop" -ForegroundColor Red
    Write-Host "https://www.docker.com/products/docker-desktop" -ForegroundColor Yellow
    exit 1
}

Write-Host "构建并启动容器..." -ForegroundColor Yellow
docker compose up -d --build

Start-Sleep -Seconds 8

try {
    $r = Invoke-WebRequest -Uri "http://localhost:$Port/health" -UseBasicParsing -TimeoutSec 10
    Write-Host "服务已启动：http://localhost:$Port" -ForegroundColor Green
    Write-Host "探测示例：http://localhost:$Port/test?url=视频链接" -ForegroundColor Cyan
} catch {
    Write-Host "服务可能未就绪，查看日志：" -ForegroundColor Yellow
    docker compose logs
}
