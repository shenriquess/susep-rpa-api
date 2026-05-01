"""
Robô conforme documento técnico: Selenium + explicit waits + XPath na SUSEP.

Fluxo:
  1. Acessa o portal.
  2. Seleciona UF = PR.
  3. Clica em Procurar.
  4. Extrai a tabela de resultados via XPath (Nome/Razão Social, CNPJ, Endereço, Email).
  5. Envia os dados à API Django via POST — sem salvar arquivos locais.
"""

from __future__ import annotations

import logging
import os
import re

from dotenv import load_dotenv
from selenium import webdriver
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.select import Select
from selenium.webdriver.support.ui import WebDriverWait

from api_client import ApiImportError, django_base_url, enviar_seguradoras

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

SUSEP_URL = os.environ.get(
    "SUSEP_URL",
    "https://www2.susep.gov.br/menuatendimento/procura_2011.asp",
)
UF_ALVO = os.environ.get("SUSEP_UF", "PR")
TIPO_EMPRESA = os.environ.get("SUSEP_TIPO_EMPRESA", "")   # '' = todos; 1=Previdência, 2=Seguradoras, 3=Resseg.Local, 4=Resseg.Admitida, 5=Autorreguladoras, 6=Capitalização, 7=Resseg.Eventual, 8=Corretores de Resseguro
NOME_CRITERIA = os.environ.get("SUSEP_NOME", "")          # filtro parcial por nome da empresa
TIMEOUT = int(os.environ.get("SUSEP_TIMEOUT", "45"))

# ---------------------------------------------------------------------------
# XPaths — HTML legado (layout <table style="padding-left: 32%">)
# ---------------------------------------------------------------------------
XPATH_TABELAS = "//table[contains(@style,'padding-left: 32%')]"
XPATH_NOME = ".//td/strong[1]"
XPATH_CNPJ = ".//td[starts-with(normalize-space(.), 'CNPJ:')]"
XPATH_ENDERECO = ".//td[starts-with(normalize-space(.), 'Endere')]"
# Email: suporta "Email:" e "E-mail:" via translate (case-insensitive nos campos EMAL)
XPATH_EMAIL = (
    ".//td[starts-with(normalize-space(translate(., 'EMAIL', 'email')), 'email') or "
    "starts-with(normalize-space(translate(., 'EMAIL', 'email')), 'e-mail')]"
)


def _texto(el) -> str:
    return (el.text or "").strip()


def _apos_dois_pontos(texto: str) -> str:
    if ":" in texto:
        return texto.split(":", 1)[1].strip()
    return texto.strip()


def _extrair_empresa(table_el) -> dict | None:
    """Extrai os quatro campos de uma <table> usando XPath relativo no DOM."""
    try:
        nome = _texto(table_el.find_element(By.XPATH, XPATH_NOME))
    except NoSuchElementException:
        return None

    try:
        cnpj = _apos_dois_pontos(_texto(table_el.find_element(By.XPATH, XPATH_CNPJ)))
    except NoSuchElementException:
        return None

    partes: list[str] = []
    try:
        partes.append(_apos_dois_pontos(_texto(table_el.find_element(By.XPATH, XPATH_ENDERECO))))
    except NoSuchElementException:
        pass

    for td in table_el.find_elements(By.XPATH, ".//td"):
        if re.search(r"\s-\s[Cc]ep:\s*\d", _texto(td)):
            partes.append(_texto(td))
            break

    email = ""
    try:
        email = _apos_dois_pontos(_texto(table_el.find_element(By.XPATH, XPATH_EMAIL)))
    except NoSuchElementException:
        pass

    if not nome or not cnpj:
        return None

    return {
        "nome_razao_social": nome,
        "cnpj": cnpj,
        "endereco": " | ".join(p for p in partes if p),
        "email": email,
    }


def _build_driver() -> webdriver.Chrome:
    opts = Options()
    if os.environ.get("SELENIUM_HEADLESS", "1").lower() in ("1", "true", "yes"):
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1280,900")
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    # selenium-manager (embutido no Selenium 4.6+) baixa e gerencia o ChromeDriver
    # automaticamente — sem dependência externa de webdriver-manager.
    return webdriver.Chrome(options=opts)


def _submit_form_fallback(driver: webdriver.Chrome) -> None:
    """Submit seguro quando nenhum botão de pesquisa é encontrado."""
    driver.execute_script(
        """
        (function () {
            var f = document.getElementById('DaForm');
            if (!f) return;
            var e = document.getElementById('Enviar');
            if (e) e.value = 'Enviar';
            f.submit();
        })();
        """
    )


def main() -> int:
    driver = _build_driver()
    wait = WebDriverWait(driver, TIMEOUT)

    try:
        driver.get(SUSEP_URL)
        logger.info(
            "Portal SUSEP aberto: %s | UF=%s | tipo=%s | nome=%r",
            SUSEP_URL, UF_ALVO, TIPO_EMPRESA or "todos", NOME_CRITERIA or "",
        )

        select_estado = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//select[@name='estado']"))
        )
        Select(select_estado).select_by_value(UF_ALVO)
        logger.info("UF selecionada: %s", UF_ALVO)

        if TIPO_EMPRESA:
            sel_tipo = wait.until(
                EC.element_to_be_clickable((By.XPATH, "//select[@name='tiposempresas']"))
            )
            Select(sel_tipo).select_by_value(TIPO_EMPRESA)
            logger.info("Tipo de empresa selecionado: %s", TIPO_EMPRESA)

        if NOME_CRITERIA:
            campo_nome = wait.until(
                EC.presence_of_element_located((By.XPATH, "//input[@name='Criteria']"))
            )
            campo_nome.clear()
            campo_nome.send_keys(NOME_CRITERIA)
            logger.info("Filtro de nome preenchido: %r", NOME_CRITERIA)

        clicou = False
        for xpath_btn in (
            "//button[contains(normalize-space(.), 'Procurar')]",
            "//button[contains(normalize-space(.), 'Pesquisar')]",
            "//input[@type='submit'][contains(@value,'Procurar') or contains(@value,'Pesquisar')]",
        ):
            try:
                btn = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, xpath_btn))
                )
                driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                btn.click()
                clicou = True
                break
            except TimeoutException:
                continue

        if not clicou:
            logger.warning("Botão de pesquisa não encontrado; usando submit() via JS.")
            _submit_form_fallback(driver)

        wait.until(
            EC.presence_of_element_located((
                By.XPATH,
                "//*[contains(., 'Empresa(s) encontrada(s)') "
                "or contains(., 'Nenhuma empresa encontrada')]",
            ))
        )

        if "Nenhuma empresa encontrada" in driver.find_element(By.TAG_NAME, "body").text:
            logger.info("Nenhuma empresa encontrada para UF=%s.", UF_ALVO)
            return 0

        try:
            WebDriverWait(driver, 5).until(
                lambda d: len(d.find_elements(By.XPATH, XPATH_TABELAS)) > 0
            )
        except TimeoutException:
            pass

        tabelas = driver.find_elements(By.XPATH, XPATH_TABELAS)
        if not tabelas:
            logger.error("Nenhuma tabela de resultado encontrada.")
            return 2

        registros: list[dict] = []
        for tabela in tabelas:
            rec = _extrair_empresa(tabela)
            if rec:
                registros.append(rec)

        if not registros:
            logger.error("Tabelas encontradas mas nenhum registro válido extraído.")
            return 2

        logger.info("%d registro(s) extraído(s).", len(registros))

        try:
            resposta = enviar_seguradoras(django_base_url(), registros)
            logger.info("API: %s", resposta)
        except ApiImportError as e:
            logger.error("Falha ao importar na API: %s", e)
            return 3

        return 0

    except WebDriverException as e:
        logger.error("Falha do WebDriver: %s", e)
        return 1

    finally:
        driver.quit()


if __name__ == "__main__":
    raise SystemExit(main())
