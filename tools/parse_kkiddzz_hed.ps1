# Parse the KKIIDDZZ.HED member table from the player's own (German) disc.
#
# The header is a 2048-byte table of little-endian u32 descriptors:
#   high 12 bits = member length in 2048-byte sectors
#   low 20 bits  = logical sector offset into the concatenated DAT+BNS payload
# This emits member metadata only (indices, sector counts, offsets) — never
# game bytes. The USA port's docs describe the same layout; only the LBAs and
# payload sizes differ, which is why this reads them from the supplied image.
#
# Usage:
#   pwsh tools/parse_kkiddzz_hed.ps1 -Bin "D:\dumps\Ape Escape (Germany).bin"
#
# Defaults match the SCES-02029 layout recorded in DISC.md.

param(
    [Parameter(Mandatory = $true)][string]$Bin,
    [int]$HedLba = 357,
    [int]$DatLba = 358,
    [int]$DatSize = 58318848,
    [int]$BnsLba = 28834,
    [int]$BnsSize = 890880,
    [string]$Out = "aot/kkiddzz_members.json"
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path $Bin)) { throw "disc image not found: $Bin" }

$fs = [IO.File]::Open((Resolve-Path $Bin).Path, 'Open', 'Read', 'ReadWrite')
try {
    $fs.Seek($HedLba * 2352 + 24, 'Begin') | Out-Null
    $hed = New-Object byte[] 2048
    $read = 0
    while ($read -lt 2048) {
        $n = $fs.Read($hed, $read, 2048 - $read)
        if ($n -le 0) { throw "short read at HED sector" }
        $read += $n
    }
}
finally { $fs.Dispose() }

$datSectors = [int]($DatSize / 2048)
$bnsSectors = [int]($BnsSize / 2048)
$entries = @()
for ($i = 0; $i -lt 512; $i++) {
    $v = [BitConverter]::ToUInt32($hed, $i * 4)
    if ($v -eq 0) { continue }
    $sectorCount = $v -shr 20
    $offset = $v -band 0xFFFFF
    $entries += [ordered]@{
        index   = $i
        raw     = ('0x{0:X8}' -f $v)
        sectors = $sectorCount
        offset  = $offset
        bytes   = $sectorCount * 2048
        payload = if ($offset -lt $datSectors) { 'DAT' }
                  elseif ($offset -lt ($datSectors + $bnsSectors)) { 'BNS' }
                  else { 'beyond' }
    }
}

$bns = @($entries | Where-Object { $_.payload -eq 'BNS' })
$bnsBytes = [long](($bns | ForEach-Object { [long]$_.bytes } | Measure-Object -Sum).Sum)
if ($bns.Count -and $bnsBytes -ne $BnsSize) {
    Write-Warning "BNS members cover $bnsBytes of $BnsSize bytes"
}

$outPath = Join-Path (Get-Location) $Out
New-Item -ItemType Directory -Force (Split-Path $outPath) | Out-Null
[ordered]@{
    disc         = 'SCES-02029'
    hed_lba      = $HedLba
    dat_lba      = $DatLba
    dat_bytes    = $DatSize
    bns_lba      = $BnsLba
    bns_bytes    = $BnsSize
    dat_sectors  = $datSectors
    bns_sectors  = $bnsSectors
    descriptors  = $entries
} | ConvertTo-Json -Depth 4 | Set-Content -Path $outPath -Encoding utf8

"descriptors: $($entries.Count)  BNS members: $($bns.Count)  BNS bytes: $bnsBytes / $BnsSize"
"wrote $outPath"
