# AGFO System Care - Microsoft Store (MSIX) paketi. Hazir calisma ortamindan (build_runtime.py ciktisi) imzasiz .msix uretir;
# Store gonderiminde imzayi Microsoft yapar. Kimlik degerleri Partner Center > Urun yonetimi > Urun kimligi sayfasindan alinir.
param(
  [Parameter(Mandatory=$true)][string]$Source,            # dist-rt\AGFO System Care
  [Parameter(Mandatory=$true)][string]$Version,           # 4.8.0 -> 4.8.0.0
  [Parameter(Mandatory=$true)][string]$Out,               # AGFO-System-Care-v4.8.0-Store.msix
  [string]$IdentityName = 'AGFO.SystemCare.Test',
  [string]$Publisher = 'CN=AGFO-Test',
  [string]$PublisherDisplayName = 'AGFO'
)
$ErrorActionPreference = 'Stop'
if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw "Surum X.Y.Z olmali: $Version" }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$work = Join-Path ([IO.Path]::GetTempPath()) ('agfo-msix-' + [guid]::NewGuid().ToString('N'))
Copy-Item -Recurse -Path $Source -Destination $work
Get-ChildItem $work -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force
$scRoot = Resolve-Path (Join-Path $here '..\..')
python (Join-Path $here 'make_assets.py') $scRoot (Join-Path $work 'assets\store') | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Logolar uretilemedi' }
$sec = [Security.SecurityElement]
$m = Get-Content (Join-Path $here 'AppxManifest.xml.in') -Raw -Encoding UTF8
$m = $m.Replace('{{IDENTITY_NAME}}', $sec::Escape($IdentityName)).Replace('{{PUBLISHER}}', $sec::Escape($Publisher))
$m = $m.Replace('{{PUBLISHER_DISPLAY_NAME}}', $sec::Escape($PublisherDisplayName)).Replace('{{VERSION}}', "$Version.0")
[IO.File]::WriteAllText((Join-Path $work 'AppxManifest.xml'), $m, [Text.UTF8Encoding]::new($false))
[xml](Get-Content (Join-Path $work 'AppxManifest.xml') -Raw) | Out-Null       # gecerli XML mi
$mk = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin" -Recurse -Filter makeappx.exe -ErrorAction SilentlyContinue |
      Where-Object { $_.FullName -match '\\x64\\' } | Sort-Object FullName -Descending | Select-Object -First 1
if (-not $mk) { throw 'makeappx.exe bulunamadi (Windows SDK gerekli)' }
& $mk.FullName pack /o /d $work /p $Out
if ($LASTEXITCODE -ne 0) { throw "makeappx basarisiz: $LASTEXITCODE" }
Remove-Item -Recurse -Force $work
Write-Output ("MSIX hazir: {0} ({1:N1} MB)" -f $Out, ((Get-Item $Out).Length / 1MB))
