"""
Monta o relatorio diario em HTML.

O arquivo e autossuficiente: abre direto do disco, sem internet, com filtros,
cartas de apresentacao embutidas e botao de copiar.
"""

from __future__ import annotations

import html
import json
from datetime import datetime

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{font:15px/1.55 -apple-system,"Segoe UI",Roboto,sans-serif;background:#eef1f6;color:#172033;padding:28px 18px 60px}
.wrap{max-width:1080px;margin:0 auto}
header{background:linear-gradient(135deg,#143a6b,#1f6fb2);color:#fff;border-radius:16px;padding:26px 30px;margin-bottom:22px}
header h1{font-size:25px;letter-spacing:-.3px;margin-bottom:4px}
header .sub{opacity:.85;font-size:14px}
.stats{display:flex;flex-wrap:wrap;gap:10px;margin-top:20px}
.stat{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.22);border-radius:11px;padding:11px 16px;min-width:116px}
.stat b{display:block;font-size:24px;line-height:1.15}
.stat span{font-size:11.5px;text-transform:uppercase;letter-spacing:.6px;opacity:.9}
.filtros{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:20px}
.filtros button{font:inherit;font-size:13.5px;cursor:pointer;border:1px solid #c3cddd;background:#fff;color:#2b3a52;padding:8px 15px;border-radius:999px;transition:.15s}
.filtros button:hover{border-color:#1f6fb2;color:#143a6b}
.filtros button.on{background:#143a6b;border-color:#143a6b;color:#fff}
.vaga{background:#fff;border:1px solid #dde3ec;border-left:5px solid #94a3b8;border-radius:13px;padding:18px 20px;margin-bottom:13px;box-shadow:0 1px 2px rgba(16,32,64,.05)}
.vaga.Alta{border-left-color:#17893f}
.vaga.Media{border-left-color:#c98406}
.vaga.Baixa{border-left-color:#94a3b8}
.topo{display:flex;justify-content:space-between;gap:16px;align-items:flex-start}
.vaga h3{font-size:17px;line-height:1.3;margin-bottom:5px}
.vaga h3 a{color:#132a4d;text-decoration:none}
.vaga h3 a:hover{text-decoration:underline}
.meta{font-size:13.5px;color:#55637a;margin-bottom:10px}
.meta .emp{font-weight:600;color:#2b3a52}
.nota{flex:none;text-align:center;min-width:62px}
.nota b{display:block;font-size:22px;line-height:1}
.nota span{font-size:10.5px;text-transform:uppercase;letter-spacing:.5px;color:#64748b}
.Alta .nota b{color:#17893f}.Media .nota b{color:#c98406}.Baixa .nota b{color:#64748b}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:11px}
.tag{font-size:11.5px;padding:3px 9px;border-radius:999px;background:#eef2f8;color:#43536e;border:1px solid #dbe3ef}
.tag.reg{background:#e7f1fb;color:#15508c;border-color:#c9e0f6}
.tag.rem{background:#e6f5ec;color:#126634;border-color:#c3e8d2}
.tag.pt{background:#f2ecfb;color:#5a2c96;border-color:#e0d2f5}
.tag.nova{background:#fdf0d8;color:#8a5a06;border-color:#f6ddab}
.linha{font-size:13.5px;margin:4px 0;padding-left:19px;position:relative}
.linha:before{position:absolute;left:0;top:0}
.ok:before{content:"\\2713";color:#17893f;font-weight:700}
.al:before{content:"\\26A0";color:#c0392b}
.al{color:#8c2f22}
.acoes{display:flex;flex-wrap:wrap;gap:8px;margin-top:13px;padding-top:13px;border-top:1px solid #eef1f6}
.acoes a,.acoes button{font:inherit;font-size:13px;cursor:pointer;text-decoration:none;border-radius:8px;padding:7px 14px;border:1px solid #c3cddd;background:#fff;color:#2b3a52;transition:.15s}
.acoes a.prim{background:#143a6b;border-color:#143a6b;color:#fff}
.acoes a:hover,.acoes button:hover{border-color:#1f6fb2}
.acoes a.prim:hover{background:#1f6fb2}
details.kit{margin-top:12px}
details.kit summary{cursor:pointer;font-size:13px;color:#15508c;font-weight:600}
details.kit pre{white-space:pre-wrap;background:#f7f9fc;border:1px solid #e3e9f2;border-radius:9px;padding:13px;font:12.5px/1.5 ui-monospace,Consolas,monospace;margin-top:9px;max-height:340px;overflow:auto}
table.resp{width:100%;border-collapse:collapse;margin-top:9px;font-size:13px}
table.resp td{border:1px solid #e3e9f2;padding:7px 10px;vertical-align:top}
table.resp td:first-child{width:210px;font-weight:600;background:#f7f9fc;color:#43536e}
h2.sec{font-size:15px;text-transform:uppercase;letter-spacing:.7px;color:#55637a;margin:26px 0 12px;padding-bottom:7px;border-bottom:2px solid #dde3ec}
.vazio{background:#fff;border:1px dashed #c3cddd;border-radius:13px;padding:34px;text-align:center;color:#55637a}
footer{margin-top:34px;padding-top:18px;border-top:1px solid #dde3ec;font-size:12.5px;color:#64748b}
footer table{border-collapse:collapse;margin-top:9px}
footer td{padding:3px 13px 3px 0}
.falha{color:#b03a2e}
.aviso{background:#fff8e6;border:1px solid #f3dfae;border-left:4px solid #d79a1e;border-radius:10px;padding:14px 17px;margin-bottom:20px;font-size:13.5px;color:#6b4e0d}
#toast{position:fixed;bottom:26px;left:50%;transform:translateX(-50%) translateY(90px);background:#143a6b;color:#fff;padding:11px 22px;border-radius:999px;font-size:13.5px;transition:.25s;pointer-events:none;opacity:0}
#toast.on{transform:translateX(-50%) translateY(0);opacity:1}
@media print{.filtros,.acoes,#toast{display:none}body{background:#fff}}
"""

JS = """
const cartas = __CARTAS__;
const faltaDados = __FALTA__;
function filtrar(f, botao){
  document.querySelectorAll('.filtros button').forEach(b=>b.classList.remove('on'));
  botao.classList.add('on');
  document.querySelectorAll('.vaga').forEach(el=>{
    el.style.display = (f==='todas' || (el.dataset.f||'').split(' ').includes(f)) ? '' : 'none';
  });
  document.querySelectorAll('h2.sec').forEach(h=>{
    let n=h.nextElementSibling, vis=false;
    while(n && n.classList.contains('vaga')){ if(n.style.display!=='none') vis=true; n=n.nextElementSibling; }
    h.style.display = vis ? '' : 'none';
  });
}
function copiar(id){
  const t = cartas[id];
  if(!t) return;
  navigator.clipboard.writeText(t).then(()=>aviso(faltaDados
      ? 'ATENCAO: carta copiada AINDA COM dados de exemplo - preencha e-mail e LinkedIn no config.json antes de enviar'
      : 'Carta copiada - cole no formulario ou no e-mail'),
    ()=>aviso('Nao consegui copiar. Abra "Ver kit" e copie a mao.'));
}
function aviso(msg){
  const t=document.getElementById('toast');
  t.textContent=msg; t.classList.add('on');
  clearTimeout(window.__tt); window.__tt=setTimeout(()=>t.classList.remove('on'),2600);
}
"""

RODAPE_REGIAO = {
    "ALVO": ("reg", "Regiao BH/Contagem/Betim"),
    "VIZINHA": ("reg", "Deslocamento viavel"),
    "REMOTO": ("rem", "Remoto"),
    "PT": ("pt", "Portugal"),
    "GLOBAL": ("", "Global"),
    "BR_OUTRO": ("", "Outra regiao"),
    "FORA": ("", "Restrito a outro pais"),
}

SECOES = [
    ("ALVO", "Regiao de BH, Contagem e Betim"),
    ("VIZINHA", "Cidades com deslocamento viavel"),
    ("REMOTO", "Vagas remotas"),
    ("PT", "Portugal"),
    ("GLOBAL", "Outras"),
    ("BR_OUTRO", "Outras"),
    ("FORA", "Outras"),
]


def _e(s) -> str:
    return html.escape(str(s or ""))


def gerar_html(vagas: list[dict], pacotes: dict, diagnostico: list[dict], cfg: dict,
               novas_ids: set[str]) -> str:
    agora = datetime.now()
    total = len(vagas)
    altas = sum(1 for v in vagas if v["nivel"] == "Alta")
    regiao = sum(1 for v in vagas if v["regiao_codigo"] in ("ALVO", "VIZINHA"))
    remotas = sum(1 for v in vagas if v["regiao_codigo"] == "REMOTO")
    portugal = sum(1 for v in vagas if v["regiao_codigo"] == "PT")
    novas = sum(1 for v in vagas if v["chave"] in novas_ids)

    partes: list[str] = []
    cartas_js: dict[str, str] = {}

    # agrupa por secao preservando a ordem de SECOES
    usadas: set[str] = set()
    for codigo, titulo_secao in SECOES:
        if titulo_secao in usadas and codigo in ("BR_OUTRO", "FORA"):
            pass
        grupo = [v for v in vagas if v["regiao_codigo"] == codigo]
        if not grupo:
            continue
        if titulo_secao not in usadas:
            partes.append(f'<h2 class="sec">{_e(titulo_secao)} ({len(grupo)})</h2>')
            usadas.add(titulo_secao)
        for v in grupo:
            chave = v["chave"]
            pacote = pacotes.get(chave)
            if pacote:
                cartas_js[chave] = pacote["carta"]

            filtros = ["todas", v["nivel"].lower(), codigo.lower()]
            if chave in novas_ids:
                filtros.append("novas")

            classe_tag, rotulo_tag = RODAPE_REGIAO.get(codigo, ("", codigo))
            tags = [f'<span class="tag {classe_tag}">{_e(rotulo_tag)}</span>']
            if v.get("modelo"):
                tags.append(f'<span class="tag">{_e(v["modelo"].capitalize())}</span>')
            if chave in novas_ids:
                tags.append('<span class="tag nova">Nova hoje</span>')
            if v.get("dias_publicada") is not None:
                tags.append(f'<span class="tag">Publicada ha {v["dias_publicada"]}d</span>')
            tags.append(f'<span class="tag">Fonte: {_e(v["fonte"])}</span>')

            linhas = [f'<div class="linha ok">{_e(m)}</div>' for m in v["motivos"][:5]]
            linhas += [f'<div class="linha al">{_e(a)}</div>' for a in v["alertas"][:4]]

            kit = ""
            if pacote:
                tabela = "".join(
                    f"<tr><td>{_e(p)}</td><td>{_e(r)}</td></tr>" for p, r in pacote["respostas"]
                )
                kit = (
                    '<details class="kit"><summary>Ver kit de candidatura '
                    f'(carta + respostas prontas - {_e(pacote["idioma"])})</summary>'
                    f'<pre>{_e(pacote["carta"])}</pre>'
                    f'<table class="resp">{tabela}</table></details>'
                )

            botao_copiar = (
                f'<button onclick="copiar(\'{_e(chave)}\')">Copiar carta</button>' if pacote else ""
            )

            partes.append(f"""
<article class="vaga {v['nivel']}" data-f="{' '.join(filtros)}">
  <div class="topo">
    <div>
      <h3><a href="{_e(v['url'])}" target="_blank" rel="noopener">{_e(v['titulo'])}</a></h3>
      <div class="meta"><span class="emp">{_e(v.get('empresa') or 'Empresa nao informada')}</span>
        &middot; {_e(v['regiao_rotulo'])}</div>
    </div>
    <div class="nota"><b>{v['nota']}</b><span>{_e(v['nivel'])}</span></div>
  </div>
  <div class="tags">{''.join(tags)}</div>
  {''.join(linhas)}
  <div class="acoes">
    <a class="prim" href="{_e(v['url'])}" target="_blank" rel="noopener">Abrir e candidatar</a>
    {botao_copiar}
  </div>
  {kit}
</article>""")

    corpo = "".join(partes) or (
        '<div class="vazio"><b>Nenhuma vaga passou no filtro hoje.</b><br>'
        "Isso acontece. O sistema roda de novo amanha. Se acontecer varios dias "
        "seguidos, baixe a <code>nota_minima_para_relatorio</code> no config.json.</div>"
    )

    diag = "".join(
        f'<tr><td>{_e(d["fonte"])}</td>'
        f'<td class="{"falha" if d["status"] == "falha" else ""}">{_e(d["status"])}</td>'
        f'<td>{_e(d["detalhe"])}</td></tr>'
        for d in diagnostico
    )

    perfil = cfg["perfil"]
    pendencias = [
        campo
        for campo in ("email", "linkedin")
        if str(perfil.get(campo, "")).upper().startswith("PREENCHER")
    ]
    aviso = ""
    if pendencias:
        aviso = (
            '<div class="aviso"><b>Falta preencher no config.json:</b> '
            + ", ".join(pendencias)
            + ". Enquanto isso, as cartas saem com esse texto no lugar dos seus dados.</div>"
        )

    js = JS.replace("__CARTAS__", json.dumps(cartas_js, ensure_ascii=False))
    js = js.replace("__FALTA__", "true" if pendencias else "false")

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vagas para {_e(perfil['nome'])} - {agora.strftime('%d/%m/%Y')}</title>
<style>{CSS}</style></head><body><div class="wrap">
<header>
  <h1>Vagas de TI &mdash; {_e(perfil['nome'])}</h1>
  <div class="sub">Busca automatica de {agora.strftime('%d/%m/%Y as %H:%M')} &middot;
    Suporte tecnico &middot; BH/Contagem/Betim, remoto e Portugal</div>
  <div class="stats">
    <div class="stat"><b>{total}</b><span>Vagas</span></div>
    <div class="stat"><b>{novas}</b><span>Novas hoje</span></div>
    <div class="stat"><b>{altas}</b><span>Aderencia alta</span></div>
    <div class="stat"><b>{regiao}</b><span>Na sua regiao</span></div>
    <div class="stat"><b>{remotas}</b><span>Remotas</span></div>
    <div class="stat"><b>{portugal}</b><span>Portugal</span></div>
  </div>
</header>
{aviso}
<div class="filtros">
  <button class="on" onclick="filtrar('todas',this)">Todas ({total})</button>
  <button onclick="filtrar('novas',this)">Novas hoje ({novas})</button>
  <button onclick="filtrar('alta',this)">Aderencia alta ({altas})</button>
  <button onclick="filtrar('alvo',this)">BH/Contagem/Betim</button>
  <button onclick="filtrar('remoto',this)">Remotas ({remotas})</button>
  <button onclick="filtrar('pt',this)">Portugal ({portugal})</button>
</div>
{corpo}
<footer>
  <b>Fontes consultadas nesta rodada</b>
  <table>{diag}</table>
  <p style="margin-top:12px">Relatorio gerado automaticamente. As cartas sao rascunhos
  personalizados: revise antes de enviar. O envio da candidatura e sempre feito por voce
  &mdash; o motivo esta no README, secao &ldquo;Por que o sistema nao se candidata sozinho&rdquo;.</p>
</footer>
</div><div id="toast"></div><script>{js}</script></body></html>"""
