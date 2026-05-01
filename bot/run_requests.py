"""
Versão alternativa ao Selenium: POST HTTP ao formulário ASP + parse do HTML.

Compartilha susep_parser.py e api_client.py com o fluxo Selenium.
"""

from __future__ import annotations

import logging
import os

import certifi
import requests
from dotenv import load_dotenv

from api_client import ApiImportError, django_base_url, enviar_seguradoras
from susep_parser import parse_susep_results_html

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# Injeta o store nativo do SO no ssl do Python (resolve CAs intermediárias no Windows)
try:
    import truststore
    truststore.inject_into_ssl()
    logger.debug("truststore: usando store nativo do SO.")
except ImportError:
    logger.debug("truststore não instalado; usando OpenSSL padrão.")

SUSEP_URL = os.environ.get(
    "SUSEP_URL",
    "https://www2.susep.gov.br/menuatendimento/procura_2011.asp",
)
UF_ALVO = os.environ.get("SUSEP_UF", "PR")
TIPO_EMPRESA = os.environ.get("SUSEP_TIPO_EMPRESA", "")   # '' = todos; 1=Previdência, 2=Seguradoras, 3=Resseg.Local, 4=Resseg.Admitida, 5=Autorreguladoras, 6=Capitalização, 7=Resseg.Eventual, 8=Corretores de Resseguro
NOME_CRITERIA = os.environ.get("SUSEP_NOME", "")          # filtro parcial por nome da empresa
TIMEOUT = int(os.environ.get("SUSEP_TIMEOUT", "60"))


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
        }
    )
    use_certifi = os.environ.get("REQUESTS_USE_CERTIFI", "0").lower() in ("1", "true", "yes")
    if use_certifi:
        s.verify = certifi.where()
    else:
        v = os.environ.get("REQUESTS_SSL_VERIFY", "true").lower()
        s.verify = v not in ("0", "false", "no")
    return s


def main() -> int:
    form_data = {
        "Busca": "OK",
        "Criteria": NOME_CRITERIA,
        "estado": UF_ALVO,
        "tiposempresas": TIPO_EMPRESA,
        "Procurar": "",
    }

    logger.info(
        "Consultando SUSEP — UF=%s | tipo=%s | nome=%r",
        UF_ALVO,
        TIPO_EMPRESA or "todos",
        NOME_CRITERIA or "",
    )
    s = _session()
    try:
        r = s.post(SUSEP_URL, data=form_data, timeout=TIMEOUT)
        r.raise_for_status()
    except requests.RequestException as e:
        logger.error("Erro ao consultar SUSEP: %s", e)
        return 1

    if r.encoding is None or r.encoding.lower() in ("iso-8859-1", "latin-1"):
        r.encoding = r.apparent_encoding or "utf-8"

    if "Nenhuma empresa encontrada" in r.text:
        logger.info("Nenhuma empresa encontrada para UF=%s.", UF_ALVO)
        return 0

    registros = parse_susep_results_html(r.text)
    if not registros:
        logger.error(
            "Nenhum registro parseado. O HTML pode ter mudado ou não há resultados."
        )
        return 2

    logger.info("%d registro(s) extraído(s).", len(registros))

    try:
        resposta = enviar_seguradoras(django_base_url(), registros)
        logger.info("API: %s", resposta)
    except ApiImportError as e:
        logger.error("Falha ao importar na API: %s", e)
        return 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
