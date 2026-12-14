# Build one region of the unified Ape Escape launcher from a legally obtained disc.
#
# Produces a native executable with the precompiled overlay shard linked in.
# Nothing is downloaded except what the framework itself fetches; no game data
# is copied into the repository.
#
# Usage:
#   pwsh ./build.ps1 -Region de -Disc "D:\dumps\Ape Escape (Germany).cue" -Toolchain "C:\retcomm-toolchain"
#
# Options:
#   -Region     de, eu, fr, es, it or us
#   -BuildDir   output directory (default regions/<region>/build/opt)
#   -Jobs       parallel compile jobs (default 10)
#   -SkipAot    skip rebuilding the static overlay shard
#   -Clean      delete the build directory first
#   -DebugTools enable the developer debug server and diagnostics

param(
    [Parameter(Mandatory = $true)][ValidateSet('de','eu','fr','es','it','us')][string]$Region,
    [Parameter(Mandatory = $true)][string]$Disc,
    [Parameter(Mandatory = $true)][string]$Toolchain,
    [string]$BuildDir = "",
    [int]$Jobs = 10,
    [switch]$SkipAot,
    [switch]$Clean,
    [switch]$DebugTools
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$regionRoot = Join-Path $root "regions/$Region"
if (-not (Test-Path (Join-Path $regionRoot 'game.toml'))) { throw "unknown region: $Region" }
if (-not (Test-Path $Disc)) { throw "disc not found: $Disc" }
if (-not (Test-Path (Join-Path $Toolchain 'bin/cmake.exe'))) { throw "toolchain not found: $Toolchain" }
if (-not $BuildDir) { $BuildDir = Join-Path $regionRoot 'build\opt' }

# The engine checkouts are git submodules pinned to the commits in
# framework_pins.txt. patches/ carries the port's changes on top of those pins:
#   psxrecomp-local.patch - XInput fallback bridge for USB pads SDL does not
#     enumerate, and the OSD reading the real present rate while the Vulkan /
#     OpenGL display-rate paths present interpolated frames;
#   recomp-ui-local.patch - controller bind-capture that works with a bridged
#     pad: single-pad fallback, polled button/axis capture for launchers whose
#     SDL never delivers a pad button edge.
# Apply idempotently; a clean pinned submodule gets the patch, an already
# patched one is left alone.
$enginePatches = @(
    @{ Name = 'psxrecomp'; Path = 'psxrecomp'; Patch = 'patches/psxrecomp-local.patch' },
    @{ Name = 'recomp-ui'; Path = 'recomp-ui'; Patch = 'patches/recomp-ui-local.patch' }
)
foreach ($engine in $enginePatches) {
    $patch = Join-Path $root $engine.Patch
    $checkout = Join-Path $root $engine.Path
    if (-not (Test-Path $patch) -or -not (Test-Path (Join-Path $checkout '.git'))) { continue }
    $ErrorActionPreference = 'Continue'
    & git -C $checkout apply --reverse --check $patch *> $null
    $already = ($LASTEXITCODE -eq 0)
    if (-not $already) {
        & git -C $checkout apply --check $patch *> $null
        if ($LASTEXITCODE -ne 0) {
            $ErrorActionPreference = 'Stop'
            throw "$($engine.Patch) does not apply to $($engine.Name); reset it to the pinned commit (git submodule update --init) and retry"
        }
    }
    $ErrorActionPreference = 'Stop'
    if ($already) {
        Write-Host "== $($engine.Name) patch: already applied =="
    } else {
        & git -C $checkout apply $patch
        if ($LASTEXITCODE -ne 0) { throw "$($engine.Name) patch failed to apply" }
        Write-Host "== $($engine.Name) patch: applied =="
    }
}

$env:PSXRECOMP_TOOLCHAIN_DIR = (Resolve-Path $Toolchain).Path
$env:Path = (Join-Path $env:PSXRECOMP_TOOLCHAIN_DIR 'bin') + ';' + $env:Path
$env:CMAKE_BUILD_PARALLEL_LEVEL = "$Jobs"
$env:CCACHE_DIR = Join-Path $root '_cache/ccache'
$env:CCACHE_TEMPDIR = Join-Path $root '_cache/ccache/tmp'

# The recompiler cannot write under the default sandbox/roaming temp; give it a
# workspace-local one.
$tmp = Join-Path $root '_cache/tmp'
New-Item -ItemType Directory -Force $tmp, $env:CCACHE_TEMPDIR | Out-Null
$env:TMP = $tmp
$env:TEMP = $tmp

$Disc = (Resolve-Path $Disc).Path
if (-not [IO.Path]::IsPathRooted($BuildDir)) { $BuildDir = Join-Path $root $BuildDir }
if ($Clean -and (Test-Path $BuildDir)) { Remove-Item $BuildDir -Recurse -Force }

$python = Join-Path $env:PSXRECOMP_TOOLCHAIN_DIR 'python/python.exe'
if (-not (Test-Path $python)) { $python = 'python' }
$cli = Join-Path $root 'psxrecomp/psxrecomp_cli.py'
$game = Join-Path $root 'psxrecomp/recompiler/build/psxrecomp-game.exe'
$aot = Join-Path $root 'psxrecomp/tools/aot_overlay_pipeline.py'

# The framework CLI resolves --config against the working directory; run it
# from the region folder and pass absolute engine/build paths.
Set-Location $regionRoot

Write-Host "== generate (emitters, BIOS, game C) =="
& $python $cli generate --project-root . --config game.toml --disc $Disc --no-aot-static
if ($LASTEXITCODE -ne 0) { throw "generate failed" }

if (-not $SkipAot) {
    Write-Host "== static overlay shard =="
    & $python $aot static `
        --profile (Join-Path $regionRoot 'aot\overlays.json') `
        --game-toml (Join-Path $regionRoot 'game.toml') `
        --recompiler $game --disc $Disc --out-dir (Join-Path $BuildDir 'aot') `
        --work-dir (Join-Path $BuildDir 'aot-work') `
        --gcc (Join-Path $env:PSXRECOMP_TOOLCHAIN_DIR 'bin/clang.exe') `
        --cmake (Join-Path $env:PSXRECOMP_TOOLCHAIN_DIR 'bin/cmake.exe') `
        --workers 2
    if ($LASTEXITCODE -ne 0) { throw "static overlay build failed" }
    Copy-Item (Join-Path $BuildDir 'aot\overlays_static*.c') (Join-Path $regionRoot 'build\generated\game\') -Force
}

Write-Host "== rebuild runtime =="
$extra = @(
    "--cmake-extra=-DPSXRECOMP_ROOT=$($root -replace '\\','/')/psxrecomp"
    "--cmake-extra=-DRECOMP_UI_ROOT=$($root -replace '\\','/')/recomp-ui"
    "--cmake-extra=-DPSX_BUILD_MODE=quick"
    "--cmake-extra=-DCMAKE_BUILD_TYPE=Release"
    "--cmake-extra=-DPython3_EXECUTABLE=$(($python -replace '\\','/'))"
)
if ($DebugTools) {
    $extra += "--cmake-extra=-DPSX_DEBUG_TOOLS=ON"
}
& $python $cli rebuild --project-root . --config game.toml --build-dir $BuildDir --no-pgo --no-toolchain-download @extra
if ($LASTEXITCODE -ne 0) { throw "runtime build failed" }

Write-Host "== stage runtime DLLs =="
foreach ($dll in 'libc++.dll', 'libunwind.dll', 'libwinpthread-1.dll') {
    Copy-Item (Join-Path $env:PSXRECOMP_TOOLCHAIN_DIR "bin/$dll") $BuildDir -Force
}

$titleToml = Join-Path $regionRoot 'title.toml'
$titleExe = 'ApeEscapeRecomp' + $Region.ToUpper()
if (Test-Path $titleToml) {
    $m = [regex]::Match((Get-Content $titleToml -Raw), '(?m)^\s*executable\s*=\s*"([^"]+)"')
    if ($m.Success) { $titleExe = $m.Groups[1].Value }
}
$exe = Join-Path $BuildDir ($titleExe + '.exe')
if (-not (Test-Path $exe)) { throw "expected executable missing: $exe" }
Write-Host "OK: $exe"
Write-Host "Launch it and select your own disc in the launcher."