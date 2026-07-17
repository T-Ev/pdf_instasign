# Removes the PDF InstaSign entry from the PDF right-click menu.
foreach ($name in "PDFInstaSign", "PDFSigner") {
    $key = "HKCU:\Software\Classes\SystemFileAssociations\.pdf\shell\$name"
    if (Test-Path $key) { Remove-Item -Path $key -Recurse -Force }
}
Write-Host "Context menu entry removed."
