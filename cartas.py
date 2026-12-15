"""
Gera, para cada vaga aderente, uma carta de apresentacao personalizada e um
bloco de respostas prontas para os campos que os formularios costumam pedir.

A carta cita a empresa, o cargo e as competencias que a propria vaga pediu e
que o candidato tem - e o que faz diferenca num processo seletivo.
"""

from __future__ import annotations

import re
import textwrap
import unicodedata

LARGURA = 78


def _montar(assunto: str, saudacao: str, paragrafos: list[str],
            fecho: str, perfil: dict) -> str:
    """
    Junta a carta e quebra as linhas numa largura fixa.

    As partes variaveis (nome da empresa, cargo, competencias) tem tamanhos
    muito diferentes, entao a quebra tem de ser feita aqui no final - montar
    com quebras fixas no texto deixava o paragrafo desalinhado.
    """
    blocos = [f"Assunto: {assunto}", saudacao]
    blocos += [
        textwrap.fill(
            re.sub(r"\s+", " ", p).strip(),
            width=LARGURA,
            break_on_hyphens=False,  # nao parte "Wi-Fi" no meio
            break_long_words=False,
        )
        for p in paragrafos
        if p and p.strip()
    ]
    blocos.append(fecho)
    blocos.append(
        "\n".join(
            [
                perfil["nome"],
                f"{perfil['telefone']} | {perfil['email']}",
                perfil["linkedin"],
            ]
        )
    )
    return "\n\n".join(blocos) + "\n"


def _ascii_seguro(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")


def nome_arquivo(vaga: dict) -> str:
    """
    Nome curto de proposito: o Windows limita o caminho completo a 260
    caracteres, e nomes longos quebravam a gravacao das cartas.
    """
    base = f"{vaga.get('empresa', 'empresa')}_{vaga.get('titulo', 'vaga')}"
    base = _ascii_seguro(base).lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    return (base[:38].rstrip("-") or "vaga") + ".txt"


def _idioma_da_vaga(vaga: dict) -> str:
    """pt-BR, pt-PT ou en, conforme a origem e o texto."""
    if vaga.get("regiao_codigo") == "PT" or vaga.get("pais") == "PT":
        return "pt-PT"
    texto = f"{vaga.get('titulo', '')} {vaga.get('descricao', '')[:600]}".lower()
    marcas_en = len(
        re.findall(
            r"\b(the|and|you|we|your|with|will|experience|requirements|responsibilities)\b",
            texto,
        )
    )
    marcas_pt = len(
        re.findall(r"\b(de|para|com|voc[eê]|nossa|experi[eê]ncia|requisitos|atividades)\b", texto)
    )
    if marcas_en > marcas_pt and vaga.get("pais") != "BR":
        return "en"
    return "pt-BR"


# ------------------------------------------------------------------ cartas


def _carta_pt_br(vaga: dict, perfil: dict) -> str:
    comp = vaga.get("competencias_em_comum") or []
    lista = ", ".join(comp[:6]) if comp else "suporte técnico, manutenção de computadores e redes"
    empresa = vaga.get("empresa") or "a empresa"
    cargo = vaga.get("titulo", "a vaga")
    anos = perfil["anos_experiencia"]
    desde = perfil.get("ano_inicio", 2014)
    empregador = perfil.get("empregador_atual", "Prefeitura Municipal de Pequi - MG")

    trecho_local = ""
    if vaga.get("regiao_codigo") == "ALVO":
        trecho_local = (
            f" Resido em {perfil['cidade_base']} ({perfil['estado_base']}), tenho CNH "
            f"categoria {perfil['cnh']} e disponibilidade para atuar na região "
            "metropolitana de Belo Horizonte."
        )
    elif vaga.get("regiao_codigo") == "VIZINHA":
        trecho_local = (
            f" Resido em {perfil['cidade_base']} ({perfil['estado_base']}) e tenho CNH "
            f"categoria {perfil['cnh']}, com disponibilidade de deslocamento para a região."
        )
    elif vaga.get("regiao_codigo") == "REMOTO":
        trecho_local = (
            " Tenho estrutura para trabalho remoto e experiência em atendimento a "
            "usuários à distância, incluindo acesso remoto e orientação por telefone."
        )

    return _montar(
        assunto=f"Candidatura - {cargo}",
        saudacao=f"Prezado(a) time de recrutamento da {empresa},",
        paragrafos=[
            f"""Escrevo para me candidatar à vaga de {cargo}. Sou Técnico em
            Informática com mais de {anos} anos de experiência em suporte técnico,
            atuando desde {desde} na {empregador} e, paralelamente, como técnico
            autônomo atendendo empresas e usuários da região.""",

            f"""Na rotina diária trabalho exatamente com o que a vaga pede:
            {lista}. Faço manutenção e montagem de computadores, instalação e
            configuração de Windows e dos softwares de trabalho, configuração de
            redes cabeadas e Wi-Fi, instalação de impressoras e, principalmente,
            atendimento ao usuário — entendendo o problema, resolvendo e deixando
            a pessoa capaz de seguir trabalhando.{trecho_local}""",

            """Além do suporte, atuei como professor de Informática na Divina
            Providência e de Informática Aplicada no PRONATEC. Essa experiência
            como instrutor ajuda muito no atendimento: explico a solução numa
            linguagem que o usuário entende, o que reduz chamados repetidos.""",

            """Tenho disponibilidade imediata e ficaria feliz em conversar sobre
            como posso contribuir com o time.""",
        ],
        fecho="Atenciosamente,",
        perfil=perfil,
    )


def _carta_pt_pt(vaga: dict, perfil: dict) -> str:
    comp = vaga.get("competencias_em_comum") or []
    lista = ", ".join(comp[:6]) if comp else "suporte técnico, manutenção de computadores e redes"
    empresa = vaga.get("empresa") or "a vossa empresa"
    cargo = vaga.get("titulo", "a vaga")
    anos = perfil["anos_experiencia"]
    desde = perfil.get("ano_inicio", 2014)

    return _montar(
        assunto=f"Candidatura - {cargo}",
        saudacao=f"Exmos. Senhores da {empresa},",
        paragrafos=[
            f"Venho por este meio apresentar a minha candidatura à vaga de {cargo}.",

            f"""Sou Técnico de Informática com mais de {anos} anos de experiência
            em suporte técnico. Desde {desde} exerço funções de suporte na Câmara
            Municipal de Pequi (Brasil) e, em paralelo, presto serviços como
            técnico independente a empresas e particulares.""",

            f"""O meu trabalho diário corresponde ao que é pedido nesta vaga:
            {lista}. Faço manutenção e montagem de equipamentos, instalação e
            configuração de Windows e aplicações, configuração de redes com fios
            e Wi-Fi, instalação de impressoras e atendimento a utilizadores, com
            registo e acompanhamento dos pedidos até à resolução.""",

            """Tenho também experiência como formador de Informática, o que me
            ajuda a comunicar soluções de forma clara a utilizadores sem
            formação técnica.""",

            """Sou cidadão brasileiro. Encontro-me disponível para esclarecer
            desde já a minha situação documental para trabalhar em Portugal e
            para iniciar funções logo que seja possível, bem como para
            entrevista presencial ou por videochamada.""",
        ],
        fecho="Com os melhores cumprimentos,",
        perfil=perfil,
    )


def _carta_en(vaga: dict, perfil: dict) -> str:
    comp = vaga.get("competencias_em_comum") or []
    lista = ", ".join(comp[:6]) if comp else "IT support, computer maintenance and networking"
    empresa = vaga.get("empresa") or "your company"
    cargo = vaga.get("titulo", "the role")

    anos = perfil["anos_experiencia"]
    desde = perfil.get("ano_inicio", 2014)

    return _montar(
        assunto=f"Application - {cargo}",
        saudacao=f"Dear Hiring Team at {empresa},",
        paragrafos=[
            f"I am writing to apply for the {cargo} position.",

            f"""I am an IT Technician with over {anos} years of hands-on technical
            support experience. Since {desde} I have provided IT support for the
            Municipality of Pequi, Brazil, and I also work independently
            supporting local businesses and end users.""",

            f"""My daily work matches what this role requires: {lista}. I handle
            computer assembly and repair, Windows installation and
            configuration, software setup, wired and Wi-Fi network
            configuration, printer installation, and above all end-user support
            - diagnosing the issue, resolving it, and making sure the user can
            get back to work.""",

            """I have also taught Computing courses (Divina Providencia and the
            Brazilian PRONATEC programme), which trained me to explain technical
            solutions in plain language - something that measurably reduces
            repeat tickets.""",

            """Please note my English is at an intermediate level: I read
            technical documentation comfortably and can handle written support,
            and I am actively improving my spoken fluency.""",

            "I am available to start immediately and would welcome the chance to talk.",
        ],
        fecho="Kind regards,",
        perfil=perfil,
    )


def gerar_carta(vaga: dict, perfil: dict) -> str:
    idioma = _idioma_da_vaga(vaga)
    if idioma == "pt-PT":
        return _carta_pt_pt(vaga, perfil)
    if idioma == "en":
        return _carta_en(vaga, perfil)
    return _carta_pt_br(vaga, perfil)


# ------------------------------------------------- respostas de formulario


def respostas_rapidas(vaga: dict, perfil: dict) -> list[tuple[str, str]]:
    """Pares (pergunta, resposta) para colar nos campos do formulario."""
    em_portugal = vaga.get("regiao_codigo") == "PT"
    pretensao = (
        perfil["pretensao_salarial_eur"] if em_portugal else perfil["pretensao_salarial_brl"]
    )

    respostas = [
        ("Nome completo", perfil["nome"]),
        ("Telefone", perfil["telefone"]),
        ("E-mail", perfil["email"]),
        ("LinkedIn", perfil["linkedin"]),
        ("Cidade / Estado", f"{perfil['cidade_base']} - {perfil['estado_base']}"),
        ("Escolaridade", perfil["escolaridade"]),
        ("Anos de experiência na área", f"{perfil['anos_experiencia']} anos"),
        ("CNH", f"Categoria {perfil['cnh']}"),
        ("Pretensão salarial", pretensao),
        ("Disponibilidade para início", "Imediata"),
        ("Disponibilidade para viagens", "Sim"),
        ("Nível de inglês", perfil["ingles"]),
        (
            "Por que você quer esta vaga?",
            f"Atuo há {perfil['anos_experiencia']} anos com suporte técnico, manutenção de "
            "computadores e redes, que é exatamente o escopo da vaga. Quero seguir "
            "nessa área num time estruturado, onde eu possa contribuir desde o "
            "primeiro dia com atendimento ao usuário e resolução de chamados.",
        ),
        (
            "Resumo profissional (campo curto)",
            perfil["resumo"],
        ),
        (
            "Principais competências",
            "; ".join(perfil["competencias"]),
        ),
    ]
    if em_portugal:
        respostas.append(
            (
                "Autorização para trabalhar na UE",
                "ATENÇÃO - confira e responda você mesmo, não copie. Esta resposta "
                "depende da sua situação documental atual: cidadania, visto de procura "
                "de trabalho, visto CPLP ou nacionalidade por descendência. Responder "
                "errado aqui elimina a candidatura.",
            )
        )
    return respostas


def montar_pacote(vaga: dict, perfil: dict) -> dict:
    """Carta + respostas, pronto para o relatorio e para o arquivo em disco."""
    return {
        "arquivo": nome_arquivo(vaga),
        "idioma": _idioma_da_vaga(vaga),
        "carta": gerar_carta(vaga, perfil),
        "respostas": respostas_rapidas(vaga, perfil),
    }
