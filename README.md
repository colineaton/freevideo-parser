# FreeVideo 解析服务

真正的视频解析后端，支持爱奇艺、腾讯视频、优酷、哔哩哔哩、芒果TV等平台。

## API 接口

### GET /parse?url=视频链接
返回 JSON 格式的解析结果：
```json
{
  "status": "success",
  "platform": "qq",
  "original_url": "https://v.qq.com/...",
  "video_url": "https://...m3u8"
}
```

### GET /redirect?url=视频链接
直接重定向到视频播放地址

### GET /health
健康检查

## 部署到 Railway

1. 上传所有文件到 GitHub
2. Railway → New Project → Deploy from GitHub repo
3. 等待部署完成
4. 获取 URL：https://your-app.up.railway.app

## 配置到 FreeVideo 网站

在 FreeVideo 网站的「自定义接口」中填入：
```
https://your-app.up.railway.app/redirect?url=
```

## 本地测试

```bash
# 安装依赖
pip install -r requirements.txt

# 运行
python app.py

# 测试
curl "http://localhost:8080/parse?url=https://v.qq.com/x/cover/mzc00200fca7946/q4101tkrmk8.html"
```
