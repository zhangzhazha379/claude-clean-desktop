# Standalone tests for Windows PowerShell. No installs, downloads or system changes.
$ErrorActionPreference = 'Stop'
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'Bootstrap.ps1')
$script:count = 0
function Confirm-Test([bool]$Condition,[string]$Label) {
    if (!$Condition) {throw "FAILED: $Label"}
    Write-Host "PASS $Label"
    $script:count++
}
function Confirm-Rejected([scriptblock]$Action,[string]$Label) {
    $blocked = $false
    try { & $Action } catch { $blocked = $true }
    Confirm-Test $blocked $Label
}
Confirm-Rejected {Assert-Installer "$root\Install.cmd" 'Docker Inc' ''} 'unsigned installer blocked'
Confirm-Rejected {Assert-Installer "$root\Install.cmd" 'Python Software Foundation' $pyHash} 'hash mismatch blocked'
Confirm-Test (!(Test-Python312 "$root\not-present.exe")) 'missing Python detected'
& {
    function Start-Process {return [pscustomobject]@{ExitCode=3010}}
    Confirm-Rejected {Invoke-SetupProgram 'mock' @('install')} 'restart exit code stops installation'
    Confirm-Test ($script:stage -eq 'E31') 'restart guidance selected'
}
& {
    function Test-Python312 {return $true}
    function Install-PythonRuntime {throw 'unexpected Python installation'}
    Initialize-Python
    Confirm-Test $true 'existing runtime reused'
}
& {
    function Get-VerifiedInstaller([string]$Name,[string]$Url,[string]$Publisher,[string]$Hash) {
        Confirm-Test ($Publisher -eq 'Python Software Foundation' -and $Hash.Length -eq 64 -and $Url.StartsWith('https://www.python.org/')) 'Python URL and signature policy'
        return 'python-installer'
    }
    function Invoke-SetupProgram([string]$Exe,[string[]]$Options) {
        Confirm-Test ($Exe -eq 'python-installer' -and $Options -contains 'InstallAllUsers=0' -and $Options -contains 'Include_tcltk=1' -and $Options -contains 'PrependPath=0') 'non-global Python install'
    }
    Install-PythonRuntime
}
& {
    function Find-DockerDesktop {return 'existing'}
    function Test-LocalEngine {return $true}
    function Initialize-Wsl {throw 'unexpected WSL installation'}
    function Get-VerifiedInstaller {throw 'unexpected download'}
    Initialize-Docker
    Confirm-Test $true 'ready Docker requires no changes'
}
& {
    $state = @{installed=$false;wsl=$false}
    function Initialize-Wsl {$state.wsl=$true}
    function Find-DockerDesktop {if ($state.installed) {return 'docker'}}
    function Get-VerifiedInstaller([string]$Name,[string]$Url,[string]$Publisher) {
        Confirm-Test ($state.wsl -and $Publisher -eq 'Docker Inc' -and $Url.StartsWith('https://desktop.docker.com/')) 'WSL checked before official Docker installer'
        return 'docker-installer'
    }
    function Invoke-SetupProgram([string]$Exe,[string[]]$Options) {
        Confirm-Test ($Exe -eq 'docker-installer' -and $Options -contains '--user' -and $Options -contains '--backend=wsl-2' -and $Options -notcontains '--accept-license') 'Docker WSL2 per user, leave license to user'
        $state.installed=$true
    }
    function Test-LocalEngine {return $state.installed}
    Initialize-Docker
    Confirm-Test $state.installed 'Docker rediscovered'
}
& {
    function Get-CimInstance {return [pscustomobject]@{HypervisorPresent=$true;InstallState=1}}
    function Test-Path {return $true}
    function Read-WslVersion {return [version]'3.0.0'}
    function Invoke-SetupProgram {throw 'unexpected WSL update'}
    Initialize-Wsl
    Confirm-Test $true 'recent WSL retained'
}
& {
    function Get-CimInstance {return [pscustomobject]@{HypervisorPresent=$true;InstallState=2}}
    function Test-Path {return $true}
    function Read-WslVersion {return $null}
    $state = @{called=$false}
    function Invoke-SetupProgram([string]$Exe,[string[]]$Options,[switch]$Admin) {
        $state.called=($Admin -and $Options -contains '--no-distribution')
    }
    Confirm-Rejected {Initialize-Wsl} 'new WSL waits for reboot'
    Confirm-Test ($state.called -and $script:stage -eq 'E31') 'no extra distribution or forced reboot'
}
& {
    function Get-CimInstance {return [pscustomobject]@{HypervisorPresent=$false;VirtualizationFirmwareEnabled=$false}}
    Confirm-Rejected {Initialize-Wsl} 'firmware virtualization disabled'
}
Write-Host "$script:count bootstrap assertions passed."
