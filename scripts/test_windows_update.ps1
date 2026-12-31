# 在真的 Windows 上测安装和更新（CI 的 windows-update.yml 用，会装服务、建数据库，不要在正式服务器上运行）：
#  1. 用 install.ps1 装好
#  2. 像网页那样写 update-request.json、启动计划任务 WorkRecordUpdate（SYSTEM），更新到这个提交
#  3. 程序反复崩溃、服务正好在两次重启之间（Stopped）时停服务：不能再被 Windows 的失败恢复拉起来
#  4. 更新到一个「数据库升级了、但是程序起不来」的坏版本：要自动退回原来的程序和数据库，数据一条不丢
# 兼容 Windows PowerShell 5.1，UTF-8 带 BOM。
param([Parameter(Mandatory)][string]$Sha)

$ErrorActionPreference = 'Stop'
if (-not $env:CI) { throw '只在 CI 里运行' }
$repo = Split-Path -Parent $PSScriptRoot
$root = 'C:\WorkRecord'
$backend = "$root\app\backend"
$pgBin = (Get-ChildItem 'C:\Program Files\PostgreSQL\*\bin\psql.exe' | Select-Object -First 1).DirectoryName
$dbPass = 'citest'

function Assert([bool]$Ok, [string]$What) {
    if (-not $Ok) { throw "没通过：$What" }
    Write-Host "通过：$What" -ForegroundColor Green
}
function Sql([string]$User, [string]$Pass, [string]$Db, [string]$Q) {
    $ErrorActionPreference = 'Continue'
    $env:PGPASSWORD = $Pass
    $out = & "$pgBin\psql.exe" -h 127.0.0.1 -U $User -d $Db -v ON_ERROR_STOP=1 -tAc $Q
    Remove-Item Env:\PGPASSWORD   # 免得传给被测的脚本
    if ($LASTEXITCODE -ne 0) { throw "SQL 失败：$Q" }
    return "$out".Trim()
}
function AppSql([string]$Q) { return Sql 'workrecord' $dbPass 'workrecord' $Q }
# 打印服务管理器从某时起的事件，返回其中 WorkRecordApp（显示名 WorkRecord App）的事件号（7031 = 崩溃并排了重启，7032 = 重启没有成功）
function ScmEvents([datetime]$From) {
    $ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Service Control Manager'; StartTime = $From } -ErrorAction SilentlyContinue | Sort-Object TimeCreated)
    foreach ($e in $ev) { Write-Host "$($e.TimeCreated.ToString('HH:mm:ss'))  $($e.Id)  $($e.Message)" }
    return @($ev | Where-Object { $_.Message -like '*WorkRecord App*' } | ForEach-Object { $_.Id })
}
function Healthy {
    try { return (Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 'http://127.0.0.1:8000/api/health').StatusCode -eq 200 } catch { return $false }
}

try {
    Write-Host '=== 1. 安装'
    Stop-Service W3SVC, WAS -Force -ErrorAction SilentlyContinue   # GitHub 的机器自带 IIS，占着 80 端口
    $svc = Get-Service 'postgresql*' | Select-Object -First 1
    Set-Service $svc.Name -StartupType Automatic
    Start-Service $svc.Name
    Sql 'postgres' 'root' 'postgres' "CREATE ROLE workrecord WITH LOGIN PASSWORD '$dbPass'" | Out-Null
    Sql 'postgres' 'root' 'postgres' "CREATE DATABASE workrecord OWNER workrecord ENCODING 'UTF8' TEMPLATE template0" | Out-Null
    New-Item -ItemType Directory -Force -Path $backend | Out-Null
    $envText = "DATABASE_URL=postgresql+psycopg://workrecord:$dbPass@127.0.0.1:5432/workrecord`r`nSECRET_KEY=ci-only-not-a-real-secret-0123456789abcdef`r`nADMIN_PASSWORD=admin12345`r`nUPLOAD_DIR=C:/WorkRecord/data/uploads`r`n"
    [IO.File]::WriteAllText("$backend\.env", $envText, (New-Object Text.UTF8Encoding $false))
    & "$repo\deploy\windows\install.ps1" -SiteHosts '127.0.0.1' -BackupTarget "$root\backups"
    Assert (Healthy) '安装后系统能打开'
    AppSql "CREATE TABLE ci_probe (v text); INSERT INTO ci_probe VALUES ('kept')" | Out-Null

    Write-Host '=== 2. 网页发起的更新'
    # 用只读令牌下载程序和安卓安装包（仓库改成私有以后只能这样）。先看 .env 里的读不读得到，再换成像网页那样加密存库的，更新用后一种
    Assert ([bool]$env:CI_GITHUB_TOKEN) '有 GitHub 令牌'
    [IO.File]::AppendAllText("$backend\.env", "GITHUB_UPDATE_TOKEN=$($env:CI_GITHUB_TOKEN)`r`n")
    function ScriptToken { . "$repo\deploy\windows\common.ps1"; return Get-UpdateToken }
    Assert ((ScriptToken) -ceq $env:CI_GITHUB_TOKEN) '脚本读得到 .env 里的令牌'
    [IO.File]::WriteAllText("$backend\.env", $envText, (New-Object Text.UTF8Encoding $false))
    Assert (-not (ScriptToken)) '没有令牌时返回空'
    $py = @'
import os
from app import secretbox
from app.db import SessionLocal
from app.models import AppSetting
with SessionLocal() as db:
    db.add(AppSetting(key="update_token", value={"token_enc": secretbox.encrypt(os.environ["CI_GITHUB_TOKEN"]), "expires": None}))
    db.commit()
'@
    [IO.File]::WriteAllText("$env:TEMP\ci_token.py", $py, (New-Object Text.UTF8Encoding $false))
    Push-Location $backend
    $env:PYTHONPATH = $backend
    & "$backend\.venv\Scripts\python.exe" "$env:TEMP\ci_token.py"
    $saved = $LASTEXITCODE
    Remove-Item Env:\PYTHONPATH
    Pop-Location
    Assert ($saved -eq 0) '令牌加密存进了数据库'
    Assert ((ScriptToken) -ceq $env:CI_GITHUB_TOKEN) '脚本读得到数据库里的令牌'
    $TypedToken = 'ci-typed'
    Assert ((ScriptToken) -ceq 'ci-typed') '窗口里输入的令牌优先'
    Remove-Variable TypedToken
    Remove-Item "$root\data\app" -Recurse -Force -ErrorAction SilentlyContinue
    $req = @{ id = 'ci1'; sha = $Sha; by = 'CI'; by_id = $null } | ConvertTo-Json
    [IO.File]::WriteAllText("$root\data\update-request.json", $req, (New-Object Text.UTF8Encoding $false))
    & schtasks /Run /TN WorkRecordUpdate
    $st = $null
    $last = ''
    for ($i = 0; $i -lt 300; $i++) {
        Start-Sleep -Seconds 4
        try { $st = Get-Content "$root\data\update-status.json" -Raw -Encoding UTF8 | ConvertFrom-Json } catch { continue }
        if ("$($st.state) $($st.step)" -ne $last) { $last = "$($st.state) $($st.step)"; Write-Host "$(Get-Date -Format 'HH:mm:ss')  $last" }
        if ($st.state -ne 'running') { break }
    }
    Assert ($null -ne $st -and $st.state -eq 'done' -and $st.id -eq 'ci1') "更新完成（$($st.message)）"
    Assert (Healthy) '更新后系统能打开'
    $updLog = Get-Content "$root\logs\update.log" -Raw -Encoding UTF8
    Assert ($updLog.Contains('api.github.com/repos/') -and -not $updLog.Contains($env:CI_GITHUB_TOKEN)) '用令牌下载的，日志里没有令牌'
    Assert ((Test-Path "$root\data\app\workrecord.apk") -and (Test-Path "$root\data\app\version.txt")) '安卓安装包也用令牌下载到了'
    Assert ((Get-Content "$backend\app\version.txt" -Raw).StartsWith($Sha)) '装的是要求的那个提交，版本号认得出来'
    Assert ((AppSql 'SELECT v FROM ci_probe') -eq 'kept') '数据还在'
    Assert (Test-Path "$backend\static\index.html") '网页文件在'
    Assert (-not (Test-Path "$root\update")) '临时目录删掉了'
    Assert ((Get-ScheduledTask WorkRecordWatchdog).State -ne 'Disabled') '看门狗开着'

    Write-Host '=== 3. 反复崩溃时停服务'
    Disable-ScheduledTask -TaskName WorkRecordWatchdog | Out-Null
    $mainPy = "$backend\app\main.py"
    $goodMain = [IO.File]::ReadAllBytes($mainPy)
    Stop-Service WorkRecordApp -Force
    [IO.File]::AppendAllText($mainPy, "`nraise RuntimeError('ci: crash loop')`n")
    $crashFrom = Get-Date
    Start-Service WorkRecordApp
    # 等到崩溃后、Windows 还没重新拉起来的那一刻（自动退回以前就是在这时候把它当成「已经停了」）
    $crashed = $false
    for ($i = 0; $i -lt 240 -and -not $crashed; $i++) {
        Start-Sleep -Milliseconds 250
        $crashed = (Get-Service WorkRecordApp).Status -eq 'Stopped'
    }
    Assert $crashed '服务崩溃了，正在等 Windows 重新拉起'
    $exit = (Get-CimInstance Win32_Service -Filter "Name='WorkRecordApp'").ExitCode
    Assert ($exit -ne 0 -and $exit -ne 1077) "崩溃后的退出码看得出是崩溃（$exit）"
    & {
        . "$repo\deploy\windows\common.ps1"
        Stop-AppServices
    }
    Write-Host "$(Get-Date -Format 'HH:mm:ss')  Stop-AppServices 返回，观察 60 秒"
    $revived = ''
    for ($i = 0; $i -lt 240; $i++) {
        Start-Sleep -Milliseconds 250
        $now = [string](Get-Service WorkRecordApp).Status
        if ($now -ne 'Stopped') { $revived = "$(Get-Date -Format 'HH:mm:ss') $now"; break }
    }
    $ids = ScmEvents $crashFrom
    Assert ($ids -contains 7031 -and $ids -contains 7032) 'Windows 排过一次重新启动，而且被拒绝了'
    Assert (-not $revived) "停了以后没有再被拉起来（$revived）"
    Assert ([string](Get-Service WorkRecordApp).StartType -eq 'Automatic') '启动类型还是自动'

    # 又崩溃一次（这次排的重启是 30 秒后），马上手动启动、正常停下：退出码变成 0，但早先排的重启还在
    $crashFrom = Get-Date
    Start-Service WorkRecordApp
    for ($i = 0; $i -lt 240 -and (Get-Service WorkRecordApp).Status -ne 'Stopped'; $i++) { Start-Sleep -Milliseconds 250 }
    [IO.File]::WriteAllBytes($mainPy, $goodMain)
    Start-Service WorkRecordApp
    Start-Sleep -Seconds 1
    Stop-Service WorkRecordApp -Force
    $exit = (Get-CimInstance Win32_Service -Filter "Name='WorkRecordApp'").ExitCode
    Assert ($exit -eq 0) "正常停下后的退出码是 0（$exit），看不出刚崩溃过"
    Set-Service WorkRecordWincc -StartupType Manual   # 看看不是「自动」的会不会原样改回
    & {
        . "$repo\deploy\windows\common.ps1"
        Stop-AppServices -Force
    }
    $revived = $false
    for ($i = 0; $i -lt 160 -and -not $revived; $i++) {   # 40 秒，比排着的 30 秒长：没等就返回的话这里能看到
        Start-Sleep -Milliseconds 250
        $revived = (Get-Service WorkRecordApp).Status -ne 'Stopped'
    }
    $ids = ScmEvents $crashFrom
    Assert ($ids -contains 7031 -and $ids -contains 7032) '正常停过以后，早先排的重启还是来了，而且被拒绝了'
    Assert (-not $revived) '崩溃后又正常停过一次，也没有再被拉起来'
    Assert ([string](Get-Service WorkRecordWincc).StartType -eq 'Manual') '「手动」的服务改回了手动'
    # 禁用以后出错，启动类型也要改回来
    $msg = ''
    & {
        . "$repo\deploy\windows\common.ps1"
        function Stop-OneService([string]$Name) { throw 'ci: stop failed' }
        try { Stop-AppServices -Force } catch { $script:msg = $_.Exception.Message }
    }
    Assert ($msg -eq 'ci: stop failed') '停服务出错会报出来'
    Assert ([string](Get-Service WorkRecordApp).StartType -eq 'Automatic' -and [string](Get-Service WorkRecordWincc).StartType -eq 'Manual') '出错时启动类型也改回来了'
    Set-Service WorkRecordWincc -StartupType Automatic

    # 配置文件被短暂占用时会重试
    $probe = "$root\tools\ci-lock.xml"
    [IO.File]::WriteAllText($probe, 'old')
    $job = Start-Job -ArgumentList $probe -ScriptBlock {
        param($f)
        $h = [IO.File]::Open($f, 'Open', 'Read', 'Read')
        [IO.File]::WriteAllText("$f.locked", '')
        Start-Sleep -Seconds 4
        $h.Close()
    }
    for ($i = 0; $i -lt 120 -and -not (Test-Path "$probe.locked"); $i++) { Start-Sleep -Milliseconds 250 }
    Assert (Test-Path "$probe.locked") '测试文件被占用了'
    & {
        . "$repo\deploy\windows\common.ps1"
        Write-Utf8NoBom $probe 'new'
    }
    Assert ([IO.File]::ReadAllText($probe) -eq 'new') '文件被短暂占用时重试后写进去了'
    $t = Get-Date
    $msg = ''
    & {
        . "$repo\deploy\windows\common.ps1"
        try { Write-Utf8NoBom "$root\no-such-dir\x.xml" 'x' } catch { $script:msg = $_.Exception.Message }
    }
    Assert ($msg -and ((Get-Date) - $t).TotalSeconds -lt 5) '不是被占用的错误马上报，不重试'
    Remove-Job $job -Force
    Remove-Item $probe, "$probe.locked"
    & {
        . "$repo\deploy\windows\common.ps1"
        Start-AppServices
        Wait-Health
    }
    Assert (Healthy) '程序改好后服务能正常启动'
    Enable-ScheduledTask -TaskName WorkRecordWatchdog | Out-Null

    Write-Host '=== 4. 坏版本自动退回'
    $bad = 'C:\bad'
    & robocopy "$root\app" $bad /MIR /XD .venv node_modules static /XF .env /NFL /NDL /NJH /NJS /NP | Out-Null
    $rev = AppSql 'SELECT version_num FROM alembic_version'
    $mig = "import sqlalchemy as sa`nfrom alembic import op`nrevision = 'ci_bad'`ndown_revision = '$rev'`nbranch_labels = depends_on = None`n`n`ndef upgrade():`n    op.create_table('ci_bad', sa.Column('id', sa.Integer(), primary_key=True))`n`n`ndef downgrade():`n    op.drop_table('ci_bad')`n"
    [IO.File]::WriteAllText("$bad\backend\migrations\versions\ci_bad.py", $mig, (New-Object Text.UTF8Encoding $false))
    [IO.File]::AppendAllText("$bad\backend\app\main.py", "`nraise RuntimeError('ci: broken version')`n")
    $msg = ''
    try { & "$bad\deploy\windows\update.ps1" } catch { $msg = $_.Exception.Message }
    Write-Host "报错：$msg"
    Assert ($msg -like '*已自动退回原来的版本*') '报告已自动退回'
    Assert (Healthy) '退回后系统能打开'
    Assert (-not (Select-String -Path "$backend\app\main.py" -Pattern 'ci: broken version' -Quiet)) '程序是原来的'
    Assert (-not (Test-Path "$backend\migrations\versions\ci_bad.py")) '坏版本的文件清掉了'
    Assert ((AppSql 'SELECT version_num FROM alembic_version') -eq $rev) '数据库结构是原来的版本'
    Assert ((AppSql "SELECT count(*) FROM pg_tables WHERE tablename = 'ci_bad'") -eq '0') '坏版本建的表没有了'
    Assert ((AppSql 'SELECT v FROM ci_probe') -eq 'kept') '数据还在'
    Assert ((Get-ScheduledTask WorkRecordWatchdog).State -ne 'Disabled') '看门狗重新打开了'
    Write-Host '全部通过' -ForegroundColor Green
} catch {
    Write-Host "失败：$($_.Exception.Message)" -ForegroundColor Red
    Write-Host $_.ScriptStackTrace
    foreach ($f in 'update.log', 'backup.log', 'restore.log', 'WorkRecordApp.err.log') {
        if (Test-Path "$root\logs\$f") { Write-Host "----- $f"; Get-Content "$root\logs\$f" -Tail 60 -Encoding UTF8 }
    }
    exit 1
}
exit 0
