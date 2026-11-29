# freevideo-parser

FreeVideo 的解析接口探测后端：给定视频播放页链接，批量测试公共解析接口并跟踪
iframe 包装层，返回每个接口的真实状态，供前端「自动搜索可用接口」使用。

## 端点

| 端点 | 说明 |
| --- | --- |
| `GET /` | 服务信息 |
| `GET /health` | 健康检查 |
| `GET /parsers` | 内置候选接口列表 |
| `GET /test?url=<视频链接>` | 批量探测，返回 JSON（前端用这个） |
| `GET /redirect?url=<视频链接>` | 302 跳到第一个确认可用的接口 |
| `GET /play?url=<视频链接>` | 返回可直接嵌入 iframe 的播放页 |

### /test 返回示例

```json
{
  "cached": false,
  "summary": { "ok": 1, "unknown": 2, "error": 6 },
  "results": [
    { "name": "接口E", "url": "https://...", "state": "ok", "ok": true, "ms": 812, "reason": "含播放源" }
  ]
}
```

状态含义：`ok` 已确认可用 / `unknown` 连得上但无法确认 / `error` 明确不可用。

## 本地运行

```bash
pip install -r requirements.txt
python app.py            # 监听 http://localhost:8080
curl "http://localhost:8080/test?url=https://v.qq.com/x/cover/xxx/yyy.html"
```

## 部署

Railway：新建项目 → Deploy from GitHub repo → 自动识别 Dockerfile。
部署完成后把服务地址填入 FreeVideo 页面的「后端探测服务」，再点「自动搜索可用接口」。
