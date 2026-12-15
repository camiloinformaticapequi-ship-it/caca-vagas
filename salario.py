"""
Extracao de salario do texto da vaga.

Portais raramente publicam salario: medindo numa rodada real, 19% das
vagas aprovadas traziam algum valor. Pior, um padrao ingenuo de "R$ X"
confunde salario com vale-refeicao, diaria e ate rodada de investimento
da empresa. Este modulo so aceita um valor quando ha rotulo de salario
perto dele, e recusa quando ha palavra de beneficio.
"""

from __future__ import annotations

import re

_VALOR = re.compile(r"(R\$|€)\s*(\d{1,3}(?:[.\s]\d{3})*(?:,\d{2})?|\d+(?:,\d{2})?)", re.I)

# "Remuneracao:", "Salario 💰:", "Faixa salarial", "Salario CLT (R$ ...)"
_ROTULO = re.compile(
    r"sal[aá]ri|remunera[cç]|vencimento|faixa\s*salarial|pro\s*-?\s*labore|"
    r"\bclt\b|ganhos?\s+de|receba",
    re.I,
)

# Tudo que vem com cifrao numa vaga e NAO e salario.
_BENEFICIO = re.compile(
    r"vale|alimenta[cç]|refei[cç]|cart[aã]o|aux[ií]lio|benef[ií]ci|"
    r"plano\s+de\s+sa[uú]de|odontol|transporte|combust[ií]vel|"
    r"bonifica[cç]|pr[eê]mi|gympass|totalpass|seguro\s+de\s+vida|"
    r"por\s+dia|di[aá]ri[ao]|mensalidade|desconto|"
    r"milh[oõ]es|milh[aã]o|aporte|investimento|faturamento|captou|"
    r"economia|custo|multa|taxa",
    re.I,
)

# Fora dessa faixa nao e salario mensal de suporte tecnico.
_MIN_BRL, _MAX_BRL = 900.0, 60000.0
_MIN_EUR, _MAX_EUR = 500.0, 20000.0


def _numero(txt: str) -> float | None:
    """Converte '3.431,41' e '1848' em float."""
    limpo = txt.replace(" ", "").replace(".", "").replace(",", ".")
    try:
        return float(limpo)
    except ValueError:
        return None


def extrair(texto: str) -> dict | None:
    """
    Devolve {'minimo': float, 'maximo': float, 'moeda': 'R$'|'€',
             'texto': 'R$ 3.622 a R$ 4.128'} ou None.
    """
    if not texto:
        return None

    aceitos: list[tuple[float, str]] = []
    for m in _VALOR.finditer(texto):
        moeda = "€" if "€" in m.group(1) else "R$"
        valor = _numero(m.group(2))
        if valor is None:
            continue

        piso, teto = (_MIN_EUR, _MAX_EUR) if moeda == "€" else (_MIN_BRL, _MAX_BRL)
        if not (piso <= valor <= teto):
            continue

        antes = texto[max(0, m.start() - 70):m.start()]
        # Beneficio perto do valor manda descartar, mesmo com rotulo longe.
        if _BENEFICIO.search(antes[-45:]):
            continue
        # Precisa de rotulo de salario por perto: sem isso, e numero solto.
        if not _ROTULO.search(antes):
            continue
        aceitos.append((valor, moeda))

    if not aceitos:
        return None

    moeda = aceitos[0][1]
    valores = sorted(v for v, mo in aceitos if mo == moeda)
    minimo, maximo = valores[0], valores[-1]

    def fmt(v: float) -> str:
        inteiro = f"{int(round(v)):,}".replace(",", ".")
        return f"{moeda} {inteiro}"

    texto_fmt = fmt(minimo) if minimo == maximo else f"{fmt(minimo)} a {fmt(maximo)}"
    return {"minimo": minimo, "maximo": maximo, "moeda": moeda, "texto": texto_fmt}
