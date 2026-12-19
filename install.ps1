# tinderbox installer for windows (powershell 5.1 and 7+)
# usage:
#   irm https://raw.githubusercontent.com/FlintSH/tinderbox/main/install.ps1 | iex
#   .\install.ps1 [-NoSetup] [-Defaults] [-Dir PATH] [-BinDir PATH]

[CmdletBinding()]
param(
    [switch]$NoSetup,
    [switch]$Defaults,
    [string]$Dir = "",
    [string]$BinDir = "",
    [switch]$Help
)

$ErrorActionPreference = "Stop"
$script:Rc = 0

function Invoke-TinderboxInstall {
    if ($Help) {
        @"
usage: install.ps1 [options]

installs tinderbox and puts tb on your user PATH.

options:
  -NoSetup        install without launching tb setup
  -Defaults       run tb setup --defaults non-interactively
  -Dir PATH       clone directory (default: %LOCALAPPDATA%\tinderbox\repo)
  -BinDir PATH    bin directory for tb shim (default: %LOCALAPPDATA%\tinderbox\bin)
  -Help           show this help

environment overrides:
  TINDERBOX_REPO          git repo url
  TINDERBOX_REF           branch, tag, or commit (default: main)
  TINDERBOX_INSTALL_DIR   clone directory
  TINDERBOX_BIN_DIR       bin directory
  TINDERBOX_NO_SETUP      set to 1 to skip tb setup
"@ | Write-Output
        $script:Rc = 0
        return
    }

    $repo = if ($env:TINDERBOX_REPO) { $env:TINDERBOX_REPO } else { "https://github.com/FlintSH/tinderbox.git" }
    $ref = if ($env:TINDERBOX_REF) { $env:TINDERBOX_REF } else { "main" }

    $baseData = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { Join-Path $HOME ".local\share" }
    $rawInstallDir = if ($Dir) {
        $Dir
    } elseif ($env:TINDERBOX_INSTALL_DIR) {
        $env:TINDERBOX_INSTALL_DIR
    } else {
        Join-Path $baseData "tinderbox\repo"
    }

    $rawBinPath = if ($BinDir) {
        $BinDir
    } elseif ($env:TINDERBOX_BIN_DIR) {
        $env:TINDERBOX_BIN_DIR
    } else {
        Join-Path $baseData "tinderbox\bin"
    }

    function Resolve-AbsPath([string]$p) {
        $cwd = (Get-Location).ProviderPath
        $full = [System.IO.Path]::GetFullPath([System.IO.Path]::Combine($cwd, $p))
        if ($full.Length -gt 3) {
            $full = $full.TrimEnd("\", "/")
        }
        return $full
    }

    function Normalize-RepoUrl([string]$u) {
        if (-not $u) { return "" }
        $s = $u.Trim().TrimEnd("/", "\")
        if ($s.EndsWith(".git", [System.StringComparison]::OrdinalIgnoreCase)) {
            $s = $s.Substring(0, $s.Length - 4)
        }
        return $s.TrimEnd("/", "\")
    }

    $installDir = Resolve-AbsPath $rawInstallDir
    $binPath = Resolve-AbsPath $rawBinPath

    $skipSetup = $NoSetup.IsPresent -or ($env:TINDERBOX_NO_SETUP -eq "1")

    # terminal palette when virtual terminal is available and NO_COLOR is unset
    $supportsVt = $false
    try {
        if ($Host -and $Host.UI -and $Host.UI.SupportsVirtualTerminal) {
            $supportsVt = $true
        }
    } catch {
        $supportsVt = $false
    }
    if ($env:WT_SESSION -or $env:TERM_PROGRAM) {
        $supportsVt = $true
    }
    $useColor = $supportsVt -and (-not $env:NO_COLOR) -and ($env:TERM -ne "dumb")

    $e = [char]27
    if ($useColor) {
        $cPrimary = "$e[38;2;134;124;255m"
        $cDim     = "$e[38;2;107;99;204m"
        $cBright  = "$e[38;2;164;153;255m"
        $cCyan    = "$e[38;2;0;255;255m"
        $cGreen   = "$e[38;2;0;255;65m"
        $cAmber   = "$e[38;2;255;170;0m"
        $cRed     = "$e[38;2;255;68;68m"
        $cMuted   = "$e[38;2;153;153;153m"
        $cBold    = "$e[1m"
        $cReset   = "$e[0m"
    } else {
        $cPrimary = ""; $cDim = ""; $cBright = ""; $cCyan = ""
        $cGreen = ""; $cAmber = ""; $cRed = ""; $cMuted = ""
        $cBold = ""; $cReset = ""
    }

    function Say-Section([string]$title) {
        Write-Host ""
        Write-Host ("{0}//{1} {2}{3}{4}" -f $cDim, $cReset, ($cBold + $cPrimary), $title, $cReset)
    }
    function Say-Ok([string]$msg)   { Write-Host ("  {0}[ok]{1}   {2}" -f $cGreen,  $cReset, $msg) }
    function Say-Info([string]$msg) { Write-Host ("  {0}[info]{1} {2}" -f $cCyan,   $cReset, $msg) }
    function Say-Warn([string]$msg) { Write-Host ("  {0}[warn]{1} {2}" -f $cAmber,  $cReset, $msg) }
    function Say-Err([string]$msg)  { Write-Host ("  {0}[err]{1}  {2}" -f $cRed,    $cReset, $msg) }
    function Say-Hint([string]$msg) { Write-Host ("  {0}[hint]{1} {2}" -f $cMuted,  $cReset, $msg) }
    function Say-Next([string]$msg) { Write-Host ("  {0}[next]{1} {2}" -f $cBright, $cReset, $msg) }

    function Invoke-Git {
        param(
            [Parameter(Mandatory = $true)]
            [string[]]$GitArgs,
            [switch]$CaptureOutput
        )
        $prevEap = $ErrorActionPreference
        $hasNativePref = $null -ne (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue)
        if ($hasNativePref) {
            $prevNative = $PSNativeCommandUseErrorActionPreference
        }
        try {
            $ErrorActionPreference = "Continue"
            if ($hasNativePref) {
                $PSNativeCommandUseErrorActionPreference = $false
            }
            if ($CaptureOutput) {
                $out = & git @GitArgs 2>$null
                $code = $LASTEXITCODE
                $text = if ($null -ne $out) { ($out -join "`n").Trim() } else { "" }
                return @{ Code = $code; Output = $text }
            } else {
                & git @GitArgs 2>$null | Out-Null
                return $LASTEXITCODE
            }
        } finally {
            $ErrorActionPreference = $prevEap
            if ($hasNativePref) {
                $PSNativeCommandUseErrorActionPreference = $prevNative
            }
        }
    }

    Write-Host ("{0}// tinderbox{1}  {2}[windows]{3}" -f ($cBold + $cBright), $cReset, $cMuted, $cReset)
    Write-Host ("{0}a shared context layer for your agents{1}" -f $cMuted, $cReset)
    Write-Host ("{0}----------------------------------------{1}" -f $cDim, $cReset)

    Say-Section "checks"

    $gitCmd = Get-Command git -ErrorAction SilentlyContinue
    if (-not $gitCmd) {
        Say-Err "git is not installed"
        Say-Hint "install with: winget install Git.Git"
        $script:Rc = 1
        return
    }
    Say-Ok "git found"

    $pyExe = $null
    $pyArgs = @()
    $pyVer = ""
    $pyCandidates = @(
        @{ Exe = "py";      Prefix = @("-3") },
        @{ Exe = "python";  Prefix = @() },
        @{ Exe = "python3"; Prefix = @() }
    )
    foreach ($cand in $pyCandidates) {
        $cmdInfo = Get-Command $cand.Exe -ErrorAction SilentlyContinue
        if (-not $cmdInfo) { continue }
        $prevEap = $ErrorActionPreference
        $hasNativePref = $null -ne (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue)
        if ($hasNativePref) {
            $prevNative = $PSNativeCommandUseErrorActionPreference
        }
        try {
            $ErrorActionPreference = "Continue"
            if ($hasNativePref) {
                $PSNativeCommandUseErrorActionPreference = $false
            }
            $checkArgs = @()
            $checkArgs += $cand.Prefix
            $checkArgs += @("-c", "import sys; print('%d.%d' % sys.version_info[:2]); sys.exit(0 if sys.version_info >= (3,10) else 1)")
            $out = & $cand.Exe @checkArgs 2>$null
            if ($LASTEXITCODE -eq 0 -and $out) {
                $pyExe = $cand.Exe
                $pyArgs = $cand.Prefix
                $pyVer = ($out | Select-Object -First 1).ToString().Trim()
                break
            }
        } catch {
            continue
        } finally {
            $ErrorActionPreference = $prevEap
            if ($hasNativePref) {
                $PSNativeCommandUseErrorActionPreference = $prevNative
            }
        }
    }

    if (-not $pyExe) {
        Say-Err "python 3.10+ is required"
        Say-Hint "install with: winget install Python.Python.3.12"
        $script:Rc = 1
        return
    }
    Say-Ok ("python {0} found ({1})" -f $pyVer, $pyExe)

    Say-Section "install"

    function Clone-Repo([string]$url, [string]$targetRef, [string]$dest) {
        $parent = Split-Path -Parent $dest
        if ($parent -and (-not (Test-Path $parent))) {
            New-Item -ItemType Directory -Force -Path $parent | Out-Null
        }
        $cloneRc = Invoke-Git -GitArgs @("clone", "--quiet", "--branch", $targetRef, $url, $dest)
        if ($cloneRc -eq 0) { return }
        if (Test-Path $dest) {
            Remove-Item -Recurse -Force $dest
        }
        $cloneRc = Invoke-Git -GitArgs @("clone", "--quiet", $url, $dest)
        if ($cloneRc -ne 0) { throw "git clone failed for $url" }
        $coRc = Invoke-Git -GitArgs @("-C", $dest, "-c", "advice.detachedHead=false", "checkout", "--quiet", $targetRef)
        if ($coRc -ne 0) { throw "git checkout failed for $targetRef" }
    }

    if (Test-Path (Join-Path $installDir ".git")) {
        $originRes = Invoke-Git -GitArgs @("-C", $installDir, "remote", "get-url", "origin") -CaptureOutput
        $normOrigin = Normalize-RepoUrl $originRes.Output
        $normRepo = Normalize-RepoUrl $repo
        if (($originRes.Code -ne 0) -or (-not $normOrigin) -or (-not $normOrigin.Equals($normRepo, [System.StringComparison]::OrdinalIgnoreCase))) {
            $originDisplay = if ($originRes.Output) { [regex]::Replace($originRes.Output, '^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/@]+@', '$1') } else { "none" }
            Say-Err ("existing git checkout in {0} points to a different origin ({1}), aborting" -f $installDir, $originDisplay)
            Say-Hint ("move {0} aside, or pass -Dir PATH to install elsewhere" -f $installDir)
            $script:Rc = 1
            return
        } else {
            $dirtyRes = Invoke-Git -GitArgs @("-C", $installDir, "status", "--porcelain") -CaptureOutput
            if ($dirtyRes.Output) {
                Say-Warn ("local changes in {0}, keeping your checkout as-is" -f $installDir)
            } else {
                $fetchRc = Invoke-Git -GitArgs @("-C", $installDir, "fetch", "--quiet", "origin", $ref)
                if ($fetchRc -eq 0) {
                    $updated = $false
                    $coRc = Invoke-Git -GitArgs @("-C", $installDir, "checkout", "--quiet", $ref)
                    if ($coRc -eq 0) {
                        $mergeRc = Invoke-Git -GitArgs @("-C", $installDir, "merge", "--ff-only", "--quiet", "FETCH_HEAD")
                        if ($mergeRc -eq 0) {
                            $updated = $true
                        }
                    } else {
                        $detachRc = Invoke-Git -GitArgs @("-C", $installDir, "-c", "advice.detachedHead=false", "checkout", "--quiet", "FETCH_HEAD")
                        if ($detachRc -eq 0) {
                            $updated = $true
                        }
                    }
                    if ($updated) {
                        Say-Ok ("updated {0} ({1})" -f $installDir, $ref)
                    } else {
                        Say-Warn ("could not fast-forward {0} to {1}, keeping existing checkout" -f $installDir, $ref)
                    }
                } else {
                    Say-Warn "could not fetch updates from origin, keeping existing checkout"
                }
            }
        }
    } elseif (Test-Path $installDir) {
        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $backupDir = "{0}.bak.{1}" -f $installDir, $stamp
        Move-Item -Path $installDir -Destination $backupDir
        Say-Warn ("moved existing non-git path to {0}" -f $backupDir)
        Clone-Repo $repo $ref $installDir
        Say-Ok ("cloned into {0}" -f $installDir)
    } else {
        Clone-Repo $repo $ref $installDir
        Say-Ok ("cloned into {0}" -f $installDir)
    }

    $targetTb = Join-Path $installDir "bin\tb"
    $targetCmd = Join-Path $installDir "bin\tb.cmd"
    if ((-not (Test-Path $targetTb)) -or (-not (Test-Path $targetCmd))) {
        Say-Err ("expected {0} and {1} in the checkout" -f $targetTb, $targetCmd)
        $script:Rc = 1
        return
    }

    if (-not (Test-Path $binPath)) {
        New-Item -ItemType Directory -Force -Path $binPath | Out-Null
    }

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)

    $shimCmdPath = Join-Path $binPath "tb.cmd"
    if (Test-Path $shimCmdPath) {
        $existingShim = Get-Content -Raw -Path $shimCmdPath -ErrorAction SilentlyContinue
        $isTinderboxShim = $false
        if ($existingShim -and (($existingShim -like "*tinderbox-shim*") -or ($existingShim.IndexOf($targetCmd, [System.StringComparison]::OrdinalIgnoreCase) -ge 0))) {
            $isTinderboxShim = $true
        }
        if (-not $isTinderboxShim) {
            $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
            $backupCmd = "{0}.bak.{1}" -f $shimCmdPath, $stamp
            Move-Item -Path $shimCmdPath -Destination $backupCmd
            Say-Warn ("backed up existing {0} to {1}" -f $shimCmdPath, $backupCmd)
        }
    }

    $shimCmdBody = "@echo off`r`nrem tinderbox-shim`r`ncall `"$targetCmd`" %*`r`nexit /b`r`n"
    [System.IO.File]::WriteAllText($shimCmdPath, $shimCmdBody, $utf8NoBom)
    Say-Ok ("installed shim in {0}" -f $binPath)

    Say-Section "path"
    $normBin = $binPath.TrimEnd("\")
    $envKey = $null
    try {
        $envKey = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey("Environment", $true)
        $rawUserPath = ""
        if ($envKey) {
            $val = $envKey.GetValue("Path", "", [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            if ($null -ne $val) {
                $rawUserPath = [string]$val
            }
        }
        $entries = @()
        if ($rawUserPath) {
            $entries = $rawUserPath.Split(";") | Where-Object { $_ -and $_.Trim() -ne "" }
        }
        $alreadyInUser = $false
        foreach ($entry in $entries) {
            $expanded = [Environment]::ExpandEnvironmentVariables($entry).TrimEnd("\")
            if ($entry.TrimEnd("\").Equals($normBin, [System.StringComparison]::OrdinalIgnoreCase) -or
                $expanded.Equals($normBin, [System.StringComparison]::OrdinalIgnoreCase)) {
                $alreadyInUser = $true
                break
            }
        }
        if (-not $alreadyInUser) {
            $newEntries = @()
            $newEntries += $entries
            $newEntries += $binPath
            $joinedPath = $newEntries -join ";"
            if ($envKey) {
                $envKey.SetValue("Path", $joinedPath, [Microsoft.Win32.RegistryValueKind]::ExpandString)
                try {
                    if (-not ("TinderboxNativeMethods" -as [type])) {
                        Add-Type -Namespace "" -Name "TinderboxNativeMethods" -MemberDefinition @"
[System.Runtime.InteropServices.DllImport("user32.dll", SetLastError = true, CharSet = System.Runtime.InteropServices.CharSet.Auto)]
public static extern System.IntPtr SendMessageTimeout(
    System.IntPtr hWnd, uint Msg, System.UIntPtr wParam, string lParam,
    uint fuFlags, uint uTimeout, out System.UIntPtr lpdwResult);
"@ -ErrorAction SilentlyContinue
                    }
                    $broadcastResult = [System.UIntPtr]::Zero
                    [void][TinderboxNativeMethods]::SendMessageTimeout(
                        [System.IntPtr]0xffff, 0x001A, [System.UIntPtr]::Zero, "Environment",
                        2, 2000, [ref]$broadcastResult
                    )
                } catch {
                    # best-effort WM_SETTINGCHANGE broadcast
                }
                Say-Ok ("added {0} to user PATH" -f $binPath)
            } else {
                Say-Warn ("could not open HKCU\Environment; add {0} to user PATH manually" -f $binPath)
            }
        } else {
            Say-Ok ("{0} is already on user PATH" -f $binPath)
        }
    } finally {
        if ($envKey) {
            $envKey.Close()
        }
    }

    $sessionEntries = @()
    if ($env:PATH) {
        $sessionEntries = $env:PATH.Split(";") | Where-Object { $_ -and $_.Trim() -ne "" }
    }
    $alreadyInSession = $false
    foreach ($entry in $sessionEntries) {
        if ($entry.TrimEnd("\").Equals($normBin, [System.StringComparison]::OrdinalIgnoreCase)) {
            $alreadyInSession = $true
            break
        }
    }
    if (-not $alreadyInSession) {
        $env:PATH = "$binPath;$env:PATH"
    }

    Say-Section "setup"
    if ($skipSetup) {
        Say-Info "skipped guided setup (-NoSetup)"
        Say-Next "run: tb setup"
        $script:Rc = 0
        return
    }

    $isNonInteractive = $false
    try {
        if ([Console]::IsInputRedirected -or [Console]::IsOutputRedirected) {
            $isNonInteractive = $true
        }
    } catch {
        $isNonInteractive = $true
    }

    if ((-not $Defaults) -and $isNonInteractive) {
        Say-Info "non-interactive shell, skipping guided setup"
        Say-Next "run: tb setup (or: tb setup --defaults)"
        $script:Rc = 0
        return
    }

    $setupArgs = @($targetTb, "setup")
    if ($Defaults) {
        $setupArgs += "--defaults"
    }
    $invokeArgs = @()
    $invokeArgs += $pyArgs
    $invokeArgs += $setupArgs
    $env:TINDERBOX_BIN_DIR = $binPath

    $prevEap = $ErrorActionPreference
    $hasNativePref = $null -ne (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue)
    if ($hasNativePref) {
        $prevNative = $PSNativeCommandUseErrorActionPreference
    }
    try {
        $ErrorActionPreference = "Continue"
        if ($hasNativePref) {
            $PSNativeCommandUseErrorActionPreference = $false
        }
        & $pyExe @invokeArgs
        $script:Rc = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prevEap
        if ($hasNativePref) {
            $PSNativeCommandUseErrorActionPreference = $prevNative
        }
    }
}

Invoke-TinderboxInstall
if ($script:Rc -ne 0) {
    $global:LASTEXITCODE = $script:Rc
    if ($PSCommandPath) {
        exit $script:Rc
    }
}
