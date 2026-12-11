param(
    [Parameter(Mandatory = $true)][string]$Docx,
    [Parameter(Mandatory = $true)][string]$Pdf
)
# Opens the python-docx output in Microsoft Word, autofits tables to the text width,
# updates all fields (TOC, TC, PAGE), saves the DOCX and exports the PDF.
$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($Docx, $false, $false)
    foreach ($t in $doc.Tables) {
        $t.AllowAutoFit = $true
        $t.AutoFitBehavior(1)   # wdAutoFitContent
        $t.AutoFitBehavior(2)   # wdAutoFitWindow
    }
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
    $doc.Save()
    $doc.ExportAsFixedFormat($Pdf, 17)   # wdExportFormatPDF
    $pages = $doc.ComputeStatistics(2)   # wdStatisticPages
    Write-Output ("Word: {0} TOCs updated, {1} tables autofit, {2} pages; PDF -> {3}" -f $doc.TablesOfContents.Count, $doc.Tables.Count, $pages, $Pdf)
    $doc.Close($false)
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
