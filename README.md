# FreeVideo 解析服务部署指南

## 🚀 方式一：Docker Compose（推荐）

### 前提条件
- 安装 Docker Desktop: https://www.docker.com/products/docker-desktop

### 部署步骤
```bash
# Linux/Mac
chmod +x deploy.sh
./deploy.sh

# Windows PowerShell
.\deploy.ps1
```

### 访问
- 本地：http://localhost:8080
- 接口：http://localhost:8080/?url=视频链接

---

## 🌐 方式二：Railway 云端部署（免费，无需服务器）

1. Fork 本仓库到 GitHub
2. 访问 https://railway.app
3. 点击 "New Project" → "Deploy from GitHub repo"
4. 选择你的仓库
5. Railway 自动检测 Dockerfile 并部署
6. 获取公开 URL：https://your-app.railway.app

---

## 🌐 方式三：Render 云端部署（免费）

1. 访问 https://render.com
2. 点击 "New" → "Web Service"
3. 连接 GitHub 仓库
4. 选择 Docker 环境
5. 点击 "Create Web Service"
6. 获取 URL：https://your-app.onrender.com

---

## 🔧 配置到 FreeVideo 网站

部署成功后，将接口地址填入 FreeVideo 网站的「自定义接口」区域：

```
http://localhost:8080/?url=          (本地)
https://your-app.railway.app/?url=   (Railway)
https://your-app.onrender.com/?url=   (Render)
```

---

## 📝 接口测试

```bash
# 测试腾讯视频
curl "http://localhost:8080/?url=https://v.qq.com/x/cover/mzc00200fca7946/q4101tkrmk8.html"

# 测试爱奇艺
curl "http://localhost:8080/?url=https://www.iqiyi.com/v_xxxxxxxxx.html"
```

---

## ⚠️ 注意事项

1. **公网访问**：本地部署只能局域网访问，公网需端口映射或云服务器
2. **HTTPS**：生产环境建议配置 SSL 证书（Let's Encrypt 免费）
3. **限流**：公共接口可能被限流，建议添加 Redis 缓存
4. **更新**：`docker compose pull && docker compose up -d` 更新镜像
