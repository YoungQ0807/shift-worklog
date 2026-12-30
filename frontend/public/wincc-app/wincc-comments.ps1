# 从西门子 WinCC V7 读出变量的 Comment，存成 CSV，再到 MICA「WinCC 监控 → 列表 → 导入变量」导入。
# Reads tag comments from Siemens WinCC V7 and saves them as CSV for import into MICA.
#
# 在装有 WinCC 项目的电脑上，用能打开这个项目的 Windows 账号运行。只查询，不改 WinCC 的任何东西。
# 会先让你选一张表（MICA「导出变量」的 CSV，或采集程序导出的 CSV），第一列是变量名，只取表里有的变量；
# 不选表 = 导出全部变量的备注。
#   powershell -STA -ExecutionPolicy Bypass -File wincc-comments.ps1
#   powershell -ExecutionPolicy Bypass -File wincc-comments.ps1 -Table C:\tmp\variables.csv -Out C:\tmp\comments.csv
# 老电脑上可能是 PowerShell 2.0，不要用更新的写法。
param(
    [string]$Table = '',
    [string]$Out = '',
    [string]$Source = '',
    [string]$Server = '.\WINCC',
    [string]$Database = '',
    [switch]$All
)
$ErrorActionPreference = 'Stop'

function Say($zh, $en) { Write-Host $zh; Write-Host "  $en" -ForegroundColor DarkGray }

# OPC 的写法比 WinCC 里的变量名多一段前缀，和网页 vars.js 的 bare 一样
function Get-BareName([string]$name) {
    $n = $name -replace '^ns=\d+;s=([a-z]\|)?', ''
    return ($n -replace '^.*::', '').Trim()
}

# 变量名原样保留，连续空格也是名字的一部分；备注里的换行、连续空白并成一个空格。
# 表格软件会把 = + - @ 开头的当公式，前面加一个单引号；读的时候去掉
function Protect-Cell([string]$t) {
    if ($t -match "^[=+\-@']") { $t = "'" + $t }
    return '"' + $t.Replace('"', '""') + '"'
}

function Read-Table([string]$path) {
    Add-Type -AssemblyName Microsoft.VisualBasic
    $bytes = [System.IO.File]::ReadAllBytes($path)
    $text = $null
    if ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) { $text = [System.Text.Encoding]::Unicode.GetString($bytes) }
    else {
        try { $text = (New-Object System.Text.UTF8Encoding($false, $true)).GetString($bytes) }
        catch { $text = [System.Text.Encoding]::Default.GetString($bytes) }
    }
    $text = $text.TrimStart([char]0xFEFF)
    $first = ($text -split "`n")[0]
    $sep = ','
    foreach ($c in @("`t", ';')) { if ($first.Split($c[0]).Length -gt $first.Split($sep[0]).Length) { $sep = $c } }
    $parser = New-Object Microsoft.VisualBasic.FileIO.TextFieldParser((New-Object System.IO.StringReader($text)))
    $parser.SetDelimiters([string[]]@($sep))
    $parser.HasFieldsEnclosedInQuotes = $true
    $parser.TrimWhiteSpace = $false
    $heads = 'itemid', 'name', 'tag', 'tagname', 'variable', 'variablename', 'varname', '名称', '变量', '变量名', '变量名称', '位号'
    $source = -1; $line = 0
    while (-not $parser.EndOfData) {
        $cells = @($parser.ReadFields())
        $line++
        $tag = $cells[0] -replace "^'(?=[=+\-@'])", ''
        if ($line -eq 1 -and $heads -contains ($tag.ToLower() -replace '[\s_]', '')) {
            for ($i = 1; $i -lt $cells.Length; $i++) { if ($cells[$i] -eq 'Source') { $source = $i } }
            continue
        }
        if (-not $tag) { continue }
        $from = ''
        if ($source -ge 0 -and $cells.Length -gt $source) { $from = $cells[$source] }
        New-Object PSObject -Property @{ Tag = $tag; Source = $from }
    }
    $parser.Close()
}

function Invoke-Query($connection, [string]$sql) {
    $command = $connection.CreateCommand()
    $command.CommandText = $sql
    $command.CommandTimeout = 60
    $data = New-Object System.Data.DataTable
    $reader = $command.ExecuteReader()
    $data.Load($reader)
    $reader.Close()
    return , $data
}

function Get-Quoted([string]$name) { return '[' + $name.Replace(']', ']]') + ']' }

# WinCC 的配置库叫 CC_项目名_日期时间，变量在 MCPTVARIABLEDESC 表；结尾带 R 的是运行库，里面没有这张表。
# 列名各版本可能不同，先看表里有哪些列。
function Find-TagTable($connection) {
    $sql = "SELECT name FROM sys.databases WHERE state = 0 AND HAS_DBACCESS(name) = 1 AND name LIKE 'CC[_]%' ORDER BY name"
    if ($Database) { $sql = "SELECT name FROM sys.databases WHERE name = N'" + $Database.Replace("'", "''") + "'" }
    foreach ($row in (Invoke-Query $connection $sql).Rows) {
        $db = [string]$row['name']
        $columns = Invoke-Query $connection ("SELECT TABLE_SCHEMA, COLUMN_NAME FROM " + (Get-Quoted $db) + ".INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'MCPTVARIABLEDESC'")
        $name = ''; $comment = ''; $schema = 'dbo'
        foreach ($c in $columns.Rows) {
            $column = [string]$c['COLUMN_NAME']; $schema = [string]$c['TABLE_SCHEMA']
            if (@('VARNAME', 'VARIABLENAME') -contains $column) { $name = $column }
            if (@('COMMENTS', 'COMMENT') -contains $column) { $comment = $column }
        }
        if ($name -and $comment) {
            New-Object PSObject -Property @{ Database = $db; Name = $name; Comment = $comment; From = (Get-Quoted $db) + '.' + (Get-Quoted $schema) + '.[MCPTVARIABLEDESC]' }
        }
        elseif ($columns.Rows.Count) {
            Say "$db 里有变量表，但没认出备注列，跳过。WinCC V7.4 SP1 以前没有变量备注。" "$db has the tag table but no known comment column, skipped. Tag comments exist since WinCC V7.4 SP1."
        }
    }
}

function Get-Comments {
    $connection = New-Object System.Data.SqlClient.SqlConnection("Data Source=$Server;Initial Catalog=master;Integrated Security=SSPI;Connect Timeout=10;Application Name=MICA comments (read only)")
    try { $connection.Open() }
    catch {
        Say "连不上 WinCC 的数据库 $Server。请在装有 WinCC 项目的电脑上，用平时打开项目的 Windows 账号运行。" "Cannot connect to $Server. Run this on the WinCC project computer with the Windows account that opens the project."
        throw
    }
    try {
        # 只查一次，不等也不加行锁，尽量不影响正在运行的 WinCC
        $command = $connection.CreateCommand(); $command.CommandText = 'SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED'; [void]$command.ExecuteNonQuery()
        $found = @(Find-TagTable $connection)
        if (-not $found.Length) { throw '没有找到带变量备注的 WinCC 项目，请先打开项目 / No WinCC project with tag comments found. Open the project first.' }
        $pick = $found[0]
        if ($found.Length -gt 1) {
            Say '这台电脑上有几个 WinCC 项目：' 'Several WinCC projects on this computer:'
            for ($i = 0; $i -lt $found.Length; $i++) { Write-Host ('  {0}  {1}' -f ($i + 1), $found[$i].Database) }
            $n = 0
            while ($n -lt 1 -or $n -gt $found.Length) { [void][int]::TryParse((Read-Host '输入序号 / Number'), [ref]$n) }
            $pick = $found[$n - 1]
        }
        Say "项目：$($pick.Database)" "Project: $($pick.Database)"
        $data = Invoke-Query $connection ("SELECT " + (Get-Quoted $pick.Name) + " AS tag, " + (Get-Quoted $pick.Comment) + " AS comment FROM " + $pick.From + " ORDER BY 1")
        foreach ($row in $data.Rows) { New-Object PSObject -Property @{ Tag = [string]$row['tag']; Comment = ([string]$row['comment'] -replace '\s+', ' ').Trim() } }
    }
    finally { $connection.Close() }
}

if (-not $Table -and -not $All) {
    Say '选变量表（第一列是变量名）。点「取消」= 导出全部变量。' 'Choose the variable table (variable name in the first column). Cancel = export all tags.'
    if ([System.Threading.Thread]::CurrentThread.GetApartmentState() -eq 'STA') {
        Add-Type -AssemblyName System.Windows.Forms
        $dialog = New-Object System.Windows.Forms.OpenFileDialog
        $dialog.Filter = 'CSV (*.csv)|*.csv|*.*|*.*'
        if ($dialog.ShowDialog() -eq 'OK') { $Table = $dialog.FileName }
    }
    else { $Table = (Read-Host '输入 CSV 的完整路径，直接回车 = 全部 / Full path of the CSV, Enter = all').Trim().Trim('"') }   # PowerShell 2.0 默认开不了选文件窗口
}
if ($Table) { $Table = (Resolve-Path -LiteralPath $Table).ProviderPath }
if (-not $Out) {
    $folder = [Environment]::GetFolderPath('Desktop')
    if ($Table) { $folder = Split-Path -Parent $Table }
    $Out = Join-Path $folder ('wincc-comments-{0}.csv' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
}
$Out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out)
if (Test-Path -LiteralPath $Out) { throw "文件已经存在 / File already exists: $Out" }

$rows = @()
if ($Table) {
    $rows = @(Read-Table $Table)
    # 两套 WinCC 可能有同名变量：这台电脑只对应一个来源，别的来源不能填
    $codes = @($rows | ForEach-Object { $_.Source } | Where-Object { $_ } | Sort-Object -Unique)
    if ($Source -and $codes -notcontains $Source) { throw "表里没有来源 $Source / Source $Source is not in the table" }
    if (-not $Source -and $codes.Length -gt 1) {
        Say '表里有几个来源，这台电脑的 WinCC 是哪一个？只填这一个来源的备注。' 'The table has several sources. Which one is the WinCC on this computer? Only that source is filled.'
        while ($codes -notcontains $Source) { $Source = (Read-Host ('来源 / Source (' + ($codes -join ', ') + ')')).Trim() }
    }
    if ($Source) { $rows = @($rows | Where-Object { $_.Source -eq $Source }) }
}
$comments = @(Get-Comments)
$lines = New-Object System.Collections.ArrayList
$filled = 0; $empty = 0; $missing = 0
if ($Table) {
    [void]$lines.Add('ItemID,Source,Comment')
    $byName = @{}   # PowerShell 的 @{} 不分大小写，和 WinCC 一致
    foreach ($c in $comments) { $byName[$c.Tag] = $c.Comment }
    $bareCount = @{}   # 去掉前缀后重名的（S1::P 和 S2::P）不猜
    foreach ($row in $rows) { $bareCount[(Get-BareName $row.Tag)] += 1 }
    foreach ($row in $rows) {
        $key = $row.Tag
        if (-not $byName.ContainsKey($key)) { $key = Get-BareName $row.Tag; if ($bareCount[$key] -gt 1) { $key = '' } }
        $text = ''
        if (-not $byName.ContainsKey($key)) { $missing++ }
        elseif ($byName[$key]) { $text = $byName[$key]; $filled++ }
        else { $empty++ }
        [void]$lines.Add((Protect-Cell $row.Tag) + ',' + (Protect-Cell $row.Source) + ',' + (Protect-Cell $text))
    }
}
else {
    [void]$lines.Add('ItemID,Comment')
    foreach ($c in $comments) {
        if (-not $c.Comment) { $empty++; continue }
        $filled++
        [void]$lines.Add((Protect-Cell $c.Tag) + ',' + (Protect-Cell $c.Comment))
    }
}
[System.IO.File]::WriteAllLines($Out, [string[]]$lines.ToArray([string]), (New-Object System.Text.UTF8Encoding($true)))

Say "有备注 $filled 个，WinCC 里没写备注 $empty 个，WinCC 里没有这个变量 $missing 个。" "With comment: $filled, empty in WinCC: $empty, not found in WinCC: $missing."
Say "已存到：$Out" "Saved to: $Out"
if ($Host.Name -eq 'ConsoleHost' -and -not $PSBoundParameters.ContainsKey('Out')) { [void](Read-Host '按回车关闭 / Press Enter to close') }
