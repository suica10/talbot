<#
.SYNOPSIS
    TALBOT Phase 2 bake-off Python 3.13 environment setup script (Windows / PowerShell).
.DESCRIPTION
    Creates an isolated Python 3.13 virtual environment (leaving Python 3.15 or other
    system Pythons untouched), installs CUDA-enabled PyTorch, Hugging Face Transformers,
    and bake-off dependencies, and verifies CUDA & GPU detection.
.PARAMETER VenvDir
    Target virtual environment directory (default: .venv inside tools/bakeoff).
.PARAMETER CudaIndex
    PyTorch wheel index tag: cu126 (default), cu124, cu128, or cpu.
.PARAMETER PythonVersion
    Python version passed to the Windows py launcher (default: 3.13).
#>
[CmdletBinding()]
param(
    [string]$VenvDir = "",
    [ValidateSet("cu124", "cu126", "cu128", "cpu")]
    [string]$CudaIndex = "cu126",
    [string]$PythonVersion = "3.13"
)

$ErrorActionPreference = "Stop"

if (-not $VenvDir) {
    $scriptDir = if ($PSScriptRoot) { $PSScriptRoot } else { Split-Path -Parent $MyInvocation.MyCommand.Path }
    $VenvDir = Join-Path $scriptDir ".venv"
}

Write-Host "=== TALBOT Bake-off Environment Setup ===" -ForegroundColor Cyan

# 1. Locate Python 3.13 strictly via py launcher (never touch Python 3.15)
$pyLauncher = Get-Command py -ErrorAction SilentlyContinue
if (-not $pyLauncher) {
    throw "Windows 'py' launcher not found. Install Python $PythonVersion (64-bit) from python.org."
}

$pyCheck = & py "-$PythonVersion" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} ({sys.executable})')" 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Python $PythonVersion not found via 'py -$PythonVersion'. Output: $pyCheck"
}
Write-Host "[OK] Found Python: $pyCheck" -ForegroundColor Green

# 2. Create venv
if (-not (Test-Path $VenvDir)) {
    Write-Host "[*] Creating virtual environment at $VenvDir ..."
    & py "-$PythonVersion" -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create venv at $VenvDir" }
} else {
    Write-Host "[OK] Using existing virtual environment at $VenvDir" -ForegroundColor Yellow
}

$venvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "venv python not found at $venvPython"
}

# Verify venv is actually Python 3.13
$venvVer = & $venvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($venvVer.Trim() -ne $PythonVersion) {
    throw "Existing venv at $VenvDir is Python $venvVer, expected $PythonVersion. Remove it or pass -VenvDir."
}

# 3. Upgrade pip
Write-Host "[*] Upgrading pip..."
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed" }

# 4. Install PyTorch (CUDA or CPU)
$torchUrl = "https://download.pytorch.org/whl/$CudaIndex"
Write-Host "[*] Installing PyTorch ($CudaIndex) from $torchUrl ..."
& $venvPython -m pip install torch torchvision --index-url $torchUrl
if ($LASTEXITCODE -ne 0) { throw "PyTorch install failed" }

# 5. Install Transformers & bake-off dependencies
Write-Host "[*] Installing transformers, huggingface-hub, accelerate, safetensors, scipy..."
& $venvPython -m pip install `
    "transformers>=4.51.0" `
    "huggingface-hub>=0.29.0" `
    "accelerate>=1.0.0" `
    "safetensors>=0.4.5" `
    "pillow>=10.0.0" `
    "numpy>=1.26.0" `
    "scipy>=1.13.0"
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed" }

# 6. Verify CUDA & GPU detection (no hardcoded VRAM assumptions)
Write-Host ""
Write-Host "=== Environment Verification ===" -ForegroundColor Cyan
& $venvPython -c @"
import sys, torch, transformers
print(f'Python       : {sys.version.split()[0]}')
print(f'PyTorch      : {torch.__version__}')
print(f'Transformers : {transformers.__version__}')
print(f'CUDA built   : {torch.version.cuda}')
print(f'CUDA avail   : {torch.cuda.is_available()}')
if torch.cuda.is_available():
    for i in range(torch.cuda.device_count()):
        props = torch.cuda.get_device_properties(i)
        vram_gb = props.total_memory / (1024 ** 3)
        print(f'GPU [{i}]      : {props.name} ({vram_gb:.2f} GB VRAM)')
else:
    print('GPU          : None (CPU fallback mode)')
"@
if ($LASTEXITCODE -ne 0) { throw "Verification check failed" }

Write-Host ""
Write-Host "[DONE] Activate with: `"$VenvDir\Scripts\Activate.ps1`"" -ForegroundColor Green
