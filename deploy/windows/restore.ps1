<#
工作记录系统 · 从备份恢复（用备份整体覆盖现在的数据库和照片）

用法：右键「以管理员身份运行」PowerShell，然后：
    Set-ExecutionPolicy -Scope Process Bypass -Force
    cd C:\WorkRecord\app\deploy\windows
    .\restore.ps1                                     # 列出所有备份，按提示选一个
    .\restore.ps1 workrecord-20261122-0340.dump       # 直接指定（备份位置 db 文件夹里的文件名，或完整路径）

换了一台新电脑（先在新电脑上运行 install.ps1，再把旧备份拷过来恢复）：
    .\restore.ps1 D:\旧备份\db\workrecord-20261122-0340.dump -NewServer
    -NewServer 还会恢复 HTTPS 证书（手机和 App 不用重装证书）和 SECRET_KEY（系统设置里保存的 API Key 照样能用）

做了什么（按顺序）：
  1. 先自动备份一次现在的数据（-SkipSafetyBackup 可以跳过，只在数据库已经坏了、备份不了时用）
  2. 暂停看门狗、停服务
  3. 恢复数据库：现在的数据先整体改名放一边（public → public_before_restore），备份恢复进空的 public（一个事务）；
     成功才删掉放一边的旧数据，失败就改名回来，数据库回到恢复前，一条都不丢
  4. 恢复照片：备份里的照片复制回去（只补缺的，不删备份之后新拍的）
  5. 启动服务（程序启动时会自动把旧备份的数据库结构升级到当前版本）、重新打开看门狗

也可以在网页「系统设置 → 存储与备份 → 从备份恢复」里做：网页把选的备份写进 data\restore-request.json，
再启动计划任务 WorkRecordRestore，它以 SYSTEM 运行「restore.ps1 -FromFile」；进度和结果写进 data\restore-status.json。
日志：C:\WorkRecord\logs\restore.log
#>
param([Parameter(Position = 0)][string]$File = '', [switch]$FromFile, [switch]$SkipSafetyBackup, [switch]$NewServer, [switch]$Yes)

. (Join-Path $PSScriptRoot 'common.ps1')
$requestFile = Join-Path $DataDir 'restore-request.json'
$statusFile = Join-Path $DataDir 'restore-status.json'
$log = Join-Path $LogDir 'restore.log'
$started = Get-Date
$req = [ordered]@{ id = ''; by = ''; by_id = $null }
$safety = ''
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Log([string]$Msg) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $Msg"
    Write-Host $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

# 进度和结果写给网页看（只有网页发起的恢复才写；网页按 id 对上自己的请求）
function Write-RestoreStatus([string]$State, [string]$Message) {
    if (-not $FromFile) { return }
    $o = [ordered]@{
        id = $req.id; state = $State; started = $started.ToString('yyyy-MM-dd HH:mm:ss'); at = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
        file = $File; safety_backup = $safety; by = $req.by; by_id = $req.by_id; message = $Message
    }
    Write-Utf8NoBom $statusFile ($o | ConvertTo-Json)
}

# 备份位置：和 backup.ps1 一样（data\backup-target.txt，没设 = C:\WorkRecord\backups）
$Target = ''
if (Test-Path $BackupCfg) { $Target = (Get-Content $BackupCfg -Raw -Encoding UTF8).Trim() }
if (-not $Target) { $Target = Join-Path $Root 'backups' }
$dbDir = Join-Path $Target 'db'
$namePattern = '^workrecord-\d{8}-\d{4}\.dump$'

if ($FromFile) {
    if (-not (Test-Path $requestFile)) { exit 0 }
    $r = Get-Content -Path $requestFile -Raw -Encoding UTF8 | ConvertFrom-Json
    Remove-Item -Path $requestFile -Force -ErrorAction SilentlyContinue
    $req.id = [string]$r.id; $req.by = [string]$r.by; $req.by_id = $r.by_id
    $File = [string]$r.file
    $Yes = $true
}

$exitCode = 0
$stopped = $false
$tmpDump = ''
$wdWasEnabled = $false
try {
    Assert-Admin
    Write-RestoreStatus 'running' ''

    # ---------- 选备份 ----------
    if (-not $File) {
        $list = @(Get-ChildItem $dbDir -Filter 'workrecord-*.dump' -ErrorAction SilentlyContinue | Sort-Object Name -Descending)
        if (-not $list.Count) { throw "在 $dbDir 里没有找到备份（workrecord-*.dump）。备份在别处的话，把完整路径写在命令后面。" }
        Write-Host ''
        Write-Host "备份位置：$dbDir"
        for ($i = 0; $i -lt $list.Count; $i++) {
            Write-Host ('  {0,3}.  {1}   {2:N1} MB' -f ($i + 1), $list[$i].Name, ($list[$i].Length / 1MB))
        }
        $n = Read-Host '要恢复哪一个？输入前面的序号（直接回车 = 取消）'
        if (-not $n) { Write-Host '已取消。'; exit 0 }
        if ($n -notmatch '^\d+$' -or [int]$n -lt 1 -or [int]$n -gt $list.Count) { throw "序号不对：$n" }
        $File = $list[[int]$n - 1].FullName
    }
    if ($FromFile) {
        # 网页发来的只能是备份位置 db 文件夹里的文件名，不接受路径
        if ($File -notmatch $namePattern) { throw "备份文件名不对：$File" }
        $dumpPath = Join-Path $dbDir $File
    } elseif (Test-Path -LiteralPath $File -PathType Leaf) {
        $dumpPath = (Resolve-Path -LiteralPath $File).Path
    } else {
        $dumpPath = Join-Path $dbDir $File
    }
    if (-not (Test-Path -LiteralPath $dumpPath -PathType Leaf)) { throw "找不到备份文件：$dumpPath" }
    $File = Split-Path $dumpPath -Leaf
    $backupRoot = Split-Path (Split-Path $dumpPath -Parent) -Parent   # 备份的根目录（db 的上一级），照片和证书在这里

    if (-not $Yes) {
        Write-Host ''
        Write-Host "将用这个备份覆盖现在的所有数据：$dumpPath" -ForegroundColor Yellow
        Write-Host '备份之后新录入的内容会丢失（恢复前会先自动备份一次现在的数据，恢复错了还能用它恢复回来）。' -ForegroundColor Yellow
        Write-Host '恢复期间系统会停几分钟。' -ForegroundColor Yellow
        $ok = Read-Host '确定要恢复吗？输入「恢复」两个字确认'
        if ($ok.Trim() -ne '恢复') { Write-Host '已取消。'; exit 0 }
    }
    Log "开始恢复：$dumpPath（发起人：$(if ($req.by) { $req.by } else { $env:USERNAME })）"

    # 先复制一份到临时目录再恢复：下面的安全备份可能和它同一分钟（同名会被覆盖），也会清理 30 天前的旧备份
    $tmpDump = Join-Path $env:TEMP "workrecord-restore-$(Get-Date -Format 'yyyyMMddHHmmss').dump"
    Copy-Item -LiteralPath $dumpPath -Destination $tmpDump -Force

    # ---------- 1. 恢复前先备份现在的数据 ----------
    if (-not $SkipSafetyBackup) {
        Write-Step '1/5 恢复前先备份现在的数据'
        $global:LASTEXITCODE = 0
        & (Join-Path $PSScriptRoot 'backup.ps1')
        if ($LASTEXITCODE -ne 0) {
            throw '恢复前的备份没有成功，为了安全没有恢复（现在的数据没动）。原因见 logs\backup.log。数据库已经坏了、备份不了时，在服务器上运行 restore.ps1 -SkipSafetyBackup。'
        }
        $newest = Get-ChildItem $dbDir -Filter 'workrecord-*.dump' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($newest) { $safety = $newest.Name }
        Log "恢复前的备份：$safety"
        Write-RestoreStatus 'running' ''
    } else {
        Log '跳过了恢复前的备份（-SkipSafetyBackup）'
    }

    # ---------- 2. 停服务 ----------
    Write-Step '2/5 暂停看门狗、停止服务'
    $wd = Get-ScheduledTask -TaskName $TaskWatchdog -ErrorAction SilentlyContinue
    $wdWasEnabled = [bool]($wd -and $wd.State -ne 'Disabled')
    Disable-Watchdog
    $stopped = $true
    Stop-AppServices

    # ---------- 3. 数据库 ----------
    Write-Step '3/5 恢复数据库'
    $cfg = Read-EnvFile $EnvFile
    if ($cfg['DATABASE_URL'] -notmatch '^postgresql\+psycopg://([^:]+):([^@]+)@([^:/]+):(\d+)/(.+)$') { throw 'backend\.env 里的 DATABASE_URL 格式不对' }
    $pgBin = Find-PgBin
    if (-not $pgBin) { throw '找不到 PostgreSQL 的 psql / pg_restore' }
    $psql = Join-Path $pgBin 'psql.exe'
    $conn = @('-h', $Matches[3], '-p', $Matches[4], '-U', $Matches[1], '-d', $Matches[5])
    $env:PGPASSWORD = $Matches[2]
    $env:PGOPTIONS = '-c client_min_messages=warning'   # 不输出「级联删除了 N 个对象」这类提示
    try {
        # 上一次恢复中途断了留下的旧数据：不能自动删（里面可能是真正的数据），停下来让人处理
        $ErrorActionPreference = 'Continue'
        $left = & $psql @($conn + @('-tAc', "SELECT count(*) FROM pg_namespace WHERE nspname = 'public_before_restore'"))
        $ErrorActionPreference = 'Stop'
        if ($LASTEXITCODE -ne 0) { throw '连不上数据库（PostgreSQL 服务启动了吗？）' }
        if ([string]$left -match '1') {
            throw '数据库里有上一次恢复留下的 public_before_restore（上次恢复中途断了）。为了安全没有继续。请联系技术负责人确认里面的数据后再处理。'
        }
        Invoke-Native $psql ($conn + @('-v', 'ON_ERROR_STOP=1', '-q', '-c', 'ALTER SCHEMA public RENAME TO public_before_restore; CREATE SCHEMA public')) '把现在的数据放一边'
        try {
            Invoke-Native (Join-Path $pgBin 'pg_restore.exe') ($conn + @('--no-owner', '--no-privileges', '--single-transaction', '--exit-on-error', $tmpDump)) '恢复数据库（pg_restore）'
        } catch {
            $why = $_.Exception.Message
            Invoke-Native $psql ($conn + @('-v', 'ON_ERROR_STOP=1', '-q', '-c', 'DROP SCHEMA public CASCADE; ALTER SCHEMA public_before_restore RENAME TO public')) '回到恢复前的数据'
            throw "恢复数据库失败，已回到恢复前的数据（一条都没丢）：$why"
        }
        Invoke-Native $psql ($conn + @('-v', 'ON_ERROR_STOP=1', '-q', '-c', 'DROP SCHEMA public_before_restore CASCADE')) '删掉放一边的旧数据'
    } finally {
        Remove-Item Env:\PGPASSWORD, Env:\PGOPTIONS -ErrorAction SilentlyContinue
    }
    Log "数据库已恢复：$File"

    # ---------- 4. 照片（和证书、密钥） ----------
    Write-Step '4/5 恢复照片'
    $up = Join-Path $backupRoot 'uploads'
    if (Test-Path $up) {
        $ErrorActionPreference = 'Continue'
        & robocopy $up (Join-Path $DataDir 'uploads') /E /XO /NFL /NDL /NJH /NJS /NP | Out-Null
        $rc = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        if ($rc -ge 8) { throw "照片恢复失败（robocopy 退出码 $rc）。数据库已经恢复好了，可以稍后再运行一次。" }
        $global:LASTEXITCODE = 0
        Log '照片已恢复（只补缺的，备份之后新拍的照片保留）'
    } else {
        Write-Note "备份里没有照片文件夹：$up"
    }
    if ($NewServer) {
        $pki = Join-Path $backupRoot 'caddy-pki'
        if (Test-Path $pki) {
            $ErrorActionPreference = 'Continue'
            & robocopy $pki (Join-Path $DataDir 'caddy\caddy\pki') /E /NFL /NDL /NJH /NJS /NP | Out-Null
            $rc = $LASTEXITCODE
            $ErrorActionPreference = 'Stop'
            if ($rc -ge 8) { throw "证书恢复失败（robocopy 退出码 $rc）" }
            $global:LASTEXITCODE = 0
            Log 'HTTPS 证书已恢复（手机和 App 不用重装证书）'
        }
        $oldEnv = Join-Path $backupRoot 'config\backend.env'
        if (Test-Path $oldEnv) {
            $key = (Read-EnvFile $oldEnv)['SECRET_KEY']
            if ($key) {
                $lines = @(Get-Content -Path $EnvFile -Encoding UTF8 | ForEach-Object { if ($_ -match '^\s*SECRET_KEY\s*=') { "SECRET_KEY=$key" } else { $_ } })
                Write-Utf8NoBom $EnvFile (($lines -join "`r`n") + "`r`n")
                Log 'SECRET_KEY 已换成旧服务器的（系统设置里保存的 API Key 照样能用）'
            }
        }
    }

    # ---------- 5. 启动 ----------
    Write-Step '5/5 启动服务'
    Start-AppServices
    $stopped = $false
    Wait-Health
    Log '恢复完成'
    Write-RestoreStatus 'done' ''
} catch {
    $msg = $_.Exception.Message
    Log "恢复失败：$msg"
    try { Write-RestoreStatus 'failed' $msg } catch { }
    if ($stopped) { try { Start-AppServices } catch { Log "服务启动失败：$($_.Exception.Message)" } }
    if (-not $FromFile) { Write-Host ''; Write-Host "恢复失败：$msg" -ForegroundColor Red }
    $exitCode = 1
} finally {
    if ($tmpDump) { Remove-Item -LiteralPath $tmpDump -Force -ErrorAction SilentlyContinue }
    if ($wdWasEnabled) { Enable-ScheduledTask -TaskName $TaskWatchdog -ErrorAction SilentlyContinue | Out-Null }
}
if ($exitCode) { exit $exitCode }

Write-Host ''
Write-Host '恢复完成。' -ForegroundColor Green
if ($safety) { Write-Host "  恢复前的数据备份在：$dbDir\$safety（恢复错了可以用它恢复回来）" }
