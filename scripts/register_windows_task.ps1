<#
.SYNOPSIS
Windows タスクスケジューラへ3チャンネル対応の毎日自動生成・自動投稿ジョブを登録（または解除）するスクリプト。

.EXAMPLE
powershell -ExecutionPolicy Bypass -File .\scripts\register_windows_task.ps1 -RunTime "17:15" -Channel "all"
powershell -ExecutionPolicy Bypass -File .\scripts\register_windows_task.ps1 -RunTime "17:15" -Channel "money_loopholes"
powershell -ExecutionPolicy Bypass -File .\scripts\register_windows_task.ps1 -Unregister
#>

param(
    [string]$TaskName = "AtlasCast_3Ch_Daily_AutoPublish",
    [string]$RunTime = "17:15",
    [ValidateSet("all", "geo_mystery", "money_loopholes", "extreme_science")]
    [string]$Channel = "all",
    [switch]$Unregister
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$RunnerScript = Join-Path $ProjectRoot "run_pipeline.py"
$LogDir = Join-Path $ProjectRoot "output"

if ($Unregister) {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "[OK] タスク '$TaskName' を解除しました。" -ForegroundColor Green
    } else {
        Write-Host "[Info] タスク '$TaskName' は登録されていません。" -ForegroundColor Yellow
    }
    exit 0
}

if (-not (Test-Path $PythonExe)) {
    throw ".venv の Python が見つかりません: $PythonExe"
}
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir | Out-Null
}

$CmdArgs = "/c `"`"$PythonExe`" `"$RunnerScript`" --channel $Channel --target youtube --advance --wait-and-resume >> `"$LogDir\daily_scheduler.log`" 2>&1`""
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument $CmdArgs -WorkingDirectory $ProjectRoot
$Trigger = New-ScheduledTaskTrigger -Daily -At $RunTime
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 12)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "3-Channel YouTube Shorts Auto-Publishing Pipeline (GeoMystery + Vault & Loophole + Edge of Failure)" -Force | Out-Null

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "[登録完了] Windows タスクスケジューラへ登録しました！" -ForegroundColor Green
Write-Host "タスク名 : $TaskName"
Write-Host "対象Ch   : $Channel"
Write-Host "実行時刻 : 毎日 $RunTime (StartWhenAvailable 有効)"
Write-Host "ログ出力 : $LogDir\daily_scheduler.log"
Write-Host "解除方法 : powershell -ExecutionPolicy Bypass -File .\scripts\register_windows_task.ps1 -Unregister"
Write-Host "============================================================" -ForegroundColor Cyan
