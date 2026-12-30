$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$Host.UI.RawUI.WindowTitle = "LUNA Image Tool"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$LogDir = Join-Path $Root "logs"
$RuntimeRoot = Join-Path $Root "_LUNA_RUNTIME"
$Packages = Join-Path $RuntimeRoot "packages"
$Python312Dir = Join-Path $RuntimeRoot "python312"
$Python312Exe = Join-Path $Python312Dir "python.exe"
$SetupLog = Join-Path $LogDir "setup.log"
$AppOut = Join-Path $LogDir "app-output.log"
$AppErr = Join-Path $LogDir "app-error.log"
$Requirements = Join-Path $Root "requirements.txt"
$ReadyMarker = Join-Path $RuntimeRoot "runtime-v4.0.0.ready"

New-Item -ItemType Directory -Force -Path $LogDir, $RuntimeRoot | Out-Null

function Write-Step([string]$Message) {
    Write-Host ("[LUNA] " + $Message) -ForegroundColor Cyan
    Add-Content -LiteralPath $SetupLog -Value ((Get-Date -Format "yyyy-MM-dd HH:mm:ss") + " " + $Message) -Encoding UTF8
}

function Write-Log([string]$Message) {
    Add-Content -LiteralPath $SetupLog -Value $Message -Encoding UTF8
}

function Show-Failure([string]$Message) {
    Write-Host ""
    Write-Host ("[LỖI] " + $Message) -ForegroundColor Red
    try {
        Add-Type -AssemblyName PresentationFramework
        [System.Windows.MessageBox]::Show($Message, "LUNA Image Tool", "OK", "Error") | Out-Null
    } catch {}
}

function Get-PythonInfo([string]$Exe, [string[]]$PrefixArgs = @()) {
    try {
        $code = "import sys; print(sys.executable); print('%d.%d.%d' % sys.version_info[:3])"
        $args = @($PrefixArgs) + @('-X', 'utf8', '-c', $code)
        $result = & $Exe @args 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $result -or $result.Count -lt 2) { return $null }
        $path = ([string]$result[0]).Trim()
        $version = ([string]$result[1]).Trim()
        if (-not (Test-Path -LiteralPath $path)) { return $null }
        return [PSCustomObject]@{ Path = (Resolve-Path -LiteralPath $path).Path; Version = $version }
    } catch {
        return $null
    }
}

function Find-SystemPython {
    $candidates = New-Object System.Collections.Generic.List[object]

    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) {
        foreach ($selector in @('-3.13', '-3.12', '-3.11', '-3.10', '-3')) {
            $info = Get-PythonInfo $py.Source @($selector)
            if ($info) { $candidates.Add($info) }
        }
    }

    foreach ($name in @('python.exe', 'python3.exe')) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if ($cmd) {
            $info = Get-PythonInfo $cmd.Source
            if ($info) { $candidates.Add($info) }
        }
    }

    $patterns = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python*\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Python\pythoncore-*\python.exe'),
        (Join-Path $env:ProgramFiles 'Python*\python.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Python*\python.exe')
    )
    foreach ($pattern in $patterns) {
        if (-not $pattern) { continue }
        foreach ($file in @(Get-ChildItem -Path $pattern -File -ErrorAction SilentlyContinue | Sort-Object FullName -Descending)) {
            $info = Get-PythonInfo $file.FullName
            if ($info) { $candidates.Add($info) }
        }
    }

    $unique = @{}
    foreach ($item in $candidates) {
        $key = $item.Path.ToLowerInvariant()
        if (-not $unique.ContainsKey($key)) { $unique[$key] = $item }
    }

    $preferred = @($unique.Values | Sort-Object {
        try {
            $parts = $_.Version.Split('.')
            $major = [int]$parts[0]
            $minor = [int]$parts[1]
            if ($major -eq 3 -and $minor -ge 10 -and $minor -le 13) { return 0 }
            if ($major -eq 3 -and $minor -eq 14) { return 1 }
            return 2
        } catch { return 3 }
    }, Version -Descending)

    if ($preferred.Count -gt 0) { return $preferred[0] }
    return $null
}

function Ensure-Pip([string]$Python) {
    & $Python -X utf8 -m pip --version *> $null
    if ($LASTEXITCODE -eq 0) { return $true }

    Write-Step "Python chưa có pip. Đang kích hoạt pip..."
    $ensureOutput = & $Python -X utf8 -m ensurepip --upgrade 2>&1
    foreach ($line in @($ensureOutput)) { Write-Log ([string]$line) }
    & $Python -X utf8 -m pip --version *> $null
    return ($LASTEXITCODE -eq 0)
}

function Install-LocalPython312 {
    if (Test-Path -LiteralPath $Python312Exe) {
        $info = Get-PythonInfo $Python312Exe
        if ($info) { return $info }
    }

    Write-Step "Đang cài runtime Python 3.12 riêng cho LUNA..."
    New-Item -ItemType Directory -Force -Path $Python312Dir | Out-Null
    $installer = Join-Path $RuntimeRoot "python-3.12.10-amd64.exe"
    if (-not (Test-Path -LiteralPath $installer)) {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $url = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $installer
    }

    $arguments = @(
        '/quiet',
        'InstallAllUsers=0',
        ("TargetDir=`"$Python312Dir`""),
        'PrependPath=0',
        'AppendPath=0',
        'Include_launcher=0',
        'InstallLauncherAllUsers=0',
        'Include_pip=1',
        'Include_test=0',
        'Include_doc=0',
        'Include_dev=0',
        'Include_debug=0',
        'Include_tcltk=1',
        'Shortcuts=0',
        'SimpleInstall=1'
    )
    $process = Start-Process -FilePath $installer -ArgumentList $arguments -Wait -PassThru
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $Python312Exe)) {
        throw "Không thể cài runtime Python 3.12 riêng. Mã lỗi: $($process.ExitCode)."
    }

    $info = Get-PythonInfo $Python312Exe
    if (-not $info) { throw "Runtime Python 3.12 đã cài nhưng không thể khởi động." }
    return $info
}

function Test-AppImports([string]$Python) {
    $oldPath = $env:PYTHONPATH
    try {
        $env:PYTHONPATH = $Packages
        & $Python -X utf8 -c "import flask, PIL; print('OK')" *> $null
        return ($LASTEXITCODE -eq 0)
    } finally {
        $env:PYTHONPATH = $oldPath
    }
}

function Install-AppPackages([string]$Python) {
    if (-not (Ensure-Pip $Python)) { return $false }

    Write-Step "Đang cài thành phần xử lý ảnh cho LUNA. Chỉ thực hiện ở lần đầu..."
    if (Test-Path -LiteralPath $Packages) {
        Remove-Item -LiteralPath $Packages -Recurse -Force -ErrorAction SilentlyContinue
    }
    New-Item -ItemType Directory -Force -Path $Packages | Out-Null

    $pipOutput = & $Python -X utf8 -m pip install --disable-pip-version-check --no-warn-script-location --only-binary=:all: --upgrade --target $Packages -r $Requirements 2>&1
    $pipExit = $LASTEXITCODE
    foreach ($line in @($pipOutput)) { Write-Log ([string]$line) }
    if ($pipExit -ne 0) { return $false }
    return (Test-AppImports $Python)
}

try {
    Clear-Content -LiteralPath $SetupLog -ErrorAction SilentlyContinue
    Write-Step "Đang kiểm tra hệ thống..."

    $PythonInfo = $null
    if (Test-Path -LiteralPath $Python312Exe) {
        $PythonInfo = Get-PythonInfo $Python312Exe
    }
    if (-not $PythonInfo) {
        $PythonInfo = Find-SystemPython
    }
    if (-not $PythonInfo) {
        $PythonInfo = Install-LocalPython312
    }

    Write-Step ("Python: " + $PythonInfo.Path + " (" + $PythonInfo.Version + ")")

    $packagesReady = (Test-Path -LiteralPath $ReadyMarker) -and (Test-AppImports $PythonInfo.Path)
    if (-not $packagesReady) {
        $installed = Install-AppPackages $PythonInfo.Path
        if (-not $installed) {
            Write-Step "Python hiện tại không tương thích đầy đủ. Đang chuyển sang runtime Python 3.12 riêng..."
            $PythonInfo = Install-LocalPython312
            if (-not (Install-AppPackages $PythonInfo.Path)) {
                throw "Không thể cài Flask/Pillow cho LUNA. Chi tiết nằm trong setup.log."
            }
        }
        Set-Content -LiteralPath $ReadyMarker -Value ("Python=" + $PythonInfo.Path + "`nVersion=" + $PythonInfo.Version) -Encoding ASCII
    }

    $env:PYTHONPATH = $Packages
    $env:PYTHONUTF8 = '1'
    $env:PYTHONIOENCODING = 'utf-8'

    Write-Step "Đang mở LUNA Image Tool v4.0.0..."
    Remove-Item $AppOut, $AppErr -Force -ErrorAction SilentlyContinue
    $proc = Start-Process -FilePath $PythonInfo.Path -ArgumentList @('-X', 'utf8', 'app.py') -WorkingDirectory $Root -WindowStyle Hidden -RedirectStandardOutput $AppOut -RedirectStandardError $AppErr -PassThru
    Start-Sleep -Milliseconds 1400
    if ($proc.HasExited) {
        $detail = if (Test-Path $AppErr) { Get-Content -Raw -LiteralPath $AppErr } else { "Không có nhật ký lỗi ứng dụng." }
        throw ("Ứng dụng dừng ngay khi khởi động.`n" + $detail)
    }

    Write-Step "LUNA đã chạy. Trình duyệt sẽ tự mở."
    exit 0
} catch {
    $detail = ($_ | Out-String)
    Write-Log $detail
    $message = $_.Exception.Message
    Show-Failure ($message + "`n`nNhật ký: " + $SetupLog)
    exit 1
}
