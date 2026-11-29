import http.server
import json
import os
from urllib.parse import urlparse, parse_qs

PORT = int(os.environ.get('PORT', 8080))

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        
        if parsed.path == '/health':
            response = {"status": "ok", "service": "freevideo-parser"}
        elif 'url' in params:
            url = params['url'][0]
            response = {
                "status": "ok",
                "message": "FreeVideo Parser Service",
                "url": url,
                "note": "请配置实际解析后端"
            }
        else:
            response = {
                "status": "ok",
                "message": "FreeVideo Parser Service",
                "usage": "GET /?url=视频链接",
                "version": "1.0.0"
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
