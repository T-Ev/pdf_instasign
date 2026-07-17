# Adds "Sign with PDF InstaSign" to the right-click menu for PDF files
# (current user only, no admin needed). Run from the repo folder.
$app = Join-Path $PSScriptRoot "pdf_instasign.py"
$icon = Join-Path $PSScriptRoot "assets\logo.ico"
$py = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command python.exe -ErrorAction Stop).Source }
$key = "HKCU:\Software\Classes\SystemFileAssociations\.pdf\shell\PDFInstaSign"
New-Item -Path "$key\command" -Force | Out-Null
Set-ItemProperty -Path $key -Name "(default)" -Value "Sign with PDF InstaSign"
Set-ItemProperty -Path $key -Name "Icon" -Value $icon
Set-ItemProperty -Path "$key\command" -Name "(default)" -Value ('"' + $py + '" "' + $app + '" "%1"')
Write-Host "Context menu entry installed. On Windows 11 it appears under 'Show more options'."
