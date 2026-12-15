"""
Pontuacao de aderencia entre uma vaga e o perfil do candidato.

A nota vai de 0 a 100 e sai acompanhada dos motivos (o que somou pontos)
e dos alertas (o que voce precisa conferir antes de se candidatar).
"""

from __future__ import annotations

import re
from datetime import date, datetime

# ------------------------------------------------------------- dicionarios

CARGOS_FORTES = [
    r"suporte\s+t[eé]cnic",
    r"t[eé]cnic[oa]\s+(de|em)\s+inform[aá]tica",
    r"t[eé]cnic[oa]\s+(de|em)\s+suporte",
    r"analista\s+de\s+suporte",
    r"help\s?desk",
    r"service\s?desk",
    r"suporte\s+ao\s+usu[aá]rio",
    r"suporte\s+(de|em)\s+ti\b",
    r"t[eé]cnic[oa]\s+(de|em)\s+ti\b",
    r"manuten[cç][aã]o\s+de\s+computador",
    r"suporte\s+inform[aá]tic",
    r"it\s+support",
    r"technical\s+support",
    r"desktop\s+support",
    r"it\s+technician",
    r"support\s+technician",
    r"tier\s*[1i]\b",
    r"\bn[1i]\b.*suporte|suporte.*\bn[1i]\b",
    r"n[ií]vel\s*[1i]\b.*suporte|suporte.*n[ií]vel\s*[1i]\b",
    r"field\s+service",
    r"t[eé]cnic[oa]\s+de\s+campo",
    r"(assistente|auxiliar)\s+de\s+(ti|inform[aá]tica)",
    r"t[eé]cnic[oa]\s+help\s?desk",
]

CARGOS_MEDIOS = [
    r"infraestrutura\s+de\s+ti",
    r"\bnoc\b",
    r"monitoramento",
    r"atendimento\s+t[eé]cnic",
    r"suporte\s+ao\s+cliente",
    r"customer\s+support",
    r"t[eé]cnic[oa]\s+de\s+redes",
    r"administrador\s+de\s+redes",
    r"\bsysadmin\b",
    r"operador\s+de\s+ti",
    r"professor\s+de\s+inform[aá]tica",
    r"instrutor\s+de\s+inform[aá]tica",
    r"t[eé]cnic[oa]\s+de\s+telecomunica",
    r"operador\s+de\s+monitoramento",
]

# Cargos de outra area. Penalidade forte: evita lotar o relatorio de ruido.
AREAS_ERRADAS = [
    r"desenvolvedor|developer|programador",
    r"engenheir[oa]\s+de\s+software|software\s+engineer",
    r"front[\s-]?end|back[\s-]?end|full[\s-]?stack",
    r"\b(react|angular|vue|node\.?js|django|laravel|spring)\b",
    r"\b(java|python|php|ruby|golang|kotlin|swift|c\+\+|c#|\.net)\s+(developer|dev|engineer|programador)",
    r"\bdevops\b|\bsre\b|site\s+reliability",
    r"cloud\s+engineer|kubernetes|terraform",
    r"cientista\s+de\s+dados|data\s+scientist|data\s+engineer|engenheir[oa]\s+de\s+dados",
    r"analista\s+de\s+dados|business\s+intelligence|\bbi\b\s+analyst",
    r"\bux\b|\bui\b\s+design|designer\s+gr[aá]fic|product\s+(manager|owner|designer)",
    r"scrum\s+master|agile\s+coach",
    r"\bqa\b|quality\s+assurance|analista\s+de\s+teste",
    r"arquitet[oa]\s+de\s+(solu|software|dados)|solutions?\s+architect",
    r"\bsap\b|\babap\b|salesforce|\berp\b\s+consultant|oracle\s+consultant",
    r"(consultor|executivo|analista|assistente|gerente)\s+(comercial|de\s+vendas)",
    r"\bvendas\b|\bsales\b|account\s+executive|\bvendedor",
    r"marketing|social\s+media|copywriter|redator",
    r"recrutamento|recursos\s+humanos|\brh\b|talent\s+acquisition",
    r"cont[aá]bil|financeir[oa]|fiscal|auditor|\bcontador",
    r"advogad|jur[ií]dic|paralegal",
    r"enfermeir|t[eé]cnic[oa]\s+de\s+enfermagem|m[eé]dic[oa]|farmac[eê]utic",
    r"motorista|entregador|moto\s?boy|carreteiro",
    r"auxiliar\s+de\s+(limpeza|produ[cç][aã]o|cozinha|servi[cç]os\s+gerais|log[ií]stica)",
    r"operador\s+de\s+(caixa|empilhadeira|m[aá]quina|produ[cç][aã]o)",
    r"engenheir[oa]\s+(civil|mec[aâ]nic|el[eé]tric|produ[cç][aã]o|qu[ií]mic)",
    r"\bchef\b|cozinheir|gar[cç]o|atendente\s+de\s+(loja|restaurante|lanchonete)",
    r"professor\s+de\s+(matem[aá]tica|portugu[eê]s|hist[oó]ria|geografia|ingl[eê]s|ci[eê]ncias|educa[cç][aã]o\s+f[ií]sica)",
    r"seguran[cç]a\s+patrimonial|vigilante|porteir",
    r"\bestoquista\b|\brepositor\b|\bconferente\b",
    # cargos administrativos/comerciais que citam "suporte" na descricao
    r"\brfp\b|rev\s?ops|deliverability",
    r"project\s+(coordinator|manager)|program\s+manager",
    r"\brecrutador|\bfarmac|\bnutri[cç]|restaura[cç][aã]o|\bviveiro",
    r"call\s?center|telemarketing|teleoperador",
    r"manuten[cç][aã]o\s+industrial|extintor",
    r"assistente\s+(administrativ|de\s+loja|log[ií]stic)|recepcionist|rececionist",
]

SENIORIDADE_ALTA = [
    r"\bs[eê]nior\b", r"\bsenior\b", r"\bsr\.?\b",
    r"\bespecialista\b", r"\bspecialist\b",
    r"\blead\b", r"\bprincipal\b", r"\bhead\b", r"\bstaff\b",
    r"\bcoordenador", r"\bgerente\b", r"\bmanager\b", r"\bsupervisor",
    r"\bdirector\b", r"\bdiretor", r"\bcoordinator\b", r"\bchief\b", r"\bvp\b",
    r"\biii\b", r"\biv\b",
]

SENIORIDADE_BOA = [
    r"\bj[uú]nior\b", r"\bjunior\b", r"\bjr\.?\b",
    r"\bauxiliar\b", r"\bassistente\b", r"\baprendiz\b", r"\btrainee\b",
    r"\bt[eé]cnic", r"\bpleno\b", r"\bn[1i]\b", r"n[ií]vel\s*[1i]\b",
    r"\bentry[\s-]level\b", r"\bi\b$",
]

COMPETENCIAS = {
    "Windows": r"\bwindows\b",
    "Pacote Office": r"pacote\s+office|\boffice\s?365|microsoft\s?365|\bexcel\b",
    "Redes TCP/IP": r"tcp\s?/?\s?ip|\bredes?\b|\blan\b|\bswitch\b|cabeament",
    "Wi-Fi / roteadores": r"wi-?fi|roteador|access\s+point",
    "Impressoras": r"impressor|printer",
    "Hardware / manutenção": r"\bhardware\b|montagem|formata[cç][aã]o|troca\s+de\s+pe[cç]as|manuten[cç][aã]o",
    "Chamados / ticket": r"\bchamado|\bticket|\bglpi\b|servicenow|zendesk|movidesk|\bostick",
    "Active Directory": r"active\s+directory|\bgpo\b|\bad\b\s+(dom[ií]nio|corporativ)",
    "Backup": r"\bbackup\b",
    "Antivírus": r"antiv[ií]rus|antivirus|endpoint",
    "VPN / acesso remoto": r"\bvpn\b|acesso\s+remoto|anydesk|teamviewer|\brdp\b",
    "Linux": r"\blinux\b|ubuntu|debian",
    "Atendimento ao usuário": r"atendimento\s+(ao\s+)?(usu[aá]rio|cliente)|suporte\s+ao\s+usu[aá]rio",
    "ITIL": r"\bitil\b",
}

EXIGE_SUPERIOR = (
    r"(ensino\s+)?superior\s+completo"
    r"|gradua[cç][aã]o\s+completa"
    r"|bacharelad"
    r"|bachelor'?s?\s+degree"
)
SUPERIOR_FLEXIVEL = (
    r"ou\s+cursando|em\s+andamento|cursando|desej[aá]vel|ou\s+t[eé]cnico"
    r"|t[eé]cnico\s+ou\s+superior|or\s+equivalent"
)

INGLES_FLUENTE = (
    r"ingl[eê]s\s+(fluente|avan[cç]ado)"
    r"|fluent\s+(in\s+)?english"
    r"|advanced\s+english"
    r"|english\s+(fluency|proficiency)"
    r"|\bc1\b|\bc2\b"
)

# Restricoes de pais que inviabilizam a candidatura
FORA_DE_ALCANCE = (
    r"\b(usa|u\.s\.|united\s+states|us\s+only|usa\s+only)\b"
    r"|\bcanada\s+only\b"
    r"|\buk\s+only\b|united\s+kingdom\s+only"
    r"|\b(india|australia|new\s+zealand|philippines|japan|singapore)\s+only\b"
    r"|\bus[\s-]based\b|must\s+be\s+located\s+in\s+the\s+us"
)
DENTRO_DE_ALCANCE = (
    r"worldwide|anywhere|global|\bbrazil\b|brasil|\blatam\b|latin\s+america"
    r"|portugal|\beurope\b|\bemea\b|\beu\b"
)


# --------------------------------------------------------------- auxiliares


def sem_acento(s: str) -> str:
    tabela = str.maketrans(
        "áàâãäéèêëíìîïóòôõöúùûüçñ", "aaaaaeeeeiiiiooooouuuucn"
    )
    return s.lower().translate(tabela)


def _algum(padroes, texto: str) -> list[str]:
    """Devolve os padroes que casaram no texto."""
    return [p for p in padroes if re.search(p, texto, re.I)]


def dias_desde(data_iso: str) -> int | None:
    if not data_iso:
        return None
    try:
        d = datetime.strptime(data_iso, "%Y-%m-%d").date()
    except ValueError:
        return None
    return (date.today() - d).days


# ------------------------------------------------------------------- regiao


# Cidades brasileiras que comecam com "Porto" e eram confundidas com a cidade
# do Porto, em Portugal. Sem isto, "Porto Seguro - BA" virava vaga portuguesa.
PORTO_BRASILEIRO = (
    r"porto\s+(alegre|seguro|velho|feliz|nacional|uniao|ferreira|calvo|"
    r"belo|esperanca|real|franco|murtinho|walter|grande|amazonas|acre|trombetas)"
)


def _cidade_no_texto(cidade: str, texto: str) -> bool:
    """Compara nome de cidade como palavra inteira, nao como pedaco de palavra."""
    return re.search(r"(?<![a-z])" + re.escape(cidade) + r"(?![a-z])", texto) is not None


def classificar_regiao(vaga: dict, cfg: dict) -> tuple[str, str]:
    """
    Devolve (codigo, rotulo).
    Codigos: REMOTO, ALVO, VIZINHA, PT, BR_OUTRO, GLOBAL, FORA
    """
    locais = cfg["locais_prioritarios"]
    cidade = sem_acento(vaga.get("cidade", ""))
    local_txt = sem_acento(vaga.get("local_txt", ""))
    titulo = sem_acento(vaga.get("titulo", ""))
    pais = (vaga.get("pais") or "").upper()
    modelo = vaga.get("modelo", "")

    texto_local = f"{cidade} {local_txt} {titulo}"

    def _br(texto: str) -> tuple[str, str] | None:
        """Classificacao dentro do Brasil."""
        if modelo == "remoto":
            onde = vaga.get("cidade") or vaga.get("local_txt") or "Brasil"
            return "REMOTO", f"Remoto - {onde}"
        for c in locais["regiao_alvo"]:
            if _cidade_no_texto(c, texto):
                return "ALVO", f"{vaga.get('cidade') or c.title()} - regiao alvo"
        for c in locais["regiao_vizinha"]:
            if _cidade_no_texto(c, texto):
                return "VIZINHA", f"{vaga.get('cidade') or c.title()} - deslocamento viavel"
        return None

    # 1) Vaga declarada como brasileira nunca e vaga de Portugal.
    if pais == "BR":
        resultado = _br(texto_local)
        if resultado:
            return resultado
        return "BR_OUTRO", (
            f"{vaga.get('cidade') or '?'} - {vaga.get('estado') or '?'} (fora da sua regiao)"
        )

    # 2) Portugal
    e_portugal = pais == "PT" or "portugal" in texto_local
    if not e_portugal and not re.search(PORTO_BRASILEIRO, texto_local):
        e_portugal = any(
            _cidade_no_texto(c, texto_local) for c in locais["cidades_portugal"]
        )
    if e_portugal:
        if modelo == "remoto":
            return "PT", "Portugal (remoto)"
        return "PT", f"Portugal - {vaga.get('cidade') or vaga.get('local_txt') or 'local a confirmar'}"

    # 3) Regiao alvo mesmo sem pais declarado (feeds sem campo de pais)
    resultado = _br(texto_local) if pais != "PT" else None
    if resultado and resultado[0] in ("ALVO", "VIZINHA"):
        return resultado

    # 4) Remoto internacional
    if modelo == "remoto":
        if re.search(FORA_DE_ALCANCE, local_txt, re.I) and not re.search(
            DENTRO_DE_ALCANCE, local_txt, re.I
        ):
            return "FORA", f"Remoto, mas restrito a {vaga.get('local_txt')}"
        return "REMOTO", f"Remoto ({vaga.get('local_txt') or 'local nao informado'})"

    return "GLOBAL", vaga.get("local_txt") or "Local nao informado"


# ---------------------------------------------------------------- pontuacao


def pontuar(vaga: dict, cfg: dict) -> dict:
    """Calcula nota, motivos e alertas de uma vaga."""
    p = cfg["pontuacao"]
    titulo = vaga.get("titulo", "") or ""
    descricao = vaga.get("descricao", "") or ""
    texto_tudo = f"{titulo}\n{descricao}\n{vaga.get('tags', '')}"

    nota = 0
    motivos: list[str] = []
    alertas: list[str] = []

    # --- 1. cargo (o que mais pesa) -------------------------------------
    fortes_titulo = _algum(CARGOS_FORTES, titulo)
    fortes_desc = _algum(CARGOS_FORTES, descricao)
    medios_titulo = _algum(CARGOS_MEDIOS, titulo)

    # Portao de entrada: sem nenhuma referencia a um cargo de TI, a vaga nao
    # entra no relatorio. Sem isto, "Tecnico de Nutricao" e "Tecnico Auxiliar
    # de Farmacia" pontuavam so por conter a palavra "tecnico".
    if not (fortes_titulo or medios_titulo or fortes_desc):
        return {
            "nota": 0,
            "nivel": "Baixa",
            "regiao_codigo": "GLOBAL",
            "regiao_rotulo": "",
            "motivos": [],
            "alertas": ["Nao parece ser vaga de TI/suporte"],
            "competencias_em_comum": [],
            "dias_publicada": dias_desde(vaga.get("publicada_em", "")),
        }

    if fortes_titulo:
        nota += p["cargo_forte"]
        motivos.append("Cargo no titulo bate direto com o perfil de suporte tecnico")
    elif medios_titulo:
        nota += p["cargo_medio"]
        motivos.append("Cargo no titulo e proximo do perfil")
    elif fortes_desc:
        # So a descricao cita suporte: vale menos, porque muita vaga de outra
        # area menciona "suporte" de passagem.
        nota += p.get("cargo_so_na_descricao", 10)
        motivos.append("A descricao cita atividades de suporte tecnico")
        alertas.append("O titulo nao e de suporte - confira se a vaga e mesmo da area")

    # --- 2. area errada --------------------------------------------------
    erradas = _algum(AREAS_ERRADAS, titulo)
    if erradas and not fortes_titulo:
        nota += p["penalidade_area_errada"]
        alertas.append("Cargo parece ser de outra area")

    # --- 3. competencias --------------------------------------------------
    encontradas = [
        nome for nome, padrao in COMPETENCIAS.items() if re.search(padrao, texto_tudo, re.I)
    ]
    if encontradas:
        ganho = min(len(encontradas) * p["competencia_cada"], p["competencia_teto"])
        nota += ganho
        motivos.append("Competencias em comum: " + ", ".join(encontradas[:8]))

    # --- 4. localizacao / modelo -------------------------------------------
    codigo, rotulo = classificar_regiao(vaga, cfg)
    if codigo == "REMOTO":
        nota += p["remoto"]
        motivos.append("Vaga remota (sua preferencia)")
    elif codigo == "ALVO":
        nota += p["regiao_alvo"]
        motivos.append("Fica na regiao de BH / Contagem / Betim")
    elif codigo == "VIZINHA":
        nota += p["regiao_vizinha"]
        motivos.append("Cidade com deslocamento viavel a partir de Pequi")
    elif codigo == "PT":
        nota += p["portugal"]
        motivos.append("Vaga em Portugal")
        alertas.append(
            "Portugal exige autorizacao de trabalho na UE (visto de procura de "
            "trabalho, visto CPLP ou nacionalidade). Confirme se a empresa patrocina."
        )
    elif codigo == "FORA":
        nota += p["penalidade_fora_de_alcance"]
        alertas.append("Remota, mas restrita a outro pais")
    elif codigo == "BR_OUTRO":
        nota += p["penalidade_fora_de_alcance"]
        alertas.append("Presencial fora da sua regiao")

    if vaga.get("modelo") == "hibrido" and codigo in ("ALVO", "VIZINHA"):
        motivos.append("Modelo hibrido")

    # --- 5. senioridade ----------------------------------------------------
    if _algum(SENIORIDADE_ALTA, titulo):
        nota += p["penalidade_senioridade_alta"]
        alertas.append("Senioridade alta: pode pedir mais que o seu perfil formal")
    elif _algum(SENIORIDADE_BOA, titulo):
        nota += p["junior_ou_tecnico"]
        motivos.append("Nivel compativel (tecnico / junior / pleno)")

    # --- 6. requisitos que podem travar -------------------------------------
    if re.search(EXIGE_SUPERIOR, descricao, re.I) and not re.search(
        SUPERIOR_FLEXIVEL, descricao, re.I
    ):
        nota += p["penalidade_exige_superior"]
        alertas.append("Pede ensino superior completo (voce tem tecnico)")

    if re.search(INGLES_FLUENTE, texto_tudo, re.I):
        nota += p["penalidade_ingles_fluente"]
        alertas.append("Pede ingles fluente/avancado")

    if re.search(r"\bcnh\b|carteira\s+de\s+habilita|driver'?s?\s+licen", texto_tudo, re.I):
        motivos.append("Pede CNH - voce tem categoria B")
        nota += 3

    if re.search(r"\bpcd\b|defici[eê]ncia", texto_tudo, re.I):
        alertas.append("Vaga sinalizada para PcD - confira se e exclusiva")

    # --- 7. idade do anuncio --------------------------------------------------
    dias = dias_desde(vaga.get("publicada_em", ""))
    if dias is not None:
        if dias <= 3:
            nota += 6
            motivos.append(f"Publicada ha {dias} dia(s)")
        elif dias <= 10:
            nota += 3
        elif dias > 30:
            nota -= 6
            alertas.append(f"Anuncio antigo ({dias} dias) - pode ja estar encerrado")

    # fontes agregadoras entregam menos certeza
    if vaga.get("fonte") == "google-news":
        nota -= 8
        alertas.append("Veio de agregador - confirme o anuncio original")

    nota = max(0, min(100, nota))

    if nota >= 70:
        nivel = "Alta"
    elif nota >= 45:
        nivel = "Media"
    else:
        nivel = "Baixa"

    return {
        "nota": nota,
        "nivel": nivel,
        "regiao_codigo": codigo,
        "regiao_rotulo": rotulo,
        "motivos": motivos,
        "alertas": alertas,
        "competencias_em_comum": encontradas,
        "dias_publicada": dias,
    }


def filtrar_e_ordenar(vagas: list[dict], cfg: dict) -> list[dict]:
    """Pontua, descarta o que nao serve e ordena da melhor para a pior."""
    minimo = cfg["busca"]["nota_minima_para_relatorio"]
    limite_dias = cfg["busca"]["dias_maximos_publicacao"]
    incluir_fora = cfg["busca"].get("incluir_fora_da_regiao", False)

    avaliadas = []
    for v in vagas:
        if not v.get("titulo") or not v.get("url"):
            continue
        res = pontuar(v, cfg)
        if res["nota"] < minimo:
            continue
        if res["dias_publicada"] is not None and res["dias_publicada"] > limite_dias:
            continue
        # Presencial fora da regiao ou remoto travado em outro pais nao ajuda:
        # ele nao tem como se candidatar de verdade.
        if not incluir_fora and res["regiao_codigo"] in ("BR_OUTRO", "FORA"):
            continue
        v = dict(v)
        v.update(res)
        avaliadas.append(v)

    ordem_regiao = {"ALVO": 0, "REMOTO": 1, "VIZINHA": 2, "PT": 3, "GLOBAL": 4}
    avaliadas.sort(
        key=lambda x: (-x["nota"], ordem_regiao.get(x["regiao_codigo"], 9), x["titulo"])
    )
    return avaliadas


def remover_duplicadas(vagas: list[dict]) -> list[dict]:
    """
    Remove a mesma vaga publicada em fontes diferentes, comparando
    empresa + titulo normalizados.
    """
    vistas: set[str] = set()
    saida = []
    for v in vagas:
        chave = sem_acento(
            re.sub(r"[^a-z0-9]+", "", f"{v.get('empresa', '')}{v.get('titulo', '')}".lower())
        )
        if chave and chave in vistas:
            continue
        vistas.add(chave)
        saida.append(v)
    return saida


# ------------------------------------------------------- categoria de cargo

CATEGORIAS_CARGO = [
    ("campo",    r"field\s*service|t[eé]cnico\s+de\s+campo|campo|externo|"
                 r"instala[cç][aã]o|visita\s+t[eé]cnica"),
    ("infra",    r"infraestrutura|infra\b|redes?\b|network|noc\b|servidor|"
                 r"cloud|datacenter|cabeamento"),
    ("servicedesk", r"service\s*desk|help\s*desk|helpdesk|n1|n2|"
                    r"central\s+de\s+atendimento"),
    ("suporte",  r"suporte|support"),
    ("tecnico",  r"t[eé]cnico\s+(em|de)\s+(inform[aá]tica|ti\b|computa)|"
                 r"manuten[cç][aã]o|hardware"),
    ("analista", r"analista|assistente|auxiliar"),
]

ROTULO_CARGO = {
    "campo": "Field service / campo",
    "infra": "Infraestrutura e redes",
    "servicedesk": "Service desk / help desk",
    "suporte": "Suporte tecnico",
    "tecnico": "Tecnico de informatica",
    "analista": "Analista / assistente",
    "outros": "Outros",
}


def categoria_cargo(titulo: str) -> str:
    """
    Classifica a vaga numa familia de cargo, a partir do titulo.

    A ordem importa: "Analista de Service Desk" deve cair em servicedesk,
    nao em analista, porque e o service desk que descreve o trabalho.
    """
    t = sem_acento((titulo or "").lower())
    for codigo, padrao in CATEGORIAS_CARGO:
        if re.search(padrao, t):
            return codigo
    return "outros"
