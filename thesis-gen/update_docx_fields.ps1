param(
    [Parameter(Mandatory = $true)]
    [string]$DocxPath
)

$ErrorActionPreference = "Stop"

function Open-WithComApp {
    param(
        [string]$ProgId,
        [string]$Path
    )

    $app = New-Object -ComObject $ProgId
    $app.Visible = $false
    $app.DisplayAlerts = 0
    $document = $app.Documents.Open($Path)
    return @{ App = $app; Document = $document; ProgId = $ProgId }
}

$resolvedPath = (Resolve-Path -LiteralPath $DocxPath).Path
$session = $null

foreach ($progId in @("Word.Application", "Kwps.Application")) {
    try {
        $session = Open-WithComApp -ProgId $progId -Path $resolvedPath
        break
    } catch {
        if ($session -and $session.Document) {
            try { $session.Document.Close($false) } catch { }
        }
        if ($session -and $session.App) {
            try { $session.App.Quit() } catch { }
        }
        $session = $null
    }
}

if (-not $session) {
    throw "Unable to open document via Word.Application or Kwps.Application COM automation."
}

try {
    $document = $session.Document
    $document.Repaginate() | Out-Null
    $document.Fields.Update() | Out-Null

    foreach ($table in @($document.TablesOfContents)) {
        try {
            $table.Update()
            $table.UpdatePageNumbers()
        } catch {
        }
    }

    $document.Repaginate() | Out-Null
    $document.Save()
    Write-Output ("Updated fields with " + $session.ProgId + ": " + $resolvedPath)
} finally {
    if ($session.Document) {
        try { $session.Document.Close($false) } catch { }
    }
    if ($session.App) {
        try { $session.App.Quit() } catch { }
    }
}
