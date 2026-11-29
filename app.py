# -*- coding: utf-8 -*-
"""
FreeVideo Parser Backend
========================
给定视频播放页链接，服务端批量探测一批公共解析接口，并跟踪 iframe 包装层，
判断每个接口当前是否还能正常工作。

端点：
  GET /                 服务信息
  GET /health           健康检查
  GET /parsers          候选接口列表
  GET /test?url=...     批量探测（前端「自动搜索可用接口」调用这个）
  GET /redirect?url=... 302 跳到第一个可用接口
  GET /play?url=...     返回可直接嵌入 iframe 的播放页

结果状态：
  ok      已确认可用（页面内含 m3u8 / mp4 / video / MacPlayer 等播放源标记）
  unknown 连得上但无法确认（包装层过深 / 页面过空）
  error   明确不可用（错误文案、HTTP 错误、超时、证书问题）
"""
import os
import re
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urljoin

import requests
from flask import Flask, request, jsonify, redirect

app = Flask(__name__)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# 候选公共解析接口（可自由增删）
CANDIDATES = [
    {"name": "接口A", "url": "https://jx.xmflv.com/?url="},
    {"name": "接口B", "url": "https://jx.aidouer.net/?url="},
    {"name": "接口C", "url": "https://jx.m3u8.tv/?url="},
    {"name": "接口D", "url": "https://jx.parwix.com:4433/player/?url="},
    {"name": "接口E", "url": "https://www.8090g.cn/jiexi/?url="},
    {"name": "接口F", "url": "https://jx.61la.com/?url="},
    {"name": "接口G", "url": "https://jx.m3u8.pw/?url="},
    {"name": "接口H", "url": "https://jx.yparse.com/?url="},
    {"name": "接口I", "url": "https://api-api.789jiexi.net/jiexi.php?url="},
]

ERROR_MARKERS = [
    "江湖路远", "后会无期", "解析失败", "切换线路", "视频不存在",
    "无法播放", "链接错误", "解析错误", "请刷新", "not found",
]
MEDIA_RE = re.compile(r"\.m3u8|\.mp4|<video|player_aaaa|MacPlayer|dplayer", re.I)
IFRAME_RE = re.compile(r"<iframe[^>]*src=[\"']([^\"']+)[\"']", re.I)

MAX_DEPTH = 3
CACHE_TTL = 600
_cache = {}
_cache_lock = threading.Lock()


def fetch(url, referer, timeout=6):
    resp = requests.get(
        url,
        timeout=timeout,
        allow_redirects=True,
        headers={
            "User-Agent": UA,
            "Referer": referer,
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    return resp.status_code, resp.text[:8000]


def evaluate(url, referer, depth=0, seen=None):
    """返回 (state, detail)。state: ok / unknown / error"""
    seen = seen if seen is not None else set()
    if url in seen:
        return "unknown", "包装层循环"
    if depth > MAX_DEPTH:
        return "unknown", "包装层过深"
    seen.add(url)

    try:
        status, body = fetch(url, referer)
    except requests.exceptions.SSLError:
        return "error", "证书错误"
    except requests.exceptions.Timeout:
        return "error", "连接超时"
    except requests.RequestException:
        return "error", "无法连接"

    if status >= 400:
        return "error", "HTTP %d" % status

    low = body.lower()
    for marker in ERROR_MARKERS:
        if marker.lower() in low:
            return "error", "返回错误页"

    if MEDIA_RE.search(body):
        return "ok", "含播放源"

    match = IFRAME_RE.search(body)
    if match:
        child = urljoin(url, match.group(1))
        sub_state, sub_detail = evaluate(child, referer, depth + 1, seen)
        if sub_state == "ok":
            return "ok", "包装层内含播放源"
        if sub_state == "error":
            return "error", "内层" + sub_detail
        return "unknown", sub_detail

    if len(body) < 400:
        return "unknown", "页面过空"
    return "unknown", "无法确认"


def probe_one(parser, video_url):
    target = parser["url"] + quote(video_url, safe="")
    started = time.time()
    state, detail = evaluate(target, video_url)
    return {
        "name": parser["name"],
        "url": parser["url"],
        "target": target,
        "state": state,
        "ok": state == "ok",
        "ms": int((time.time() - started) * 1000),
        "reason": detail,
    }


def probe_all(video_url):
    with ThreadPoolExecutor(max_workers=len(CANDIDATES)) as pool:
        results = list(pool.map(lambda p: probe_one(p, video_url), CANDIDATES))
    weight = {"ok": 0, "unknown": 1, "error": 2}
    results.sort(key=lambda r: (weight[r["state"]], r["ms"]))
    return results


def probe_cached(video_url, force=False):
    now = time.time()
    with _cache_lock:
        hit = _cache.get(video_url)
        if hit and not force and now - hit[0] < CACHE_TTL:
            return hit[1], True
    results = probe_all(video_url)
    with _cache_lock:
        _cache[video_url] = (now, results)
    return results, False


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
        "version": "5.0.0",
        "endpoints": {
            "test": "/test?url=视频链接",
            "redirect": "/redirect?url=视频链接",
            "play": "/play?url=视频链接",
        },
        "candidates": len(CANDIDATES),
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/parsers", methods=["GET"])
def parsers():
    return jsonify({"count": len(CANDIDATES), "parsers": CANDIDATES})


@app.route("/test", methods=["GET", "OPTIONS"])
def test_parsers():
    if request.method == "OPTIONS":
        return ("", 204)
    video_url = (request.args.get("url") or "").strip()
    if not video_url:
        return jsonify({"error": "缺少 url 参数"}), 400

    force = request.args.get("refresh") == "1"
    results, cached = probe_cached(video_url, force)
    summary = {
        "ok": sum(1 for r in results if r["state"] == "ok"),
        "unknown": sum(1 for r in results if r["state"] == "unknown"),
        "error": sum(1 for r in results if r["state"] == "error"),
    }
    return jsonify({
        "cached": cached,
        "video_url": video_url,
        "summary": summary,
        "results": results,
    })


def _best(video_url):
    results, _ = probe_cached(video_url)
    for item in results:
        if item["state"] == "ok":
            return item
    return None


@app.route("/redirect", methods=["GET"])
def redirect_to_parser():
    video_url = (request.args.get("url") or "").strip()
    if not video_url:
        return jsonify({"error": "缺少 url 参数"}), 400
    best = _best(video_url)
    if not best:
        return jsonify({"status": "error", "message": "当前没有确认可用的解析接口"}), 503
    return redirect(best["target"], code=302)


@app.route("/play", methods=["GET"])
def play_page():
    video_url = (request.args.get("url") or "").strip()
    if not video_url:
        return "<h3>缺少 url 参数</h3>", 400
    best = _best(video_url)
    if not best:
        body = (
            "<!doctype html><meta charset='utf-8'>"
            "<body style='background:#0f172a;color:#e2e8f0;font-family:system-ui;"
            "display:flex;align-items:center;justify-content:center;height:100vh;margin:0'>"
            "<div style='text-align:center;max-width:420px'>"
            "<h3 style='color:#f87171'>当前没有确认可用的解析接口</h3>"
            "<p style='color:#94a3b8;line-height:1.7'>公共解析接口失效比较频繁，"
            "稍后重试或在站点里换一个接口。</p></div></body>"
        )
        return body, 503
    body = (
        "<!doctype html><meta charset='utf-8'><title>正在播放</title>"
        "<style>html,body{margin:0;height:100%;background:#000}"
        "iframe{width:100%;height:100%;border:0}</style>"
        "<iframe src='%s' allowfullscreen "
        "allow='autoplay; fullscreen; encrypted-media; picture-in-picture'></iframe>"
    ) % best["target"]
    return body


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print("FreeVideo parser listening on 0.0.0.0:%d" % port, flush=True)
    app.run(host="0.0.0.0", port=port, threaded=True)
