$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pptx = (Get-ChildItem -Path $dir -Filter *.pptx | Select-Object -First 1).FullName
$pdf  = Join-Path $dir "report.pdf"
if (-not $pptx) { throw "no pptx found" }
$pp = New-Object -ComObject PowerPoint.Application
try {
    $pres = $pp.Presentations.Open($pptx, $true, $false, $false)
    $pres.SaveAs($pdf, 32)
    $pres.Close()
    Write-Output "PDF saved: $pdf"
} finally {
    $pp.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($pp) | Out-Null
}
