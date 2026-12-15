<#
    Cria um atalho "Buscar vagas agora" na Area de Trabalho.

    Uma pagina da web nao consegue iniciar um programa no seu computador:
    o navegador bloqueia isso de proposito, senao qualquer site conseguiria
    rodar coisas na sua maquina. Entao o botao de "buscar quando eu quiser"
    mora na Area de Trabalho, nao no relatorio.

        .\criar_atalho.ps1              cria o atalho
        .\criar_atalho.ps1 -Remover     tira o atalho
#>
param([switch]$Remover)

$ErrorActionPreference = "Stop"
$projeto = Split-Path -Parent $MyInvocation.MyCommand.Path
$area    = [Environment]::GetFolderPath("Desktop")
$atalho  = Join-Path $area "Buscar vagas agora.lnk"

if ($Remover) {
    if (Test-Path $atalho) { Remove-Item $atalho -Force; Write-Host "Atalho removido." }
    else { Write-Host "Nao havia atalho na Area de Trabalho." }
    return
}

$destino = Join-Path $projeto "buscar_agora.cmd"
if (-not (Test-Path $destino)) { throw "buscar_agora.cmd nao encontrado em $projeto" }

$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut($atalho)
$lnk.TargetPath       = $destino
$lnk.WorkingDirectory = $projeto
$lnk.Description      = "Busca vagas de TI agora e abre o relatorio"
$lnk.IconLocation     = "$env:SystemRoot\System32\imageres.dll,169"
$lnk.Save()

Write-Host ""
Write-Host "Atalho criado na Area de Trabalho: 'Buscar vagas agora'"
Write-Host "Clique duas vezes nele quando quiser buscar fora do horario de sempre."
