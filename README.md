# freevideo-parser

FreeVideo 的解析后端。思路参考 `jx.61la.com` 的「线路三」（麒麟播放器）：

> 播放器页里带一个加密的 `apiToken`，前端再请求 `api/resolve.php?token=...`
> 换取真实播放地址（`{code:200, url:"...", type:"m3u8"|"auto"}`）。

本服务把这一整套放到服务端做，并自动比对所有候选线路：

1. 从聚合页发现当前线路（抓不到时用内置兜底列表）
2. 对每条线路取播放器页 → 抽 `apiToken` → 调 resolve → 拿真实地址
3. 直接把「这条线路对这个视频到底能不能播」告诉前端

## 端点

| 端点 | 说明 |
| --- | --- |
| `GET /` | 服务信息 |
| `GET /health` | 健康检查 |
| `GET /lines` | 当前发现的线路（`?refresh=1` 强制刷新） |
| `GET /test?url=<视频链接>` | 批量探测，返回每条线路的状态和可播地址 |
| `GET /play?url=<视频链接>` | 直接播放：拿到直链用 `<video>`/hls.js，否则回落线路页 iframe |
| `GET /redirect?url=<视频链接>` | 302 到真实地址或线路页 |

### /test 返回示例

```json
{
  "cached": false,
  "line_source": "fallback",
  "summary": { "ok": 1, "unknown": 3, "error": 2 },
  "results": [
    {
      "name": "线路三",
      "url": "https://free.maccms.xyz/?url=",
      "state": "ok",
      "play_url": "https://v6-ipv6.toutiaovod.com/.../video.mp4",
      "type": "auto",
      "reason": "已取得播放地址",
      "ms": 2677
    }
  ]
}
```

状态含义：`ok` 已拿到播放地址 / `unknown` 连得上但该线路没有可取流的接口 /
`error` 明确不可用（错误文案、HTTP 错误、超时）。

## 为什么线路三能播

它**不是**去破解腾讯的加密流，而是「搜源」：根据剧集信息在自己的资源库里找
同集资源（实测返回的是字节跳动 CDN 上的 MP4），再直接给出地址。所以：

- 能播不代表那集在腾讯有权限，而是那集刚好在源库里
- 覆盖不完整 —— 同一个剧，A 集能出、B 集返回 `code:404 无法解析`
- 播放器页带了 `<meta name="referrer" content="no-referrer">`，避开 CDN 防盗链

## 本地运行

```bash
pip install -r requirements.txt
python app.py
curl "http://localhost:8080/test?url=https://v.qq.com/x/cover/xxx/yyy.html"
```

## 部署

Railway：新建项目 → Deploy from GitHub repo → 自动识别 Dockerfile。
部署完成后把服务地址填进 FreeVideo 页面的「后端探测服务」。
