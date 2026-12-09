[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1, 99)][int]$Week,
    [Parameter(Mandatory)][datetimeoffset[]]$At,
    [string]$PythonExecutable = ".venv\Scripts\python.exe",
    [string]$EnvFile = ".env"
)

$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pythonPath = if ([IO.Path]::IsPathRooted($PythonExecutable)) { $PythonExecutable }
    else { Join-Path $repo $PythonExecutable }
$python = (Resolve-Path -LiteralPath $pythonPath).Path
if ($At.Count -lt 1 -or $At.Count -gt 6 -or @($At | Where-Object { $_ -le [DateTimeOffset]::UtcNow }).Count) {
    throw "Provide one to six future observation times with explicit UTC offsets."
}

$name = "War Room live evidence week $Week"
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
    throw "A task for this week already exists. Inspect it in Task Scheduler before replacing it."
}
$triggers = @($At | ForEach-Object { New-ScheduledTaskTrigger -Once -At $_.LocalDateTime })
$source = Join-Path $repo "src"
$config = (Resolve-Path -LiteralPath $EnvFile).Path
$arguments = '-c "import sys; sys.path.insert(0, sys.argv[1]); from fantasy_football.live_evidence_capture import main; raise SystemExit(main(sys.argv[2:]))" "{0}" --week {1} --env-file "{2}"' -f $source, $Week, $config
$action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $repo -Argument $arguments
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive
$settings = New-ScheduledTaskSettingsSet -WakeToRun -RunOnlyIfNetworkAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Principal $principal -Settings $settings | Out-Null
Write-Host "Registered $($triggers.Count) one-time captures for week $Week."
