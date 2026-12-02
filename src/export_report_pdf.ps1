$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$source = Get-ChildItem -LiteralPath (Join-Path $root 'reports') -File -Filter '支付反欺诈与风控策略分析报告.docx'
if (-not $source) { throw 'Run delivery_report.py before exporting the PDF.' }
$pdf = [IO.Path]::ChangeExtension($source.FullName, 'pdf')
$word = New-Object -ComObject Word.Application
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $document = $word.Documents.Open($source.FullName, $false, $true, $false)
    try {
        $document.Repaginate()
        $document.ExportAsFixedFormat($pdf, 17)
        "Word rendered $($document.ComputeStatistics(2)) pages."
    } finally {
        $document.Close(0)
    }
} finally {
    $word.Quit(0)
}
