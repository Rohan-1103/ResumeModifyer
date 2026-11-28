param(
    [Parameter(Mandatory=$true)][string]$InputDocument,
    [Parameter(Mandatory=$true)][string]$OutputPdf,
    [Parameter(Mandatory=$true)][string]$MetadataPath
)
$ErrorActionPreference = 'Stop'
$word = $null
$document = $null
$originalUpdateLinks = $null
try {
    # A separate, invisible automation instance; never interact with user documents.
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    $originalUpdateLinks = $word.Options.UpdateLinksAtOpen
    $word.Options.UpdateLinksAtOpen = $false
    $document = $word.Documents.Open($InputDocument, $false, $true, $false)
    $document.ExportAsFixedFormat($OutputPdf, 17)
    @{renderer='Microsoft Word'; version=$word.Version; build=$word.Build} |
        ConvertTo-Json | Set-Content -LiteralPath $MetadataPath -Encoding utf8
}
finally {
    $doNotSave = 0
    try {
        if ($null -ne $document) {
            try { $document.Close([ref]$doNotSave) }
            finally { [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($document) }
        }
    }
    finally {
        if ($null -ne $word) {
            try {
                if ($null -ne $originalUpdateLinks) { $word.Options.UpdateLinksAtOpen = $originalUpdateLinks }
            }
            finally {
                try { $word.Quit([ref]$doNotSave) }
                finally { [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($word) }
            }
        }
    }
}
