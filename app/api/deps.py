import secrets
import sqlite3
from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.db.connection import open_connection
from app.services import auth_service


def get_connection() -> Iterator[sqlite3.Connection]:
    conn = open_connection()
    try:
        yield conn
    finally:
        conn.close()


ConnectionDep = Annotated[sqlite3.Connection, Depends(get_connection)]

bearer = HTTPBearer(auto_error=False)
service_key = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_service_api_key(key: Annotated[str | None, Depends(service_key)]) -> None:
    expected = settings.service_api_key.get_secret_value()
    if not key or not secrets.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(
            status_code=401,
            detail="서비스 API 키가 필요합니다.",
            headers={"WWW-Authenticate": "APIKey"},
        )


def get_current_user(
    conn: ConnectionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> dict[str, Any]:
    user = auth_service.get_current_user(conn, credentials.credentials) if credentials else None
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="로그인이 필요합니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


UserDep = Annotated[dict[str, Any], Depends(get_current_user)]


def require_manager(user: UserDep) -> None:
    if user["role"] != "manager":
        raise HTTPException(status_code=403, detail="매니저만 일정을 등록할 수 있습니다.")
