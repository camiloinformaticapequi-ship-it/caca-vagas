#!/usr/bin/env python3
"""
Busca diaria de vagas - ponto de entrada.

Uso:
    python buscar_vagas.py                 rodada normal
    python buscar_vagas.py --abrir         abre o relatorio no navegador ao final
    python buscar_vagas.py --sem-email     ignora o envio de e-mail desta vez
    python buscar_vagas.py --so-novas      so mostra o que apareceu hoje
    python buscar_vagas.py --historico     resumo do que ja foi encontrado

So usa a biblioteca padrao do Python: roda sem instalar dependencias.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import smtplib
import sqlite3
import subprocess
import sys
import traceback
import webbrowser
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path

import cartas as mod_cartas
import fontes
import pontuacao
import relatorio as mod_relatorio
import salario as mod_salario

RAIZ = Path(__file__).resolve().parent
DIR_DADOS = RAIZ / "dados"
DIR_RELATORIOS = RAIZ / "relatorios"
DIR_CARTAS = RAIZ / "cartas_geradas"
DIR_LOGS = RAIZ / "logs"
DIR_PUBLICO = RAIZ / "docs"
BANCO = DIR_DADOS / "vagas.db"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass


# ------------------------------------------------------------------- infra


def log(msg: str) -> None:
    carimbo = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linha = f"[{carimbo}] {msg}"
    print(linha, flush=True)
    DIR_LOGS.mkdir(parents=True, exist_ok=True)
    with open(DIR_LOGS / "execucao.log", "a", encoding="utf-8") as f:
        f.write(linha + "\n")


def preparar_pastas() -> None:
    for d in (DIR_DADOS, DIR_RELATORIOS, DIR_CARTAS, DIR_LOGS):
        d.mkdir(parents=True, exist_ok=True)


def escrever_texto(destino: Path, conteudo: str) -> None:
    """
    Grava texto aguentando o limite de 260 caracteres de caminho do Windows.
    O prefixo \\\\?\\ desliga esse limite quando o caminho e absoluto.
    """
    try:
        destino.write_text(conteudo, encoding="utf-8")
    except (OSError, FileNotFoundError):
        if os.name == "nt":
            longo = "\\\\?\\" + str(destino.resolve())
            with open(longo, "w", encoding="utf-8") as f:
                f.write(conteudo)
        else:
            raise


def carregar_config() -> dict:
    caminho = RAIZ / "config.json"
    if not caminho.exists():
        exemplo = RAIZ / "config.exemplo.json"
        if exemplo.exists():
            raise SystemExit(
                "config.json nao encontrado.\n\n"
                "Primeiro uso? Copie o modelo e preencha os seus dados:\n"
                f"    copy \"{exemplo.name}\" \"config.json\"\n\n"
                "Depois abra config.json e preencha nome, telefone, e-mail e LinkedIn."
            )
        raise SystemExit(f"config.json nao encontrado em {RAIZ}")
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def chave_vaga(v: dict) -> str:
    """Identidade estavel da vaga entre execucoes e entre fontes."""
    base = pontuacao.sem_acento(
        f"{v.get('empresa', '')}|{v.get('titulo', '')}|{v.get('cidade', '')}"
    )
    base = re.sub(r"[^a-z0-9|]+", "", base)
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]


# ------------------------------------------------------------------- banco


def abrir_banco() -> sqlite3.Connection:
    con = sqlite3.connect(BANCO)
    con.execute(
        """CREATE TABLE IF NOT EXISTS vagas(
             chave TEXT PRIMARY KEY,
             titulo TEXT, empresa TEXT, cidade TEXT, regiao TEXT,
             modelo TEXT, fonte TEXT, url TEXT,
             nota INTEGER, nivel TEXT,
             publicada_em TEXT,
             vista_primeiro TEXT, vista_ultimo TEXT,
             vezes INTEGER DEFAULT 1,
             status TEXT DEFAULT 'nova',
             anotacao TEXT DEFAULT ''
           )"""
    )
    con.execute(
        """CREATE TABLE IF NOT EXISTS execucoes(
             id INTEGER PRIMARY KEY AUTOINCREMENT,
             quando TEXT, coletadas INTEGER, aprovadas INTEGER,
             novas INTEGER, cartas INTEGER, erros TEXT
           )"""
    )
    con.commit()
    return con


def registrar_vagas(con: sqlite3.Connection, vagas: list[dict]) -> set[str]:
    """Grava/atualiza e devolve as chaves que nunca tinham aparecido."""
    hoje = date.today().isoformat()
    novas: set[str] = set()
    for v in vagas:
        chave = v["chave"]
        linha = con.execute("SELECT vezes FROM vagas WHERE chave=?", (chave,)).fetchone()
        if linha is None:
            novas.add(chave)
            con.execute(
                """INSERT INTO vagas(chave,titulo,empresa,cidade,regiao,modelo,fonte,url,
                                     nota,nivel,publicada_em,vista_primeiro,vista_ultimo,vezes)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,1)""",
                (
                    chave, v.get("titulo"), v.get("empresa"), v.get("cidade"),
                    v.get("regiao_codigo"), v.get("modelo"), v.get("fonte"), v.get("url"),
                    v.get("nota"), v.get("nivel"), v.get("publicada_em"), hoje, hoje,
                ),
            )
        else:
            con.execute(
                "UPDATE vagas SET vista_ultimo=?, vezes=vezes+1, nota=?, nivel=? WHERE chave=?",
                (hoje, v.get("nota"), v.get("nivel"), chave),
            )
    con.commit()
    return novas


def resumo_historico(con: sqlite3.Connection) -> None:
    total = con.execute("SELECT COUNT(*) FROM vagas").fetchone()[0]
    print(f"\nVagas distintas ja encontradas: {total}\n")
    print("Por regiao:")
    for regiao, n in con.execute(
        "SELECT regiao, COUNT(*) FROM vagas GROUP BY regiao ORDER BY COUNT(*) DESC"
    ):
        print(f"  {regiao or '-':<10} {n}")
    print("\nMelhores notas ja vistas:")
    for t, e, nota, url in con.execute(
        "SELECT titulo, empresa, nota, url FROM vagas ORDER BY nota DESC LIMIT 15"
    ):
        print(f"  [{nota:>3}] {t} - {e}")
        print(f"        {url}")
    print("\nUltimas execucoes:")
    for quando, col, apr, nov in con.execute(
        "SELECT quando, coletadas, aprovadas, novas FROM execucoes ORDER BY id DESC LIMIT 10"
    ):
        print(f"  {quando}  coletadas={col:<5} aprovadas={apr:<4} novas={nov}")


# ------------------------------------------------------------------ e-mail


def enviar_email(cfg: dict, caminho_html: Path, vagas: list[dict], novas: int) -> None:
    n = cfg["notificacao"]
    if not n.get("ativo"):
        return
    if str(n.get("remetente", "")).upper().startswith("PREENCHER"):
        log("E-mail ativo no config, mas remetente/senha nao preenchidos. Pulando envio.")
        return

    altas = [v for v in vagas if v["nivel"] == "Alta"]
    linhas = "\n".join(
        f"  [{v['nota']}] {v['titulo']} - {v.get('empresa') or 's/ empresa'}\n"
        f"        {v['regiao_rotulo']}\n        {v['url']}"
        for v in vagas[:20]
    )
    corpo = (
        f"Busca de vagas de {date.today().strftime('%d/%m/%Y')}\n\n"
        f"{len(vagas)} vagas aderentes | {novas} novas hoje | {len(altas)} de aderencia alta\n\n"
        f"TOP 20:\n{linhas}\n\n"
        f"Relatorio completo (abra no navegador):\n{caminho_html}\n"
    )

    msg = EmailMessage()
    msg["Subject"] = (
        f"[Vagas TI] {len(vagas)} vagas - {novas} novas - {len(altas)} alta aderencia"
    )
    msg["From"] = n["remetente"]
    msg["To"] = n["destinatario"]
    msg.set_content(corpo)
    msg.add_attachment(
        caminho_html.read_bytes(),
        maintype="text",
        subtype="html",
        filename=caminho_html.name,
    )

    with smtplib.SMTP(n["smtp_host"], int(n["smtp_porta"]), timeout=60) as s:
        s.starttls()
        s.login(n["remetente"], n["senha_app"])
        s.send_message(msg)
    log(f"E-mail enviado para {n['destinatario']}")


def _copiar_arquivo(origem: Path, destino: Path) -> None:
    """Copia aguentando o limite de 260 caracteres de caminho do Windows."""
    try:
        shutil.copyfile(origem, destino)
    except OSError:
        if os.name != "nt":
            raise
        shutil.copyfile("\\\\?\\" + str(origem.resolve()),
                        "\\\\?\\" + str(destino.resolve()))


def copiar_resultado(cfg: dict, relatorio_do_dia: Path) -> None:
    """
    Copia o resultado do dia para uma pasta fora do projeto - tipicamente
    uma pasta do Google Drive, para abrir o relatorio no celular.

    So o RESULTADO viaja. A pasta dados/ nunca e copiada de proposito: o
    banco SQLite e reescrito a cada rodada, e sincronizacao em nuvem sobre
    banco aberto gera "arquivo em conflito" e corrompe o historico de
    vagas ja vistas - que e justamente o que impede o relatorio de repetir
    as mesmas vagas todo dia.

    Nada e apagado no destino: cartas de dias anteriores ficam onde estao,
    porque podem ser de vagas para as quais voce ja se candidatou.
    """
    conf = cfg.get("copia_resultado") or {}
    if not conf.get("ativa"):
        return

    bruto = (conf.get("pasta") or "").strip()
    if not bruto:
        log("copia_resultado ligada, mas 'pasta' esta vazia - nada copiado")
        return

    destino = Path(os.path.expandvars(bruto)).expanduser()
    # Se nem a pasta acima existe, o Drive esta desconectado ou o caminho
    # mudou. Nao e erro da rodada: a busca em si continua valendo.
    if not destino.parent.exists():
        log(f"Pasta de copia indisponivel ({destino.parent}) - copia adiada")
        return

    try:
        pasta_relatorios = destino / "relatorios"
        pasta_cartas = destino / "cartas"
        pasta_relatorios.mkdir(parents=True, exist_ok=True)
        pasta_cartas.mkdir(parents=True, exist_ok=True)

        copiados = 0
        # Nome fixo: e o arquivo que a pessoa abre todo dia.
        _copiar_arquivo(relatorio_do_dia, destino / "RELATORIO-DE-HOJE.html")
        _copiar_arquivo(relatorio_do_dia, pasta_relatorios / relatorio_do_dia.name)
        copiados += 2

        for carta in sorted(DIR_CARTAS.glob("*.txt")):
            _copiar_arquivo(carta, pasta_cartas / carta.name)
            copiados += 1

        log(f"{copiados} arquivos copiados para {destino}")
    except OSError as e:  # noqa: BLE001
        log(f"Falha ao copiar para {destino}: {type(e).__name__}: {e}")


def _contato_vazado(html: str, perfil: dict) -> list[str]:
    """
    Procura dados de contato no HTML que vai para a internet aberta.

    Compara tambem so os digitos do telefone: "(37) 99976-2806" e
    "37999762806" sao o mesmo numero para quem quiser liga-lo.
    """
    achados = []
    baixo = html.lower()
    for campo in ("telefone", "email", "linkedin"):
        valor = (perfil.get(campo) or "").strip()
        if valor and len(valor) > 5 and valor.lower() in baixo:
            achados.append(f"{campo} ({valor})")

    digitos = re.sub(r"\D", "", perfil.get("telefone") or "")
    if len(digitos) >= 10 and digitos in re.sub(r"\D", "", html):
        achados.append("telefone sem formatacao")
    return achados


def publicar_pagina(cfg, vagas, diagnostico, novas_ids) -> None:
    """
    Grava docs/index.html: a mesma lista de vagas, SEM as cartas.

    O relatorio completo traz telefone, e-mail e LinkedIn dezenas de vezes,
    dentro das cartas que o botao "Copiar carta" usa. Esta pagina e servida
    pelo GitHub Pages na internet aberta, entao sai sem cartas.

    Se mesmo assim sobrar algum dado de contato, a pagina NAO e gravada.
    Ficar sem pagina e melhor do que publicar telefone: o GitHub guarda o
    historico, entao um vazamento desses nao se desfaz apagando o arquivo.
    """
    if not (cfg.get("pagina_publica") or {}).get("ativa"):
        return

    # pacotes vazio = nenhuma carta no HTML e nenhum botao de copiar
    html = mod_relatorio.gerar_html(vagas, {}, diagnostico, cfg, novas_ids)

    vazou = _contato_vazado(html, cfg["perfil"])
    if vazou:
        log("PAGINA PUBLICA NAO GRAVADA - dado de contato encontrado: " + ", ".join(vazou))
        return

    DIR_PUBLICO.mkdir(parents=True, exist_ok=True)
    escrever_texto(DIR_PUBLICO / "index.html", html)
    escrever_texto(DIR_PUBLICO / ".nojekyll", "")
    log(f"Pagina publica gravada em docs/index.html ({len(vagas)} vagas, sem cartas)")


def _achar_git() -> str | None:
    """O git costuma estar no PATH; se nao estiver, procura onde ele se instala."""
    for caminho in ("git",
                    r"C:\Program Files\Git\cmd\git.exe",
                    r"C:\Program Files\Git\ucrt64\bin\git.exe",
                    r"C:\Program Files (x86)\Git\cmd\git.exe"):
        try:
            subprocess.run([caminho, "--version"], capture_output=True, timeout=20, check=True)
            return caminho
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def enviar_pagina_ao_github(cfg) -> None:
    """
    Envia docs/index.html ao GitHub, atualizando a pagina publica do dia.

    Roda depois de publicar_pagina, que ja recusou gravar o arquivo se
    houvesse dado de contato nele. Falha aqui (sem rede, credencial
    expirada, alguem empurrou algo antes) nao derruba a busca: fica o
    aviso no log e a pagina continua com a versao anterior.
    """
    if not (cfg.get("pagina_publica") or {}).get("enviar_ao_github"):
        return
    if not (DIR_PUBLICO / "index.html").exists():
        return

    git = _achar_git()
    if git is None:
        log("git nao encontrado; pagina publica nao enviada")
        return

    def rodar(*args):
        return subprocess.run([git, *args], cwd=str(RAIZ),
                              capture_output=True, text=True, timeout=180)

    try:
        # Sem mudanca nenhuma, nao vale sujar o historico com commit vazio.
        if rodar("diff", "--quiet", "--", "docs").returncode == 0:
            log("Pagina publica sem alteracoes; nada enviado")
            return

        rodar("add", "--", "docs")
        r = rodar("commit", "-m", f"Vagas de {date.today().isoformat()}")
        if r.returncode != 0 and "nothing to commit" not in (r.stdout + r.stderr):
            log(f"Falha ao registrar a pagina: {(r.stderr or r.stdout).strip()[:200]}")
            return

        r = rodar("push", "origin", "HEAD")
        if r.returncode != 0:
            # O remoto andou (outro computador, ou voce mesmo). Rebaseia por
            # cima e tenta de novo; sem isto a tarefa pararia de publicar em
            # silencio a partir do primeiro desencontro.
            rodar("fetch", "origin")
            ramo = (rodar("rev-parse", "--abbrev-ref", "HEAD").stdout or "main").strip()
            if rodar("rebase", f"origin/{ramo}").returncode != 0:
                # ATENCAO: num rebase "ours" e o lado de destino (o remoto) e
                # "theirs" e o commit sendo reaplicado - o inverso do merge.
                # A pagina certa e a que acabou de ser gerada: --theirs.
                rodar("checkout", "--theirs", "--", "docs/index.html")
                rodar("add", "--", "docs")
                if rodar("-c", "core.editor=true", "rebase", "--continue").returncode != 0:
                    rodar("rebase", "--abort")
                    log("Conflito ao publicar a pagina; envio adiado para a proxima rodada")
                    return
            r = rodar("push", "origin", "HEAD")
            if r.returncode != 0:
                log(f"Falha ao enviar a pagina ao GitHub: {(r.stderr or r.stdout).strip()[:200]}")
                return
        log("Pagina publica atualizada no GitHub")
    except subprocess.SubprocessError as e:
        log(f"Falha ao enviar a pagina: {type(e).__name__}: {e}")


# ----------------------------------------------------------------- rodada


def executar(args) -> int:
    preparar_pastas()
    cfg = carregar_config()
    perfil = cfg["perfil"]

    log("=" * 62)
    log(f"Iniciando busca de vagas para {perfil['nome']}")

    brutas = fontes.coletar_tudo(cfg)
    log(f"Coletadas {len(brutas)} vagas brutas de {len(fontes.DIAGNOSTICO)} fontes")

    unicas = pontuacao.remover_duplicadas(brutas)
    log(f"{len(unicas)} vagas apos remover duplicadas")

    aprovadas = pontuacao.filtrar_e_ordenar(unicas, cfg)
    for v in aprovadas:
        v["chave"] = chave_vaga(v)
        v["salario"] = mod_salario.extrair(
            (v.get("descricao") or "") + " " + (v.get("titulo") or ""))
        v["cargo_cat"] = pontuacao.categoria_cargo(v.get("titulo") or "")
        v["cargo_rotulo"] = pontuacao.ROTULO_CARGO.get(v["cargo_cat"], "Outros")
    log(f"{len(aprovadas)} vagas passaram no filtro de aderencia")

    con = abrir_banco()
    novas_ids = registrar_vagas(con, aprovadas)
    log(f"{len(novas_ids)} vagas novas (nunca vistas antes)")

    if args.so_novas:
        aprovadas = [v for v in aprovadas if v["chave"] in novas_ids]
        log(f"Modo --so-novas: mostrando {len(aprovadas)} vagas")

    # ---- cartas de apresentacao
    pacotes: dict[str, dict] = {}
    if cfg["candidatura"]["gerar_cartas"]:
        minimo = cfg["busca"]["nota_minima_para_carta"]
        teto = cfg["candidatura"]["maximo_cartas_por_dia"]
        candidatas = [v for v in aprovadas if v["nota"] >= minimo][:teto]
        for v in candidatas:
            try:
                pacote = mod_cartas.montar_pacote(v, perfil)
                pacotes[v["chave"]] = pacote
                # prefixo curto evita que duas vagas parecidas gravem no mesmo arquivo
                destino = DIR_CARTAS / f"{v['chave'][:6]}_{pacote['arquivo']}"
                texto = pacote["carta"] + "\n\n" + "-" * 60 + "\nRESPOSTAS PRONTAS\n" + "-" * 60 + "\n"
                texto += "\n".join(f"{p}:\n  {r}\n" for p, r in pacote["respostas"])
                texto += f"\n{'-' * 60}\nLINK DA VAGA: {v['url']}\n"
                escrever_texto(destino, texto)
            except Exception as e:  # noqa: BLE001
                log(f"Falha ao gerar carta de '{v['titulo']}': {e}")
        log(f"{len(pacotes)} cartas de apresentacao geradas em cartas_geradas/")

    # ---- relatorio
    html = mod_relatorio.gerar_html(aprovadas, pacotes, fontes.DIAGNOSTICO, cfg, novas_ids)
    nome = f"{date.today().isoformat()}.html"
    caminho = DIR_RELATORIOS / nome
    escrever_texto(caminho, html)
    escrever_texto(DIR_RELATORIOS / "ultimo.html", html)
    log(f"Relatorio salvo em relatorios/{nome}")

    erros = [d for d in fontes.DIAGNOSTICO if d["status"] == "falha"]
    con.execute(
        "INSERT INTO execucoes(quando,coletadas,aprovadas,novas,cartas,erros) VALUES(?,?,?,?,?,?)",
        (
            datetime.now().isoformat(timespec="seconds"),
            len(brutas), len(aprovadas), len(novas_ids), len(pacotes),
            "; ".join(f"{d['fonte']}: {d['detalhe'][:80]}" for d in erros),
        ),
    )
    con.commit()
    con.close()

    if erros:
        log(f"Atencao: {len(erros)} fonte(s) falharam nesta rodada (detalhe no rodape do relatorio)")

    copiar_resultado(cfg, caminho)
    publicar_pagina(cfg, aprovadas, fontes.DIAGNOSTICO, novas_ids)
    enviar_pagina_ao_github(cfg)

    if not args.sem_email:
        try:
            enviar_email(cfg, caminho, aprovadas, len(novas_ids))
        except Exception as e:  # noqa: BLE001
            log(f"Falha ao enviar e-mail: {type(e).__name__}: {e}")

    if args.abrir or cfg["candidatura"].get("abrir_relatorio_ao_final"):
        webbrowser.open(caminho.as_uri())

    log(f"Concluido: {len(aprovadas)} vagas no relatorio, {len(novas_ids)} novas")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Busca diaria de vagas de TI")
    p.add_argument("--abrir", action="store_true", help="abre o relatorio ao final")
    p.add_argument("--sem-email", action="store_true", help="nao envia e-mail nesta rodada")
    p.add_argument("--so-novas", action="store_true", help="mostra apenas vagas novas de hoje")
    p.add_argument("--historico", action="store_true", help="mostra o resumo do historico e sai")
    args = p.parse_args()

    preparar_pastas()
    if args.historico:
        con = abrir_banco()
        resumo_historico(con)
        con.close()
        return 0

    try:
        return executar(args)
    except Exception:  # noqa: BLE001
        log("ERRO FATAL:\n" + traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
