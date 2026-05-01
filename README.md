# Teste técnico — RPA + Django REST (Lojacorr)

## Visão geral

| Caminho | Descrição |
|---------|-----------|
| `backend/` | API **Django REST Framework** — SQLite, importação com *upsert* + listagem paginada |
| `bot/run_selenium.py` | Fluxo do PDF: **Selenium** + *explicit waits* + **XPath** direto no DOM |
| `bot/run_requests.py` | Alternativa: **requests** (POST direto ao formulário ASP) + BeautifulSoup/lxml |
| `bot/susep_parser.py` | Parser HTML compartilhado pelo `run_requests.py` |
| `bot/api_client.py` | Cliente HTTP compartilhado pelos dois fluxos (`POST /api/v1/importar/`) |

---

## Backend — Endpoints

| Método | URL | Descrição |
|--------|-----|-----------|
| `POST` | `/api/v1/importar/` | Recebe lista de seguradoras do robô e persiste (upsert por CNPJ) |
| `GET`  | `/api/docs/` | **Swagger UI** — interface interativa para testar a API no browser |
| `GET`  | `/api/redoc/` | **ReDoc** — documentação legível |
| `GET`  | `/api/schema/` | Schema OpenAPI 3.0 (JSON/YAML) |
| `GET`  | `/api/v1/seguradora/` | Lista paginada; filtros: `?search=...` (nome, cnpj, email), `?ordering=nome_razao_social` ou `-atualizado_em` |
| `GET`  | `/api/v1/seguradora/<id>/` | Detalhe de uma seguradora |

**Regra de negócio:** se o CNPJ já existir no banco, o registro é **atualizado** (`update_or_create`) em vez de duplicata. O CNPJ é armazenado apenas com os 14 dígitos.

Se o **mesmo CNPJ** aparecer **mais de uma vez no mesmo JSON**, a API deduplica (última ocorrência vence) e devolve `duplicatas_descartadas_no_payload` na resposta.

### Exemplo de payload — POST /api/v1/importar/

```json
{
  "seguradoras": [
    {
      "nome_razao_social": "JUNTO SEGUROS S.A.",
      "cnpj": "84.948.157/0001-33",
      "endereco": "AV. DR. DÁRIO LOPES DOS SANTOS, 2197 | CURITIBA - Cep: 80210010",
      "email": "elisafm@juntoseguros.com"
    }
  ]
}
```

**Resposta típica (200):** `message`, `total_recebido`, `total_processado`, `duplicatas_descartadas_no_payload`, `criadas`, `atualizadas`. Lista vazia → **400** com detalhe de validação.

---

## Como rodar

### 1) Subir o backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py test seguradoras
python manage.py runserver 127.0.0.1:8000
```

Com o servidor rodando, abra o **Swagger UI** em: http://127.0.0.1:8000/api/docs/

### 2) Instalar dependências do bot

Em outro terminal:

```powershell
cd bot
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

### 3a) Robô Selenium (documento técnico)

Exige **Google Chrome** instalado; o **selenium-manager** (embutido no Selenium 4.6+) baixa o ChromeDriver compatível automaticamente — sem dependência extra.

```powershell
python run_selenium.py
```

**O que o robô faz:**

1. Abre o portal SUSEP (`procura_2011.asp`) via ChromeDriver.
2. **Explicit wait** até o `<select name="estado">` estar clicável → seleciona **PR**.
3. Localiza o botão **Procurar** com XPath `//button[contains(normalize-space(.), 'Procurar')]` e clica.
4. **Explicit wait** até o texto de resultado **ou** `Nenhuma empresa encontrada`.
5. Se não houver resultados, encerra com sucesso (exit 0) **sem** chamar a API.
6. Localiza tabelas via XPath `//table[contains(@style,'padding-left: 32%')]`.
7. Para cada tabela, extrai do DOM com XPath:
   - **Nome/Razão Social** → `.//td/strong[1]`
   - **CNPJ** → `.//td[starts-with(normalize-space(.), 'CNPJ:')]`
   - **Endereço** → `.//td[starts-with(normalize-space(.), 'Endere')]` + linha da cidade/CEP
   - **Email** → XPath com `translate(., 'EMAIL', 'email')` para cobrir `Email:` / `E-mail:`
8. Envia lista JSON para `POST /api/v1/importar/` — **sem salvar arquivo local**.

Para ver o navegador abrindo (modo não-headless):

```powershell
$env:SELENIUM_HEADLESS = "0"
python run_selenium.py
```

Para filtrar por tipo de empresa ou nome (funciona nos dois bots):

```powershell
$env:SUSEP_UF = "SP"
$env:SUSEP_TIPO_EMPRESA = "2"   # 2 = Seguradoras
$env:SUSEP_NOME = "Porto"       # filtro parcial por nome
python run_selenium.py
```

### 3b) Robô requests (alternativa sem navegador)

```powershell
python run_requests.py
```

Envia o mesmo `POST` de formulário que o botão «Procurar» enviaria, obtém o HTML de resposta e extrai os dados com **BeautifulSoup** (`lxml` se instalado; senão `html.parser`). Encerra sem chamar a API se não houver resultados. Reutiliza o mesmo `api_client.py`.

> **SSL no Windows:** o script usa o pacote `truststore` para aproveitar o store de certificados nativo do Windows (o mesmo que o Chrome usa). Isso resolve erros de CA intermediária ausente no bundle do `certifi`. Basta ter `truststore` instalado (já está em `requirements.txt`).

### Selenium vs requests — quando usar cada um

| | Selenium | requests |
|---|---|---|
| Requerido pelo teste | ✅ sim | complementar |
| Abre browser | sim (headless por padrão) | não |
| Depende do Chrome | sim | não |
| Velocidade | ~15s | ~5s |
| Quando usar | JavaScript obrigatório no site | formulário HTML puro (mais rápido e simples) |

---

## Banco de dados

O banco SQLite é criado automaticamente em `backend/db.sqlite3` ao rodar `python manage.py migrate`.

Para inspecionar os dados com **DBeaver** ou outro client SQLite:

- Tipo de conexão: `SQLite`
- Arquivo: `<raiz-do-projeto>/backend/db.sqlite3`
- Tabela principal: `seguradoras_seguradora`

> O arquivo `db.sqlite3` está no `.gitignore` e não é versionado.

---

## Variáveis de ambiente

Copie o template e ajuste os valores:

```powershell
copy backend\.env.example backend\.env
copy bot\.env.example bot\.env
```

Os arquivos `.env` **não são versionados** (estão no `.gitignore`). Sem `.env`, os valores padrão do código são usados — suficiente para rodar localmente.

### Backend (`backend/.env`)

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `DJANGO_SECRET_KEY` | *(valor dev)* | Gere em produção: `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"` |
| `DJANGO_DEBUG` | `true` | `false` desativa modo debug |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Lista separada por vírgula |
| `CORS_ALLOWED_ORIGINS` | *(vazio)* | Origens CORS em produção (ex: `https://meusite.com`) |

### Bot (`bot/.env`)

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `DJANGO_API_BASE` | `http://127.0.0.1:8000` | URL base da API Django |
| `SUSEP_URL` | URL `procura_2011.asp` | Endereço do portal SUSEP |
| `SUSEP_UF` | `PR` | Siglas aceitas: `BA` `CE` `DF` `ES` `GO` `MG` `PE` `PI` `PR` `RJ` `RS` `SC` `SP`; vazio = todas |
| `SUSEP_TIPO_EMPRESA` | *(vazio = todos)* | `1`=Previdência `2`=Seguradoras `3`=Resseg.Local `4`=Resseg.Admitida `5`=Autorreguladoras `6`=Capitalização `7`=Resseg.Eventual `8`=Corretores de Resseguro |
| `SUSEP_NOME` | *(vazio = todas)* | Filtro parcial por nome da empresa |
| `SUSEP_TIMEOUT` | `45` (Selenium) / `60` (requests) | Timeout em segundos |
| `SELENIUM_HEADLESS` | `1` | `1` = sem janela (padrão); `0` = abre o browser visível |

---

## Estrutura de pastas

```
backend/              ← projeto Django
  config/             ← settings, urls, wsgi/asgi
  seguradoras/        ← app + tests (tests.py)
  manage.py
  requirements.txt
  .env.example

bot/                  ← automação (independente do Django)
  run_selenium.py     ← fluxo Selenium + XPath (documento técnico)
  run_requests.py     ← fluxo requests + BeautifulSoup (alternativa)
  susep_parser.py     ← parser HTML legado da SUSEP
  api_client.py       ← cliente HTTP para a API Django
  requirements.txt
  .env.example

README.md
.gitignore
```

---

## Testes automatizados

### Backend (API Django)

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test seguradoras --verbosity=2
```

Saída esperada: **9 tests OK** em menos de 1 segundo.

| Teste | O que verifica |
|-------|---------------|
| `test_import_cria_registro` | POST cria novo registro corretamente |
| `test_import_atualiza_mesmo_cnpj` | POST atualiza registro existente (upsert por CNPJ) |
| `test_import_lista_no_root` | GET lista os registros importados |
| `test_import_rejeita_lista_vazia` | POST com lista vazia retorna 400 |
| `test_import_dedupe_payload` | Dois CNPJs iguais no payload — só um persiste |
| `test_cnpj_invalido` | CNPJ com dígitos insuficientes retorna 400 |
| `test_save_normaliza_cnpj` | Model remove pontuação do CNPJ no `save()` |
| `test_lista_paginada` | GET retorna estrutura paginada correta |
| `test_busca_search` | `?search=` filtra por nome corretamente |

### Bot (parser HTML)

```powershell
cd bot
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Saída esperada: **8 tests OK** em menos de 1 segundo.

| Teste | O que verifica |
|-------|---------------|
| `test_extrai_uma_empresa` | Parser reconhece uma empresa corretamente |
| `test_campos_corretos` | Nome, CNPJ, endereço e email extraídos com precisão |
| `test_extrai_duas_empresas` | Itera sobre múltiplas tabelas |
| `test_html_vazio_retorna_lista_vazia` | HTML vazio não quebra o parser |
| `test_sem_empresa_retorna_lista_vazia` | "Nenhuma empresa" retorna lista vazia |
| `test_empresa_sem_cnpj_ignorada` | Tabela sem CNPJ é descartada silenciosamente |
| `test_email_variantes` | Reconhece `email:`, `E-mail:` e `EMAIL:` |
| `test_chaves_obrigatorias_presentes` | Todas as chaves da API estão no retorno |

---

## Critérios do PDF — como foram atendidos

| Critério | Implementação |
|----------|--------------|
| Lógica de extração / XPath em HTML legado | `run_selenium.py`: XPaths documentados no código para tabelas, nome, CNPJ, endereço e e-mail. `susep_parser.py`: fluxo requests com BeautifulSoup. |
| Arquitetura da API — Serializers e ViewSets | Serializers de entrada/saída; `ReadOnlyModelViewSet` com `SearchFilter` e `OrderingFilter`. |
| Integridade de dados — sem duplicatas | `cnpj` único; `update_or_create`; deduplicação no payload (último vence). |
| Testes automatizados | `python manage.py test seguradoras` — import, upsert, lista, busca, validação. |
| Documentação — README com instruções | Este arquivo. |
| Separação RPA / Django | `bot/` não tem nenhuma dependência do projeto Django; o RPA é cliente puro da API. |
| Explicit Waits | `WebDriverWait` + `expected_conditions` em todos os passos do Selenium. |
| Banco SQLite | Configurado em `backend/config/settings.py`. |
| requirements.txt | Um por contexto (`backend/` e `bot/`). |
