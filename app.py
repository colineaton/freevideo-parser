"""
FreeVideo Parser Backend v4.0
Real video parsing service for VIP videos from major platforms
"""
import os
import re
import json
import requests
from flask import Flask, request, jsonify, redirect, Response
from urllib.parse import urlparse, parse_qs, quote

app = Flask(__name__)

class BaseParser:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        })
    
    def parse(self, url):
        raise NotImplementedError

class TencentParser(BaseParser):
    def parse(self, url):
        try:
            vid_match = re.search(r'/(\w{11})\.html', url) or re.search(r'vid=(\w+)', url) or re.search(r'cover/[^/]+/(\w+)', url)
            if not vid_match:
                return None
            vid = vid_match.group(1)
            
            # Try getvinfo
            api_url = f"https://vv.video.qq.com/getvinfo?vids={vid}&platform=101001&charge=0&otype=json"
            resp = self.session.get(api_url, timeout=10)
            data = resp.text
            
            if data.startswith('QZOutputJson='):
                data = data[len('QZOutputJson='):]
            if data.endswith(';'):
                data = data[:-1]
            
            try:
                import json as json_mod
                json_data = json_mod.loads(data)
                vi = json_data.get('vl', {}).get('vi', [{}])[0]
                if 'ul' in vi and 'ui' in vi['ul']:
                    for ui in vi['ul']['ui']:
                        if 'url' in ui and ui['url'].startswith('http'):
                            fn = vi.get('fn', '')
                            if fn:
                                return ui['url'] + fn
                            return ui['url']
            except:
                pass
            
            return None
        except Exception as e:
            print(f"Tencent error: {e}")
            return None

class IqiyiParser(BaseParser):
    def parse(self, url):
        try:
            resp = self.session.get(url, timeout=10)
            text = resp.text
            
            # Try to find m3u8 in page
            patterns = [
                r'"m3u8":\s*"([^"]+)"',
                r'"mp4":\s*"([^"]+)"',
                r'videoUrl["']?\s*[:=]\s*["']([^"']+)["']',
            ]
            for pattern in patterns:
                match = re.search(pattern, text)
                if match:
                    result = match.group(1).replace('\\/', '/')
                    if result.startswith('http'):
                        return result
            return None
        except Exception as e:
            print(f"Iqiyi error: {e}")
            return None

class YoukuParser(BaseParser):
    def parse(self, url):
        try:
            vid_match = re.search(r'id_(\w+)\.html', url)
            if not vid_match:
                return None
            vid = vid_match.group(1)
            
            api_url = f"https://ups.youku.com/ups/get.json?vid={vid}&ccode=0502&client_ip=192.168.1.1&utid=test&client_ts=1234567890"
            resp = self.session.get(api_url, timeout=10)
            data = resp.json()
            
            if 'data' in data and 'stream' in data['data']:
                streams = data['data']['stream']
                for stream in streams:
                    if 'm3u8_url' in stream:
                        return stream['m3u8_url']
                    if 'url' in stream:
                        return stream['url']
            return None
        except Exception as e:
            print(f"Youku error: {e}")
            return None

class BilibiliParser(BaseParser):
    def parse(self, url):
        try:
            bvid_match = re.search(r'/video/(BV\w+)', url)
            if not bvid_match:
                return None
            bvid = bvid_match.group(1)
            
            api_url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
            resp = self.session.get(api_url, timeout=10)
            data = resp.json()
            
            if data.get('code') == 0:
                cid = data['data']['cid']
                play_url = f"https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&qn=80&fnval=16"
                play_resp = self.session.get(play_url, timeout=10)
                play_data = play_resp.json()
                
                if play_data.get('code') == 0 and 'data' in play_data:
                    if 'dash' in play_data['data'] and 'video' in play_data['data']['dash']:
                        return play_data['data']['dash']['video'][0]['baseUrl']
                    if 'durl' in play_data['data']:
                        return play_data['data']['durl'][0]['url']
            return None
        except Exception as e:
            print(f"Bilibili error: {e}")
            return None

class MgtvParser(BaseParser):
    def parse(self, url):
        try:
            vid_match = re.search(r'/b/(\d+)\.html', url)
            if not vid_match:
                return None
            vid = vid_match.group(1)
            
            api_url = f"https://pcweb.api.mgtv.com/player/info?video_id={vid}"
            resp = self.session.get(api_url, timeout=10)
            data = resp.json()
            
            if data.get('code') == 200 and 'data' in data:
                if 'stream' in data['data']:
                    streams = data['data']['stream']
                    for stream in streams:
                        if 'url' in stream:
                            return stream['url']
            return None
        except Exception as e:
            print(f"Mgtv error: {e}")
            return None

PARSERS = {
    'qq': TencentParser,
    'iqiyi': IqiyiParser,
    'youku': YoukuParser,
    'bilibili': BilibiliParser,
    'mgtv': MgtvParser,
}

def detect_platform(url):
    domain = urlparse(url).netloc.lower()
    if 'qq.com' in domain:
        return 'qq'
    elif 'iqiyi.com' in domain or 'qiyi.com' in domain:
        return 'iqiyi'
    elif 'youku.com' in domain:
        return 'youku'
    elif 'bilibili.com' in domain or 'b23.tv' in domain:
        return 'bilibili'
    elif 'mgtv.com' in domain or 'hunantv.com' in domain:
        return 'mgtv'
    return None

@app.route('/')
def index():
    return jsonify({
        "status": "ok",
        "message": "FreeVideo Parser Backend",
        "version": "4.0.0",
        "supported_platforms": list(PARSERS.keys()),
        "usage": "GET /parse?url=视频链接 或 GET /redirect?url=视频链接"
    })

@app.route('/health')
def health():
    return jsonify({"status": "ok", "service": "freevideo-parser"})

@app.route('/parse')
def parse():
    url = request.args.get('url', '')
    if not url:
        return jsonify({"error": "Missing url parameter"}), 400
    
    platform = detect_platform(url)
    if not platform:
        return jsonify({"error": "Unsupported platform", "url": url}), 400
    
    parser_class = PARSERS.get(platform)
    if not parser_class:
        return jsonify({"error": "Parser not implemented", "platform": platform}), 501
    
    parser = parser_class()
    video_url = parser.parse(url)
    
    if video_url:
        return jsonify({
            "status": "success",
            "platform": platform,
            "original_url": url,
            "video_url": video_url
        })
    else:
        return jsonify({
            "status": "error",
            "platform": platform,
            "message": "Failed to parse video URL. Platform API may have changed."
        }), 500

@app.route('/redirect')
def redirect_parse():
    url = request.args.get('url', '')
    if not url:
        return jsonify({"error": "Missing url parameter"}), 400
    
    platform = detect_platform(url)
    
    if platform and platform in PARSERS:
        try:
            parser = PARSERS[platform]()
            video_url = parser.parse(url)
            if video_url:
                return redirect(video_url)
        except Exception as e:
            print(f"Parse failed: {e}")
    
    # All parsers failed
    return jsonify({
        "error": "Failed to parse video URL",
        "platform": platform,
        "message": "Platform API may have changed or video is protected"
    }), 500

@app.route('/iframe')
def iframe_page():
    url = request.args.get('url', '')
    if not url:
        return "Missing url", 400
    
    platform = detect_platform(url)
    video_url = None
    
    if platform and platform in PARSERS:
        try:
            parser = PARSERS[platform]()
            video_url = parser.parse(url)
        except Exception as e:
            print(f"Parse failed: {e}")
    
    if video_url:
        html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>播放</title>
<style>body{{margin:0;background:#000;display:flex;justify-content:center;align-items:center;height:100vh;}}
video{{max-width:100%;max-height:100vh;}}</style></head>
<body><video controls autoplay src="{video_url}"></video></body></html>'''
        return html
    
    return "Failed to parse video", 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    print(f'Starting server on port {port}')
    app.run(host='0.0.0.0', port=port, debug=False)
