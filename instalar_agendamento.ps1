<#
    Agenda a busca de vagas para rodar todos os dias no Windows.

    Uso:
        .\instalar_agendamento.ps1                 agenda para as 08:00
        .\instalar_agendamento.ps1 -Hora 07:30     agenda para outro horario
        .\instalar_agendamento.ps1 -Testar         roda uma vez agora, sem agendar
        .\instalar_agendamento.ps1 -Remover        remove o agendamento

    Nao precisa de administrador: a tarefa e criada no seu proprio usuario.
#>

[CmdletBinding()]
param(
    [string]$Hora = "08:00",
    [switch]$Remover,
    [switch]$Testar
)

$ErrorActionPreference = "Stop"
$NomeTarefa = "CacaVagas-SuporteTI"
$Pasta = $PSScriptRoot
$Script = Join-Path $Pasta "buscar_vagas.py"

function Escrever($texto, $cor = "White") { Write-Host $texto -ForegroundColor $cor }

Escrever ""
Escrever "=== Busca diaria de vagas - agendamento ===" "Cyan"
Escrever "Pasta do projeto: $Pasta"
Escrever ""

# ---------------------------------------------------------------- remover
if ($Remover) {
    $existe = Get-ScheduledTask -TaskName $NomeTarefa -ErrorAction SilentlyContinue
    if ($existe) {
        Unregister-ScheduledTask -TaskName $NomeTarefa -Confirm:$false
        Escrever "Agendamento removido. A busca nao roda mais sozinha." "Yellow"
    } else {
        Escrever "Nao havia agendamento para remover." "Yellow"
    }
    return
}

# ------------------------------------------------------- localizar o Python
$python = $null
foreach ($candidato in @("pythonw.exe", "python.exe")) {
    $achado = Get-Command $candidato -ErrorAction SilentlyContinue
    if ($achado) { $python = $achado.Source; break }
}
if (-not $python) {
    Escrever "Python nao encontrado no PATH." "Red"
    Escrever "Instale em https://www.python.org/downloads/ marcando 'Add python.exe to PATH'." "Red"
    exit 1
}
Escrever "Python encontrado: $python"

if (-not (Test-Path $Script)) {
    Escrever "buscar_vagas.py nao encontrado em $Pasta" "Red"
    exit 1
}

# ------------------------------------------------------------------ testar
if ($Testar) {
    Escrever "Rodando uma busca agora (pode levar 1 a 3 minutos)..." "Cyan"
    $exe = $python -replace "pythonw\.exe$", "python.exe"
    & $exe $Script
    Escrever ""
    Escrever "Pronto. O relatorio esta em: $(Join-Path $Pasta 'relatorios\ultimo.html')" "Green"
    return
}

# ------------------------------------------------------------------ validar
try {
    $alvo = [datetime]::ParseExact($Hora, "HH:mm", $null)
} catch {
    Escrever "Horario invalido: '$Hora'. Use o formato HH:mm, por exemplo 08:00." "Red"
    exit 1
}

# ------------------------------------------------------------------ agendar
$acao = New-ScheduledTaskAction -Execute $python `
                                -Argument "`"$Script`"" `
                                -WorkingDirectory $Pasta

$gatilho = New-ScheduledTaskTrigger -Daily -At $alvo

# StartWhenAvailable: se o computador estiver desligado no horario, roda assim
# que ligar. Sem isso, um dia desligado e um dia sem busca.
$opcoes = New-ScheduledTaskSettingsSet -StartWhenAvailable `
                                       -DontStopIfGoingOnBatteries `
                                       -AllowStartIfOnBatteries `
                                       -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
                                       -MultipleInstances IgnoreNew

$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

if (Get-ScheduledTask -TaskName $NomeTarefa -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $NomeTarefa -Confirm:$false
    Escrever "Agendamento anterior substituido."
}

Register-ScheduledTask -TaskName $NomeTarefa `
                       -Action $acao `
                       -Trigger $gatilho `
                       -Settings $opcoes `
                       -Principal $principal `
                       -Description "Busca diaria de vagas de suporte tecnico em TI (BH/Contagem/Betim, remoto e Portugal)" | Out-Null

Escrever ""
Escrever "Agendado com sucesso." "Green"
Escrever "  Tarefa:   $NomeTarefa"
Escrever "  Horario:  todos os dias as $Hora"
Escrever "  Relatorio: $(Join-Path $Pasta 'relatorios\ultimo.html')"
Escrever ""
Escrever "Para rodar agora mesmo sem esperar:" "Cyan"
Escrever "  Start-ScheduledTask -TaskName $NomeTarefa"
Escrever ""
Escrever "Para desativar depois:" "Cyan"
Escrever "  .\instalar_agendamento.ps1 -Remover"
Escrever ""
