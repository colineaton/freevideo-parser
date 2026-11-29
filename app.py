# -*- coding: utf-8 -*-
"""
FreeVideo Parser Backend v6
===========================
思路参考 jx.61la.com 的「线路三」（麒麟播放器）：解析页把视频链接和一个加密
apiToken 交给前端，前端再调 api/resolve.php?token=... 换取真实播放地址。

本服务把这件事放到服务端做：
  1. 自动从聚合页发现当前线路（默认 jx.61la.com，可换成任意同结构站点）
  2. 对每条线路：取播放器页 → 抽 apiToken → 调 resolve → 拿到真实地址
  3. /test 直接告诉前端「这条线路对这个视频到底能不能播」

端点：
  GET /                  服务信息
  GET /health            健康检查
  GET /lines             当前发现的线路
  GET /test?url=...      批量探测（含可播地址）
  GET /play?url=...      直接播放（能拿到直链就用 video/hls，否则回落到线路页 iframe）
  GET /redirect?url=...  302 到真实地址或线路页
"""
import os
import re
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urljoin, urlparse

import requests
from flask import Flask, request, jsonify, redirect, Response

app = Flask(__name__)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

AGGREGATOR = "https://jx.61la.com/"

# 聚合站抓不到时的兜底线路
FALLBACK_LINES = [
    {"name": "线路三", "url": "https://free.maccms.xyz/?url="},
    {"name": "线路一", "url": "https://bfq.txnp.cn/player?url="},
    {"name": "线路二", "url": "https://jx.202617.xyz/tv.php?url="},
    {"name": "线路四", "url": "https://tv.time1080.xyz/player/?url="},
    {"name": "线路五", "url": "https://im1907.top/?jx="},
    {"name": "线路六", "url": "https://yparse.ik9.cc/index.php?url="},
]

OPTION_RE = re.compile(
    r'<option[^>]*value="([^"]+)"[^>]*>\s*(线路[^<\s]*)\s*</option>', re.I
)
TOKEN_RE = re.compile(r'apiToken\s*:\s*"([^"]+)"')
MEDIA_RE = re.compile(r"\.m3u8|\.mp4|<video|MacPlayer|dplayer|artplayer", re.I)
ERROR_MARKERS = ["江湖路远", "后会无期", "解析失败", "切换线路", "无法播放", "视频不存在"]

_lines_cache = {"ts": 0, "data": None}
_result_cache = {}
_lock = threading.Lock()


def http_get(url, referer=None, timeout=8, allow_redirects=True):
    return requests.get(
        url,
        timeout=timeout,
        allow_redirects=allow_redirects,
        headers={
            "User-Agent": UA,
            "Referer": referer or url,
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )


def discover_lines(force=False):
    """从聚合页抓当前线路；失败则用兜底列表"""
    now = time.time()
    with _lock:
        if not force and _lines_cache["data"] and now - _lines_cache["ts"] < 600:
            return _lines_cache["data"], "cache"
    try:
        html = http_get(AGGREGATOR, timeout=8).text
        found = []
        for url, name in OPTION_RE.findall(html):
            url = url.strip()
            if not url.startswith("http"):
                continue
            found.append({"name": name.strip(), "url": url})
        if found:
            # 去重保序
            seen, uniq = set(), []
            for item in found:
                if item["url"] in seen:
                    continue
                seen.add(item["url"])
                uniq.append(item)
            with _lock:
                _lines_cache.update(ts=now, data=uniq)
            return uniq, "live"
    except requests.RequestException:
        pass
    return FALLBACK_LINES, "fallback"


def probe_line(line, video_url, timeout=10):
    """返回 {name,url,state,play_url,type,reason,ms}"""
    started = time.time()
    page_url = line["url"] + quote(video_url, safe="")
    result = {
        "name": line["name"],
        "url": line["url"],
        "state": "unknown",
        "play_url": None,
        "type": None,
        "reason": "",
        "ms": 0,
    }
    try:
        resp = http_get(page_url, referer=video_url, timeout=timeout)
    except requests.exceptions.Timeout:
        result.update(state="error", reason="页面超时")
        result["ms"] = int((time.time() - started) * 1000)
        return result
    except requests.RequestException:
        result.update(state="error", reason="无法连接")
        result["ms"] = int((time.time() - started) * 1000)
        return result

    if resp.status_code >= 400:
        result.update(state="error", reason="HTTP %d" % resp.status_code)
        result["ms"] = int((time.time() - started) * 1000)
        return result

    html = resp.text
    token_match = TOKEN_RE.search(html)

    # 走麒麟播放器那套 token 解析
    if token_match:
        token = token_match.group(1)
        try:
            api_url = urljoin(page_url, "/api/resolve.php") + "?token=" + quote(token, safe="")
            api_resp = http_get(api_url, referer=page_url, timeout=timeout)
            data = api_resp.json()
            if data.get("code") == 200 and data.get("url"):
                play_url = urljoin(page_url, data["url"])
                if urlparse(play_url).scheme in ("http", "https"):
                    result.update(
                        state="ok",
                        play_url=play_url,
                        type=data.get("type") or "auto",
                        reason="已取得播放地址",
                    )
            else:
                result.update(
                    state="error",
                    reason=data.get("msg") or ("resolve code=%s" % data.get("code")),
                )
        except (requests.RequestException, ValueError):
            result.update(state="error", reason="resolve 接口异常")
        result["ms"] = int((time.time() - started) * 1000)
        return result

    # 没有 token 的线路：只能做页面级判断
    if any(m in html for m in ERROR_MARKERS):
        result.update(state="error", reason="线路返回错误页")
    elif MEDIA_RE.search(html):
        result.update(state="ok", reason="页面含播放器")
    elif len(html) < 300:
        result.update(state="unknown", reason="页面过空")
    else:
        result.update(state="unknown", reason="无法确认（无取流接口）")
    result["ms"] = int((time.time() - started) * 1000)
    return result


def probe_all(video_url, force_lines=False):
    lines, source = discover_lines(force=force_lines)
    with ThreadPoolExecutor(max_workers=min(6, len(lines))) as pool:
        results = list(pool.map(lambda l: probe_line(l, video_url), lines))
    weight = {"ok": 0, "unknown": 1, "error": 2}
    results.sort(key=lambda r: (weight[r["state"]], r["ms"]))
    return results, source


def cached_probe(video_url, force=False):
    key = video_url
    now = time.time()
    with _lock:
        hit = _result_cache.get(key)
        if hit and not force and now - hit[0] < 300:
            return hit[1], hit[2], True
    results, source = probe_all(video_url)
    with _lock:
        _result_cache[key] = (now, results, source)
    return results, source, False


def best_of(results):
    for item in results:
        if item["state"] == "ok" and item.get("play_url"):
            return item
    for item in results:
        if item["state"] == "ok":
            return item
    return None


def player_html(play_url, kind):
    """直链播放页：mp4 用 <video>，m3u8 用 hls.js"""
    is_hls = kind == "m3u8" or ".m3u8" in play_url.lower()
    if is_hls:
        return """<!doctype html><meta charset="utf-8"><title>正在播放</title>
<style>html,body{margin:0;height:100%%;background:#000}video{width:100%%;height:100%%}</style>
<video id="v" controls autoplay playsinline></video>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1.5.13/dist/hls.min.js"></script>
<script>
var url = %s, v = document.getElementById('v');
if (window.Hls && Hls.isSupported()) {
  var hls = new Hls({maxBufferLength: 30});
  hls.loadSource(url); hls.attachMedia(v); hls.on(Hls.Events.MANIFEST_PARSED, function(){ v.play(); });
} else { v.src = url; }
</script>""" % ('"' + play_url.replace('"', '\"') + '"')
    return """<!doctype html><meta charset="utf-8"><title>正在播放</title>
<style>html,body{margin:0;height:100%%;background:#000}video{width:100%%;height:100%%}</style>
<video controls autoplay playsinline src="%s"></video>""" % play_url


def error_page(message, hint=""):
    return """<!doctype html><meta charset="utf-8">
<body style="background:#0f172a;color:#e2e8f0;font-family:system-ui;display:flex;
align-items:center;justify-content:center;height:100vh;margin:0">
<div style="text-align:center;max-width:460px">
<div style="font-size:2rem;margin-bottom:12px">🎬</div>
<h3 style="color:#f87171;margin:0 0 10px">%s</h3>
<p style="color:#94a3b8;line-height:1.7;margin:0">%s</p></div></body>""" % (message, hint)


@app.after_request
def add_cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return resp


@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "status": "ok",
        "service": "freevideo-parser",
        "version": "6.0.0",
        "aggregator": AGGREGATOR,
        "endpoints": {
            "lines": "/lines",
            "test": "/test?url=视频链接",
            "play": "/play?url=视频链接",
            "redirect": "/redirect?url=视频链接",
        },
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/lines", methods=["GET"])
def lines():
    data, source = discover_lines(force=request.args.get("refresh") == "1")
    return jsonify({"source": source, "count": len(data), "lines": data})


@app.route("/test", methods=["GET", "OPTIONS"])
def test_parsers():
    if request.method == "OPTIONS":
        return ("", 204)
    video_url = (request.args.get("url") or "").strip()
    if not video_url:
        return jsonify({"error": "缺少 url 参数"}), 400

    force = request.args.get("refresh") == "1"
    results, source, cached = cached_probe(video_url, force)
    summary = {
        "ok": sum(1 for r in results if r["state"] == "ok"),
        "unknown": sum(1 for r in results if r["state"] == "unknown"),
        "error": sum(1 for r in results if r["state"] == "error"),
    }
    return jsonify({
        "cached": cached,
        "video_url": video_url,
        "line_source": source,
        "summary": summary,
        "results": results,
    })


@app.route("/play", methods=["GET"])
def play():
    video_url = (request.args.get("url") or "").strip()
    if not video_url:
        return error_page("缺少 url 参数"), 400

    results, _, _ = cached_probe(video_url)
    best = best_of(results)
    if not best:
        return error_page(
            "这个视频当前解析不了",
            "所有线路都没拿到播放地址。换一集、换一个视频，或者稍后再试。",
        ), 503

    if best.get("play_url"):
        return Response(player_html(best["play_url"], best.get("type") or "auto"), mimetype="text/html")

    page_url = best["url"] + quote(video_url, safe="")
    body = """<!doctype html><meta charset="utf-8"><title>%s</title>
<style>html,body{margin:0;height:100%%;background:#000}iframe{width:100%%;height:100%%;border:0}</style>
<iframe src="%s" allowfullscreen allow="autoplay; fullscreen; encrypted-media; picture-in-picture"></iframe>""" % (
        best["name"], page_url)
    return Response(body, mimetype="text/html")


@app.route("/redirect", methods=["GET"])
def redirect_to_parser():
    video_url = (request.args.get("url") or "").strip()
    if not video_url:
        return jsonify({"error": "缺少 url 参数"}), 400
    results, _, _ = cached_probe(video_url)
    best = best_of(results)
    if not best:
        return jsonify({"status": "error", "message": "当前没有可用线路"}), 503
    if best.get("play_url"):
        return redirect(best["play_url"], code=302)
    return redirect(best["url"] + quote(video_url, safe=""), code=302)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print("FreeVideo parser v6 listening on 0.0.0.0:%d" % port, flush=True)
    app.run(host="0.0.0.0", port=port, threaded=True)
