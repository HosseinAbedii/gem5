[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$InputMarkdown,

    [string]$PdfOutput,

    [string]$HtmlOutput,

    [ValidateSet('rtl', 'ltr')]
    [string]$Direction = 'rtl',

    [string]$Language = 'fa',

    [string]$Browser,

    [string]$NodePath
)

$ErrorActionPreference = 'Stop'
$inputPath = (Resolve-Path -LiteralPath $InputMarkdown).ProviderPath
$generatorPath = Join-Path $PSScriptRoot 'markdown_to_pdf.mjs'

$runtimeNode = $NodePath
if (-not $runtimeNode) { $runtimeNode = $env:CODEX_NODE_EXE }
if (-not $runtimeNode) {
    $runtimeNode = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_arm64__3k8sg7r9htsxt\dependencies\node\bin\node.exe'
}

if (-not (Test-Path -LiteralPath $runtimeNode)) {
    throw 'Bundled Codex Node.js was not found. Set CODEX_NODE_EXE to the runtime path from load_workspace_dependencies.'
}

$nodeArgs = @($generatorPath, '--input', $inputPath, '--direction', $Direction, '--language', $Language)
if ($PdfOutput) { $nodeArgs += @('--pdf', [System.IO.Path]::GetFullPath($PdfOutput)) }
if ($HtmlOutput) { $nodeArgs += @('--html', [System.IO.Path]::GetFullPath($HtmlOutput)) }
if ($Browser) { $nodeArgs += @('--browser', [System.IO.Path]::GetFullPath($Browser)) }

# Node's bundled module resolver cannot initialize from the WSL UNC current
# directory, so run it from a local Windows directory while keeping input and
# output paths explicit.
Push-Location $env:TEMP
try {
    & $runtimeNode @nodeArgs
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
} finally {
    Pop-Location
}
