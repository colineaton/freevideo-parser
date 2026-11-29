"""
FreeVideo Parser Backend
Real video parsing service for VIP videos from major platforms
"""
import os
import re
import json
import requests
from flask import Flask, request, jsonify, redirect
from urllib.parse import urlparse, parse_qs, quote
from bs4 import BeautifulSoup

app = Flask(__name__)

# Platform-specific parsers
class BaseParser:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        })
    
    def parse(self, url):
        raise NotImplementedError

class TencentParser(BaseParser):
    """腾讯视频解析 - 多API尝试"""
    def parse(self, url):
        try:
            # Extract vid from URL
            vid_match = re.search(r'/(\w{11})\.html', url) or re.search(r'vid=(\w+)', url) or re.search(r'cover/[^/]+/(\w+)', url)
            if not vid_match:
                print(f"Tencent: Could not extract vid from {url}")
                return None
            vid = vid_match.group(1)
            print(f"Tencent: Extracted vid={vid}")
            
            # Try multiple API endpoints
            api_urls = [
                f"https://vv.video.qq.com/getinfo?vids={vid}&platform=101001&charge=0&otype=json",
                f"https://vv.video.qq.com/getinfo?vids={vid}&platform=10901&charge=0&otype=json",
                f"https://h5vv.video.qq.com/getinfo?vids={vid}&platform=10901&charge=0&otype=json",
            ]
            
            for api_url in api_urls:
                try:
                    resp = self.session.get(api_url, timeout=10)
                    data = resp.text
                    print(f"Tencent: API response length={len(data)}")
                    
                    # Try to find m3u8 or mp4 URL
                    patterns = [
                        r'"m3u8":\s*"([^"]+)"',
                        r'"url":\s*"([^"]+\.mp4[^"]*)"',
                        r'"url":\s*"([^"]+\.m3u8[^"]*)"',
                        r'fuip=([^&"\s]+)',
                    ]
                    
                    for pattern in patterns:
                        match = re.search(pattern, data)
                        if match:
                            result = match.group(1).replace('\\/', '/')
                            if result.startswith('http'):
                                print(f"Tencent: Found URL via {pattern}")
                                return result
                except Exception as e:
                    print(f"Tencent: API {api_url} failed: {e}")
                    continue
            
            # Try page scraping as fallback
            try:
                page_resp = self.session.get(url, timeout=10)
                page_text = page_resp.text
                
                # Look for video URL in page
                m3u8_match = re.search(r'"m3u8":\s*"([^"]+)"', page_text)
                if m3u8_match:
                    return m3u8_match.group(1).replace('\\/', '/')
                
                mp4_match = re.search(r'"url":\s*"([^"]+\.mp4[^"]*)"', page_text)
                if mp4_match:
                    return mp4_match.group(1).replace('\\/', '/')
            except Exception as e:
                print(f"Tencent: Page scrape failed: {e}")
            
            return None
        except Exception as e:
            print(f"Tencent parse error: {e}")
            return None

class IqiyiParser(BaseParser):
    """爱奇艺视频解析"""
    def parse(self, url):
        try:
            # Extract tvid from URL
            tvid_match = re.search(r'v_(\w+)\.html', url) or re.search(r'tvid=(\d+)', url)
            if not tvid_match:
                return None
            
            # Try iQiyi API
            vid = tvid_match.group(1)
            api_url = f"https://www.iqiyi.com/v_{vid}.html"
            resp = self.session.get(api_url, timeout=10)
            
            # Look for video URL in page
            m3u8_match = re.search(r'"m3u8":\s*"([^"]+)"', resp.text)
            if m3u8_match:
                return m3u8_match.group(1)
            
            mp4_match = re.search(r'"mp4":\s*"([^"]+)"', resp.text)
            if mp4_match:
                return mp4_match.group(1)
            
            return None
        except Exception as e:
            print(f"Iqiyi parse error: {e}")
            return None

class YoukuParser(BaseParser):
    """优酷视频解析"""
    def parse(self, url):
        try:
            # Extract video id
            vid_match = re.search(r'id_(\w+)\.html', url) or re.search(r'vid=(\w+)', url)
            if not vid_match:
                return None
            vid = vid_match.group(1)
            
            # Youku API
            api_url = f"https://ups.youku.com/ups/get.json?vid={vid}&ccode=0502&client_ip=192.168.1.1&utid=test&client_ts=1234567890"
            resp = self.session.get(api_url, timeout=10)
            data = resp.json()
            
            if 'data' in data and 'stream' in data['data']:
                streams = data['data']['stream']
                if streams:
                    # Get first available stream
                    for stream in streams:
                        if 'm3u8_url' in stream:
                            return stream['m3u8_url']
                        if 'url' in stream:
                            return stream['url']
            
            return None
        except Exception as e:
            print(f"Youku parse error: {e}")
            return None

class BilibiliParser(BaseParser):
    """哔哩哔哩视频解析"""
    def parse(self, url):
        try:
            # Extract bvid or aid
            bvid_match = re.search(r'/video/(BV\w+)', url)
            aid_match = re.search(r'/video/av(\d+)', url)
            
            if bvid_match:
                bvid = bvid_match.group(1)
                api_url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
            elif aid_match:
                aid = aid_match.group(1)
                api_url = f"https://api.bilibili.com/x/web-interface/view?aid={aid}"
            else:
                return None
            
            resp = self.session.get(api_url, timeout=10)
            data = resp.json()
            
            if data.get('code') == 0:
                cid = data['data']['cid']
                bvid = data['data']['bvid']
                
                # Get play URL
                play_url = f"https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&qn=80&fnval=16"
                play_resp = self.session.get(play_url, timeout=10)
                play_data = play_resp.json()
                
                if play_data.get('code') == 0:
                    # Try to get m3u8 or dash
                    if 'data' in play_data:
                        if 'dash' in play_data['data'] and 'video' in play_data['data']['dash']:
                            video_url = play_data['data']['dash']['video'][0]['baseUrl']
                            return video_url
                        if 'durl' in play_data['data']:
                            return play_data['data']['durl'][0]['url']
            
            return None
        except Exception as e:
            print(f"Bilibili parse error: {e}")
            return None

class MgtvParser(BaseParser):
    """芒果TV视频解析"""
    def parse(self, url):
        try:
            # Extract video id
            vid_match = re.search(r'/b/(\d+)\.html', url) or re.search(r'vid=(\d+)', url)
            if not vid_match:
                return None
            vid = vid_match.group(1)
            
            # Mango TV API
            api_url = f"https://pcweb.api.mgtv.com/player/info?video_id={vid}"
            resp = self.session.get(api_url, timeout=10)
            data = resp.json()
            
            if data.get('code') == 200:
                # Try to get stream URL
                if 'data' in data and 'stream' in data['data']:
                    streams = data['data']['stream']
                    if streams:
                        for stream in streams:
                            if 'url' in stream:
                                return stream['url']
            
            return None
        except Exception as e:
            print(f"Mgtv parse error: {e}")
            return None

# Parser registry
PARSERS = {
    'qq': TencentParser,
    'iqiyi': IqiyiParser,
    'youku': YoukuParser,
    'bilibili': BilibiliParser,
    'mgtv': MgtvParser,
}

def detect_platform(url):
    """Detect video platform from URL"""
    domain = urlparse(url).netloc.lower()
    if 'qq.com' in domain or 'v.qq.com' in domain:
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
        "version": "3.0.0",
        "supported_platforms": list(PARSERS.keys()),
        "usage": "GET /parse?url=视频链接"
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
            "message": "Failed to parse video URL"
        }), 500

@app.route('/redirect')
def redirect_parse():
    """Redirect to parsed video URL"""
    url = request.args.get('url', '')
    if not url:
        return jsonify({"error": "Missing url parameter"}), 400
    
    platform = detect_platform(url)
    if not platform:
        return "Unsupported platform", 400
    
    parser_class = PARSERS.get(platform)
    if not parser_class:
        return "Parser not implemented", 501
    
    parser = parser_class()
    video_url = parser.parse(url)
    
    if video_url:
        return redirect(video_url)
    else:
        return jsonify({"error": "Failed to parse"}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port)
