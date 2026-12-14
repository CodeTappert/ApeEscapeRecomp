# Disc identity — Ape Escape (Germany)

This project contains **no disc data, no extracted executable and no game
assets**. Everything below is metadata used to verify the player's own dump.

| Field | Value |
|---|---|
| Title | Ape Escape (Germany) |
| Serial | `SCES-02029-P` (Platinum) |
| Region | PAL, German language only |
| Boot EXE | `SCES_020.29` |
| EXE image | PS-X EXE, load `0x80010000`, entry `0x800A3730`, text `0xA5000` |
| Track | 01, MODE2/2352, single data track |
| Size (.bin) | 427,320,768 bytes |
| CRC32 | `b5660f4d` |
| MD5 | `63710ae74dfc705eddc9d2c20e260d4d` |
| SHA-1 | `091b3236796f8abf94b084d4d49d2c8b74e78758` |
| SHA-256 | `42c6f319030249a9eb06133aadb0daab2a8b1294d9db889b85edd5066b920ef6` |
| LibCrypt | Yes — 32 protected sectors, requires a matching `.sbi` companion |
| Anti-modchip | Yes |

Verified against Redump for `Ape Escape (Germany)`, serial `SCES-02029-P`.
At least one other German pressing may exist; this project pins the one above.

## LibCrypt

The German disc carries LibCrypt subchannel protection, so the runtime needs a
lawfully obtained `.sbi` beside the image (`Ape Escape (Germany).sbi` for a cue
of that name). Without it the game can stop at the anti-piracy check. The SBI
is not part of this repository.

## PAL

The German release is a 50 Hz PAL build. It runs at its authentic cadence
(5/6 of the NTSC rate); that is the disc, not the port.
