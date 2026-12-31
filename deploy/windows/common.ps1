# 工作记录系统 · Windows 部署公共函数（被 install / update / backup / uninstall 引用）
# 兼容 Windows PowerShell 5.1。本文件必须保存为 UTF-8 带 BOM，否则中文会乱码。

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
# 让本窗口里运行的所有 Python 程序都按 UTF-8 读写文件（中文 Windows 默认是 GBK，会读坏配置文件）
$env:PYTHONUTF8 = '1'

# ---------------- 路径 ----------------
$Root      = 'C:\WorkRecord'
if ($env:WORKRECORD_ROOT) { $Root = $env:WORKRECORD_ROOT }
$AppDir    = Join-Path $Root 'app'          # 程序（每次更新覆盖）
$DataDir   = Join-Path $Root 'data'         # 图片、HTTPS 证书（不会被更新覆盖）
$ToolsDir  = Join-Path $Root 'tools'        # caddy.exe、WinSW 服务包装程序
$LogDir    = Join-Path $Root 'logs'
$BackupCfg = Join-Path $DataDir 'backup-target.txt'
$Backend   = Join-Path $AppDir 'backend'
$Frontend  = Join-Path $AppDir 'frontend'
$VenvPy    = Join-Path $Backend '.venv\Scripts\python.exe'
$RunServer = Join-Path $Backend 'run_server.py'   # 服务的启动入口（见 Get-AppServiceXml）
$EnvFile   = Join-Path $Backend '.env'
$SvcWincc  = 'WorkRecordWincc'
$SvcApp    = 'WorkRecordApp'
$SvcCaddy  = 'WorkRecordCaddy'
$TaskBackup = 'WorkRecordBackup'
# 从这里下载最新代码：update.ps1 -Online 下载 master 分支的 ZIP，网页「系统更新」下载管理员确认的那个提交的 ZIP
# （backend/app/update_service.py 的 REPO_API 是同一个仓库）。设了只读令牌（见 Get-UpdateToken）时改从 $UpdateRepoApi 下载，仓库是私有的也能用
$UpdateRepoUrl = 'https://github.com/sy0814/shift-worklog'
$UpdateRepoApi = 'https://api.github.com/repos/sy0814/shift-worklog'
$UpdateZipUrl = "$UpdateRepoUrl/archive/refs/heads/master.zip"
if ($env:WORKRECORD_UPDATE_URL) { $UpdateZipUrl = $env:WORKRECORD_UPDATE_URL }
$TaskWatchdog = 'WorkRecordWatchdog'
# 安卓 App 安装包：GitHub Release「android-latest」（.github/workflows/android.yml 打包），update / install 时下载到 data\app
$MobileReleaseUrl = 'https://github.com/sy0814/shift-worklog/releases/download/android-latest'
$TaskUpdate = 'WorkRecordUpdate'   # 网页「系统设置 → 系统更新」由程序启动（没有定时触发），以 SYSTEM 运行 update.ps1 -FromFile
$UpdateDir = Join-Path $Root 'update'         # 更新时下载、构建新版本用的临时目录，更新完删掉（路径要短，node_modules 里的路径很长）
$PreviousDir = Join-Path $Root 'app-previous' # 更新前的程序，更新失败时自动退回用
$UpdateStatusFile = Join-Path $DataDir 'update-status.json'   # 网页发起的更新的进度和结果
$TaskRestore = 'WorkRecordRestore'   # 网页「系统设置 → 存储与备份 → 从备份恢复」由程序启动（没有定时触发），以 SYSTEM 运行 restore.ps1 -FromFile
$TaskAddress = 'WorkRecordSetAddress'   # 网页「系统设置 → 访问地址」保存后由程序启动（没有定时触发），以 SYSTEM 运行 set-address.ps1 -FromFile   # 看门狗：每 5 分钟检查服务、备份、磁盘（watchdog.ps1）

# Caddy：从官方 GitHub Releases 下载（caddyserver.com 的下载接口现在要登录，会返回 401）
$CaddyLatestApi = 'https://api.github.com/repos/caddyserver/caddy/releases/latest'
$CaddyFallbackVersion = '2.10.2'
$WinSWUrl = 'https://github.com/winsw/winsw/releases/download/v2.12.0/WinSW-x64.exe'

# ---------------- 输出 ----------------
function Write-Step([string]$Msg) { Write-Host ''; Write-Host "==> $Msg" -ForegroundColor Cyan }
function Write-Ok([string]$Msg)   { Write-Host "    $Msg" -ForegroundColor Green }
function Write-Note([string]$Msg) { Write-Host "    $Msg" -ForegroundColor Yellow }

function Assert-Admin {
    $p = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw '请右键「以管理员身份运行」PowerShell 后再执行本脚本。'
    }
}

# 运行外部程序，失败就停下并说明是哪一步
# 注意 Windows PowerShell 5.1 的两个坑：
#  - 外部程序写到错误输出的内容，在 $ErrorActionPreference='Stop' 下可能被当成致命错误 → 这里局部改成 Continue，只看退出码
#  - 传给外部程序的参数里如果有双引号，会被悄悄去掉 → 参数里不要带双引号
function Invoke-Native {
    param([Parameter(Mandatory)][string]$File, [string[]]$Arguments = @(), [Parameter(Mandatory)][string]$What)
    $ErrorActionPreference = 'Continue'
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) {
        $hint = Get-ExitCodeHint $LASTEXITCODE
        if ($hint) { $hint = "：$hint" }
        throw "$What 失败（退出码 $LASTEXITCODE$hint）。请看上面的输出。"
    }
}

# Windows 程序「没跑起来 / 崩溃」的常见退出码（负数 = 0xC0000xxx）是什么意思；普通的错误退出码返回空。
# $Lang：zh / sr / en（看门狗按网页上设的报警语言传；安装、更新脚本是中文的，用默认）
function Get-ExitCodeHint([long]$Code, [string]$Lang = 'zh') {
    $map = @{
        '-1073741515' = @('程序缺少 DLL 文件，安装不完整（被部分卸载、删除或被杀毒软件隔离），请重装这个软件', 'Programu nedostaje DLL fajl, instalacija je nepotpuna (delimično deinstalirana, obrisana ili u karantinu antivirusa); ponovo instalirajte taj program', 'The program is missing a DLL, the installation is incomplete (partly uninstalled, deleted or quarantined by the antivirus); reinstall that software')   # 0xC0000135
        '-1073741701' = @('程序的 DLL 文件损坏或 32 / 64 位不匹配，请重装这个软件', 'DLL fajl programa je oštećen ili ne odgovara 32 / 64 bita; ponovo instalirajte taj program', 'A DLL of the program is damaged or the 32 / 64 bit does not match; reinstall that software')   # 0xC000007B
        '-1073741819' = @('程序崩溃（内存访问错误）', 'Program se srušio (greška pristupa memoriji)', 'The program crashed (memory access violation)')   # 0xC0000005
        '-1073740791' = @('程序崩溃（内部错误）', 'Program se srušio (interna greška)', 'The program crashed (internal error)')   # 0xC0000409
        '-1073741510' = @('程序被中断（关机或按了 Ctrl+C）', 'Program je prekinut (gašenje računara ili Ctrl+C)', 'The program was interrupted (shutdown or Ctrl+C)')   # 0xC000013A
        '-1073741801' = @('内存不够', 'Nema dovoljno memorije', 'Not enough memory')   # 0xC0000017
    }
    $k = [string]$Code
    if (-not $map.ContainsKey($k)) { return '' }
    $i = 0
    if ($Lang -eq 'sr') { $i = 1 } elseif ($Lang -eq 'en') { $i = 2 }
    return $map[$k][$i]
}

function Update-PathFromRegistry {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

function New-RandomString([int]$Length = 40) {
    $chars = 'abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'.ToCharArray()
    $bytes = New-Object byte[] $Length
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    -join ($bytes | ForEach-Object { $chars[$_ % $chars.Length] })
}

# 文件正被别的程序短暂占用（例如服务程序正在读它的配置）时每秒重试一次，最多 15 次；其他错误马上报
function Write-Utf8NoBom([string]$Path, [string]$Text) {
    for ($i = 1; ; $i++) {
        try {
            [IO.File]::WriteAllText($Path, $Text, (New-Object Text.UTF8Encoding $false))
            return
        } catch {
            $code = $_.Exception.GetBaseException().HResult
            # 0x80070020 = 共享冲突，0x80070021 = 文件被锁
            if ($i -ge 15 -or ($code -ne -2147024864 -and $code -ne -2147024863)) { throw }
            Start-Sleep -Seconds 1
        }
    }
}

# 读 backend\.env（KEY=VALUE）
function Read-EnvFile([string]$Path) {
    $h = @{}
    if (Test-Path $Path) {
        foreach ($line in [IO.File]::ReadAllLines($Path)) {
            if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') { $h[$Matches[1]] = $Matches[2].Trim() }
        }
    }
    return $h
}

# ---------------- 依赖查找 ----------------
function Find-Python {
    # 注意：Windows 自带的 python.exe「应用执行别名」会打开应用商店，要排除 WindowsApps
    $cands = @()
    $cands += Get-ChildItem 'C:\Program Files\Python31*\python.exe' -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object { $_.FullName }
    $cands += Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python31*\python.exe" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object { $_.FullName }
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notmatch 'WindowsApps') { $cands += $cmd.Source }
    $ErrorActionPreference = 'Continue'  # 只在本函数内生效
    foreach ($c in $cands) {
        # 用 --version 判断版本（不能用 -c "代码"：PowerShell 5.1 会吞掉参数里的双引号）
        $v = (& $c --version 2>&1 | Out-String)
        if ($v -match 'Python (\d+)\.(\d+)') {
            if ([int]$Matches[1] -eq 3 -and [int]$Matches[2] -ge 11) { return $c }
        }
    }
    return $null
}

function Find-Npm {
    $p = 'C:\Program Files\nodejs\npm.cmd'
    if (Test-Path $p) { return $p }
    $cmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

function Find-PgBin {
    $psql = Get-ChildItem 'C:\Program Files\PostgreSQL\*\bin\psql.exe' -ErrorAction SilentlyContinue |
        Sort-Object { [int]($_.Directory.Parent.Name -replace '\D', '') } -Descending | Select-Object -First 1
    if ($psql) { return $psql.DirectoryName }
    return $null
}

function Get-PgServiceName {
    $s = Get-Service -Name 'postgresql*' -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1
    if ($s) { return $s.Name }
    return $null
}

# 下载 caddy.exe 到 tools 目录：先问 GitHub 最新版本，失败就用固定版本
function Install-Caddy([string]$Target) {
    $ver = $CaddyFallbackVersion
    try {
        $rel = Invoke-RestMethod -UseBasicParsing -Uri $CaddyLatestApi -Headers @{ 'User-Agent' = 'workrecord-installer' } -TimeoutSec 20
        if ($rel.tag_name) { $ver = $rel.tag_name.TrimStart('v') }
    } catch { Write-Note "查询 Caddy 最新版本失败，使用 $ver" }
    $url = "https://github.com/caddyserver/caddy/releases/download/v$ver/caddy_${ver}_windows_amd64.zip"
    $zip = Join-Path $env:TEMP "caddy_$ver.zip"
    $dir = Join-Path $env:TEMP "caddy_$ver"
    try {
        Write-Ok "下载 $url"
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip
        if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
        Expand-Archive -Path $zip -DestinationPath $dir -Force
        Copy-Item (Join-Path $dir 'caddy.exe') $Target -Force
    } catch {
        throw @"
下载 Caddy 失败：$($_.Exception.Message)
请手动下载后放到指定位置，再重新运行本脚本（脚本发现文件已存在就会跳过下载）：
  1. 浏览器打开 https://github.com/caddyserver/caddy/releases/latest
  2. 在 Assets 里下载 caddy_<版本号>_windows_amd64.zip（不要选 arm64）
  3. 解压，把里面的 caddy.exe 复制到 $Target
"@
    } finally {
        Remove-Item $zip, $dir -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# ---------------- 程序文件 ----------------
# 把源码复制到 C:\WorkRecord\app。/MIR 会删掉目标里多余的旧文件，但被排除的不会动：
# 虚拟环境 .venv、配置 .env、前端构建结果 static、node_modules、数据 data。
function Copy-Source([string]$Source) {
    if (-not (Test-Path (Join-Path $Source 'backend\app\main.py'))) { throw "源码目录不对：$Source（里面应该有 backend、frontend、deploy）" }
    New-Item -ItemType Directory -Force -Path $AppDir | Out-Null
    & robocopy $Source $AppDir /MIR /XD .git node_modules .venv data static __pycache__ .pytest_cache /XF .env /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "复制程序文件失败（robocopy 退出码 $LASTEXITCODE）" }
    $global:LASTEXITCODE = 0
}

# 建 Python 虚拟环境、装依赖
function Install-PythonDeps([string]$Python) {
    if (-not (Test-Path $VenvPy)) {
        Write-Ok '创建 Python 虚拟环境'
        Invoke-Native $Python @('-m', 'venv', (Join-Path $Backend '.venv')) '创建虚拟环境'
    }
    Write-Ok '安装 Python 依赖（第一次要几分钟）'
    Invoke-Native $VenvPy @('-m', 'pip', 'install', '--upgrade', 'pip', '-q') '升级 pip'
    Invoke-Native $VenvPy @('-m', 'pip', 'install', '-r', (Join-Path $Backend 'requirements.txt'), '-q') '安装 Python 依赖'
}

# 构建网页：在 $SourceRoot\frontend 里构建，结果在 $SourceRoot\backend\static
function Build-Frontend([string]$Npm, [string]$SourceRoot) {
    Write-Ok '构建网页（第一次要几分钟）'
    $env:Path = (Split-Path $Npm -Parent) + ';' + $env:Path   # 计划任务以 SYSTEM 运行时，PATH 里不一定有 node
    Push-Location (Join-Path $SourceRoot 'frontend')
    try {
        Invoke-Native $Npm @('ci', '--no-audit', '--no-fund', '--loglevel=error') '安装前端依赖（npm ci）'
        Invoke-Native $Npm @('run', 'build') '构建前端（npm run build）'
    } finally { Pop-Location }
    if (-not (Test-Path (Join-Path $SourceRoot 'backend\static\index.html'))) { throw '前端构建后没有找到 backend\static\index.html' }
}

function Build-App([string]$Python, [string]$Npm) {
    Install-PythonDeps $Python
    Build-Frontend $Npm $AppDir
}

# 整个目录照搬（多余的删掉）；虚拟环境、node_modules、配置 .env 不动
function Copy-Mirror([string]$From, [string]$To, [string]$What) {
    & robocopy $From $To /MIR /XD .venv node_modules __pycache__ /XF .env /R:5 /W:2 /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "$What 失败（robocopy 退出码 $LASTEXITCODE）" }
    $global:LASTEXITCODE = 0
}

# 数据库结构升级到最新版本（Alembic 迁移，数据保留）。单独执行，出错能直接在窗口里看到
function Invoke-Migrate {
    Write-Ok '升级数据库结构（已有数据保留）'
    Push-Location $Backend
    try {
        Invoke-Native $VenvPy @('-m', 'alembic', 'upgrade', 'head') '数据库升级'
        Write-Ok '数据库已是最新版本'
    } finally { Pop-Location }
}

# 数据库现在的结构版本（迁移号）；查不到返回空
function Get-DbRevision {
    $ErrorActionPreference = 'Continue'
    Push-Location $Backend
    try { $out = & $VenvPy -m alembic current } finally { Pop-Location }
    $code = $LASTEXITCODE
    $global:LASTEXITCODE = 0
    if ($code -eq 0 -and "$out" -match '(\w+)') { return $Matches[1] }
    return ''
}

# 运行 backup.ps1，失败就停下
function Invoke-Backup([switch]$DbOnly) {
    $global:LASTEXITCODE = 0
    & (Join-Path $PSScriptRoot 'backup.ps1') -DbOnly:$DbOnly
    if ($LASTEXITCODE -ne 0) { throw '更新前的备份没有成功，为了安全没有更新。原因见 logs\backup.log（备份盘接上了吗？）' }
}

# ---------------- 网页发起的更新：进度 ----------------
# update.ps1 -FromFile 设 WORKRECORD_UPDATE_WEB=1；在服务器上手动更新时不写
function Write-UpdateStatus($Status) {
    $Status.at = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Write-Utf8NoBom $UpdateStatusFile ($Status | ConvertTo-Json)
}

function Set-UpdateStep([string]$Step) {
    if ($env:WORKRECORD_UPDATE_WEB -ne '1') { return }
    $st = Get-Content -Path $UpdateStatusFile -Raw -Encoding UTF8 | ConvertFrom-Json
    $st.step = $Step
    Write-UpdateStatus $st
}

# ---------------- 服务 ----------------
function Invoke-WinSW([string]$Name, [string]$Command) {
    $ErrorActionPreference = 'Continue'
    $exe = Join-Path $ToolsDir "$Name.exe"
    if (-not (Test-Path $exe)) { return }
    & $exe $Command | Out-Host
    $global:LASTEXITCODE = 0
}

# 基础 Python（venv 是从它建的，写在 .venv\pyvenv.cfg 的 home 里）
function Get-BasePython {
    $cfg = Join-Path $Backend '.venv\pyvenv.cfg'
    if (Test-Path $cfg) {
        foreach ($line in (Get-Content -Path $cfg -Encoding UTF8)) {
            if ($line -match '^\s*home\s*=\s*(.+?)\s*$') {
                $exe = Join-Path $Matches[1] 'python.exe'
                if (Test-Path $exe) { return $exe }
            }
        }
    }
    return $VenvPy
}

# 接收服务做磁盘保护、网页显示剩余空间，两处都应使用 PostgreSQL 数据目录所在盘。
function Get-WinccDisk([string]$PgService) {
    if ($PgService) {
        $service = Get-CimInstance Win32_Service -Filter "Name='$PgService'" -ErrorAction SilentlyContinue
        if ($service -and $service.PathName -match '(?i)\s-D\s+"?([A-Z]:\\)') { return $Matches[1] }
    }
    return [IO.Path]::GetPathRoot($DataDir)
}

# 程序服务的 WinSW 配置。直接用基础 Python 运行 run_server.py，不用 .venv\Scripts\python.exe：
# 后者只是个转接程序，会再启动一个真正的 Python；停服务时真正的那个可能留下来一直占着 8000 端口，
# 之后服务就再也启动不了（日志里报 10048）。install、update 都用这里生成，update 会覆盖旧配置。
function Get-AppServiceXml([string]$PgService) {
    $py = Get-BasePython
    $depend = ''
    if ($PgService) { $depend = "  <depend>$PgService</depend>" }
    return @"
<service>
  <id>$SvcApp</id>
  <name>WorkRecord App</name>
  <description>工作记录系统（交接班 / 工作安排）后台程序</description>
  <executable>$py</executable>
  <arguments>"$RunServer" app.main:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips 127.0.0.1</arguments>
  <workingdirectory>$Backend</workingdirectory>
  <startmode>Automatic</startmode>
$depend
  <onfailure action="restart" delay="10 sec"/>
  <onfailure action="restart" delay="30 sec"/>
  <resetfailure>1 hour</resetfailure>
  <stoptimeout>15 sec</stoptimeout>
  <env name="PYTHONIOENCODING" value="utf-8"/>
  <env name="WINCC_DISK" value="$(Get-WinccDisk $PgService)"/>
  <env name="PYTHONUTF8" value="1"/>
  <logpath>$LogDir</logpath>
  <log mode="roll-by-size"><sizeThreshold>10240</sizeThreshold><keepFiles>8</keepFiles></log>
</service>
"@
}

# 使用 WinSW 默认的 LocalSystem。接收进程每 5 秒读取数据库，只在来源或端口变化时更新专用防火墙规则。
function Get-WinccServiceXml {
    $py = Get-BasePython
    $pg = Get-PgServiceName
    $depend = ''
    $disk = Get-WinccDisk $pg
    if ($pg) { $depend = "  <depend>$pg</depend>" }
    return @"
<service>
  <id>$SvcWincc</id>
  <name>WorkRecord WinCC</name>
  <description>MICA WinCC UDP 接收、汇总与报表</description>
  <executable>$py</executable>
  <arguments>"$Backend\run_wincc.py"</arguments>
  <workingdirectory>$Backend</workingdirectory>
  <startmode>Automatic</startmode>
$depend
  <onfailure action="restart" delay="10 sec"/>
  <onfailure action="restart" delay="30 sec"/>
  <resetfailure>1 hour</resetfailure>
  <stoptimeout>30 sec</stoptimeout>
  <env name="WINCC_SERVICE" value="1"/>
  <env name="WINCC_DISK" value="$disk"/>
  <env name="WINCC_STATUS" value="$DataDir\wincc-status.txt"/>
  <env name="PYTHONUTF8" value="1"/>
  <logpath>$LogDir</logpath>
  <log mode="roll-by-size"><sizeThreshold>10240</sizeThreshold><keepFiles>8</keepFiles></log>
</service>
"@
}

# 旧版升级时复用已经安装的同一份 WinSW，不需要停机下载。
function Install-WinccService {
    $exe = Join-Path $ToolsDir "$SvcWincc.exe"
    if (-not (Test-Path $exe)) { Copy-Item (Join-Path $ToolsDir "$SvcApp.exe") $exe }
    Write-Utf8NoBom (Join-Path $ToolsDir "$SvcWincc.xml") (Get-WinccServiceXml)
    if (-not (Get-Service -Name $SvcWincc -ErrorAction SilentlyContinue)) {
        Invoke-Native $exe @('install') "注册服务 $SvcWincc"
    }
}

# 服务已经停了、8000 端口却还被 Python 占着（以前的版本停服务后会留下这种进程）：结束它。
# 不是 Python 的程序占着就只提示，不动它。
function Stop-StaleApp {
    $ErrorActionPreference = 'Continue'
    foreach ($c in @(Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)) {
        $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
        if (-not $p) { continue }
        if ($p.ProcessName -like 'python*') {
            Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
            Write-Note "已结束占着 8000 端口的残留进程 $($p.ProcessName)（$($p.Id)）"
        } else {
            Write-Note "8000 端口被 $($p.ProcessName)（$($p.Id)）占用，不是本系统的程序，请手动处理"
        }
    }
}

# 停一个服务，停不下来才报错。程序一启动就崩溃时，Windows 每隔 10～30 秒又把它拉起来（服务配置的 onfailure），
# 正好在这时候停，Stop-Service 会报「stop failed」；以前自动退回就断在这里。所以报错时看实际状态，没停就再试
function Stop-OneService([string]$Name) {
    $why = ''
    for ($i = 0; $i -lt 6; $i++) {
        if ($i -gt 0) { Start-Sleep -Seconds 3 }
        if ((Get-Service -Name $Name).Status -eq 'Stopped') { return }
        try { Stop-Service -Name $Name -Force -ErrorAction Stop } catch { $why = $_.Exception.Message }
    }
    if ((Get-Service -Name $Name).Status -ne 'Stopped') { throw "服务 $Name 停不下来。$why" }
}

# 服务停着，但看起来是自己崩溃停的（退出码不是 0，也不是 1077「开机后没启动过」）；查不到就当成是，宁可多等
function Test-CrashStopped([string]$Name) {
    for ($i = 0; $i -lt 5; $i++) {
        # 状态和退出码要一次读出来：分两次读，中间正好被拉起来的话，读到的是运行中的退出码 0，会漏掉
        $svc = $null
        try { $svc = Get-CimInstance Win32_Service -Filter "Name='$Name'" -ErrorAction Stop } catch { Write-Note "查不到服务 $Name 的状态：$($_.Exception.Message)" }
        if (-not $svc) { Start-Sleep -Seconds 1; continue }
        if ($svc.State -ne 'Stopped') { Stop-OneService $Name; continue }
        return ($svc.ExitCode -ne 0 -and $svc.ExitCode -ne 1077)
    }
    return $true
}

# 服务崩溃后，Windows 排了一次重新启动，过 10～30 秒才执行，停服务、去掉失败恢复都取消不了它。所以先把服务设成「禁用」，
# 等这一次过去（启动会被 Windows 拒绝），再改回原来的启动类型。等待时间要比服务配置里 onfailure 最长的 delay（30 秒）长。
# 只禁用这几十秒、在这里就改回来，不留给后面的步骤：正好在这几十秒里断电或被强行结束，才会留下「禁用」，要手动改回
function Clear-PendingRestart([string[]]$Names) {
    $modes = @{}
    foreach ($n in $Names) {
        $mode = [string](Get-Service -Name $n).StartType
        if ($mode -ne 'Disabled') { $modes[$n] = $mode }   # 本来就禁用的不会被拉起来，也不改它
    }
    if (-not $modes.Count) { return }
    Write-Ok "等 40 秒，确认 Windows 不会再把崩溃的服务拉起来（$(@($modes.Keys) -join '、')）"
    $failed = @()
    try {
        foreach ($n in @($modes.Keys)) { Set-Service -Name $n -StartupType Disabled }
        foreach ($n in @($modes.Keys)) { Stop-OneService $n }   # 禁用之前那一瞬间可能已经被拉起来了
        Start-Sleep -Seconds 40
    } finally {
        foreach ($n in @($modes.Keys)) {
            for ($i = 1; $i -le 5; $i++) {
                try { Set-Service -Name $n -StartupType $modes[$n]; break } catch {
                    if ($i -eq 5) { $failed += "$n → $($modes[$n])（$($_.Exception.Message)）" } else { Start-Sleep -Seconds 2 }
                }
            }
        }
        if ($failed.Count) { throw "服务的启动类型没有改回来，请在「服务」里手动改：$($failed -join '；')" }
    }
}

# -Force：不管退出码，三个服务都防一遍。更新失败退回时用：服务刚反复崩溃过，早先排的重启可能还没到时间，
# 而服务后来又正常停过一次的话，退出码是 0，看不出来
function Stop-AppServices([switch]$Force) {
    $names = @(@($SvcCaddy, $SvcWincc, $SvcApp) | Where-Object { Get-Service -Name $_ -ErrorAction SilentlyContinue })
    foreach ($n in $names) {
        if ((Get-Service -Name $n).Status -ne 'Stopped') { Write-Ok "停止服务 $n"; Stop-OneService $n }
    }
    # 已经是 Stopped 的也要看：可能只是崩溃后还没重新拉起来
    $guard = @($names | Where-Object { $Force -or (Test-CrashStopped $_) })
    if ($guard.Count) {
        Clear-PendingRestart $guard
        foreach ($n in $names) { Stop-OneService $n }   # Caddy 被拉起来时会连带启动程序服务，最后都再确认一遍
    }
    if ($names -contains $SvcApp) {
        Start-Sleep -Seconds 2
        Stop-StaleApp
    }
}

function Start-AppServices {
    foreach ($n in @($SvcApp, $SvcWincc, $SvcCaddy)) {
        $s = Get-Service -Name $n -ErrorAction SilentlyContinue
        if (-not $s) { continue }
        if ($n -eq $SvcApp -and $s.Status -ne 'Running') { Stop-StaleApp }
        Write-Ok "启动服务 $n"; Start-Service -Name $n
    }
}

# 计划任务默认「用电池时不启动」（笔记本没插电、接了 USB 的 UPS 也可能算）：schtasks /Run 照样返回成功，任务却一直排队（Queued）。
# 所以建任务时都带 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries；备份任务只在 install 时建，更新时用这个函数补上，时间等设置不动
function Repair-BackupTask {
    $task = Get-ScheduledTask -TaskName $TaskBackup -ErrorAction SilentlyContinue
    if (-not $task) { return }
    $task.Settings.DisallowStartIfOnBatteries = $false
    $task.Settings.StopIfGoingOnBatteries = $false
    Set-ScheduledTask -InputObject $task | Out-Null
}

# 看门狗计划任务：每 5 分钟运行 watchdog.ps1（服务停了先尝试启动再报警；备份失败、磁盘快满也报警）
function Register-Watchdog {
    $wdScript = Join-Path $AppDir 'deploy\windows\watchdog.ps1'
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$wdScript`""
    $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Minutes 5)
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 4)
    Register-ScheduledTask -TaskName $TaskWatchdog -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
}

# 改访问地址的计划任务：网页上保存新地址后，程序用 schtasks /Run 启动它（程序服务自己不能重启 HTTPS 服务）
function Register-AddressTask {
    $script = Join-Path $AppDir 'deploy\windows\set-address.ps1'
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`" -FromFile"
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
    Register-ScheduledTask -TaskName $TaskAddress -Action $action -Principal $principal -Settings $settings -Force | Out-Null
}

# 从备份恢复的计划任务：网页上选好备份、确认后，程序用 schtasks /Run 启动它（程序服务自己不能停自己、也不能动数据库结构）
function Register-RestoreTask {
    $script = Join-Path $AppDir 'deploy\windows\restore.ps1'
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`" -FromFile"
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
    Register-ScheduledTask -TaskName $TaskRestore -Action $action -Principal $principal -Settings $settings -Force | Out-Null
}

# 在线更新的计划任务：网页上确认后，程序用 schtasks /Run 启动它（程序不能一边运行一边替换自己）
function Register-UpdateTask {
    # 正在由这个任务更新时不重新注册自己（下次在服务器上运行 update.ps1 / install.ps1 时会更新设置）
    if ($env:WORKRECORD_UPDATE_WEB -eq '1') { return }
    $script = Join-Path $AppDir 'deploy\windows\update.ps1'
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`" -FromFile"
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
    Register-ScheduledTask -TaskName $TaskUpdate -Action $action -Principal $principal -Settings $settings -Force | Out-Null
}

# 从私有仓库下载用的 GitHub 只读令牌，没有就返回空（仓库公开时不需要）。不要把它写到屏幕或日志里。和网页用同一个：
# 先看网页「系统设置 → 系统更新 → 访问令牌」存的（加密在数据库里，由程序解密），没有再看 backend\.env 的 GITHUB_UPDATE_TOKEN
function Get-UpdateToken {
    $ErrorActionPreference = 'Continue'   # 只在本函数内生效：程序写到错误输出的内容不当成致命错误
    # update.ps1 -Online 刚才让人输入的（只在内存里，新版本的 update.ps1 由它调用，看得到这个变量）
    $typed = Get-Variable -Name TypedToken -ValueOnly -ErrorAction SilentlyContinue
    if ($typed) { return $typed }
    $ok = '^[A-Za-z0-9_.\-]{20,2000}$'
    if ((Test-Path $VenvPy) -and (Test-Path (Join-Path $Backend 'app\update_token.py'))) {
        Push-Location $Backend   # 程序从当前目录读 .env
        try {
            $out = "$(& $VenvPy -m app.update_token 2>$null)".Trim()
            if ($LASTEXITCODE -eq 0 -and $out -match $ok) { return $out }
        } catch {
            Write-Note '没有读到网页上设的访问令牌'
        } finally { Pop-Location }
    }
    $envToken = "$((Read-EnvFile $EnvFile)['GITHUB_UPDATE_TOKEN'])"
    if ($envToken -match $ok) { return $envToken }
    return ''
}

# 只能用在 $UpdateRepoApi 的地址上。GitHub 会转到带临时签名的下载地址，转过去时 PowerShell 自己会去掉 Authorization
function Get-GitHubHeader([string]$Token, [string]$Accept = 'application/vnd.github+json') {
    return @{ Authorization = "Bearer $Token"; Accept = $Accept }
}

function Update-MobileApk {
    # 下载最新的安卓 App 安装包到 data\app（workrecord.apk + version.txt），手机从 http://服务器地址/app.apk 下载安装。
    # 版本没变就跳过；下载失败只提示，不影响系统更新
    $dir = Join-Path $DataDir 'app'
    $tmpVer = Join-Path $env:TEMP 'workrecord-app-version.txt'
    $tmpApk = Join-Path $env:TEMP 'workrecord-app.apk'
    $verReq = @{ Uri = "$MobileReleaseUrl/version.txt" }
    $apkReq = @{ Uri = "$MobileReleaseUrl/workrecord.apk" }
    $oldProgress = $ProgressPreference
    $ProgressPreference = 'SilentlyContinue'   # PowerShell 5.1 显示进度条时下载很慢
    try {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
        $token = Get-UpdateToken
        if ($token) {   # 私有仓库的安装包只能按编号从 API 下载
            $rel = Invoke-RestMethod -UseBasicParsing -TimeoutSec 30 -Uri "$UpdateRepoApi/releases/tags/android-latest" -Headers (Get-GitHubHeader $token)
            $h = Get-GitHubHeader $token 'application/octet-stream'
            $verReq = @{ Uri = [string]($rel.assets | Where-Object { $_.name -eq 'version.txt' }).url; Headers = $h }
            $apkReq = @{ Uri = [string]($rel.assets | Where-Object { $_.name -eq 'workrecord.apk' }).url; Headers = $h }
        }
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 30 @verReq -OutFile $tmpVer
        $ver = (Get-Content -Raw -Encoding UTF8 $tmpVer).Trim()
        $apk = Join-Path $dir 'workrecord.apk'
        $verFile = Join-Path $dir 'version.txt'
        $cur = ''
        if (Test-Path $verFile) { $cur = (Get-Content -Raw -Encoding UTF8 $verFile).Trim() }
        if ($ver -and $ver -eq $cur -and (Test-Path $apk)) {
            Write-Ok "安卓 App 已是最新版本 $ver"
            return
        }
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 600 @apkReq -OutFile $tmpApk
        Move-Item -Path $tmpApk -Destination $apk -Force
        Write-Utf8NoBom $verFile $ver
        Write-Ok "安卓 App $ver 已下载：手机浏览器打开 http://服务器地址/app.apk 安装"
    } catch {
        Write-Note "安卓 App 安装包没下载成功（不影响系统，可以稍后再运行 update.ps1 -Online）：$($_.Exception.Message)"
    } finally {
        $ProgressPreference = $oldProgress
        Remove-Item -LiteralPath $tmpVer, $tmpApk -Force -ErrorAction SilentlyContinue
    }
}

# 更新、恢复、卸载时先暂停看门狗（正在检查的那一次也停掉），免得它把刚停下的服务又启动起来
function Disable-Watchdog {
    Disable-ScheduledTask -TaskName $TaskWatchdog -ErrorAction SilentlyContinue | Out-Null
    Stop-ScheduledTask -TaskName $TaskWatchdog -ErrorAction SilentlyContinue
}

function Wait-Health {
    Write-Ok '等待系统启动……'
    for ($i = 0; $i -lt 60; $i++) {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 -Uri 'http://127.0.0.1:8000/api/health'
            if ($r.StatusCode -eq 200) { Write-Ok '系统已启动'; return }
        } catch { Start-Sleep -Seconds 2 }
    }
    throw "系统 60 秒内没有启动成功。请查看日志：$LogDir\$SvcApp.err.log"
}
