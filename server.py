import http.server
import json
import os
import urllib.parse
import urllib.request
from urllib.parse import urlparse, parse_qs

PORT = int(os.environ.get('PORT', 8080))

# List of public parser APIs to try (fallback chain)
PUBLIC_PARSERS = [
    "https://jx.xmflv.com/?url=",
    "https://jx.aidouer.net/?url=",
    "https://jx.m3u8.tv/?url=",
    "https://jx.parwix.com:4433/player/?url=",
    "https://www.8090g.cn/jiexi/?url=",
    "https://jx.61la.com/?url=",
    "https://jx.m3u8.pw/?url=",
]

def test_parser(parser_url, video_url):
    """Test if a parser URL returns valid content"""
    try:
        test_url = parser_url + urllib.parse.quote(video_url, safe='')
        req = urllib.request.Request(test_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            content = response.read(500).decode('utf-8', errors='ignore')
            # Check if it's not an error page
            if '江湖路远' in content or '后会无期' in content:
                return False
            if '404' in content or 'not found' in content.lower():
                return False
            return True
    except Exception:
        return False

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        
        if 'url' in params:
            video_url = params['url'][0]
            
            # Try each parser
            for parser in PUBLIC_PARSERS:
                if test_parser(parser, video_url):
                    redirect_url = parser + urllib.parse.quote(video_url, safe='')
                    self.send_response(302)
                    self.send_header('Location', redirect_url)
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    return
            
            # All parsers failed
            self.send_response(503)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            response = {
                "status": "error",
                "message": "所有解析接口均不可用，请稍后重试或使用其他接口"
            }
            self.wfile.write(json.dumps(response).encode())
            return
        
        if parsed.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "service": "freevideo-parser"}).encode())
            return
        
        # Root path - show info
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        response = {
            "status": "ok",
            "message": "FreeVideo Parser Service",
            "usage": "GET /?url=视频链接",
            "version": "1.0.0",
            "parsers": PUBLIC_PARSERS
        }
        self.wfile.write(json.dumps(response).encode())
    
    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def log_message(self, format, *args):
        pass

if __name__ == '__main__':
    print(f"Starting server on port {PORT}")
    http.server.HTTPServer(('', PORT), Handler).serve_forever()
