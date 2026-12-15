---
name: how-to-control-3d-print
description: Slice and print on the user's Creality Ender-3 V3 KE from the Mac (OrcaSlicer CLI with Creality presets, upload, start, monitor, troubleshoot CR Touch error 2194). Use when the user wants to print a part, check the printer, or a print fails.
---

# Controlling the 3D printer

Printer: Creality Ender-3 V3 KE, stock firmware (not rooted), on the home Wi-Fi as `Ender3V3KE-D217.local`
(IP changes with DHCP; the tools find it by mDNS and cache it in `tools/print/.printer-ip`). Bed 220×220×240 mm.
Default filament: Creality Ender PLA, gray (preset "Ender-PLA Cinza @Creality Ender-3 V3 KE 0.4 nozzle").

## The rule
**Never start a print without the user's OK for that exact file.** Flow:
remodel → export STL → slice → show the user the model screenshot + G-code preview + time/grams →
**wait for "ok"** → send → monitor. If the last print finished (state 2), ask whether the bed is clear.

## 1. Export from SolidCraft
`file.save_mesh` with `path: projects/<p>/<name>.stl` (bodies as needed; `lay_on_print_faces` if the part
has a print face). Orientation on the bed = the orientation in the STL; put the flattest big face down.

## 2. Slice (headless)
```bash
node tools/print/prepare_for_print.mjs projects/<p>/<name>.stl [--profile liso|rapido|rapido-liso] [--set wall_loops=4] [--set sparse_infill_density=25%]
```
- Uses the Creality Print 7.3 presets, flattened (`tools/print/flatten_presets.mjs`), and OrcaSlicer's CLI.
- Profiles (`tools/print/profiles/`): `liso` smooth top (ironing, 5 top layers, 3 walls, 20%), `rapido` 0.24 mm
  draft, `rapido-liso` draft with ironing. No profile = "0.20mm Standard". Any Orca key works with `--set`.
- Writes `<name>.gcode` (with the 96/300 px thumbnails the KE screen needs) and `<name>-fatiado.png` next to
  the STL; prints time, grams, layers, height, warnings.
- Check the preview: Read the PNG. For walls/layers inside, `python3 tools/helpers/generate_section_from_gcode.py x.gcode /tmp/sec.png [--axis y --at 10]`.
- Keep version names in the file (`capa-tomada-v9.gcode`) so old files are not overwritten by surprise.

## 3. Send and monitor
```bash
node tools/print/print.mjs status                    # state, temps, progress, error
node tools/print/print.mjs send <file.gcode> --yes   # upload + start (refuses if printing / bed not cleared)
node tools/print/print.mjs send <file.gcode> --yes --bed-clear   # after the user confirmed the bed is clear
node tools/print/print.mjs status --watch            # every 30 s
node tools/print/print.mjs files | upload | start <name> --yes | history | mesh
```
States: 0 idle after boot, 1 printing, 2 finished (part may be on the bed), 3 stopped by error, 4 idle/stopped.
Don't rely on pause/resume over the websocket: `pause:1` before the print started acted as a cancel and `pause:0`
did not resume. To restart, start the file again.

## 4. Troubleshooting
- **Printer not found**: is it on? same Wi-Fi? `dns-sd -G v4 Ender3V3KE-D217.local`; or `PRINTER_IP=… node tools/print/print.mjs status`.
- **Error 2194 "unknown exception"** = CR Touch alarm on Z homing (fails < 1 s after Z starts descending at bed
  centre). Not the file. Try `node tools/print/print.mjs clear-error`, then `home-test` (homes without printing,
  reports the error). If the probe blinks red at power-on and its pin doesn't deploy, it failed its own
  self-test: hardware (clean/straighten the pin, reseat the probe connector and the 30-pin ribbon at both ends,
  else replace the CR Touch). It has recovered on its own before. Root would not help.
- **Screen says "no geometry data"**: the G-code has no thumbnail; re-slice with prepare_for_print.
- Bed mesh: `print.mjs mesh` (bed was tilted ~1.6 mm on the diagonal in Dec 2026).
- Any websocket command: `print.mjs raw '{"method":"set","params":{"gcodeCmd":"G28"}}'` (gcode replies are
  not echoed back).

## 5. After printing
Ask how it fit. Record what changed and what still needs a measure in `projects/<p>/README.md`.
