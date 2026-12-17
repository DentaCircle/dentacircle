"""Writes samples.md: S7.2 sample requests and responses against a running proof API.

Usage: python3 samples.py http://127.0.0.1:18720 > samples.md   (API seeded by seed.py)
"""

import json
import sys
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

API = sys.argv[1]
opener = build_opener(HTTPCookieProcessor(CookieJar()))


def call(method: str, path: str, body: object | None = None) -> tuple[int, object]:
    data = None if body is None else json.dumps(body).encode()
    request = Request(API + path, data=data, method=method, headers={"content-type": "application/json"})
    try:
        with opener.open(request) as response:
            return response.status, json.loads(response.read() or b"null")
    except HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"null")


def sample(title: str, method: str, path: str, body: object | None = None) -> None:
    status, payload = call(method, path, body)
    if isinstance(payload, dict) and "error" in payload:
        payload["error"]["request_id"] = "<request id>"
    print(f"## {title}\n\n```http\n{method} {path}")
    if body is not None:
        print(json.dumps(body))
    print(f"```\n\nResponse `{status}`:\n\n```json\n{json.dumps(payload, indent=2)}\n```\n")


print("# S7.2 sample requests and responses\n")
print("Synthetic account and data from `seed.py`. Request ids are replaced with a placeholder.\n")
sample(
    "Unknown field on login",
    "POST",
    "/auth/login",
    {"email": "demo@x.test", "password": "synthetic-demo-password", "remember": "synthetic-extra-marker"},
)
sample("Over-length login email (255 characters)", "POST", "/auth/login",
       {"email": "a" * 248 + "@x.test", "password": "synthetic-demo-password"})
status, _ = call("POST", "/auth/login", {"email": "demo@x.test", "password": "synthetic-demo-password"})
assert status == 200
sample("Unknown field on patient create", "POST", "/patients",
       {"full_name": "Synthetic Bea", "phone": "9000000002", "notes": "synthetic-extra-marker"})
sample("201-character search text", "GET", "/patients?" + urlencode({"q": "s" * 201}))
sample("201-character inventory search text", "GET", "/inventory/items?" + urlencode({"q": "s" * 201}))
sample("Analytics bare 422 (range ends before it starts)", "GET",
       "/analytics/appointments?" + urlencode({"from": "2026-02-01", "to": "2026-01-01"}))
