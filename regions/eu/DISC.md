# Disc identity — Ape Escape (Europe)

This project contains **no disc data, no extracted executable and no game
assets**. Everything below is metadata used to verify the player's own dump.

| Field | Value |
|---|---|
| Title | Ape Escape (Europe) |
| Serial | `SCES-01564` |
| Region | PAL, English (Europe / Netherlands) |
| Boot EXE | `SCES_015.64` |
| EXE image | PS-X EXE, load `0x80010000`, entry `0x800A3740`, text `0xA5000` |
| Track | 01, MODE2/2352, single data track |
| Size (.bin) | 427,198,464 bytes |
| CRC32 | `fe56b133` |
| MD5 | `41b939b0d59bf39e5dc89ec38ea421fb` |
| SHA-1 | `abe619ea253b6af1ceee54d31499f0db2919915d` |
| SHA-256 | `53163e5a00ee0947c56e5b22d7c4e0bf564b459b791ce27603c61bf6e6a3df16` |
| LibCrypt | Yes — PAL disc, needs a matching `.sbi` companion |
| Anti-modchip | Yes |

Verified against Redump for `Ape Escape (Europe)`, serial `SCES-01564`.
At least one other European pressing may exist; this project pins the one above.
The disc carries three minigame executables on the archive (`MINI1`, `MINI2`,
`MINI3`), unlike the German release.

## LibCrypt

The European disc carries LibCrypt subchannel protection, so the runtime needs
a lawfully obtained `.sbi` beside the image (`Ape Escape (Europe).sbi` for a cue
of that name). Without it the game can stop at the anti-piracy check. The SBI
is not part of this repository.

## PAL

The European release is a 50 Hz PAL build. It runs at its authentic cadence
(5/6 of the NTSC rate); that is the disc, not the port.
