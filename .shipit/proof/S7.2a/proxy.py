"""Fault-injection proxy for S7.2a proof. Forwards to the API and breaks contacted requests.

Faults are switched on by empty files in FAULT_DIR, so they can change while it runs:
  hang-contacted    POST .../contacted never answers until the client gives up.
  forbid-contacted  POST .../contacted answers 403 in the API's error shape.
Inactive-patient and already-changed answers are real: change the data through the API.
"""

import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

API = sys.argv[1]
PORT = int(sys.argv[2])
FAULT_DIR = sys.argv[3]


def fault(name: str) -> bool:
    return os.path.exists(os.path.join(FAULT_DIR, name))


class Proxy(BaseHTTPRequestHandler):
    def log_message(self, *_args: object) -> None:
        return

    def _forward(self) -> None:
        contacted = self.command == "POST" and self.path.endswith("/contacted")
        if contacted and fault("hang-contacted"):
            time.sleep(30)
            return
        if contacted and fault("forbid-contacted"):
            body = {"error": {"code": "forbidden", "message": "You do not have access.", "request_id": "proof"}}
            self._send(403, json.dumps(body).encode(), {})
            return
        length = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() in ("cookie", "content-type")}
        request = Request(API + self.path, data=data, headers=headers, method=self.command)
        try:
            response = urlopen(request)
            self._send(response.status, response.read(), response.headers)
        except HTTPError as exc:
            self._send(exc.code, exc.read(), exc.headers)

    def _send(self, status: int, body: bytes, headers: object) -> None:
        self.send_response(status)
        content_type = headers.get("Content-Type") if hasattr(headers, "get") else None
        self.send_header("Content-Type", content_type or "application/json")
        get_all = getattr(headers, "get_all", None)
        for cookie in (get_all("Set-Cookie") or []) if get_all else []:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _forward


ThreadingHTTPServer(("127.0.0.1", PORT), Proxy).serve_forever()
