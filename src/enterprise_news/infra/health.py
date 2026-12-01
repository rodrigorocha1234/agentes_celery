"""Verificações de saúde e conectividade da Etapa 1 (enl_fundacao)."""

from __future__ import annotations

import base64
import json
import socket
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from enterprise_news.config import Settings


def check_rabbitmq(settings: Settings, timeout: float = 5.0) -> dict[str, Any]:
    """Verifica o vhost no RabbitMQ via Management API aliveness-test."""
    vhost_enc = quote(settings.rabbitmq_vhost, safe="")
    url = f"{settings.rabbitmq_management_url}/api/aliveness-test/{vhost_enc}"
    token = base64.b64encode(
        f"{settings.rabbitmq_user}:{settings.rabbitmq_password}".encode("utf-8")
    ).decode("ascii")
    req = Request(url, headers={"Authorization": f"Basic {token}"})

    try:
        with urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            ok = resp.status == 200 and payload.get("status") == "ok"
            return {"service": "enl_rabbitmq", "ok": ok, "detail": payload}
    except (HTTPError, URLError, OSError, ValueError) as exc:
        return {"service": "enl_rabbitmq", "ok": False, "detail": str(exc)}


def check_postgres(settings: Settings, timeout: float = 5.0) -> dict[str, Any]:
    """Verifica conectividade com o PostgreSQL (usa psycopg se disponível, senão TCP)."""
    try:
        import psycopg  # type: ignore[import-not-found]
    except ImportError:
        try:
            with socket.create_connection(
                (settings.postgres_host, settings.postgres_port), timeout=timeout
            ):
                return {
                    "service": "enl_postgres",
                    "ok": True,
                    "detail": "TCP conectado (psycopg não instalado no ambiente local)",
                }
        except OSError as exc:
            return {"service": "enl_postgres", "ok": False, "detail": str(exc)}

    try:
        with psycopg.connect(settings.postgres_dsn, connect_timeout=int(timeout)) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database(), current_user, version();")
                row = cur.fetchone()
        return {
            "service": "enl_postgres",
            "ok": True,
            "detail": {"database": row[0], "user": row[1], "version": row[2]},
        }
    except Exception as exc:  # noqa: BLE001
        return {"service": "enl_postgres", "ok": False, "detail": str(exc)}


def check_storage(settings: Settings, timeout: float = 5.0) -> dict[str, Any]:
    """Verifica conectividade com o RustFS/S3 (usa boto3 se disponível, senão TCP/HTTP)."""
    try:
        import boto3  # type: ignore[import-not-found]
        from botocore.config import Config  # type: ignore[import-not-found]
    except ImportError:
        try:
            with socket.create_connection(
                (settings.storage_host, settings.storage_port), timeout=timeout
            ):
                return {
                    "service": "enl_storage",
                    "ok": True,
                    "detail": "TCP conectado (boto3 não instalado no ambiente local)",
                }
        except OSError as exc:
            return {"service": "enl_storage", "ok": False, "detail": str(exc)}

    try:
        client = boto3.client(
            "s3",
            endpoint_url=settings.storage_endpoint_url,
            aws_access_key_id=settings.storage_access_key,
            aws_secret_access_key=settings.storage_secret_key,
            region_name=settings.storage_region,
            config=Config(connect_timeout=timeout, read_timeout=timeout),
        )
        resp = client.list_buckets()
        buckets = [b["Name"] for b in resp.get("Buckets", [])]
        return {"service": "enl_storage", "ok": True, "detail": {"buckets": buckets}}
    except Exception as exc:  # noqa: BLE001
        return {"service": "enl_storage", "ok": False, "detail": str(exc)}


def run_foundation_checks(settings: Settings | None = None) -> dict[str, Any]:
    """Executa todas as verificações de conectividade da fundação ENL."""
    cfg = settings or Settings.from_env()
    results = [
        check_rabbitmq(cfg),
        check_postgres(cfg),
        check_storage(cfg),
    ]
    return {
        "all_ok": all(item["ok"] for item in results),
        "checks": results,
    }


if __name__ == "__main__":
    report = run_foundation_checks()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    raise SystemExit(0 if report["all_ok"] else 1)

