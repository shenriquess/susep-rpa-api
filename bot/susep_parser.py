"""
Parser da resposta HTML da SUSEP — «Relação de Empresas» (procura_2011.asp).
Cada empresa vem em uma <table> com style contendo padding-left: 32%.
"""

from __future__ import annotations

import re
from html import unescape

from bs4 import BeautifulSoup

_EMAIL_RE = re.compile(r"(?i)^e-?mail\s*:\s*(.+)$")

_BACKEND = "lxml"
try:
    import lxml  # noqa: F401
except ImportError:
    _BACKEND = "html.parser"


def parse_susep_results_html(html: str) -> list[dict]:
    """Retorna lista de dicts com chaves exigidas pela API: nome_razao_social, endereco, cnpj, email."""
    if not html:
        return []
    soup = BeautifulSoup(html, _BACKEND)
    tables = soup.select('table[style*="padding-left: 32%"]')
    out: list[dict] = []
    for table in tables:
        cells: list[str] = []
        for tr in table.find_all("tr"):
            td = tr.find("td")
            if td is None:
                continue
            text = unescape(" ".join(td.stripped_strings)).strip()
            if text:
                cells.append(text)
        rec = _cells_to_record(cells)
        if rec:
            out.append(rec)
    return out


def _cells_to_record(cells: list[str]) -> dict | None:
    nome = None
    cnpj = None
    email = ""
    endereco_parts: list[str] = []

    for raw in cells:
        cl = raw.strip()
        low = cl.lower()

        if low.startswith("cnpj:"):
            cnpj = cl.split(":", 1)[1].strip()
            continue
        if "código fip" in low or "codigo fip" in low:
            continue
        if low.startswith("endereço:") or low.startswith("endereco:"):
            endereco_parts.append(cl.split(":", 1)[1].strip())
            continue
        if re.search(r"\s-\s[Cc]ep:\s*", cl):
            endereco_parts.append(cl)
            continue
        if low.startswith("ddd:") or low.startswith("site:"):
            continue
        if low.startswith("data "):
            continue
        m = _EMAIL_RE.match(cl)
        if m:
            email = m.group(1).strip()
            continue
        if "informações sobre" in low or "informacoes sobre" in low:
            continue
        if nome is None and cl:
            nome = cl

    if not nome or not cnpj:
        return None

    endereco = " | ".join(p for p in endereco_parts if p).strip()
    return {
        "nome_razao_social": nome,
        "cnpj": cnpj,
        "endereco": endereco,
        "email": email,
    }
