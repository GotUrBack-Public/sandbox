"""FastAPI application: JSON API plus the single-page web interface."""

from __future__ import annotations

import csv
import io
import ipaddress
import json
import logging
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import __version__
from ..storage import (
    ConflictError,
    DataStore,
    DuplicateRecordError,
    RecordNotFoundError,
)
from .auth import AccessControl, Session, TooManyAttempts

STATIC_DIR = Path(__file__).parent / "static"
SESSION_COOKIE = "datalib_session"
CSRF_HEADER = "x-datalib-request"
MAX_IMPORT_BYTES = 10 * 1024 * 1024
MAX_IMPORT_RECORDS = 50_000
CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

log = logging.getLogger("datalib.web")


# ------------------------------------------------------------------ schemas


class LoginRequest(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    code: str = Field(min_length=1, max_length=40)


class CreateRecordRequest(BaseModel):
    collection: str = Field(min_length=1, max_length=200)
    id: str = Field(min_length=1, max_length=200)
    data: dict[str, Any]


class UpdateRecordRequest(BaseModel):
    collection: str = Field(min_length=1, max_length=200)
    id: str = Field(min_length=1, max_length=200)
    data: dict[str, Any]
    version: int | None = None


class ImportRequest(BaseModel):
    collection: str = Field(min_length=1, max_length=200)
    format: Literal["json", "csv"]
    content: str
    mode: Literal["skip", "overwrite", "fail"] = "skip"


# ------------------------------------------------------------------ helpers


def _client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _is_loopback(address: str) -> bool:
    try:
        return ipaddress.ip_address(address).is_loopback
    except ValueError:
        return address == "localhost"


def _error(status: int, code: str, message: str, **extra: Any) -> JSONResponse:
    return JSONResponse({"error": code, "detail": message, **extra}, status_code=status)


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="strict",
        path="/",
        max_age=7 * 24 * 3600,
    )


def _csv_cell(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    # Protect spreadsheet programs against formula injection.
    if text.startswith(CSV_FORMULA_PREFIXES):
        text = "'" + text
    return text


def _parse_csv_cell(text: str) -> Any:
    if text.startswith("'") and text[1:].startswith(CSV_FORMULA_PREFIXES):
        return text[1:]
    if text == "":
        return ""
    try:
        value = json.loads(text)
    except ValueError:
        return text
    # Plain words stay strings; numbers, booleans, null, objects and arrays are
    # restored from their JSON form.
    return value


def records_to_csv(records: list[dict[str, Any]]) -> str:
    columns: list[str] = []
    for record in records:
        for key in record["data"]:
            if key not in columns:
                columns.append(key)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", *columns])
    for record in records:
        data = record["data"]
        writer.writerow(
            [_csv_cell(record["id"])]
            + [_csv_cell(data[c]) if c in data else "" for c in columns]
        )
    return buffer.getvalue()


def parse_import(fmt: str, content: str) -> list[tuple[str, dict[str, Any]]]:
    """Turn uploaded JSON or CSV text into ``(record_id, data)`` pairs."""
    if fmt == "json":
        try:
            parsed = json.loads(content)
        except ValueError as error:
            raise ValueError(f"the file is not valid JSON: {error}") from error
        if isinstance(parsed, dict):
            items = list(parsed.items())
        elif isinstance(parsed, list):
            items = []
            for index, entry in enumerate(parsed, start=1):
                if not isinstance(entry, dict) or "id" not in entry or "data" not in entry:
                    raise ValueError(
                        f"entry {index} must be an object with 'id' and 'data'"
                    )
                items.append((entry["id"], entry["data"]))
        else:
            raise ValueError("JSON must be a list of {id, data} objects or an object")
        result = []
        for record_id, data in items:
            if not isinstance(record_id, str):
                record_id = str(record_id)
            if not isinstance(data, dict):
                raise ValueError(f"the data of record {record_id!r} must be an object")
            result.append((record_id, data))
        return result

    reader = csv.reader(io.StringIO(content.lstrip("\ufeff")))
    rows = list(reader)
    if not rows:
        return []
    header = rows[0]
    if not header or header[0].strip().lower() != "id":
        raise ValueError("the first CSV column must be named 'id'")
    columns = [c.strip() for c in header[1:]]
    if any(not c for c in columns) or len(set(columns)) != len(columns):
        raise ValueError("CSV column names must be nonempty and unique")
    result = []
    for line_number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) > len(header):
            raise ValueError(f"line {line_number} has more cells than the header")
        row = row + [""] * (len(header) - len(row))
        record_id = _parse_csv_cell(row[0])
        record_id = record_id if isinstance(record_id, str) else str(record_id)
        data = {
            column: _parse_csv_cell(cell)
            for column, cell in zip(columns, row[1:])
            if cell != ""
        }
        result.append((record_id, data))
    return result


# ------------------------------------------------------------- application


def create_app(store: DataStore, access: AccessControl) -> FastAPI:
    app = FastAPI(
        title="Datalib",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.store = store
    app.state.access = access

    # ------------------------------------------------------------ middleware

    @app.middleware("http")
    async def security(request: Request, call_next):
        path = request.url.path
        if (
            path.startswith("/api/")
            and request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and request.headers.get(CSRF_HEADER) != "1"
        ):
            return _error(403, "csrf", "missing request header")
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if path.startswith("/api/docs"):
            # Swagger UI loads its assets from a CDN and runs inline code.
            response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
        else:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' data:; style-src 'self'; "
                "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
                "base-uri 'none'; form-action 'self'"
            )
        if path.startswith("/api/") or path == "/":
            response.headers["Cache-Control"] = "no-store"
        return response

    # -------------------------------------------------------- error handlers

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        message = first.get("msg", "invalid request")
        return _error(422, "invalid", f"{where}: {message}" if where else message)

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException):
        if isinstance(exc.detail, dict):
            return JSONResponse(exc.detail, status_code=exc.status_code,
                                headers=exc.headers)
        return _error(exc.status_code, "error", str(exc.detail))

    # ---------------------------------------------------------- dependencies

    def current_session(request: Request) -> Session:
        session = access.get_session(request.cookies.get(SESSION_COOKIE))
        if session is None:
            raise HTTPException(401, {"error": "unauthorized", "detail": "login required"})
        return session

    def fail(status: int, code: str, message: str, **extra: Any) -> HTTPException:
        return HTTPException(status, {"error": code, "detail": message, **extra})

    # ------------------------------------------------------------------ pages

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/auth/host/{token}", include_in_schema=False)
    def host_login(token: str, request: Request):
        address = _client_address(request)
        if not _is_loopback(address) or not access.redeem_host_token(token):
            return RedirectResponse("/", status_code=303)
        session = access.create_session(request.app.state.host_name, address)
        store.log_activity(session.name, "login", details="host")
        response = RedirectResponse("/", status_code=303)
        _set_session_cookie(response, session.token)
        return response

    app.state.host_name = "Host"

    # ------------------------------------------------------------------- auth

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "version": __version__}

    @app.post("/api/login")
    def login(body: LoginRequest, request: Request, response: Response):
        address = _client_address(request)
        name = " ".join(body.name.split())
        if not name:
            raise fail(422, "invalid", "name: must not be empty")
        try:
            ok = access.check_code(body.code, address)
        except TooManyAttempts as error:
            log.warning("login locked for %s", address)
            raise HTTPException(
                429,
                {"error": "locked", "detail": str(error), "retry_after": error.retry_after},
                headers={"Retry-After": str(error.retry_after)},
            ) from error
        if not ok:
            log.warning("failed login from %s", address)
            raise fail(401, "wrong_code", "the login code is not correct")
        session = access.create_session(name, address)
        store.log_activity(name, "login", details=address)
        log.info("login: %s from %s", name, address)
        _set_session_cookie(response, session.token)
        return {"name": session.name}

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        token = request.cookies.get(SESSION_COOKIE)
        session = access.get_session(token)
        if session:
            store.log_activity(session.name, "logout")
        access.end_session(token)
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"ok": True}

    @app.get("/api/me")
    def me(session: Session = Depends(current_session)) -> dict[str, Any]:
        return {
            "name": session.name,
            "version": __version__,
            "online": sorted({s.name for s in access.active_sessions()}),
        }

    # ------------------------------------------------------------ collections

    @app.get("/api/collections")
    def collections(_s: Session = Depends(current_session)) -> list[dict[str, Any]]:
        return store.list_collections()

    # ---------------------------------------------------------------- records

    @app.get("/api/records")
    def records(
        collection: str = Query(min_length=1, max_length=200),
        search: str | None = Query(default=None, max_length=200),
        limit: int = Query(default=50, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
        _s: Session = Depends(current_session),
    ) -> dict[str, Any]:
        try:
            items, total = store.query_records(
                collection, search=search, limit=limit, offset=offset
            )
        except ValueError as error:
            raise fail(422, "invalid", str(error)) from error
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    @app.get("/api/record")
    def record(
        collection: str = Query(min_length=1, max_length=200),
        id: str = Query(min_length=1, max_length=200),
        _s: Session = Depends(current_session),
    ) -> dict[str, Any]:
        try:
            found = store.get_record(collection, id)
        except ValueError as error:
            raise fail(422, "invalid", str(error)) from error
        if found is None:
            raise fail(404, "not_found", f"{collection}/{id} not found")
        return found

    @app.post("/api/record", status_code=201)
    def create_record(
        body: CreateRecordRequest, session: Session = Depends(current_session)
    ) -> dict[str, Any]:
        try:
            store.create(body.collection, body.id, body.data, actor=session.name)
        except DuplicateRecordError as error:
            raise fail(409, "duplicate", str(error)) from error
        except (ValueError, TypeError) as error:
            raise fail(422, "invalid", str(error)) from error
        store.log_activity(session.name, "create", body.collection, body.id)
        return store.get_record(body.collection, body.id)

    @app.put("/api/record")
    def update_record(
        body: UpdateRecordRequest, session: Session = Depends(current_session)
    ) -> dict[str, Any]:
        try:
            store.update(
                body.collection,
                body.id,
                body.data,
                expected_version=body.version,
                actor=session.name,
            )
        except RecordNotFoundError as error:
            raise fail(404, "not_found", f"{body.collection}/{body.id} not found") from error
        except ConflictError as error:
            current = store.get_record(body.collection, body.id)
            raise fail(409, "conflict", str(error), current=current) from error
        except (ValueError, TypeError) as error:
            raise fail(422, "invalid", str(error)) from error
        store.log_activity(session.name, "update", body.collection, body.id)
        return store.get_record(body.collection, body.id)

    @app.delete("/api/record")
    def delete_record(
        collection: str = Query(min_length=1, max_length=200),
        id: str = Query(min_length=1, max_length=200),
        session: Session = Depends(current_session),
    ) -> dict[str, Any]:
        try:
            deleted = store.delete(collection, id)
        except ValueError as error:
            raise fail(422, "invalid", str(error)) from error
        if not deleted:
            raise fail(404, "not_found", f"{collection}/{id} not found")
        store.log_activity(session.name, "delete", collection, id)
        return {"deleted": True}

    # -------------------------------------------------------- import / export

    @app.get("/api/export")
    def export(
        collection: str = Query(min_length=1, max_length=200),
        format: Literal["json", "csv"] = "json",
        session: Session = Depends(current_session),
    ) -> Response:
        try:
            items = store.list_records(collection)
        except ValueError as error:
            raise fail(422, "invalid", str(error)) from error
        store.log_activity(session.name, "export", collection, details=format)
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in collection)
        if format == "csv":
            body = "\ufeff" + records_to_csv(items)
            media = "text/csv; charset=utf-8"
        else:
            body = json.dumps(items, ensure_ascii=False, indent=2)
            media = "application/json"
        return Response(
            body,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="{safe or "export"}.{format}"'},
        )

    @app.post("/api/import")
    def import_(
        body: ImportRequest, session: Session = Depends(current_session)
    ) -> dict[str, Any]:
        if len(body.content.encode("utf-8")) > MAX_IMPORT_BYTES:
            raise fail(413, "too_large", "the file is larger than 10 MB")
        try:
            pairs = parse_import(body.format, body.content)
            if len(pairs) > MAX_IMPORT_RECORDS:
                raise ValueError(f"at most {MAX_IMPORT_RECORDS} records per import")
            if not pairs:
                raise ValueError("the file contains no records")
            counts = store.import_records(
                body.collection, pairs, mode=body.mode, actor=session.name
            )
        except DuplicateRecordError as error:
            raise fail(409, "duplicate", str(error)) from error
        except (ValueError, TypeError) as error:
            raise fail(422, "invalid", str(error)) from error
        store.log_activity(
            session.name,
            "import",
            body.collection,
            details=json.dumps(counts),
        )
        return counts

    # --------------------------------------------------------------- activity

    @app.get("/api/activity")
    def activity(
        limit: int = Query(default=100, ge=1, le=1000),
        _s: Session = Depends(current_session),
    ) -> list[dict[str, Any]]:
        return store.list_activity(limit)

    # ------------------------------------------------------------- API docs

    @app.get("/api/openapi.json", include_in_schema=False)
    def openapi_schema(_s: Session = Depends(current_session)) -> JSONResponse:
        return JSONResponse(app.openapi())

    @app.get("/api/docs", include_in_schema=False)
    def docs(_s: Session = Depends(current_session)):
        return get_swagger_ui_html(openapi_url="/api/openapi.json", title="Datalib API")

    return app
