# FreeVideo 解析服务 Windows 部署脚本
param([string]$Port = "8080")

$ErrorActionPreference = "Stop"

Write-Host "FreeVideo 解析服务部署脚本" -ForegroundColor Cyan

try {
    $dockerVersion = docker --version
    Write-Host "Docker: $dockerVersion" -ForegroundColor Green
} catch {
    Write-Host "Docker 未安装" -ForegroundColor Red
    Write-Host "下载: https://www.docker.com/products/docker-desktop" -ForegroundColor Yellow
    exit 1
}

Write-Host "启动解析服务..." -ForegroundColor Yellow
docker compose up -d --build

Start-Sleep -Seconds 10

try {
    $response = Invoke-WebRequest -Uri "http://localhost:$Port/health" -UseBasicParsing -TimeoutSec 10
    Write-Host "解析服务已启动" -ForegroundColor Green
    Write-Host "接口地址: http://localhost:$Port/parse?url=视频链接" -ForegroundColor Cyan
} catch {
    Write-Host "服务可能未完全启动" -ForegroundColor Yellow
    docker compose logs
}
