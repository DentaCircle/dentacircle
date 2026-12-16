# S7.2 sample requests and responses

Synthetic account and data from `seed.py`. Request ids are replaced with a placeholder.

## Unknown field on login

```http
POST /auth/login
{"email": "demo@x.test", "password": "synthetic-demo-password", "remember": "synthetic-extra-marker"}
```

Response `422`:

```json
{
  "error": {
    "code": "validation_error",
    "message": "body.remember: extra_forbidden",
    "request_id": "<request id>"
  }
}
```

## Over-length login email (255 characters)

```http
POST /auth/login
{"email": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa@x.test", "password": "synthetic-demo-password"}
```

Response `422`:

```json
{
  "error": {
    "code": "validation_error",
    "message": "body.email: string_too_long",
    "request_id": "<request id>"
  }
}
```

## Unknown field on patient create

```http
POST /patients
{"full_name": "Synthetic Bea", "phone": "9000000002", "notes": "synthetic-extra-marker"}
```

Response `422`:

```json
{
  "error": {
    "code": "validation_error",
    "message": "body.notes: extra_forbidden",
    "request_id": "<request id>"
  }
}
```

## 201-character search text

```http
GET /patients?q=sssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssss
```

Response `422`:

```json
{
  "error": {
    "code": "validation_error",
    "message": "query.q: string_too_long",
    "request_id": "<request id>"
  }
}
```

## 201-character inventory search text

```http
GET /inventory/items?q=sssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssss
```

Response `422`:

```json
{
  "error": {
    "code": "validation_error",
    "message": "query.q: string_too_long",
    "request_id": "<request id>"
  }
}
```

## Analytics bare 422 (range ends before it starts)

```http
GET /analytics/appointments?from=2026-02-01&to=2026-01-01
```

Response `422`:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request is not valid.",
    "request_id": "<request id>"
  }
}
```

