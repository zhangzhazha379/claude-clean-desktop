#Requires -Version 5.1
[CmdletBinding()]
param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$cache = Join-Path $root '.setup'
$venv = Join-Path $root '.venv'
$python = Join-Path $venv 'Scripts\python.exe'
$wsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
$pipe = 'npipe:////./pipe/dockerDesktopLinuxEngine'
$script:stage = 'E01'
$script:log = $null
$pyUrl = 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe'
$pyHash = '67B5635E80EA51072B87941312D00EC8927C4DB9BA18938F7AD2D27B328B95FB'
$dockerUrl = 'https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe'

function Write-Step([string]$Text) {
    Write-Host $Text
    if ($script:log) {
        Add-Content -LiteralPath $script:log -Value ("{0:HH:mm:ss} {1}" -f (Get-Date),$Text) -Encoding UTF8
    }
}

function Test-Python312([string]$Exe) {
    if (!$Exe -or $Exe -match '\\WindowsApps\\' -or !(Test-Path -LiteralPath $Exe -PathType Leaf)) { return $false }
    $probe = "import sys,struct,venv,ensurepip,tkinter,_tkinter,ssl;sys.exit(0 if sys.version_info[:2]==(3,12) and struct.calcsize('P')==8 else 1)"
    try {
        & $Exe -I -B -c $probe *> $null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}

function Find-Python312 {
    $candidates = @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
                    "$env:ProgramFiles\Python312\python.exe","$env:LOCALAPPDATA\Python\pythoncore-3.12-64\python.exe")
    foreach ($hive in 'HKCU:', 'HKLM:') {
        $reg = Get-Item -LiteralPath "$hive\SOFTWARE\Python\PythonCore\3.12\InstallPath" -ErrorAction SilentlyContinue
        if ($reg -and $reg.GetValue('')) { $candidates += Join-Path $reg.GetValue('') 'python.exe' }
    }
    $candidates += @(Get-Command python.exe -CommandType Application -All -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source)
    foreach ($exe in ($candidates | Select-Object -Unique)) {
        if (Test-Python312 $exe) { return $exe }
    }
    $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($launcher -and $launcher.Source -notmatch '\\WindowsApps\\') {
        try {
            $exe = & $launcher.Source -3.12 -I -B -c 'import sys;print(sys.executable)' 2>$null
            if ($LASTEXITCODE -eq 0 -and (Test-Python312 $exe)) { return $exe }
        } catch {}
    }
}

function Find-DockerDesktop {
    $dirs = @("$env:ProgramFiles\Docker\Docker","$env:LOCALAPPDATA\Programs\DockerDesktop")
    $cli = Get-Command docker.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($cli) {
        $parent = ([IO.FileInfo]$cli.Source).Directory.Parent.Parent
        if ($parent) { $dirs += $parent.FullName }
    }
    foreach ($dir in $dirs) {
        if ((Test-Path -LiteralPath "$dir\Docker Desktop.exe" -PathType Leaf) -and
            (Test-Path -LiteralPath "$dir\resources\bin\docker.exe" -PathType Leaf)) {return $dir}
    }
}

function Test-LocalEngine([string]$Dir) {
    if (!$Dir) {return $false}
    $start = New-Object Diagnostics.ProcessStartInfo
    $start.FileName = "$Dir\resources\bin\docker.exe"
    $start.Arguments = "--host $pipe version --format {{.Server.Os}}"
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardError = $true
    $start.RedirectStandardOutput = $true
    foreach ($key in @($start.EnvironmentVariables.Keys)) {
        if ($key -match '^(DOCKER_|COMPOSE_)') { $start.EnvironmentVariables.Remove($key) }
    }
    $proc = New-Object Diagnostics.Process
    $proc.StartInfo = $start
    try {
        [void]$proc.Start()
        $read = $proc.StandardOutput.ReadToEndAsync()
        $err = $proc.StandardError.ReadToEndAsync()
        if (!$proc.WaitForExit(7000)) { $proc.Kill(); return $false }
        return ($proc.ExitCode -eq 0 -and $read.Result.Trim() -eq 'linux')
    } catch {return $false} finally {$proc.Dispose()}
}

function Read-WslVersion {
    if (!(Test-Path -LiteralPath $wsl)) {return}
    try {
        $line = ((& $wsl --version 2>$null) -join ' ') -replace '\x00',''
        if ($LASTEXITCODE -eq 0 -and $line -match '\b(\d+\.\d+\.\d+(?:\.\d+)?)\b') {return [version]$Matches[1]}
    } catch {}
}

function Test-Platform {
    $reg = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    $build = [int]$reg.CurrentBuild
    if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or $reg.InstallationType -ne 'Client' -or
        $build -lt 19045 -or ($build -ge 22000 -and $build -lt 22631)) {
        throw '需要受支持的 Windows 10 22H2 或 Windows 11 23H2 及以上版本，x64 桌面系统。'
    }
    $edge = @((Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft\Edge\Application\msedge.exe'),
              "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe","$env:LOCALAPPDATA\Microsoft\Edge\Application\msedge.exe")
    if (!($edge | Where-Object {Test-Path -LiteralPath $_ -PathType Leaf})) {throw '未检测到 Microsoft Edge。请先安装或修复 Edge。'}
    $framework = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full' -ErrorAction SilentlyContinue
    if ($framework.Release -lt 528040 -or !(Test-Path "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe")) {
        throw '请通过 Windows 更新安装或修复 .NET Framework 4.8。'
    }
    foreach ($file in 'requirements.txt','setup_desktops.py','ClaudeManager\src\Build.ps1','upstream\goldcage\desktop\Dockerfile') {
        if (!(Test-Path -LiteralPath (Join-Path $root $file))) {throw '安装包缺少文件。请把整个 ZIP 解压到可写的固定目录。'}
    }
    Write-Step "Windows x64 (build $build)、Edge、.NET Framework 和项目文件检查通过。"
}

function Assert-Installer([string]$File,[string]$Publisher,[string]$Hash) {
    if ($Hash -and (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -ne $Hash) {
        throw '安装文件 SHA-256 不匹配，已阻止运行。请核实来源及网络连接。'
    }
    $sig = Get-AuthenticodeSignature -LiteralPath $File
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.GetNameInfo('SimpleName',$false) -ne $Publisher) {
        throw "无法验证安装程序签名（预期 $Publisher），已阻止运行。请检查系统时间、根证书及官网连接。"
    }
}

function Get-VerifiedInstaller([string]$Name,[string]$Url,[string]$Publisher,[string]$Hash) {
    $script:stage = 'E10'
    $file = Join-Path $cache $Name
    if (Test-Path -LiteralPath $file) {
        Write-Step "检查缓存文件 $Name"
        Assert-Installer $file $Publisher $Hash
        return $file
    }
    $tmp = Join-Path $cache (([guid]::NewGuid().ToString('N')) + '.exe')
    Write-Step "从官网获取 $Name，下载完毕后将校验发布者签名。"
    $curl = "$env:SystemRoot\System32\curl.exe"
    if (!(Test-Path -LiteralPath $curl)) {throw '系统缺少 curl.exe，请按排错手册 E10 使用官方安装文件。'}
    & $curl -q --fail --location --proto '=https' --proto-redir '=https' --connect-timeout 30 --retry 2 --progress-bar --output $tmp $Url
    if ($LASTEXITCODE -ne 0) {throw "下载失败，curl 返回 $LASTEXITCODE。检查官网连通性，或按 E10 准备本地安装文件。"}
    Assert-Installer $tmp $Publisher $Hash
    [IO.File]::Move($tmp,$file)
    return $file
}

function Invoke-SetupProgram([string]$Exe,[string[]]$Options,[switch]$Admin) {
    $params = @{FilePath=$Exe;ArgumentList=$Options;PassThru=$true;Wait=$true}
    if ($Admin) {$params.Verb = 'RunAs'}
    try {$child = Start-Process @params}
    catch {throw '启动安装程序失败或未获 Windows 授权。请核对弹窗发布者后重试。'}
    if ($child.ExitCode -in 1641,3010) {
        $script:stage = 'E31'
        throw 'Windows 需要重启。请保存工作，自行重启后在原目录双击 Install.cmd。'
    }
    if ($child.ExitCode -ne 0) {throw "安装程序返回 $($child.ExitCode)。请查看对应错误编号的处理方法。"}
}

function Install-PythonRuntime {
    $file = Get-VerifiedInstaller 'python-3.12.10-amd64.exe' $pyUrl 'Python Software Foundation' $pyHash
    $script:stage = 'E20'
    Write-Step '正在为当前用户安装 Python 3.12，不改动 PATH。'
    Invoke-SetupProgram $file @('/quiet','InstallAllUsers=0','PrependPath=0','Include_launcher=0',
        'Include_pip=1','Include_tcltk=1','Include_test=0','AssociateFiles=0','Shortcuts=0')
}

function Initialize-Python {
    $script:stage = 'E20'
    if (!(Test-Python312 $python)) {
        $base = Find-Python312
        if (!$base) {
            Install-PythonRuntime
            $base = Find-Python312
            if (!$base) {throw '未检测到可用的 Python 3.12 x64。请检查 Tcl/Tk、venv 与 pip。'}
        }
        if (Test-Path -LiteralPath $venv) {
            $old = '.venv.saved-' + [guid]::NewGuid().ToString('N')
            Rename-Item -LiteralPath $venv -NewName $old
            Write-Step "已将不可用的项目环境保留为 $old。"
        }
        & $base -I -B -m venv $venv
        if ($LASTEXITCODE -ne 0 -or !(Test-Python312 $python)) {throw '无法创建项目 Python 环境，请检查目录权限。'}
    }
    Write-Step 'Python 3.12 x64 和项目虚拟环境已就绪。'
}

function Initialize-Wsl {
    $script:stage = 'E30'
    $system = Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue
    $cpu = Get-CimInstance Win32_Processor -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($system -and !$system.HypervisorPresent -and $cpu.VirtualizationFirmwareEnabled -eq $false) {
        throw '固件虚拟化未启用。请在 BIOS/UEFI 中开启 Intel VT-x 或 AMD SVM，再重试。'
    }
    if (!(Test-Path -LiteralPath $wsl)) {throw '系统找不到 wsl.exe，请先更新 Windows。'}
    $version = Read-WslVersion
    $vmp = Get-CimInstance Win32_OptionalFeature -Filter "Name='VirtualMachinePlatform'" -ErrorAction SilentlyContinue
    if (!$version -or ($vmp -and $vmp.InstallState -eq 2)) {
        Write-Step '将请求 Windows 启用 WSL 2 所需组件，不安装额外的 Linux 发行版。'
        Invoke-SetupProgram $wsl @('--install','--no-distribution') -Admin
        $version = Read-WslVersion
        if (!$version -or ($vmp -and $vmp.InstallState -eq 2)) {
            $script:stage = 'E31'
            throw 'WSL 已执行安装。请先保存工作，重启 Windows 后再次双击 Install.cmd。'
        }
    }
    if ($version -lt [version]'2.1.5') {
        Write-Step '正在请求 Windows 更新 WSL。'
        Invoke-SetupProgram $wsl @('--update') -Admin
        if ((Read-WslVersion) -lt [version]'2.1.5') {throw 'WSL 版本仍低于 2.1.5。请更新后重启。'}
    }
}

function Initialize-Docker {
    $script:stage = 'E32'
    $dir = Find-DockerDesktop
    if (!$dir) {
        Initialize-Wsl
        $file = Get-VerifiedInstaller 'Docker Desktop Installer.exe' $dockerUrl 'Docker Inc' ''
        $script:stage = 'E32'
        Write-Step '安装 Docker Desktop（当前用户、WSL 2 后端），首次启动请自行阅读并确认许可。'
        Invoke-SetupProgram $file @('install','--user','--quiet','--backend=wsl-2')
        $dir = Find-DockerDesktop
        if (!$dir) {throw 'Docker Desktop 安装后未找到程序或 CLI，请检查安装目录。'}
    }
    $script:stage = 'E33'
    if (!(Test-LocalEngine $dir)) {
        if (!(Get-Process -Name 'Docker Desktop' -ErrorAction SilentlyContinue)) {
            Start-Process -FilePath "$dir\Docker Desktop.exe"
        }
        Write-Step '正在等待本机 Docker Linux 引擎。请查看 Docker Desktop 的许可、首次启动或 WSL 更新提示。'
        $until = (Get-Date).AddMinutes(5)
        while (!(Test-LocalEngine $dir)) {
            if ((Get-Date) -ge $until) {throw '等待 Linux 引擎超时。请检查 Docker Desktop、WSL 和虚拟化设置。'}
            Start-Sleep -Seconds 4
        }
    }
    Write-Step '已连接本机 Docker Desktop Linux 引擎。'
}

function Show-Diagnostics {
    $issues = 0
    try {Test-Platform} catch {Write-Step "[E01] $($_.Exception.Message)"; $issues++}
    $pyOK = Test-Python312 $python
    if ($pyOK -or (Find-Python312)) {Write-Step 'Python 3.12 x64 可用。'}
    else {Write-Step '[E20] 缺少可用的 Python 3.12 x64。'; $issues++}
    if ($pyOK) {
        try {
            & $python -I -B -c 'import PIL.Image,psutil,win32gui,win32event' *> $null
            if ($LASTEXITCODE -ne 0) {throw 'missing'}
            Write-Step '项目 Python 依赖可用。'
        } catch {Write-Step '[E21] 项目依赖不完整。'; $issues++}
    } else {Write-Step '尚未创建项目 .venv，运行 Install.cmd 即可。'; $issues++}
    $version = Read-WslVersion
    if ($version) {Write-Step "WSL $version"} else {Write-Step '未读取到 WSL 版本，已运行的其他 Docker 后端仍可使用。'}
    $dir = Find-DockerDesktop
    if (!$dir) {Write-Step '[E32] 未找到 Docker Desktop。'; $issues++}
    elseif (!(Test-LocalEngine $dir)) {Write-Step '[E33] Docker Desktop 已安装，Linux 引擎未就绪。'; $issues++}
    else {Write-Step '本机 Docker Linux 引擎运行正常。'}
    $ports = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port
    foreach ($port in 3000..3003) {
        if ($port -in $ports) {Write-Step "端口 $port 正在监听，已启动的本项目桌面也会占用此端口。"}
        else {Write-Step "端口 $port 当前未监听。"}
    }
    if ((Test-Path -LiteralPath "$venv\ccd-ready-v0.2") -and (Test-Path -LiteralPath "$root\ClaudeManager\ClaudeManager.exe")) {
        Write-Step '找到本版安装完成标记。'
    } else {Write-Step '未找到完整的安装标记，请运行 Install.cmd。'; $issues++}
    return $issues
}

function Start-Deployment {
    Write-Step '[1/7] 检查 Windows 和安装文件。'
    Test-Platform
    Write-Step '[2/7] 检查 Python 3.12 x64 和项目环境。'
    Initialize-Python
    Write-Step '[3/7] 检查 Docker Desktop 和 Linux 引擎。'
    Initialize-Docker
    $script:stage = 'E21'
    Write-Step '[4/7] 安装本项目依赖。'
    $sourceArgs = @()
    if (Test-Path -LiteralPath "$cache\wheels" -PathType Container) {
        Write-Step '已检测到 .setup\wheels，仅从此目录安装 Python 依赖。'
        $sourceArgs = @('--no-index','--find-links',"$cache\wheels")
    }
    & $python -I -B -X utf8 -m pip install --no-input --disable-pip-version-check --only-binary=:all: --retries 3 @sourceArgs -r "$root\requirements.txt"
    if ($LASTEXITCODE -ne 0) {throw 'Python 依赖安装失败。请核对 PyPI 连接和系统时间。'}
    $script:stage = 'E40–E50'
    Write-Step '[5/7] 检查端口、生成配置、编译管理器。'
    & $python -I -B -X utf8 "$root\setup_desktops.py"
    if ($LASTEXITCODE -ne 0) {throw '部署尚未完成，请以上方具体错误编号为准。'}
    [IO.File]::WriteAllText("$venv\ccd-ready-v0.2",'OK')
    Write-Step '安装完成，日常使用请双击 Start.cmd。'
}

if ($MyInvocation.InvocationName -eq '.') {return}
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
Set-Location -LiteralPath $root
try {
    if ($CheckOnly) {
        Write-Step '本机检查模式，不安装软件、不启动桌面。'
        if ((Show-Diagnostics) -gt 0) {exit 1}
        exit 0
    }
    [void][IO.Directory]::CreateDirectory($cache)
    $script:log = Join-Path $cache 'setup.log'
    $lock = [IO.File]::Open("$cache\install.lock",'OpenOrCreate','ReadWrite','None')
    try { Start-Deployment } finally { $lock.Dispose() }
} catch {
    Write-Host "[$script:stage] $($_.Exception.Message)" -ForegroundColor Yellow
    if ($script:log) {
        try {Add-Content -LiteralPath $script:log -Value "[$script:stage] STOP" -Encoding UTF8} catch {}
    }
    Write-Host '查看 docs\Troubleshooting.md。修复后重新双击 Install.cmd，无需删除数据。'
    exit 1
}
