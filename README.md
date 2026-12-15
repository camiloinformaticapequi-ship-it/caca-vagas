# Caça-Vagas — busca diária de vagas de TI

Sistema que roda sozinho todos os dias, varre portais de emprego, pontua cada
vaga contra o currículo do **Camilo de Oliveira Filho** (Técnico em Informática,
11+ anos de suporte técnico) e entrega um relatório pronto, com carta de
apresentação escrita para cada vaga boa.

Foco da busca, nesta ordem:

1. **Vagas remotas** (preferência declarada)
2. **Belo Horizonte, Contagem e Betim** + cidades com deslocamento viável a
   partir de Pequi/MG
3. **Portugal**

---

> **Requisito:** Python 3.10 ou mais novo. Nenhuma biblioteca externa.

## Começando em 3 passos

### 1. Criar o seu `config.json`

O repositório traz `config.exemplo.json` sem dados pessoais. Copie e preencha:

```powershell
copy config.exemplo.json config.json
```

Depois abra `config.json` e preencha pelo menos:

```json
"nome": "Seu Nome Completo",
"telefone": "(00) 00000-0000",
"email": "seu.email@gmail.com",
"linkedin": "https://www.linkedin.com/in/seu-perfil",
```

`config.json` fica fora do Git de propósito — ele guarda dados pessoais e, se
você ativar o e-mail, uma senha de app. Enquanto houver campo por preencher, o
relatório mostra um aviso amarelo no topo e o botão *Copiar carta* avisa antes
de você colar uma carta com dados de exemplo.

### 2. Rodar uma vez para ver funcionando

```powershell
python buscar_vagas.py
```

Leva de 1 a 3 minutos. No final abre o relatório no navegador.

### 3. Deixar automático

```powershell
.\instalar_agendamento.ps1 -Hora 08:00
```

Pronto. Todo dia às 8h o computador busca as vagas sozinho e abre o relatório.
Se o PC estiver desligado no horário, a busca roda assim que você ligar.

Para desativar: `.\instalar_agendamento.ps1 -Remover`

---

## O que você recebe todo dia

**`relatorios/ultimo.html`** — sempre o relatório mais recente. Abre no
navegador, funciona sem internet, e traz:

- Contadores no topo: total, novas hoje, alta aderência, por região
- Filtros com um clique: *Novas hoje*, *Aderência alta*, *BH/Contagem/Betim*,
  *Remotas*, *Portugal*
- Cada vaga com **nota de 0 a 100**, o motivo de cada ponto (✓) e os alertas (⚠)
- Botão **Abrir e candidatar** → vai direto para o anúncio
- Botão **Copiar carta** → copia a carta de apresentação já personalizada
- **Ver kit de candidatura** → carta completa + tabela de respostas prontas
  (pretensão, disponibilidade, "por que esta vaga?", etc.)

**`cartas_geradas/`** — a mesma carta em arquivo `.txt`, uma por vaga.

**`relatorios/AAAA-MM-DD.html`** — o histórico, um arquivo por dia.

---

## Por que o sistema não se candidata sozinho

Você pediu candidatura automática. Eu não construí essa parte, e quero ser
direto sobre o motivo — não é frescura técnica:

**1. O LinkedIn e a Gupy proíbem automação nos termos de uso.** A punição
padrão é restrição permanente da conta. Seria perder exatamente a conta de que
você precisa para conseguir emprego, para economizar alguns cliques.

**2. Candidatura em massa automática é filtrada.** Os sistemas de recrutamento
(ATS) detectam envio robotizado e marcam o perfil. Recrutador que recebe a mesma
carta genérica em cinco vagas da mesma empresa percebe na hora. O efeito prático
é o oposto do que você quer.

**3. Formulário enviado é irreversível.** Candidatura errada, com pretensão
salarial errada ou resposta errada sobre autorização de trabalho, não tem
"desfazer" — e queima você naquela empresa.

**O que o sistema faz no lugar disso** é tirar de você todo o trabalho repetido
e deixar só o clique final:

| Etapa | Quem faz |
|---|---|
| Procurar em 9 portais, todo dia | Sistema |
| Descartar o que não serve | Sistema |
| Pontuar e ordenar por aderência | Sistema |
| Lembrar o que já apareceu antes | Sistema |
| Escrever a carta personalizada | Sistema |
| Preparar as respostas do formulário | Sistema |
| **Revisar e enviar** | **Você** |

Na prática: você abre o relatório, lê as 5 ou 10 melhores, clica em *Copiar
carta*, abre a vaga e cola. São uns 2 minutos por vaga, com uma candidatura
muito melhor do que qualquer robô entregaria.

---

## De onde vêm as vagas

| Fonte | Cobertura |
|---|---|
| **Gupy** | Brasil — principal plataforma corporativa, pega a maioria das vagas de BH/Contagem/Betim |
| **Landing.jobs** | Portugal — tecnologia |
| **Net-Empregos** | Portugal — generalista, o maior do país |
| **Remotive** | Remoto internacional |
| **RemoteOK** | Remoto internacional |
| **Jobicy** | Remoto — categorias de suporte e TI |
| **Himalayas** | Remoto internacional |
| **Arbeitnow** | Europa — inclui remoto na UE |
| **WeWorkRemotely / Jobspresso** | Remoto — suporte e sysadmin |

Todas são APIs e feeds RSS públicos, feitos para acesso automatizado. Nenhuma
exige login, nenhuma é raspada contra os termos de uso.

Se alguma fonte cair num dia, as outras continuam: o rodapé do relatório mostra
exatamente o que respondeu e o que falhou.

---

## Alcance da varredura

Cada rodada consulta 10 fontes e junta cerca de 4.400 anúncios, que viram
~3.200 depois de remover repetidos e ~74 depois da filtragem por perfil.

Fontes que **não** entraram, e por quê:

| Fonte | Motivo |
|---|---|
| Indeed | responde 403 a acesso automatizado |
| Vagas.com | protegido por Cloudflare — não vou contornar |
| Working Nomads | testado: 39 vagas no total, nenhuma de suporte |
| Catho, InfoJobs | sem acesso programático público |

Testei cada uma antes de decidir. Adicionar fonte que não entrega vaga
só acrescenta mais uma coisa para quebrar em silêncio.

## Como a nota é calculada

Começa em zero e soma:

| Critério | Pontos |
|---|---|
| Cargo de suporte no título | +34 |
| Cargo próximo no título (NOC, redes, infra) | +18 |
| Só a descrição cita suporte | +10 |
| Competências em comum (Windows, redes, impressoras…) | +4 cada, até +24 |
| Vaga remota | +16 |
| BH / Contagem / Betim | +16 |
| Cidade com deslocamento viável | +9 |
| Portugal | +11 |
| Nível técnico / júnior / pleno | +8 |
| Pede CNH (você tem B) | +3 |
| Publicada há ≤ 3 dias | +6 |

E subtrai:

| Critério | Pontos |
|---|---|
| Cargo de outra área | −45 |
| Presencial fora da sua região / remoto travado em outro país | −30 |
| Senioridade alta (sênior, coordenador, gerente) | −22 |
| Pede inglês fluente | −9 |
| Exige superior completo | −6 |
| Anúncio com mais de 30 dias | −6 |

**Portão de entrada:** vaga que não menciona nenhum cargo de TI é descartada
antes de pontuar. É o que impede "Técnico de Nutrição" e "Técnico Auxiliar de
Farmácia" de entrarem no relatório só por conterem a palavra *técnico*.

Classificação final: **Alta** ≥ 70 · **Média** 45–69 · **Baixa** abaixo de 45.
Só entra no relatório a partir de 40 (ajustável).

---

## Ajustes que você pode querer fazer

Tudo em `config.json`, sem mexer em código:

**Está vindo pouca vaga** → baixe `nota_minima_para_relatorio` de `40` para `30`.

**Está vindo vaga demais** → suba para `50`.

**Quer ver também vagas presenciais em outros estados** →
`"incluir_fora_da_regiao": true`.

**Quer mais ou menos cartas por dia** → `maximo_cartas_por_dia` (padrão 15).

**Não quer que abra o navegador sozinho** →
`"abrir_relatorio_ao_final": false`.

**Mudou de cidade** → edite `regiao_alvo` e `regiao_vizinha`.

**Quer incluir outro cargo** → adicione em `termos_br` / `termos_en`.

---

## Receber por e-mail

Opcional. Em `config.json`, seção `notificacao`:

```json
"ativo": true,
"remetente": "seu.email@gmail.com",
"senha_app": "abcd efgh ijkl mnop",
"destinatario": "seu.email@gmail.com"
```

Use uma **senha de app** do Gmail, nunca a senha da sua conta. Gere em
<https://myaccount.google.com/apppasswords> (exige verificação em duas etapas
ligada).

---

## Ler o relatório no celular (cópia para o Google Drive)

O programa precisa rodar de um **disco local**. O Google Drive guarda
arquivos, não executa programas, e o Agendador do Windows precisa de um
caminho em disco.

Mas o *resultado* pode viajar. Em `config.json`:

```json
"copia_resultado": {
  "ativa": true,
  "pasta": "G:/Meu Drive/caca-vagas"
}
```

Depois de cada busca, vão para essa pasta:

| Arquivo | O que é |
|---|---|
| `RELATORIO-DE-HOJE.html` | o relatório do dia, sempre com o mesmo nome |
| `relatorios/AAAA-MM-DD.html` | o histórico, um por dia |
| `cartas/` | as cartas de apresentação geradas |

Assim o relatório abre no celular pelo app do Drive.

**A pasta `dados/` nunca é copiada, de propósito.** Ali fica o banco SQLite
que guarda quais vagas você já viu. Sincronização em nuvem sobre um banco
que é reescrito todo dia gera "arquivo em conflito" e corrompe o histórico
— e aí o relatório volta a mostrar as mesmas vagas repetidas. O banco fica
no disco local.

Nada é apagado no destino: cartas de dias anteriores permanecem, porque
podem ser de vagas às quais você já se candidatou.

Se a pasta não existir na hora da busca (Drive desconectado, pen drive
removido), o programa anota no log e segue — a busca do dia não se perde.

## Página pública das vagas (GitHub Pages)

A lista de vagas pode ficar numa página aberta na internet, para abrir de
qualquer lugar sem instalar nada:

**https://camiloinformaticapequi-ship-it.github.io/caca-vagas/**

Em `config.json`:

```json
"pagina_publica": {
  "ativa": true,
  "enviar_ao_github": true
}
```

A cada busca, o programa grava `docs/index.html` e envia ao GitHub. O
GitHub Pages republica sozinho em cerca de um minuto.

### Por que essa página não traz as cartas

O relatório completo embute as cartas de apresentação, e cada uma termina
com telefone, e-mail e LinkedIn. No relatório de um dia qualquer isso dá
**45 repetições de cada dado**.

A página pública sai sem as cartas. E há uma trava: antes de gravar, o
programa procura telefone, e-mail e LinkedIn no HTML; se achar qualquer
um, **não grava a página** e anota o motivo no log.

A comparação do telefone usa só os dígitos, então `(37) 99999-9999`,
`37 99999 9999` e `37999999999` são pegos do mesmo jeito.

Isso é deliberadamente rígido porque o estrago não teria volta: o Git
guarda o histórico, então apagar o arquivo depois não apaga o dado — ele
continua recuperável em qualquer cópia do repositório, e já teria sido
indexado. Ficar um dia sem página é o lado seguro do erro.

As cartas continuam no seu computador e na pasta do Drive.

## Filtros do relatório

No topo da página:

| Filtro | O que faz |
|---|---|
| Campo de busca | procura no cargo, empresa, cidade, modelo e fonte |
| Local | região (BH/Contagem/Betim, remoto, Portugal) ou cidade específica |
| Cargo | suporte, service desk, field service, infraestrutura, técnico |
| Salário | tanto faz, com salário informado, ou a partir de um valor |

Os filtros se combinam: *Local = Belo Horizonte* + *Cargo = Service desk*
mostra só o cruzamento dos dois. "Limpar filtros" volta ao começo.

As opções de Local e Cargo são montadas a partir das vagas daquele dia,
com a contagem ao lado. Não aparece opção sem vaga.

### Sobre o filtro de salário

**A maioria das vagas não publica salário.** Numa rodada real, 6 de 63
(10%). Por isso a página diz isso em cima da lista: filtrar por valor
esconde as outras 57, que podem ser as melhores.

A leitura do salário é deliberadamente rigorosa. Um padrão ingênuo de
`R$ ...` confunde salário com outra coisa — estes três casos são reais,
colhidos numa rodada:

```
Vale Alimentação/Refeição: R$ 1.000,00     <- vale, não salário
no valor de R$50,00 por dia útil            <- benefício diário
nosso segundo aporte, de R$ 22,5 milhões    <- investimento na empresa
```

O extrator só aceita um valor quando há rótulo de salário perto
(`Salário`, `Remuneração`, `CLT`, `faixa salarial`) e nenhuma palavra de
benefício ao lado. Mostrar vale-refeição como salário seria pior do que
não mostrar nada.

## Buscar fora do horário

A busca roda sozinha às 08:00. Para buscar na hora que quiser:

```powershell
cd "$env:USERPROFILE\Documents\caca-vagas"; .\criar_atalho.ps1
```

Isso cria **"Buscar vagas agora"** na Área de Trabalho. Clique duas vezes
e o relatório abre sozinho ao terminar.

### Por que esse botão não fica na página

Uma página da web não consegue iniciar um programa no seu computador. O
navegador bloqueia isso de propósito — se não bloqueasse, qualquer site
que você abrisse poderia rodar coisas na sua máquina. Não é limitação
deste projeto, é uma barreira de segurança do navegador.

Por isso o botão mora na Área de Trabalho.

## Comandos

```powershell
python buscar_vagas.py              # rodada normal
python buscar_vagas.py --so-novas   # só o que apareceu hoje
python buscar_vagas.py --sem-email  # não envia e-mail desta vez
python buscar_vagas.py --historico  # resumo de tudo que já foi encontrado
```

---

## Sobre as vagas de Portugal

O sistema traz as vagas, mas vale saber antes de investir tempo: para trabalhar
em Portugal como cidadão brasileiro é preciso autorização de trabalho na UE —
visto de procura de trabalho, visto CPLP, contrato com patrocínio da empresa ou
nacionalidade por descendência.

Por isso toda vaga de Portugal vem com esse alerta no relatório, e a carta em
português europeu já se oferece para esclarecer a situação documental em vez de
esconder o assunto. Esconder só adia a conversa para a fase de entrevista.

---

## Estrutura dos arquivos

```
config.exemplo.json         modelo sem dados pessoais (vai para o Git)
config.json                 seus dados reais (fica FORA do Git)
buscar_vagas.py             ponto de entrada
fontes.py                   coletores de cada portal
pontuacao.py                regras de aderência e classificação por região
cartas.py                   cartas de apresentação e respostas prontas
relatorio.py                geração do HTML
instalar_agendamento.ps1    agendamento no Windows
publicar_no_github.ps1      publica o projeto no GitHub (privado por padrão)
dados/vagas.db              histórico (SQLite) — é o que evita repetir vaga
relatorios/                 um HTML por dia + ultimo.html
cartas_geradas/             cartas em .txt, uma por vaga
logs/execucao.log           o que aconteceu em cada rodada
```

Só usa a biblioteca padrão do Python 3 — nada para instalar.

### O que nunca vai para o GitHub

O `.gitignore` bloqueia tudo que tem dado pessoal:

| Fica fora do Git | Por quê |
|---|---|
| `config.json` | nome, telefone, e-mail, LinkedIn, senha de app |
| `cartas_geradas/` | cartas com nome completo e telefone |
| `relatorios/` | o perfil e todo o histórico de busca |
| `dados/`, `logs/` | histórico de execução |

Se você mantiver o repositório **privado** e quiser versionar o seu
`config.json` junto, apague essa linha do `.gitignore`. Em repositório
**público**, nunca faça isso: senha de app e telefone em repositório público
são indexados e raspados em questão de horas.

---

## Se algo der errado

**Nenhuma vaga apareceu** → veja o rodapé do relatório: ele lista cada fonte e
se ela respondeu. Se todas falharam, é a internet. Se uma falhou, as outras
cobriram.

**"Python não encontrado"** → instale de <https://www.python.org/downloads/>
marcando *Add python.exe to PATH*.

**A tarefa agendada não rodou** → abra o Agendador de Tarefas do Windows,
procure `CacaVagas-SuporteTI` e veja a coluna *Resultado da última execução*.
O arquivo `logs/execucao.log` também registra toda rodada.
