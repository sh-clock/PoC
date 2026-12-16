# W111: the REAL-WINDOWS .bat battery — the W110 record's own REMAIN
# ("a real-Windows RUN_CUTSCENES.bat run") closed with a runnable gate:
# every release zip's .bat files are EXECUTED on windows-latest BEFORE the
# release is published (and on demand against the newest published release
# via .github/workflows/windows-bat-test.yml — the exact artifact the owner
# downloads).
#
# What this proves, per .bat: (1) cmd.exe PARSES it (no instant-abort
# syntax death — the owner's "fails instantly" class), (2) it runs from a
# path WITH SPACES (the user's own extraction dirs), (3) the --test path
# exits 0 AND renders its SELFTEST png (fog_poc.exe actually runs on
# Windows — the zig cross build was never executed before either), (4) the
# interactive menu accepts piped stdin and quits cleanly, (5) bad input
# degrades with the graceful skip message instead of crashing.
#
# Usage: pwsh tools/tests/windows_bat_battery.ps1 -ZipPath <zip> [-ExtractRoot <dir>]

param(
    [Parameter(Mandatory = $true)][string]$ZipPath,
    [string]$ExtractRoot = "D:\sh1x bat test"
)
$ErrorActionPreference = 'Stop'
$zip = Get-Item -LiteralPath $ZipPath
if (-not $zip) { throw "zip not found: $ZipPath" }
Write-Host "== battery on $($zip.Name) ($([math]::Round($zip.Length/1MB,1)) MB) =="

if (Test-Path -LiteralPath $ExtractRoot) { Remove-Item -Recurse -Force -LiteralPath $ExtractRoot }
# the path WITH SPACES is deliberate: the owner extracts into
# "Downloads\..." dirs; a %~dp0 quoting bug must die HERE, not there.
$dst = Join-Path $ExtractRoot "extracted dir"
New-Item -ItemType Directory -Force -Path $dst | Out-Null
Expand-Archive -LiteralPath $zip.FullName -DestinationPath $dst -Force
Set-Location -LiteralPath $dst
Write-Host "== extracted to: $dst =="
Write-Host "== root contents: $((Get-ChildItem | ForEach-Object Name) -join ', ') =="

$results = New-Object System.Collections.Generic.List[object]

# ---- stage 1: the W110 emission contract, byte-verified on Windows ----
# (the POSIX assert_bats_crlf_ascii twin — every .bat CRLF + pure ASCII)
foreach ($bat in (Get-ChildItem -Filter *.bat)) {
    $b = [System.IO.File]::ReadAllBytes($bat.FullName)
    $lf = 0; $crlf = 0; $nonascii = 0
    for ($i = 0; $i -lt $b.Length; $i++) {
        if ($b[$i] -eq 10) { $lf++; if ($i -gt 0 -and $b[$i-1] -eq 13) { $crlf++ } }
        if ($b[$i] -ge 128) { $nonascii++ }
    }
    $endsCrlf = ($b.Length -ge 2 -and $b[$b.Length-2] -eq 13 -and $b[$b.Length-1] -eq 10)
    $ok = ($lf -eq $crlf) -and ($nonascii -eq 0) -and $endsCrlf -and ($b.Length -gt 0)
    $results.Add([pscustomobject]@{
        step = "hygiene $($bat.Name)"; ok = $ok
        detail = "lf=$lf crlf=$crlf nonascii=$nonascii endsCrlf=$endsCrlf"
    })
}

# ---- stage 2: EXECUTE the bats (cmd.exe for real; piped stdin where the
# interactive path needs it; hard timeout so a hung window can't eat CI) ----
function Invoke-Bat {
    param([string]$BatName, [string]$BatArgs = '', [string]$ExpectPng = '',
          [string]$PipedStdin = '', [int]$TimeoutSec = 240)
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $env:ComSpec
    $psi.WorkingDirectory = (Get-Location).Path
    $psi.Arguments = "/c $BatName $BatArgs"
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.RedirectStandardInput = $true
    $psi.EnvironmentVariables['APPDATA_DIR_NOTE'] = 'battery'
    $p = [System.Diagnostics.Process]::Start($psi)
    $outT = $p.StandardOutput.ReadToEndAsync()
    $errT = $p.StandardError.ReadToEndAsync()
    if ($PipedStdin -ne '') {
        $p.StandardInput.WriteLine($PipedStdin)
    }
    $p.StandardInput.Close()
    if (-not $p.WaitForExit($TimeoutSec * 1000)) {
        try { $p.Kill() } catch {}
        $results.Add([pscustomobject]@{ step = "run $BatName $BatArgs"; ok = $false
            detail = "TIMEOUT after ${TimeoutSec}s (hung — killed)" })
        return $null
    }
    $exit = $p.ExitCode
    $stdout = $outT.Result
    $stderr = $errT.Result
    $ok = ($exit -eq 0) -and ($null -ne $stdout)
    $detail = "exit=$exit stdoutLen=$($stdout.Length)"
    if ($ExpectPng -ne '') {
        $png = Join-Path 'shots' $ExpectPng
        $pngOk = (Test-Path -LiteralPath $png) -and ((Get-Item -LiteralPath $png).Length -gt 5000)
        $ok = $ok -and $pngOk
        $detail += " png=$ExpectPng pngOk=$pngOk pngBytes=$(if (Test-Path -LiteralPath $png) { (Get-Item -LiteralPath $png).Length } else { 0 })"
    }
    $results.Add([pscustomobject]@{ step = "run $BatName $BatArgs"; ok = $ok; detail = $detail })
    Write-Host "---- $BatName $BatArgs ----"
    Write-Host ($stdout -split "`r?`n" | Select-Object -First 40) -join "`n"
    if ($stderr) { Write-Host "STDERR: $stderr" }
    return $stdout
}

# every --test bat + expected png
$tests = @(
    @('RUN_THR.bat',       '--test', 'SELFTEST_THR.png'),
    @('RUN_HP0003.bat',    '--test', 'SELFTEST_HP0003.png'),
    @('RUN_SU0203.bat',    '--test', 'SELFTEST_SU0203.png'),
    @('RUN_DRU0100.bat',   '--test', 'SELFTEST_DRU0100.png'),
    @('RUN_SPU0401.bat',   '--test', 'SELFTEST_SPU0401.png'),
    @('RUN_CUTSCENE.bat',  '--test', 'SELFTEST_CUTSCENE.png'),
    @('RUN_CUTSCENES.bat', '--test', 'SELFTEST_CUTSCENES.png')
)
foreach ($t in $tests) {
    if (Test-Path -LiteralPath $t[0]) {
        Invoke-Bat -BatName $t[0] -BatArgs $t[1] -ExpectPng $t[2]
    } else {
        $results.Add([pscustomobject]@{ step = "run $($t[0])"; ok = $false; detail = "MISSING from zip" })
    }
}

# the graceful-degrade + menu paths of the corpus launcher
if (Test-Path -LiteralPath 'RUN_CUTSCENES.bat') {
    $out = Invoke-Bat -BatName 'RUN_CUTSCENES.bat' -BatArgs '--help'
    $helpOk = ($out -match 'usage')
    $results.Add([pscustomobject]@{ step = 'RUN_CUTSCENES --help text'; ok = $helpOk; detail = "usage line present: $helpOk" })

    $out = Invoke-Bat -BatName 'RUN_CUTSCENES.bat' -BatArgs 'NOSUCH_CUTSCENE'
    $skipOk = ($out -match 'not a cutscene in this package')
    $results.Add([pscustomobject]@{ step = 'RUN_CUTSCENES bad-name degrade'; ok = $skipOk; detail = "skip message: $skipOk" })

    Invoke-Bat -BatName 'RUN_CUTSCENES.bat' -PipedStdin 'q' -TimeoutSec 60
}

# ---- collect the rendered pngs for the artifact upload (VLM visual check) ----
$shotDir = Join-Path 'shots' ''
if (Test-Path -LiteralPath $shotDir) {
    New-Item -ItemType Directory -Force -Path (Join-Path $ExtractRoot 'battery_shots') | Out-Null
    Copy-Item -Path 'shots\*.png' -Destination (Join-Path $ExtractRoot 'battery_shots') -Force
    Write-Host "collected $((Get-ChildItem (Join-Path $ExtractRoot 'battery_shots')).Count) pngs for visual audit"
}

# ---- report ----
Write-Host "`n== BATTERY RESULT =="
$failed = 0
foreach ($r in $results) {
    $mark = if ($r.ok) { 'PASS' } else { $failed++; 'FAIL' }
    Write-Host ("{0}  {1}  ({2})" -f $mark, $r.step, $r.detail)
}
Write-Host "== $($results.Count) steps, $failed failed =="
if ($failed -gt 0) { exit 1 }
exit 0
