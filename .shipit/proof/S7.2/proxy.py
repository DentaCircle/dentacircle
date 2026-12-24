"""Fault-injection proxy for S7.2 proof. Forwards to the API and breaks chosen requests.

Faults are switched on by empty files in FAULT_DIR, so they can change while it runs:
  reminders-bad-date  GET /reminders returns one synthetic item whose date cannot be read,
                      so the reminders page throws while rendering.
  slow-patients       GET /patients waits 4 seconds, so the loading skeleton stays visible.
  hang-status         PUT /patients/<id>/status never answers until the client gives up.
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
        path = self.path
        if self.command == "GET" and path.startswith("/reminders") and fault("reminders-bad-date"):
            item = {"id": "r1", "appointment_id": "a1", "due_at": "not-a-date",
                    "starts_at": "not-a-date", "patient_id": "p1", "patient_name": "Synthetic Ada"}
            self._send(200, json.dumps({"items": [item], "total": 1, "page": 1, "page_size": 20}).encode(), {})
            return
        if self.command == "GET" and (path == "/patients" or path.startswith("/patients?")) and fault("slow-patients"):
            time.sleep(4)
        if self.command == "PUT" and path.endswith("/status") and fault("hang-status"):
            time.sleep(30)
            return
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() in ("cookie", "content-type")}
        request = Request(API + path, data=body, headers=headers, method=self.command)
        try:
            response = urlopen(request)
            self._send(response.status, response.read(), response.headers)
        except HTTPError as exc:
            self._send(exc.code, exc.read(), exc.headers)

    def _send(self, status: int, body: bytes, headers: object) -> None:
        self.send_response(status)
        get = getattr(headers, "get_all", None)
        self.send_header("Content-Type", (headers.get("Content-Type") if hasattr(headers, "get") else None) or "application/json")
        for cookie in (get("Set-Cookie") or []) if get else []:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _forward


ThreadingHTTPServer(("127.0.0.1", PORT), Proxy).serve_forever()
