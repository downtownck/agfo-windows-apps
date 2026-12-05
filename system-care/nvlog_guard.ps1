param([int]$ThresholdMBh = 500, [int]$Seconds = 60)
# AGFO System Care - NVIDIA nvlog yazma bekcisi. SYSTEM zamanlanmis gorevi olarak calisir (care_tasks.ps1 nvlog-guard-on kurar).
# NVDisplay.Container.exe yazma hizini olcer; esik asilirsa _nvtopps eklentisini devre disi birakir (DisableLoad=1),
# servisi yeniden baslatir ve nvlog.nvlgstg dosyasini siler. Surucu yeniden kurulup ayar silinirse yeniden uygular.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Svc = 'NVDisplay.ContainerLocalSystem'
$Key = 'HKLM:\SYSTEM\CurrentControlSet\Services\NVDisplay.ContainerLocalSystem\Parameters\LocalSystem\_nvtopps'
$Nct = Join-Path $env:ProgramData 'NVIDIA Corporation\nvtopps\nct'
$Dir = Split-Path -Parent $PSCommandPath
$Log = Join-Path $Dir 'guard.log'
$Flag = Join-Path $Dir 'blocked.flag'

function W($o) {
 $o['t'] = (Get-Date).ToString('yyyy-MM-dd HH:mm')
 $o['th'] = $ThresholdMBh
 try {
  Add-Content -LiteralPath $Log -Value ($o | ConvertTo-Json -Compress) -Encoding UTF8
  $l = @(Get-Content -LiteralPath $Log -Encoding UTF8)
  if ($l.Count -gt 500) { Set-Content -LiteralPath $Log -Value $l[-400..-1] -Encoding UTF8 }
 } catch {}
}
function Sample {
 $h = @{}
 foreach ($p in @(Get-CimInstance Win32_Process -Filter "Name='NVDisplay.Container.exe'" -ErrorAction SilentlyContinue)) {
  if ($null -ne $p.WriteTransferCount) { $h[[int]$p.ProcessId] = [double]$p.WriteTransferCount }
 }
 if (-not $h.Count) {
  foreach ($p in @(Get-CimInstance Win32_PerfRawData_PerfProc_Process -Filter "Name LIKE 'NVDisplay.Container%'" -ErrorAction SilentlyContinue)) {
   $h[[int]$p.IDProcess] = [double]$p.IOWriteBytesPersec
  }
 }
 return $h
}
function Rate([int]$sec) {
 $a = Sample; if (-not $a.Count) { return $null }
 Start-Sleep -Seconds $sec
 $b = Sample; $d = 0.0; $m = 0
 foreach ($k in $a.Keys) { if ($b.ContainsKey($k) -and $b[$k] -ge $a[$k]) { $d += $b[$k] - $a[$k]; $m++ } }
 if (-not $m) { return $null }
 return [math]::Round($d / 1MB * 3600 / $sec, 1)
}
function Blocked { try { return ([int](Get-ItemProperty -LiteralPath $Key -Name DisableLoad -ErrorAction Stop).DisableLoad -eq 1) } catch { return $false } }
function Block { New-Item -Path $Key -Force | Out-Null; New-ItemProperty -LiteralPath $Key -Name DisableLoad -PropertyType DWord -Value 1 -Force | Out-Null }
function RestartSvc {
 Stop-Service -Name $Svc -Force -ErrorAction Stop
 Get-ChildItem -LiteralPath $Nct -Filter 'nvlog.nvlgstg*' -File -Force -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
 Start-Service -Name $Svc -ErrorAction Stop
}

try {
 if (-not (Get-Service -Name $Svc -ErrorAction SilentlyContinue)) { W ([ordered]@{ev = 'no-service'}); exit 0 }
 $r = Rate ([math]::Max(10, [math]::Min(300, $Seconds)))
 $b = Blocked
 if ($null -ne $r -and $r -ge $ThresholdMBh) {
  if (-not $b) {
   $ev = $(if (Test-Path -LiteralPath $Flag) { 'reapply' } else { 'block' })
   Block; RestartSvc
   Set-Content -LiteralPath $Flag -Value '1' -Encoding ASCII
   W ([ordered]@{ev = $ev; mbh = $r})
  } else {
   RestartSvc
   W ([ordered]@{ev = 'restart'; mbh = $r; msg = 'engel acik ama yazma suruyor'})
  }
 } else {
  W ([ordered]@{ev = 'measure'; mbh = $r; blocked = $b})
 }
} catch {
 W ([ordered]@{ev = 'error'; msg = $_.Exception.Message})
 exit 1
}
exit 0
