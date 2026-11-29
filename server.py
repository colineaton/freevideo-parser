import http.server
import json
import os
import urllib.parse
from urllib.parse import urlparse, parse_qs

PORT = int(os.environ.get('PORT', 8080))

# List of public parser APIs to try (fallback chain)
PUBLIC_PARSERS = [
    "https://jx.xmflv.com/?url=",
    "https://jx.aidouer.net/?url=",
    "https://jx.m3u8.tv/?url=",
    "https://jx.parwix.com:4433/player/?url=",
    "https://www.8090g.cn/jiexi/?url=",
]

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        
        if 'url' in params:
            video_url = params['url'][0]
            # Redirect to first public parser
            redirect_url = PUBLIC_PARSERS[0] + urllib.parse.quote(video_url, safe='')
            
            self.send_response(302)
            self.send_header('Location', redirect_url)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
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
