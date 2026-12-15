<#
    Publica este projeto no GitHub, em repositorio PRIVADO por padrao.

    Uso:
        .\publicar_no_github.ps1 -Email "seu.email@gmail.com" -Nome "Seu Nome"
        .\publicar_no_github.ps1 -Email "..." -Nome "..." -Publico
        .\publicar_no_github.ps1 -Email "..." -Nome "..." -Repo "outro-nome"

    O script verifica o que falta, instala git e GitHub CLI se precisar, e
    conduz o login. O login no GitHub e feito por voce, no navegador - o
    script nao tem e nao pede a sua senha.
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Email,
    [Parameter(Mandatory = $true)][string]$Nome,
    [string]$Repo = "caca-vagas",
    [switch]$Publico
)

$ErrorActionPreference = "Stop"
$Pasta = $PSScriptRoot

function Passo($t) { Write-Host "`n>> $t" -ForegroundColor Cyan }
function Ok($t)    { Write-Host "   $t" -ForegroundColor Green }
function Aviso($t) { Write-Host "   $t" -ForegroundColor Yellow }
function Erro($t)  { Write-Host "   $t" -ForegroundColor Red }

function Atualizar-Path {
    # Depois de um winget install, o PATH da sessao atual ainda esta velho.
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [Environment]::GetEnvironmentVariable("Path", "User")
}

function Tem-Comando($nome) {
    return [bool](Get-Command $nome -ErrorAction SilentlyContinue)
}

Write-Host ""
Write-Host "=== Publicar no GitHub (repositorio privado) ===" -ForegroundColor Cyan
Write-Host "Pasta: $Pasta"

# ----------------------------------------------- 0. pasta temporaria?
if ($Pasta -match "scratch-workspaces|AppData\\Local\\Temp") {
    Erro "Esta pasta parece ser temporaria e sera apagada."
    Erro "Mova o projeto para um lugar definitivo (ex.: Documentos) e rode de la."
    exit 1
}

# ----------------------------------------------- 1. git e gh
Passo "Verificando git e GitHub CLI"

foreach ($f in @(@{cmd = "git"; id = "Git.Git"}, @{cmd = "gh"; id = "GitHub.cli"})) {
    if (Tem-Comando $f.cmd) {
        Ok "$($f.cmd) ja instalado"
        continue
    }
    if (-not (Tem-Comando "winget")) {
        Erro "$($f.cmd) nao esta instalado e o winget nao esta disponivel."
        Erro "Instale manualmente: https://git-scm.com/download/win e https://cli.github.com/"
        exit 1
    }
    Aviso "$($f.cmd) nao encontrado. Instalando com winget..."
    winget install --id $f.id --accept-package-agreements --accept-source-agreements --silent
    Atualizar-Path
    if (-not (Tem-Comando $f.cmd)) {
        Erro "Instalei $($f.cmd), mas ele ainda nao esta no PATH desta janela."
        Erro "Feche este terminal, abra outro e rode este script de novo."
        exit 1
    }
    Ok "$($f.cmd) instalado"
}

# ----------------------------------------------- 2. identidade do git
Passo "Configurando a identidade dos commits"
git config --global user.name $Nome
git config --global user.email $Email
Ok "$Nome <$Email>"
Aviso "Esse e-mail fica visivel no historico de commits."
Aviso "Para esconde-lo, ative o e-mail privado em github.com/settings/emails"
Aviso "e use o endereco ...@users.noreply.github.com no lugar."

# ----------------------------------------------- 3. login
Passo "Verificando o login no GitHub"
$logado = $false
try {
    gh auth status 2>&1 | Out-Null
    $logado = ($LASTEXITCODE -eq 0)
} catch {
    $logado = $false
}

if ($logado) {
    Ok "Ja existe uma sessao do GitHub CLI nesta maquina."
    Aviso "Confirme abaixo se a conta e a correta ($Email):"
    gh auth status
} else {
    Aviso "Voce nao esta logado. Vou abrir o login agora."
    Aviso "Escolha: GitHub.com -> HTTPS -> Login with a web browser."
    Aviso "Entre com a conta $Email."
    gh auth login
    if ($LASTEXITCODE -ne 0) {
        Erro "Login nao concluido. Rode o script de novo depois de entrar."
        exit 1
    }
    Ok "Login concluido"
}

# ----------------------------------------------- 4. repositorio local
Passo "Preparando o repositorio local"
Set-Location $Pasta

if (-not (Test-Path (Join-Path $Pasta ".gitignore"))) {
    Erro ".gitignore nao encontrado. Sem ele, dados pessoais iriam para o GitHub."
    exit 1
}

if (-not (Test-Path (Join-Path $Pasta ".git"))) {
    git init -b main | Out-Null
    Ok "Repositorio iniciado"
} else {
    Ok "Repositorio ja existia"
}

git add .

# Conferencia de seguranca: config.json nunca pode entrar
$naFila = git diff --cached --name-only
if ($naFila -contains "config.json") {
    Erro "PARE: config.json entrou na lista de arquivos a enviar."
    Erro "Ele tem telefone, e-mail e possivelmente senha de app."
    Erro "Verifique o .gitignore antes de continuar."
    exit 1
}

Write-Host ""
Write-Host "   Arquivos que serao enviados:" -ForegroundColor White
$naFila | ForEach-Object { Write-Host "     $_" }
Write-Host ""

if ($naFila) {
    git commit -m "Sistema de busca diaria de vagas de TI" | Out-Null
    Ok "Commit criado"
} else {
    Ok "Nada novo para registrar - o commit ja existia"
}

# ----------------------------------------------- 5. criar e enviar
$visibilidade = if ($Publico) { "--public" } else { "--private" }
Passo "Criando o repositorio no GitHub ($($visibilidade.TrimStart('-')))"

gh repo create $Repo $visibilidade --source . --remote origin --push
if ($LASTEXITCODE -ne 0) {
    Erro "Nao consegui criar o repositorio."
    Erro "Se ja existe um com esse nome, rode de novo com -Repo 'outro-nome'."
    exit 1
}

Write-Host ""
Ok "Publicado."
$usuario = (gh api user --jq .login)
Write-Host "   https://github.com/$usuario/$Repo" -ForegroundColor Green
Write-Host ""
Write-Host "   Para enviar alteracoes depois:" -ForegroundColor Cyan
Write-Host "     git add .; git commit -m 'o que mudou'; git push"
Write-Host ""
