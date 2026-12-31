<#
工作记录系统 · 更新到新版本

用法一（最省事）：网页「系统设置 → 系统更新」，不用到服务器上。它启动计划任务 WorkRecordUpdate，
    以 SYSTEM 运行「update.ps1 -FromFile」；要装的版本在 data\update-request.json，进度和结果写进 data\update-status.json。

用法二：在服务器上直接运行已安装的这份，自动从 GitHub 下载最新代码再更新：
    Set-ExecutionPolicy -Scope Process Bypass -Force
    C:\WorkRecord\app\deploy\windows\update.ps1 -Online

    仓库是私有的时候要有 GitHub 只读令牌：在网页「系统设置 → 系统更新 → 访问令牌」设一次就行；
    没有设过、或者系统坏了读不出来时，脚本会提示输入（不显示、不保存）

用法三：把新版本的代码解压到任意目录（或 git pull），然后以管理员身份：
    Set-ExecutionPolicy -Scope Process Bypass -Force
    cd <新版本目录>\deploy\windows
    .\update.ps1

做了什么（按顺序）：
  1. 在新版本的目录里构建网页、下载依赖（系统照常运行；断网、构建出错都停在这一步，现在的系统不受影响）
  2. 完整备份一次，备份失败就不更新
  3. 停服务，再备份一次数据库，替换程序（保留 .env、数据、图片、证书）、装依赖、升级数据库结构
  4. 启动服务、检查系统能不能打开
第 3、4 步出错会自动退回原来的程序（C:\WorkRecord\app-previous）和停服务时的数据库，一条数据都不丢。
日志（网页发起的）：C:\WorkRecord\logs\update.log
#>
param([switch]$Online, [switch]$FromFile)

. (Join-Path $PSScriptRoot 'common.ps1')
Assert-Admin

# 下载 ZIP 并解压到 $UpdateDir，返回新版本的目录。$Ref 是分支名或提交号；设了只读令牌就从 API 下载（私有仓库只能这样）。
# -Ask：有人在窗口前操作，GitHub 不让下载时提示输入令牌。不要叫人把令牌写在命令里，命令会留在历史记录里
function Get-NewSource([string]$Url, [string]$Ref, [switch]$Ask) {
    $req = @{}
    $github = -not $env:WORKRECORD_UPDATE_URL
    if ($env:WORKRECORD_UPDATE_URL) {
        $Url = $env:WORKRECORD_UPDATE_URL   # 别的地址：不能把令牌发过去
    } else {
        $token = Get-UpdateToken
        if ($token) {
            $Url = "$UpdateRepoApi/zipball/$Ref"
            $req = @{ Headers = (Get-GitHubHeader $token) }
        }
    }
    Write-Step '下载新版本'
    Write-Ok "从 $Url 下载……"
    if (Test-Path $UpdateDir) { Remove-Item $UpdateDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $UpdateDir | Out-Null
    $zip = Join-Path $UpdateDir 'new.zip'
    $ProgressPreference = 'SilentlyContinue'   # PowerShell 5.1 显示进度条会让下载慢很多
    while ($true) { try {
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 600 -Uri $Url -OutFile $zip @req
        break
    } catch {
        $code = 0
        if ($_.Exception -is [Net.WebException] -and $_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
        if ($Ask -and $github -and ($code -eq 401 -or $code -eq 404)) {
            $Ask = $false   # 只问一次
            Write-Note '仓库是私有的，现在没有能用的访问令牌。'
            $secure = Read-Host '请粘贴 GitHub 只读令牌（不显示、不保存），直接回车取消' -AsSecureString
            $typed = (New-Object Net.NetworkCredential('', $secure)).Password.Trim()
            if ($typed) {
                $script:TypedToken = $typed   # 后面下载安卓安装包也用它，见 Get-UpdateToken
                $Url = "$UpdateRepoApi/zipball/$Ref"
                $req = @{ Headers = (Get-GitHubHeader $typed) }
                continue
            }
        }
        if ($github -and $code -eq 401) { throw 'GitHub 不认访问令牌（过期、被删或填错了）。请在网页「系统设置 → 系统更新 → 访问令牌」换一个新的。' }
        if ($github -and $code -eq 404) { throw '下载不到新版本：仓库是私有的，但没有设访问令牌，或者令牌没有这个仓库的权限。请在网页「系统设置 → 系统更新 → 访问令牌」检查。' }
        throw "下载失败：$($_.Exception.Message)。请检查服务器能不能上网（浏览器打开 github.com 试试），或者按部署指南 9.3 手动下载。"
    } }
    $unzip = Join-Path $UpdateDir 'zip'
    Expand-Archive -Path $zip -DestinationPath $unzip -Force
    # ZIP 里多一层文件夹（例如 shift-worklog-master），找到里面有 backend\app\main.py 的那个
    $found = Get-ChildItem -Path $unzip -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'backend\app\main.py') } | Select-Object -First 1
    if (-not $found) { throw '下载的文件里没有找到程序，请按部署指南 9.3 手动下载。' }
    $src = Join-Path $UpdateDir 'src'
    Move-Item -LiteralPath $found.FullName -Destination $src
    Write-Ok "已下载到 $src"
    return $src
}

# -Online / -FromFile：先下载新版本，再运行新下载的那份 update.ps1（用的是新版本的更新步骤）
if ($Online) {
    $src = Get-NewSource $UpdateZipUrl 'master' -Ask
    & (Join-Path $src 'deploy\windows\update.ps1')
    Remove-Item $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue
    return
}

if ($FromFile) {
    $requestFile = Join-Path $DataDir 'update-request.json'
    if (-not (Test-Path $requestFile)) { exit 0 }
    $age = (Get-Date) - (Get-Item $requestFile).LastWriteTime
    $req = Get-Content -Path $requestFile -Raw -Encoding UTF8 | ConvertFrom-Json
    Remove-Item -Path $requestFile -Force
    # 任务当时没启动、排队到现在才运行：已经没人在等了，不能突然停系统
    if ($age.TotalMinutes -gt 10) { exit 0 }
    $st = [pscustomobject]@{
        id = [string]$req.id; state = 'running'; step = 'download'; started = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'); at = ''
        sha = [string]$req.sha; by = [string]$req.by; by_id = $req.by_id; message = ''
    }
    Write-UpdateStatus $st
    $env:WORKRECORD_UPDATE_WEB = '1'
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
    try { Start-Transcript -Path (Join-Path $LogDir 'update.log') -Append | Out-Null } catch { Write-Note '没有写日志' }
    try {
        if ($st.sha -notmatch '^[0-9a-f]{40}$') { throw "版本号不对：$($st.sha)" }
        $src = Get-NewSource "$UpdateRepoUrl/archive/$($st.sha).zip" $st.sha
        & (Join-Path $src 'deploy\windows\update.ps1')
        $st.state = 'done'
    } catch {
        $st.state = 'failed'
        $st.message = $_.Exception.Message
        Write-Host "更新失败：$($st.message)"
    }
    Remove-Item $UpdateDir -Recurse -Force -ErrorAction SilentlyContinue
    $st.step = ''
    Write-UpdateStatus $st
    try { Stop-Transcript | Out-Null } catch { Write-Note '日志没有正常结束' }
    if ($st.state -ne 'done') { exit 1 }
    exit 0
}

# ================ 真正的更新（用本脚本所在目录的代码） ================
$Source = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if (-not (Test-Path $EnvFile)) { throw "没有找到 $EnvFile，看起来还没安装过。请先运行 install.ps1。" }
# 直接在 C:\WorkRecord\app 里换了代码再运行：没有旧程序可留，只能停了服务再构建，也不能自动退回
$inPlace = $Source.TrimEnd('\') -eq $AppDir.TrimEnd('\')

$npm = Find-Npm
$python = Find-Python
if (-not $python) { $python = Get-BasePython }   # 以 SYSTEM 运行时找不到只给某个用户装的 Python，用现在这份
if (-not (Test-Path $python) -or -not $npm) { throw '找不到 Python 或 Node.js，请先运行一次 install.ps1。' }

Write-Step '1/4 准备新版本（系统照常运行）'
Set-UpdateStep 'prepare'
$drive = Get-PSDrive -Name $Root.Substring(0, 1) -ErrorAction SilentlyContinue
if ($drive -and $drive.Free -lt 3GB) { throw "硬盘空间不够：$($drive.Name) 盘剩余不到 3 GB，请先清理。" }
if (-not $inPlace) {
    Build-Frontend $npm $Source
    if (Test-Path $VenvPy) {
        Write-Ok '下载 Python 依赖'   # 只下载到缓存、不安装，停服务以后装得快，也先确认能下载到
        Invoke-Native $VenvPy @('-m', 'pip', 'install', '--dry-run', '-r', (Join-Path $Source 'backend\requirements.txt'), '-q') '下载 Python 依赖'
    }
}

Write-Step '2/4 更新前先备份'
Set-UpdateStep 'backup'
Invoke-Backup

$wd = Get-ScheduledTask -TaskName $TaskWatchdog -ErrorAction SilentlyContinue
$wdWasEnabled = [bool]($wd -and $wd.State -ne 'Disabled')
$svcXml = Join-Path $ToolsDir "$SvcApp.xml"
$hadWincc = [bool](Get-Service -Name $SvcWincc -ErrorAction SilentlyContinue)
$winccXml = Join-Path $ToolsDir "$SvcWincc.xml"
$oldWinccXml = ''
if (Test-Path $winccXml) { $oldWinccXml = [IO.File]::ReadAllText($winccXml) }
$oldXml = ''
if (Test-Path $svcXml) { $oldXml = [IO.File]::ReadAllText($svcXml) }
$dump = ''
$dbBefore = ''
$replaced = $false    # 程序已经开始替换
$migrating = $false   # 数据库已经开始升级
try {
    Write-Step '3/4 停止服务、替换程序、升级数据库'
    if (-not $inPlace) { Copy-Mirror $AppDir $PreviousDir '保留原来的程序' }
    Set-UpdateStep 'install'
    Disable-Watchdog
    Stop-AppServices
    # 停了服务再备份一次数据库：上面备份之后录入的也在里面，退回时一条都不丢
    Invoke-Backup -DbOnly
    $target = ''
    if (Test-Path $BackupCfg) { $target = (Get-Content $BackupCfg -Raw -Encoding UTF8).Trim() }
    if (-not $target) { $target = Join-Path $Root 'backups' }
    $dump = (Get-ChildItem (Join-Path $target 'db') -Filter 'workrecord-*.dump' | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
    $dbBefore = Get-DbRevision
    if (-not $dbBefore) { throw '查不到数据库现在的结构版本' }   # 不知道原来是哪个版本就没法判断要不要退回，先不动

    $replaced = $true
    if ($inPlace) {
        Build-App $python $npm
    } else {
        Copy-Source $Source
        Copy-Mirror (Join-Path $Source 'backend\static') (Join-Path $Backend 'static') '复制网页文件'
        Install-PythonDeps $python
    }
    $migrating = $true
    Invoke-Migrate

    Write-Step '4/4 启动服务'
    Set-UpdateStep 'start'
    # 服务配置按新版本重写（现在直接用基础 Python 运行，停服务时不会再留下进程占着 8000 端口）
    if (Get-Service -Name $SvcApp -ErrorAction SilentlyContinue) {
        Write-Utf8NoBom $svcXml (Get-AppServiceXml (Get-PgServiceName))
        Write-Ok "已更新服务配置 $SvcApp.xml"
    }
    Install-WinccService
    Start-AppServices
    Wait-Health
} catch {
    $why = $_.Exception.Message
    Write-Note "更新出错：$why"
    if ($inPlace) {
        try { Start-AppServices } catch { Write-Note "服务启动失败：$($_.Exception.Message)" }
        throw "更新失败：$why"
    }
    Write-Step '自动退回原来的版本'
    try {
        Set-UpdateStep 'rollback'
        Stop-AppServices -Force
        if ($replaced) {
            Copy-Mirror $PreviousDir $AppDir '放回原来的程序'
            if (-not $hadWincc -and (Get-Service -Name $SvcWincc -ErrorAction SilentlyContinue)) {
                Invoke-WinSW $SvcWincc 'uninstall'
                Get-NetFirewallRule -Name 'WorkRecordWincc-UDP' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
            } elseif ($oldWinccXml) {
                Write-Utf8NoBom $winccXml $oldWinccXml
            }
            if ($oldXml) { Write-Utf8NoBom $svcXml $oldXml }
            try { Install-PythonDeps $python } catch { Write-Note "原来的依赖没有全部装回（一般不影响）：$($_.Exception.Message)" }
        }
        if ($migrating -and (Get-DbRevision) -ne $dbBefore) {
            # 数据库结构已经是新的，原来的程序用不了：恢复停服务时的备份（restore.ps1 会启动服务并等系统起来）
            $global:LASTEXITCODE = 0
            & (Join-Path $PSScriptRoot 'restore.ps1') $dump -Yes -SkipSafetyBackup -UpdateRollback
            if ($LASTEXITCODE -ne 0) { throw '数据库没有恢复成功，见 logs\restore.log' }
        } else {
            Start-AppServices
            Wait-Health
        }
    } catch {
        throw "更新失败：$why。自动退回也没有成功：$($_.Exception.Message)。请到服务器上处理，更新前的数据库备份是 $dump"
    }
    throw "更新失败，已自动退回原来的版本，数据没有丢。原因：$why"
} finally {
    if ($wdWasEnabled) { Enable-ScheduledTask -TaskName $TaskWatchdog -ErrorAction SilentlyContinue | Out-Null }
}

# 系统已经是新版本而且能打开了；下面这些出错只提示，不算更新失败
Set-UpdateStep 'finish'
try {
    Repair-BackupTask      # 以前装的备份任务用电池时不启动，改掉
    Register-Watchdog
    Register-AddressTask   # 网页「系统设置 → 访问地址」用（以前的版本没有这个任务）
    Register-RestoreTask   # 网页「系统设置 → 存储与备份 → 从备份恢复」用（以前的版本没有这个任务）
    Register-UpdateTask    # 网页「系统设置 → 系统更新」用（以前的版本没有这个任务）
    Write-Ok '看门狗已开启（每 5 分钟检查服务、备份、磁盘）'
} catch { Write-Note "计划任务没有全部更新：$($_.Exception.Message)" }
Update-MobileApk       # 安卓 App 安装包（有新版本才下载）
Write-Host ''
Write-Host '更新完成。手机打开系统时会提示「有新版本」，点刷新即可。' -ForegroundColor Green
