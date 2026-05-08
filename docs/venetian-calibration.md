# Venetian Blind Calibration

Venetian blinds are difficult because many actuators do not know the real slat
angle. They estimate it from motor running time. If the reversal time is wrong,
the same percentage can end in different physical angles depending on whether
the movement started from `0%` or `100%`.

## First Principle

Calibrate the actuator in JUNG HOME first. Home Assistant should compensate only
after the native JUNG/SV Server behavior is reasonably stable.

## Recommended Procedure

1. Pick one blind as the reference blind.
2. In JUNG HOME, review:
   - blind run time,
   - slat reversal time,
   - minimum motor reversal time,
   - inverse operation setting.
3. Keep the blind run time unchanged unless the blind position itself is wrong.
4. Adjust the slat reversal time in small steps, usually `100 ms`.
5. Find the smallest near-closed position where SV Server accepts slat commands.
6. From that position, test:
   - `0 -> 50`,
   - `100 -> 50`,
   - `0 -> 25`,
   - `100 -> 75`.
7. If `50` is visually similar from both directions, keep that reversal time.
8. If quarter positions differ by direction, use this integration's calibrated
   fixed-stop logic.

## What Calibrated Mode Does

When enabled for matching venetian functions:

- Home Assistant treats the near-closed slat movement range as closed.
- Before slat commands from exact closed, the integration moves to a technical
  ready position.
- `25%` is reached by normalizing to `0%` first.
- `50%` is sent directly.
- `75%` is reached by normalizing to `100%` first.

This mirrors the practical behavior seen in SV Server while keeping the control
path local and native.

## Starting Values

These are defaults, not universal values:

| Setting | Default | Meaning |
| --- | ---: | --- |
| Closed threshold | `96` | Raw SV position considered closed by Home Assistant |
| Ready position | `99` | Raw SV position used before slat movement from exact closed |
| Ready delay | `2.0s` | Wait after moving to ready position |
| Normalize delay | `3.0s` | Wait after moving slats to `0` or `100` |

Tune these values per installation.

