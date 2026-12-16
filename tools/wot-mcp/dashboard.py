from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json,runpy,math
snapshot=runpy.run_path(str(Path(__file__).with_name('server.py')))['snapshot']
page=Path(__file__).with_name('index.html')
PORT=8765
class Dashboard(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def do_GET(self):
        if self.headers.get('Host') not in ('127.0.0.1:8765','localhost:8765') or self.headers.get('Sec-Fetch-Site')=='cross-site':
            return self.send_error(403)
        if self.path in ('/','/demo'):
            payload=page.read_bytes()
            mime='text/html'
        elif self.path=='/status':
            payload=json.dumps(snapshot()).encode()
            mime='application/json'
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        try:self.wfile.write(payload)
        except (BrokenPipeError,ConnectionResetError):pass
if __name__=='__main__':
    import threading
    http = ThreadingHTTPServer(('127.0.0.1',PORT),Dashboard)
    record = runpy.run_path(str(page.with_name('recorder.py')))['record']
    threading.Thread(target=record, daemon=True).start()
    http.serve_forever()

