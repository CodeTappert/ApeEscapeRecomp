# Assemble the unified multi-region package.
#
# Requires each selected region to be built first:
#   pwsh ./build.ps1 -Region <key> -Disc "<your cue>" -Toolchain "<toolchain>"
# Then:
#   pwsh ./package-all.ps1
# or a subset:
#   pwsh ./package-all.ps1 -Regions de,us -Entry us
#
# The package contains the built backends, the regional-launch.toml catalog and
# the documentation. It never contains disc images or saves.

param(
    [string]$Version = "",
    [string]$OutDir = "dist",
    [string]$Entry = "de",
    [string]$Regions = "de,eu,fr,es,it,us"
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

if (-not $Version) {
    $Version = (Get-Content (Join-Path $root 'VERSION') -Raw).Trim()
    if (-not $Version) { throw "VERSION is empty" }
}

$regionTable = [ordered]@{
    de = @{ exe = 'ApeEscapeRecompDE.exe'; id = 'SCES-02029';
            sha = '42c6f319030249a9eb06133aadb0daab2a8b1294d9db889b85edd5066b920ef6';
            size = 427320768; folder = '' }
    eu = @{ exe = 'ApeEscapeRecompEU.exe'; id = 'SCES-01564';
            sha = '53163e5a00ee0947c56e5b22d7c4e0bf564b459b791ce27603c61bf6e6a3df16';
            size = 427198464; folder = 'europe' }
    fr = @{ exe = 'ApeEscapeRecompFR.exe'; id = 'SCES-02028';
            sha = 'b823ad888d3e623363cba2205850cba5ed7b6626058f6a008bcaff48eee5569e';
            size = 426833904; folder = 'france' }
    es = @{ exe = 'ApeEscapeRecompES.exe'; id = 'SCES-02031';
            sha = '789e98c2d0153feb0b58acce085fefb999705083494c4a109bf26f4e0b976847';
            size = 427320768; folder = 'spain' }
    it = @{ exe = 'ApeEscapeRecompIT.exe'; id = 'SCES-02030';
            sha = 'cd4cd892a90a08d5a126d0cdb35f486e12edde7bf91639d5ed02b07bede47981';
            size = 426791568; folder = 'italy' }
    us = @{ exe = 'ApeEscapeRecompUS.exe'; id = 'SCUS-94423';
            sha = '1ae17e78ebb8c782c7c1785b0a0bd7b0ee28235b8a0c83c8df887129899a852a';
            size = 432238800; folder = 'usa' }
}
$selected = @($Regions.Split(',') | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ })
foreach ($k in $selected) { if (-not $regionTable.Contains($k)) { throw "unknown region: $k" } }
if (-not ($selected -contains $Entry)) { throw "entry region $Entry is not in -Regions" }

$stage = Join-Path $OutDir "ApeEscapeRecomp-$Version"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force $stage | Out-Null

$catalog = @"
disc_selection_locked = false
"@
foreach ($key in $selected) {
    $r = $regionTable[$key]
    $regionRoot = Join-Path $root "regions/$key"
    $build = Join-Path $regionRoot 'build/opt'
    $exe = Join-Path $build $r.exe
    if (-not (Test-Path $exe)) { throw "missing build for $key : $exe (run build.ps1 -Region $key first)" }
    $target = if ($key -eq $Entry) { $stage } else { Join-Path $stage $r.folder }
    New-Item -ItemType Directory -Force $target | Out-Null
    Copy-Item $exe $target
    foreach ($dll in 'libc++.dll', 'libunwind.dll', 'libwinpthread-1.dll') {
        $src = Join-Path $build $dll
        if (Test-Path $src) { Copy-Item $src $target }
    }
    foreach ($d in 'assets', 'bios', 'mods') {
        $src = Join-Path $build $d
        if (Test-Path $src) { Copy-Item $src $target -Recurse }
    }
    foreach ($f in 'game.toml', 'README.md', 'DISC.md') {
        $src = Join-Path $regionRoot $f
        if (Test-Path $src) { Copy-Item $src $target }
    }
    $rel = if ($key -eq $Entry) { $r.exe } else { "$($r.folder)/$($r.exe)" }
    $catalog += "`n[[profile]]`nid = `"$($r.id)`"`nsha256 = `"$($r.sha)`"`nsize = $($r.size)`nbackend = `"$rel`"`n"
    Write-Host "staged $key -> $target"
}
[IO.File]::WriteAllText((Join-Path $stage 'regional-launch.toml'), $catalog, (New-Object Text.UTF8Encoding($false)))

# Shared docs at the package root.
foreach ($f in 'README.md', 'LICENSE', 'PERMISSIONS.md') {
    $src = Join-Path $root $f
    if (Test-Path $src) { Copy-Item $src $stage -Force }
}
if (Test-Path (Join-Path $root 'docs/FEATURES.md')) { Copy-Item (Join-Path $root 'docs/FEATURES.md') $stage -Force }

# Refuse to ship disc data or saves (the bundled MIT OpenBIOS image is the one
# .bin that belongs in a release).
$bad = Get-ChildItem $stage -Recurse -File | Where-Object {
    ($_.Extension -in '.bin', '.cue', '.iso', '.chd', '.sbi', '.mcd', '.mcr') -and
    ($_.Name -ne 'openbios.bin')
}
if ($bad) {
    Remove-Item $stage -Recurse -Force
    throw ("payload contains disc/save data: " + (($bad | ForEach-Object FullName) -join ', '))
}

$zip = Join-Path $OutDir "ApeEscapeRecomp-$Version-win64.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path "$stage/*" -DestinationPath $zip
$size = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host "staged : $stage"
Write-Host "archive: $zip ($size MB)"
Write-Host "profiles: $($selected.Count) (entry $Entry)"