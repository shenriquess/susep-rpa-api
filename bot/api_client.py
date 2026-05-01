"""Cliente HTTP para POST /api/v1/importar/."""

from __future__ import annotations

import json
import os
from typing import Any

import requests


class ApiImportError(Exception):
    """Erro ao importar na API Django (HTTP ou JSON inválido)."""


def enviar_seguradoras(
    base_url: str,
    registros: list[dict[str, Any]],
    timeout: int = 120,
) -> dict[str, Any]:
    """
    Envia JSON para a API Django. `base_url` sem barra final
    (ex.: http://127.0.0.1:8000).
    """
    url = f"{base_url.rstrip('/')}/api/v1/importar/"
    try:
        resp = requests.post(
            url,
            json={"seguradoras": registros},
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json; charset=utf-8",
            },
            timeout=timeout,
        )
    except requests.RequestException as e:
        raise ApiImportError(f"Falha de rede ao chamar {url}: {e}") from e

    if not resp.ok:
        corpo = (resp.text or "")[:4000]
        raise ApiImportError(f"HTTP {resp.status_code} em {url}: {corpo}")

    if not resp.content.strip():
        return {}

    try:
        return resp.json()
    except json.JSONDecodeError as e:
        raise ApiImportError(
            f"Resposta não é JSON válido (HTTP {resp.status_code}): {resp.text[:500]}"
        ) from e


def django_base_url() -> str:
    return os.environ.get("DJANGO_API_BASE", "http://127.0.0.1:8000").rstrip("/")
