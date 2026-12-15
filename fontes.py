"""
Coletores de vagas.

Cada funcao de fonte devolve uma lista de dicionarios no mesmo formato
("registro normalizado"), para que o resto do sistema nao precise saber
de onde a vaga veio.

Registro normalizado:
    fonte          str  - nome curto da fonte
    id_externo     str  - id unico dentro da fonte
    titulo         str
    empresa        str
    local_txt      str  - local como veio da fonte
    cidade         str
    estado         str
    pais           str  - "BR", "PT", "" (desconhecido/global)
    modelo         str  - "remoto" | "presencial" | "hibrido" | ""
    publicada_em   str  - "AAAA-MM-DD" ou ""
    url            str
    descricao      str  - texto limpo, sem HTML
    tags           str

Somente biblioteca padrao do Python: o script roda sem instalar nada.
"""

from __future__ import annotations

import gzip
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

TEMPO_LIMITE = 30
TENTATIVAS = 3

# Guarda os erros de cada fonte para o relatorio mostrar o que falhou.
DIAGNOSTICO: list[dict] = []


# ---------------------------------------------------------------- utilidades


def _buscar(url: str, aceitar: str = "application/json") -> bytes:
    """GET com retentativa e backoff. Devolve os bytes do corpo."""
    ultimo_erro: Exception | None = None
    for tentativa in range(TENTATIVAS):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": UA,
                    "Accept": aceitar,
                    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
                    "Accept-Encoding": "gzip",
                },
            )
            with urllib.request.urlopen(req, timeout=TEMPO_LIMITE) as r:
                dados = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    dados = gzip.decompress(dados)
                return dados
        except Exception as e:  # noqa: BLE001 - qualquer falha de rede
            ultimo_erro = e
            if tentativa < TENTATIVAS - 1:
                time.sleep(2 * (tentativa + 1))
    raise ultimo_erro if ultimo_erro else RuntimeError("falha desconhecida")


def _json(url: str):
    return json.loads(_buscar(url).decode("utf-8", "replace"))


def _texto_limpo(bruto: str | None) -> str:
    """Remove HTML, normaliza espacos."""
    if not bruto:
        return ""
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", bruto, flags=re.S | re.I)
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"</(p|div|li|h[1-6])>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"[ \t\xa0]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _data_iso(valor) -> str:
    """Converte varios formatos de data para AAAA-MM-DD."""
    if valor in (None, "", 0):
        return ""
    # epoch (int, float ou string numerica)
    try:
        n = float(valor)
        if n > 1_000_000_000:
            return datetime.fromtimestamp(n, tz=timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        pass
    s = str(valor).strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%a, %d %b %Y %H:%M:%S %z",
        "%a, %d %b %Y %H:%M:%S %Z",
        "%d/%m/%Y",
    ):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return m.group(0)
    return ""


def _reg(**kw) -> dict:
    """Monta um registro normalizado com valores padrao."""
    base = {
        "fonte": "",
        "id_externo": "",
        "titulo": "",
        "empresa": "",
        "local_txt": "",
        "cidade": "",
        "estado": "",
        "pais": "",
        "modelo": "",
        "publicada_em": "",
        "url": "",
        "descricao": "",
        "tags": "",
    }
    base.update(kw)
    for k, v in base.items():
        if v is None:
            base[k] = ""
        elif not isinstance(v, str):
            base[k] = str(v)
    return base


def _modelo_por_texto(texto: str) -> str:
    t = texto.lower()
    if re.search(r"\b(100% remoto|totalmente remoto|home\s?office|teletrabalho|fully remote|remote)\b", t):
        return "remoto"
    if re.search(r"\b(h[ií]brido|hybrid)\b", t):
        return "hibrido"
    if re.search(r"\b(presencial|on-?site|no local)\b", t):
        return "presencial"
    return ""


def _consertar_xml(texto: str) -> str:
    """
    Conserta XML mal formado que portais de emprego costumam publicar.

    O feed do Net-Empregos traz "&" solto (em "Saude & Bem-estar", por
    exemplo), o que derruba o parser inteiro e faz a fonte sumir do
    relatorio sem aviso. Aqui o "&" que nao abre uma entidade valida vira
    "&amp;", e caracteres de controle proibidos em XML sao removidos.
    """
    texto = re.sub(r"&(?!#?\w+;)", "&amp;", texto)
    texto = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", texto)
    return texto


def _rss(url: str) -> list[dict]:
    """Le um feed RSS e devolve itens com title/link/description/pubDate."""
    dados = _buscar(url, aceitar="application/rss+xml, application/xml, text/xml, */*")
    # Respeita a codificacao declarada no proprio XML (Net-Empregos usa iso-8859-1)
    m = re.search(rb'encoding=["\']([\w-]+)["\']', dados[:200])
    cod = m.group(1).decode("ascii", "replace") if m else "utf-8"
    try:
        texto = dados.decode(cod, "replace")
    except LookupError:
        texto = dados.decode("utf-8", "replace")
    # Reescreve a declaracao para evitar conflito com a string ja decodificada
    texto = re.sub(r'^\s*<\?xml[^>]*\?>', '<?xml version="1.0"?>', texto, count=1)
    texto = _consertar_xml(texto)

    raiz = ET.fromstring(texto)
    itens = []
    for it in raiz.iter("item"):
        def pega(tag: str) -> str:
            el = it.find(tag)
            bruto = (el.text or "").strip() if el is not None and el.text else ""
            # Alguns feeds escapam duas vezes: o leitor de XML desfaz uma
            # camada e sobra "&amp;" visivel no titulo. Desfaz a que sobrou.
            return html.unescape(bruto) if "&" in bruto else bruto

        itens.append(
            {
                "title": pega("title"),
                "link": pega("link"),
                "description": pega("description"),
                "pubDate": pega("pubDate"),
                "guid": pega("guid") or pega("link"),
                "category": pega("category"),
            }
        )
    return itens


def _registrar_falha(fonte: str, erro: Exception) -> None:
    DIAGNOSTICO.append(
        {"fonte": fonte, "status": "falha", "detalhe": f"{type(erro).__name__}: {erro}"}
    )


def _registrar_ok(fonte: str, quantidade: int) -> None:
    DIAGNOSTICO.append({"fonte": fonte, "status": "ok", "detalhe": f"{quantidade} vagas"})


# ------------------------------------------------------------------- Brasil


MAPA_UF = {
    "acre": "AC", "alagoas": "AL", "amapa": "AP", "amazonas": "AM", "bahia": "BA",
    "ceara": "CE", "distrito federal": "DF", "espirito santo": "ES", "goias": "GO",
    "maranhao": "MA", "mato grosso": "MT", "mato grosso do sul": "MS",
    "minas gerais": "MG", "para": "PA", "paraiba": "PB", "parana": "PR",
    "pernambuco": "PE", "piaui": "PI", "rio de janeiro": "RJ",
    "rio grande do norte": "RN", "rio grande do sul": "RS", "rondonia": "RO",
    "roraima": "RR", "santa catarina": "SC", "sao paulo": "SP", "sergipe": "SE",
    "tocantins": "TO",
}


def _sem_acento(s: str) -> str:
    tabela = str.maketrans(
        "áàâãäéèêëíìîïóòôõöúùûüçñÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ",
        "aaaaaeeeeiiiiooooouuuucnAAAAAEEEEIIIIOOOOOUUUUCN",
    )
    return s.translate(tabela)


def gupy(termos: list[str], max_por_termo: int = 100) -> list[dict]:
    """
    Portal publico da Gupy - principal plataforma de vagas corporativas do Brasil.
    Cobre a maioria das empresas de medio e grande porte, incluindo BH/Contagem/Betim.
    """
    vistos: dict[str, dict] = {}
    for termo in termos:
        try:
            deslocamento = 0
            while deslocamento < max_por_termo:
                lote = min(100, max_por_termo - deslocamento)
                url = (
                    "https://portal.gupy.io/api/job-search/jobs"
                    f"?jobName={urllib.parse.quote(termo)}"
                    f"&limit={lote}&offset={deslocamento}"
                )
                resposta = _json(url)
                itens = resposta.get("data") or []
                if not itens:
                    break
                for j in itens:
                    jid = str(j.get("id") or "")
                    if not jid or jid in vistos:
                        continue
                    estado_txt = _sem_acento(str(j.get("state") or "")).lower().strip()
                    uf = MAPA_UF.get(estado_txt, j.get("state") or "")
                    tipo = str(j.get("workplaceType") or "").lower()
                    modelo = {
                        "remote": "remoto",
                        "on-site": "presencial",
                        "hybrid": "hibrido",
                    }.get(tipo, "")
                    cidade = str(j.get("city") or "")
                    vistos[jid] = _reg(
                        fonte="gupy",
                        id_externo=jid,
                        titulo=j.get("name"),
                        empresa=j.get("careerPageName"),
                        local_txt=f"{cidade} - {uf}".strip(" -"),
                        cidade=cidade,
                        estado=uf,
                        pais="BR",
                        modelo=modelo,
                        publicada_em=_data_iso(j.get("publishedDate")),
                        url=j.get("jobUrl"),
                        descricao=_texto_limpo(j.get("description")),
                        tags=str(j.get("type") or ""),
                    )
                deslocamento += lote
                # NAO use resposta["pagination"]["total"]: a Gupy devolve ali
                # o limite que voce pediu, nao o numero real de vagas. Com
                # limit=100 ela responde total=100 mesmo havendo 157, e o laco
                # parava sempre na primeira pagina - 57 vagas perdidas so no
                # termo "suporte tecnico". O sinal confiavel e a pagina vir
                # mais curta que o lote pedido.
                if len(itens) < lote:
                    break
                time.sleep(0.4)
        except Exception as e:  # noqa: BLE001
            _registrar_falha(f"gupy[{termo}]", e)
    resultado = list(vistos.values())
    _registrar_ok("gupy", len(resultado))
    return resultado


def google_news_vagas(consultas: list[str]) -> list[dict]:
    """
    Agregador de apoio: busca anuncios de vaga indexados pelo Google para a
    regiao de BH/Contagem/Betim. Serve para pegar portais locais e prefeituras
    que nao tem API. Qualidade menor, por isso entra como complemento.
    """
    saida: list[dict] = []
    for consulta in consultas:
        try:
            url = (
                "https://news.google.com/rss/search?q="
                + urllib.parse.quote(consulta)
                + "&hl=pt-BR&gl=BR&ceid=BR:pt-419"
            )
            for it in _rss(url):
                titulo = it["title"]
                # O titulo do Google News vem como "Texto - Veiculo"
                partes = titulo.rsplit(" - ", 1)
                fonte_txt = partes[1] if len(partes) == 2 else ""
                saida.append(
                    _reg(
                        fonte="google-news",
                        id_externo=it["guid"] or it["link"],
                        titulo=partes[0],
                        empresa=fonte_txt,
                        local_txt="Minas Gerais (verificar no anuncio)",
                        estado="MG",
                        pais="BR",
                        publicada_em=_data_iso(it["pubDate"]),
                        url=it["link"],
                        descricao=_texto_limpo(it["description"]),
                        tags="agregador",
                    )
                )
            time.sleep(0.4)
        except Exception as e:  # noqa: BLE001
            _registrar_falha(f"google-news[{consulta[:30]}]", e)
    _registrar_ok("google-news", len(saida))
    return saida


# ----------------------------------------------------------------- Portugal


def landing_jobs() -> list[dict]:
    """Landing.jobs - portal de tecnologia de Portugal, com API publica."""
    saida: list[dict] = []
    try:
        dados = _json("https://landing.jobs/api/v1/jobs?limit=200")
        for j in dados if isinstance(dados, list) else []:
            locais = j.get("locations") or []
            cidade = ""
            pais = "PT"
            if locais and isinstance(locais[0], dict):
                cidade = locais[0].get("city") or ""
                pais = locais[0].get("country_code") or "PT"
            url = j.get("url") or ""
            # A empresa nao vem em campo proprio: extrai de /at/<empresa>/<vaga>
            m = re.search(r"/at/([^/]+)/", url)
            empresa = m.group(1).replace("-", " ").title() if m else ""
            remoto = str(j.get("remote")).lower() in ("true", "1", "full", "yes")
            saida.append(
                _reg(
                    fonte="landing.jobs",
                    id_externo=str(j.get("id")),
                    titulo=j.get("title"),
                    empresa=empresa,
                    local_txt=f"{cidade} ({pais})".strip(),
                    cidade=cidade,
                    pais=pais,
                    modelo="remoto" if remoto else "presencial",
                    publicada_em=_data_iso(j.get("published_at") or j.get("created_at")),
                    url=url,
                    descricao=_texto_limpo(
                        " ".join(
                            filter(
                                None,
                                [
                                    j.get("role_description"),
                                    j.get("main_requirements"),
                                    j.get("nice_to_have"),
                                ],
                            )
                        )
                    ),
                    tags=", ".join(j.get("tags") or []),
                )
            )
        _registrar_ok("landing.jobs", len(saida))
    except Exception as e:  # noqa: BLE001
        _registrar_falha("landing.jobs", e)
    return saida


def net_empregos() -> list[dict]:
    """Net-Empregos (PT) - maior portal generalista portugues, com feed RSS."""
    saida: list[dict] = []
    feeds = [
        "https://www.net-empregos.com/rss.asp",
        "https://www.net-empregos.com/rss.asp?categoria=12",  # Informatica
    ]
    for feed in feeds:
        try:
            for it in _rss(feed):
                desc = _texto_limpo(it["description"])
                saida.append(
                    _reg(
                        fonte="net-empregos",
                        id_externo=it["guid"] or it["link"],
                        titulo=it["title"],
                        empresa="",
                        local_txt="Portugal (ver anuncio)",
                        pais="PT",
                        modelo=_modelo_por_texto(it["title"] + " " + desc),
                        publicada_em=_data_iso(it["pubDate"]),
                        url=it["link"],
                        descricao=desc,
                        tags=it.get("category", ""),
                    )
                )
            time.sleep(0.4)
        except Exception as e:  # noqa: BLE001
            _registrar_falha(f"net-empregos[{feed[-12:]}]", e)
    _registrar_ok("net-empregos", len(saida))
    return saida


def _campo_itjobs(descricao: str, rotulo: str) -> str:
    """
    Le um campo rotulado da descricao do ITJobs, que vem assim:

        Funcao: X | Empresa: Y | Tipo: Z | Localidade: W | Modelo de trabalho: V

    Devolve "" quando o campo nao existe ou vem como "n/d".
    """
    m = re.search(rotulo + r"\s*:\s*([^|]+?)(?:\s*\||$)", descricao, re.I)
    if not m:
        return ""
    valor = m.group(1).strip()
    return "" if valor.lower() in ("n/d", "n.d.", "-", "") else valor


def itjobs_pt(termos: list[str]) -> list[dict]:
    """
    ITJobs.pt - portal portugues especializado em TI, com feed RSS por
    pesquisa.

    Entra porque Portugal dependia do Net-Empregos sozinho. Aqui a
    descricao vem com campos rotulados (Empresa, Localidade, Modelo de
    trabalho), entao da para preencher cidade e modelo de verdade, em vez
    de jogar tudo em "Portugal (ver anuncio)".
    """
    saida: list[dict] = []
    vistos: set[str] = set()
    for termo in termos:
        url = "https://feeds.itjobs.pt/feed/emprego?q=" + urllib.parse.quote(termo)
        try:
            for it in _rss(url):
                chave = it["guid"] or it["link"]
                if not chave or chave in vistos:
                    continue
                vistos.add(chave)

                bruto = (it["description"] or "").replace("<br />", " | ").replace("<br>", " | ")
                desc = _texto_limpo(bruto)
                empresa = _campo_itjobs(desc, "Empresa")
                cidade = _campo_itjobs(desc, "Localidade")
                trabalho = _sem_acento(_campo_itjobs(desc, "Modelo de trabalho")).lower()
                modelo = ("remoto" if "remot" in trabalho
                          else "hibrido" if "hibrid" in trabalho
                          else "presencial" if "presenc" in trabalho
                          else _modelo_por_texto(it["title"] + " " + desc))

                saida.append(
                    _reg(
                        fonte="itjobs-pt",
                        id_externo=chave,
                        titulo=it["title"],
                        empresa=empresa,
                        local_txt=(f"{cidade} - Portugal" if cidade else "Portugal (ver anuncio)"),
                        cidade=cidade,
                        pais="PT",
                        modelo=modelo,
                        publicada_em=_data_iso(it["pubDate"]),
                        url=it["link"],
                        descricao=desc,
                    )
                )
            time.sleep(0.4)
        except Exception as e:  # noqa: BLE001
            _registrar_falha(f"itjobs-pt[{termo}]", e)
    _registrar_ok("itjobs-pt", len(saida))
    return saida


# -------------------------------------------------------------- Remoto/mundo


def remotive(termos: list[str]) -> list[dict]:
    saida: dict[str, dict] = {}
    for termo in termos:
        try:
            url = (
                "https://remotive.com/api/remote-jobs?search="
                + urllib.parse.quote(termo)
                + "&limit=80"
            )
            for j in _json(url).get("jobs", []):
                jid = str(j.get("id"))
                if jid in saida:
                    continue
                saida[jid] = _reg(
                    fonte="remotive",
                    id_externo=jid,
                    titulo=j.get("title"),
                    empresa=j.get("company_name"),
                    local_txt=j.get("candidate_required_location"),
                    modelo="remoto",
                    publicada_em=_data_iso(j.get("publication_date")),
                    url=j.get("url"),
                    descricao=_texto_limpo(j.get("description")),
                    tags=", ".join(j.get("tags") or []),
                )
            time.sleep(0.4)
        except Exception as e:  # noqa: BLE001
            _registrar_falha(f"remotive[{termo}]", e)
    _registrar_ok("remotive", len(saida))
    return list(saida.values())


def remoteok() -> list[dict]:
    saida: list[dict] = []
    try:
        dados = _json("https://remoteok.com/api")
        for j in dados:
            if not isinstance(j, dict) or not j.get("id"):
                continue
            saida.append(
                _reg(
                    fonte="remoteok",
                    id_externo=str(j.get("id")),
                    titulo=j.get("position"),
                    empresa=j.get("company"),
                    local_txt=j.get("location"),
                    modelo="remoto",
                    publicada_em=_data_iso(j.get("date") or j.get("epoch")),
                    url=j.get("url") or j.get("apply_url"),
                    descricao=_texto_limpo(j.get("description")),
                    tags=", ".join(j.get("tags") or []),
                )
            )
        _registrar_ok("remoteok", len(saida))
    except Exception as e:  # noqa: BLE001
        _registrar_falha("remoteok", e)
    return saida


def jobicy() -> list[dict]:
    saida: list[dict] = []
    for industria in ("supporting", "technical-support", "it"):
        try:
            url = f"https://jobicy.com/api/v2/remote-jobs?count=50&industry={industria}"
            for j in _json(url).get("jobs", []) or []:
                saida.append(
                    _reg(
                        fonte="jobicy",
                        id_externo=str(j.get("id")),
                        titulo=j.get("jobTitle"),
                        empresa=j.get("companyName"),
                        local_txt=j.get("jobGeo"),
                        modelo="remoto",
                        publicada_em=_data_iso(j.get("pubDate")),
                        url=j.get("url"),
                        descricao=_texto_limpo(
                            j.get("jobDescription") or j.get("jobExcerpt")
                        ),
                        tags=", ".join(j.get("jobIndustry") or []),
                    )
                )
            time.sleep(0.4)
        except Exception as e:  # noqa: BLE001
            _registrar_falha(f"jobicy[{industria}]", e)
    _registrar_ok("jobicy", len(saida))
    return saida


def himalayas() -> list[dict]:
    saida: list[dict] = []
    try:
        dados = _json("https://himalayas.app/jobs/api?limit=200")
        for j in dados.get("jobs", []) or []:
            saida.append(
                _reg(
                    fonte="himalayas",
                    id_externo=str(j.get("guid") or j.get("applicationLink")),
                    titulo=j.get("title"),
                    empresa=j.get("companyName"),
                    local_txt=", ".join(j.get("locationRestrictions") or []) or "Global",
                    modelo="remoto",
                    publicada_em=_data_iso(j.get("pubDate")),
                    url=j.get("applicationLink") or j.get("guid"),
                    descricao=_texto_limpo(j.get("description") or j.get("excerpt")),
                    tags=", ".join(j.get("categories") or []),
                )
            )
        _registrar_ok("himalayas", len(saida))
    except Exception as e:  # noqa: BLE001
        _registrar_falha("himalayas", e)
    return saida


def arbeitnow() -> list[dict]:
    """Quadro de vagas europeu (muita vaga de Portugal/Espanha e remoto na UE)."""
    saida: list[dict] = []
    try:
        for pagina in (1, 2, 3):
            url = f"https://www.arbeitnow.com/api/job-board-api?page={pagina}"
            itens = _json(url).get("data", []) or []
            if not itens:
                break
            for j in itens:
                local = j.get("location") or ""
                remoto = str(j.get("remote")).lower() in ("true", "1")
                saida.append(
                    _reg(
                        fonte="arbeitnow",
                        id_externo=str(j.get("slug")),
                        titulo=j.get("title"),
                        empresa=j.get("company_name"),
                        local_txt=local,
                        modelo="remoto" if remoto else _modelo_por_texto(local),
                        publicada_em=_data_iso(j.get("created_at")),
                        url=j.get("url"),
                        descricao=_texto_limpo(j.get("description")),
                        tags=", ".join(j.get("tags") or []),
                    )
                )
            time.sleep(0.4)
        _registrar_ok("arbeitnow", len(saida))
    except Exception as e:  # noqa: BLE001
        _registrar_falha("arbeitnow", e)
    return saida


def feeds_remotos() -> list[dict]:
    """Feeds RSS de quadros de vagas remotas com categoria de suporte."""
    saida: list[dict] = []
    feeds = {
        "weworkremotely": "https://weworkremotely.com/categories/remote-customer-support-jobs.rss",
        "weworkremotely-devops": "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
        "jobspresso": "https://jobspresso.co/?feed=job_feed",
    }
    for nome, url in feeds.items():
        try:
            for it in _rss(url):
                titulo = it["title"]
                empresa = ""
                if ":" in titulo:
                    empresa, _, resto = titulo.partition(":")
                    titulo = resto.strip() or titulo
                saida.append(
                    _reg(
                        fonte=nome,
                        id_externo=it["guid"] or it["link"],
                        titulo=titulo,
                        empresa=empresa.strip(),
                        local_txt="Remoto",
                        modelo="remoto",
                        publicada_em=_data_iso(it["pubDate"]),
                        url=it["link"],
                        descricao=_texto_limpo(it["description"]),
                        tags="remoto",
                    )
                )
            time.sleep(0.4)
        except Exception as e:  # noqa: BLE001
            _registrar_falha(nome, e)
    _registrar_ok("feeds-remotos", len(saida))
    return saida


# ------------------------------------------------------------------ fachada


def coletar_tudo(cfg: dict) -> list[dict]:
    """Roda todas as fontes e devolve a lista combinada de vagas."""
    DIAGNOSTICO.clear()
    busca = cfg["busca"]
    alvo = cfg["locais_prioritarios"]["regiao_alvo"]

    consultas_locais = []
    for cidade in alvo:
        consultas_locais.append(f'vaga "suporte tecnico" "{cidade}"')
        consultas_locais.append(f'vaga "tecnico de informatica" OR "analista de suporte" "{cidade}"')

    vagas: list[dict] = []
    vagas += gupy(busca["termos_br"], busca["max_resultados_por_termo"])
    # O Google News indexa noticias, nao anuncios de vaga: fica desligado por
    # padrao porque so trazia ruido (paginas de salario, materias). Ligue em
    # config.json -> busca.usar_agregador_noticias se quiser tentar.
    if busca.get("usar_agregador_noticias", False):
        vagas += google_news_vagas(consultas_locais)
    vagas += landing_jobs()
    vagas += net_empregos()
    vagas += itjobs_pt(busca["termos_pt_portugal"])
    vagas += remotive(busca["termos_en"])
    vagas += remoteok()
    vagas += jobicy()
    vagas += himalayas()
    vagas += arbeitnow()
    vagas += feeds_remotos()
    return vagas
