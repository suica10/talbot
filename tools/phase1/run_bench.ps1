<#
.SYNOPSIS
    TALBOT Phase 1 bottleneck measurement runner (OpenCL ON vs OFF + --bench-module).
.DESCRIPTION
    Runs darktable-cli on (raw, xmp) pairs listed in a CSV file under both OpenCL ON
    and OpenCL OFF using the same darktablerc / configdir, saving timestamped raw logs
    under perf-logs/<timestamp>/ without overwriting, detecting silent OpenCL fallback,
    recording PeakWorkingSet64 (RSS), and invoking parse_perf.py to update scores.csv.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$PairsCsv,
    [string[]]$Modules = @("demosaic", "diffuse", "denoiseprofile", "filmicrgb", "agx", "colorbalancergb", "lens", "exposure"),
    [string]$DarktableCli = $(if ($env:DARKTABLE_CLI) { $env:DARKTABLE_CLI } else { "C:\msys64\opt\darktable\bin\darktable-cli.exe" }),
    [string]$ConfigDir = "",
    [string]$CacheDir = "",
    [string]$LogRoot = "",
    [string]$ScoresCsv = "",
    [string]$PythonExe = "python",
    [switch]$SkipBenchModule,
    [switch]$SkipParse
)

$ErrorActionPreference = "Stop"

$scriptDir = if ($PSScriptRoot) { $PSScriptRoot } else { Split-Path -Parent $MyInvocation.MyCommand.Path }
if (-not $LogRoot) { $LogRoot = Join-Path $scriptDir "perf-logs" }
if (-not $ScoresCsv) { $ScoresCsv = Join-Path $scriptDir "scores.csv" }

if (-not (Test-Path $PairsCsv)) { throw "Pairs CSV not found: $PairsCsv" }
if (-not (Test-Path $DarktableCli)) { throw "darktable-cli not found: $DarktableCli" }

$pairs = Import-Csv -Path $PairsCsv
if (-not $pairs -or $pairs.Count -eq 0) { throw "No rows found in $PairsCsv" }

$runStamp = Get-Date -Format "yyyyMMdd_HHmmss"
$runLogDir = Join-Path $LogRoot $runStamp
$outImgDir = Join-Path $runLogDir "exported"
New-Item -ItemType Directory -Force $runLogDir, $outImgDir | Out-Null

# Keep configdir/cachedir consistent between OpenCL ON and OFF runs
if (-not $ConfigDir) { $ConfigDir = Join-Path $scriptDir "bench-config" }
if (-not $CacheDir) { $CacheDir = Join-Path $scriptDir "bench-cache" }
New-Item -ItemType Directory -Force $ConfigDir, $CacheDir | Out-Null

# Ensure MSYS2 UCRT64 runtime DLLs are on PATH if running from standard PowerShell
$cliBinDir = Split-Path -Parent $DarktableCli
$ucrtBin = "C:\msys64\ucrt64\bin"
if (Test-Path $ucrtBin) {
    $env:PATH = "$cliBinDir;$ucrtBin;$env:PATH"
} else {
    $env:PATH = "$cliBinDir;$env:PATH"
}

function Invoke-DtCliLogged {
    param(
        [string[]]$ArgList,
        [string]$LogPath,
        [string]$MetaFile,
        [string]$MetaOpenCL,
        [string]$MetaMode
    )

    $stdoutTmp = "$LogPath.stdout.tmp"
    $stderrTmp = "$LogPath.stderr.tmp"

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $DarktableCli
    $psi.Arguments = ($ArgList | ForEach-Object {
        if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ }
    }) -join " "
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true

    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    [void]$proc.Start()

    $stdoutTask = $proc.StandardOutput.ReadToEndAsync()
    $stderrTask = $proc.StandardError.ReadToEndAsync()

    [long]$peakBytes = 0
    while (-not $proc.HasExited) {
        try {
            $proc.Refresh()
            if ($proc.PeakWorkingSet64 -gt $peakBytes) { $peakBytes = $proc.PeakWorkingSet64 }
            if ($proc.WorkingSet64 -gt $peakBytes) { $peakBytes = $proc.WorkingSet64 }
        } catch {}
        Start-Sleep -Milliseconds 100
    }
    $proc.WaitForExit()
    try {
        if ($proc.PeakWorkingSet64 -gt $peakBytes) { $peakBytes = $proc.PeakWorkingSet64 }
    } catch {}

    $stdoutText = $stdoutTask.GetAwaiter().GetResult()
    $stderrText = $stderrTask.GetAwaiter().GetResult()
    $exitCode = $proc.ExitCode
    $peakRssMb = [math]::Round($peakBytes / 1MB, 2)

    # Inspect OpenCL actual GPU usage vs requested
    $combined = "$stdoutText`n$stderrText"
    $gpuCount = ([regex]::Matches($combined, "processed ``[^']+''?\s+on GPU|\[bench module [^\]]*GPU\]")).Count
    $cpuCount = ([regex]::Matches($combined, "processed ``[^']+''?\s+on CPU|\[bench module [^\]]*CPU\]")).Count
    $oclInitEnabled = ($combined -match "\[opencl_init\] FINALLY: opencl PREFERENCE=YES is AVAILABLE and ENABLED")
    $oclDisabledAuto = ($combined -match "marked as disabled|opencl disabled|fallback to CPU")

    $actualOcl = $MetaOpenCL
    if ($MetaOpenCL -eq "ON") {
        if (-not $oclInitEnabled -or $oclDisabledAuto -or ($gpuCount -eq 0 -and $cpuCount -gt 0)) {
            $actualOcl = "ON_FALLBACK_CPU"
        } elseif ($gpuCount -gt 0 -and $cpuCount -gt 0) {
            $actualOcl = "ON_MIXED"
        } else {
            $actualOcl = "ON_GPU"
        }
    }

    $metaLine = "# TALBOT_META file=$MetaFile mode=$MetaMode requested_opencl=$MetaOpenCL actual_opencl=$actualOcl gpu_ops=$gpuCount cpu_ops=$cpuCount peak_rss_mb=$peakRssMb exit_code=$exitCode"
    $header = @(
        "# Command: $DarktableCli $($psi.Arguments)"
        "# Timestamp: $(Get-Date -Format o)"
        $metaLine
        ""
    ) -join "`r`n"

    Set-Content -Path $LogPath -Value ($header + $combined) -Encoding UTF8
    Remove-Item $stdoutTmp, $stderrTmp -ErrorAction SilentlyContinue

    if ($MetaOpenCL -eq "ON" -and $actualOcl -eq "ON_FALLBACK_CPU") {
        Write-Warning "OpenCL ON requested for $MetaFile ($MetaMode), but actual execution fell back to CPU! (Log: $LogPath)"
    }

    return @{
        ExitCode   = $exitCode
        ActualOcl  = $actualOcl
        PeakRssMb  = $peakRssMb
        LogPath    = $LogPath
    }
}

Write-Host "=== TALBOT Phase 1 Benchmark ===" -ForegroundColor Cyan
Write-Host "Logs dir  : $runLogDir"
Write-Host "ConfigDir : $ConfigDir"
Write-Host "Modules   : $($Modules -join ', ')"

$moduleListStr = ($Modules -join ",")
$idx = 0

foreach ($row in $pairs) {
    $idx++
    $rawPath = $row.raw.Trim()
    $xmpPath = if ($row.xmp) { $row.xmp.Trim() } else { "" }
    if (-not (Test-Path $rawPath)) {
        Write-Warning "RAW file not found, skipping: $rawPath"
        continue
    }

    $baseName = [System.IO.Path]::GetFileNameWithoutExtension($rawPath)
    $fileName = [System.IO.Path]::GetFileName($rawPath)

    foreach ($oclState in @("ON", "OFF")) {
        $oclBool = if ($oclState -eq "ON") { "TRUE" } else { "FALSE" }

        # 1. Full pipeline (-d perf -d opencl -d tiling)
        $outImg = Join-Path $outImgDir ("{0:D3}_{1}_ocl{2}.jpg" -f $idx, $baseName, $oclState)
        if (Test-Path $outImg) { Remove-Item -Force $outImg }

        $cliArgs = @($rawPath)
        if ($xmpPath -and (Test-Path $xmpPath)) { $cliArgs += $xmpPath }
        $cliArgs += @(
            $outImg,
            "--core",
            "--configdir", $ConfigDir,
            "--cachedir", $CacheDir,
            "--conf", "opencl=$oclBool",
            "-d", "perf",
            "-d", "opencl",
            "-d", "tiling"
        )

        $perfLog = Join-Path $runLogDir ("{0:D3}_{1}_perf_ocl{2}.log" -f $idx, $baseName, $oclState)
        Write-Host ("[{0}] Full pipe (OpenCL={1}) -> {2}" -f $fileName, $oclState, (Split-Path -Leaf $perfLog))
        $res = Invoke-DtCliLogged -ArgList $cliArgs -LogPath $perfLog -MetaFile $fileName -MetaOpenCL $oclState -MetaMode "perf"
        Write-Host ("      actual_opencl={0}, peak_rss={1} MB, exit={2}" -f $res.ActualOcl, $res.PeakRssMb, $res.ExitCode)

        # 2. --bench-module (50x per module)
        if (-not $SkipBenchModule -and $Modules.Count -gt 0) {
            $outBench = Join-Path $outImgDir ("{0:D3}_{1}_bench_ocl{2}.jpg" -f $idx, $baseName, $oclState)
            if (Test-Path $outBench) { Remove-Item -Force $outBench }

            $benchArgs = @($rawPath)
            if ($xmpPath -and (Test-Path $xmpPath)) { $benchArgs += $xmpPath }
            $benchArgs += @(
                $outBench,
                "--core",
                "--configdir", $ConfigDir,
                "--cachedir", $CacheDir,
                "--conf", "opencl=$oclBool",
                "--bench-module", $moduleListStr,
                "-d", "perf",
                "-d", "opencl"
            )

            $benchLog = Join-Path $runLogDir ("{0:D3}_{1}_bench_ocl{2}.log" -f $idx, $baseName, $oclState)
            Write-Host ("[{0}] --bench-module (OpenCL={1}) -> {2}" -f $fileName, $oclState, (Split-Path -Leaf $benchLog))
            $bres = Invoke-DtCliLogged -ArgList $benchArgs -LogPath $benchLog -MetaFile $fileName -MetaOpenCL $oclState -MetaMode "bench_module"
            Write-Host ("      actual_opencl={0}, peak_rss={1} MB, exit={2}" -f $bres.ActualOcl, $bres.PeakRssMb, $bres.ExitCode)
        }
    }
}

if (-not $SkipParse) {
    $parser = Join-Path $scriptDir "parse_perf.py"
    Write-Host "[*] Parsing logs into $ScoresCsv ..."
    & $PythonExe $parser --logs $runLogDir --csv $ScoresCsv
    if ($LASTEXITCODE -ne 0) { throw "parse_perf.py failed with exit code $LASTEXITCODE" }
}

Write-Host "[DONE] Logs saved under $runLogDir" -ForegroundColor Green
