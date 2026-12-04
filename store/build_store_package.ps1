# Builds the Microsoft Store package (.msix) of Foldy Ebook Converter from the real app folder.
# Run it in PowerShell:  & ".\build_store_package.ps1"
# It reads store_identity.txt, copies the app into build\layout, draws the icons, and packs build\<name>.msix.
# The Store signs the package itself after you upload it, so no certificate is needed here.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$app  = Join-Path $here "..\app\Ebook Converter"                 # on Guangzhen's PC
if ((Split-Path $here -Leaf) -eq "store") { $app = Join-Path $here ".." }   # inside the GitHub repository (runtime\ must be added, see README)
$kit  = "C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64"
$pil  = "$env:USERPROFILE\AppData\Local\Programs\Python\Python314\python.exe"   # a Python that has Pillow (for the icons)

# 1. the identity values (from Partner Center)
$id = @{}
Get-Content (Join-Path $here "store_identity.txt") | Where-Object { $_ -match '^\s*[A-Z_]+=' } | ForEach-Object {
  $k, $v = $_ -split '=', 2; $id[$k.Trim()] = $v.Trim() }

# 2. a clean copy of the app (no shortcut, no old Clawd file)
$lay = Join-Path $here "build\layout"
if (Test-Path $lay) { Remove-Item $lay -Recurse -Force }
New-Item -ItemType Directory -Force "$lay\ui" | Out-Null
Copy-Item "$app\ebook_to_pdf.py", "$app\ebook_converter.ico", "$app\icon_preview.png" $lay
Copy-Item "$app\ui\index.html", "$app\ui\app.js" "$lay\ui"
Copy-Item "$app\runtime" $lay -Recurse
$lic = Join-Path $here "github\LICENSE"; if (-not (Test-Path $lic)) { $lic = Join-Path $here "..\LICENSE" }
Copy-Item $lic "$lay\LICENSE.txt"
# this file switches the AI reader off in the Store version (it needs a separate 5 GB install)
Set-Content "$lay\store_build.txt" "Microsoft Store build: the optional AI reader (Marker) is switched off." -Encoding utf8

# 3. icons and the package description
& $pil (Join-Path $here "tools\make_store_assets.py") "$lay\Assets"
$m = Get-Content (Join-Path $here "tools\AppxManifest.template.xml") -Raw
foreach ($k in $id.Keys) { $m = $m.Replace("{{$k}}", [Security.SecurityElement]::Escape($id[$k])) }
if ($m -match '\{\{') { throw "store_identity.txt is missing a value: $([regex]::Match($m,'\{\{\w+\}\}').Value)" }
[IO.File]::WriteAllText("$lay\AppxManifest.xml", $m, (New-Object Text.UTF8Encoding $false))

# 4. the resource index (tells Windows which icon size to use where), then pack
Push-Location (Join-Path $here "build")
& "$kit\makepri.exe" createconfig /cf priconfig.xml /dq en-US /o | Out-Null
& "$kit\makepri.exe" new /pr layout /cf priconfig.xml /of layout\resources.pri /o | Out-Null
Pop-Location
$out = Join-Path $here ("build\" + $id["PACKAGE_NAME"] + "_" + $id["VERSION"] + "_x64.msix")
& "$kit\makeappx.exe" pack /o /d $lay /p $out | Select-Object -Last 1
Write-Host "Package: $out"
