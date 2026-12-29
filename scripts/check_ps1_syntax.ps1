$ErrorActionPreference = 'Stop'
Write-Host ("PowerShell version: {0}" -f $PSVersionTable.PSVersion)

if (($env:CI -or $env:GITHUB_ACTIONS) -and $PSVersionTable.PSVersion.Major -ne 5) {
    Write-Host 'Windows script checks failed: CI requires Windows PowerShell 5.1.'
    exit 1
}

$deployPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'deploy/windows'
$files = @(Get-ChildItem -LiteralPath $deployPath -Filter '*.ps1' -File | Sort-Object Name)
$files += Get-Item -LiteralPath (Join-Path (Split-Path -Parent $PSScriptRoot) 'frontend/public/wincc-app/wincc-comments.ps1')
$parseErrorCount = 0

foreach ($file in $files) {
    $tokens = $null
    $parseErrors = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile(
        $file.FullName, [ref]$tokens, [ref]$parseErrors
    )
    foreach ($parseError in $parseErrors) {
        Write-Host ('{0}:{1}:{2} {3}' -f $file.FullName,
            $parseError.Extent.StartLineNumber, $parseError.Extent.StartColumnNumber,
            $parseError.Message)
        $parseErrorCount++
    }
}
Write-Host ('Parsed {0} deployment script(s), found {1} syntax error(s).' -f $files.Count, $parseErrorCount)

$analyzerErrorCount = 0
$analyzerStatus = 'completed'
try {
    if (-not (Get-Module -ListAvailable -Name PSScriptAnalyzer)) {
        if (-not (Get-PackageProvider -ListAvailable -Name NuGet -ErrorAction SilentlyContinue)) {
            Install-PackageProvider -Name NuGet -Force | Out-Null
        }
        Set-PSRepository -Name PSGallery -InstallationPolicy Trusted
        Install-Module -Name PSScriptAnalyzer -Scope CurrentUser -Force -SkipPublisherCheck
    }
    Import-Module -Name PSScriptAnalyzer
} catch {
    Write-Host ('PSScriptAnalyzer setup failed (installation source: PSGallery): {0}' -f $_.Exception.Message)
    $analyzerStatus = 'setup failed'
}

if ($analyzerStatus -eq 'completed') {
    try {
        $analyzerErrors = @($files | ForEach-Object { Invoke-ScriptAnalyzer -Path $_.FullName -Severity Error })
        $analyzerErrorCount = $analyzerErrors.Count
        foreach ($diagnostic in $analyzerErrors) {
            Write-Host ('{0}:{1}:{2} [{3}] {4}' -f $diagnostic.ScriptPath,
                $diagnostic.Line, $diagnostic.Column, $diagnostic.RuleName, $diagnostic.Message)
        }

        $analyzerWarnings = @($files | ForEach-Object { Invoke-ScriptAnalyzer -Path $_.FullName -Severity Warning })
        Write-Host ('PSScriptAnalyzer warnings: {0}' -f $analyzerWarnings.Count)
        foreach ($group in ($analyzerWarnings | Group-Object -Property RuleName | Sort-Object Name)) {
            Write-Host ('  {0}: {1}' -f $group.Name, $group.Count)
        }
    } catch {
        Write-Host ('PSScriptAnalyzer execution failed: {0}' -f $_.Exception.Message)
        $analyzerStatus = 'execution failed'
    }
}

Write-Host ('Summary: {0} syntax error(s), {1} analyzer error(s), analyzer {2}.' -f $parseErrorCount,
    $analyzerErrorCount, $analyzerStatus)
if ($parseErrorCount -gt 0 -or $analyzerErrorCount -gt 0 -or $analyzerStatus -ne 'completed') {
    exit 1
}
exit 0
