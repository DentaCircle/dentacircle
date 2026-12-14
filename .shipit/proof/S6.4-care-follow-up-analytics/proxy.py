from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
class Proxy(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/analytics/care-follow-ups'):
            self.send_response(503)
            self.end_headers()
            return
        request = Request('http://127.0.0.1:18002' + self.path, headers={'Cookie': self.headers.get('Cookie', '')})
        try:
            response = urlopen(request)
            self.send_response(response.status)
            self.send_header('Content-Type', response.headers.get('Content-Type', 'application/json'))
            self.end_headers()
            self.wfile.write(response.read())
        except HTTPError as exc:
            self.send_response(exc.code)
            self.end_headers()
HTTPServer(('127.0.0.1', 18000), Proxy).serve_forever()
