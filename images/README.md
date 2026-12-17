# Screenshots

Straight screen captures from KiCad 9.0.2 — the editors as they actually look,
toolbars and all. Nothing here is a plot or an offline render.

For the clean 3D renders used at the top of the main README, see
[`../docs/`](../docs). For machine-readable exports — Gerbers, drill files,
BOM, pick-and-place — see [`../fab/`](../fab).

All images are 1920 × 1200.

## The design

| | |
|---|---|
| [`schematic.png`](schematic.png) | The whole schematic on one A4 sheet: ESP32, MPU-6050, the four DRV8833 drivers, the regulator and the power entry. |
| [`pcb-layout.png`](pcb-layout.png) | The board in the PCB editor with every layer on. The status bar along the bottom reads the live totals — 238 pads, 207 vias, 733 track segments, 79 nets, **0 unrouted**. |
| [`pcb-layout-closeup.png`](pcb-layout-closeup.png) | The crowded middle at 8× — ESP32 escape routing, the MCP1826S regulator, F1, and the VBAT spine running underneath it all. |
| [`pcb-layout-back.png`](pcb-layout-back.png) | The same board with *Flip Board View* on, i.e. seen from underneath. Text reads mirrored, which is the point: this is the view you want when checking bottom-side parts. |

## The board in 3D

Captured from KiCad's built-in 3D viewer, so component models, soldermask and
silkscreen are all the real ones from the project libraries.

| | |
|---|---|
| [`3d-top.png`](3d-top.png) | Straight down on the component side. |
| [`3d-angled.png`](3d-angled.png) | Tilted, so the arms and board thickness are visible. |
| [`3d-bottom.png`](3d-bottom.png) | The underside. Mostly ground plane, plus C16–C19 — the four capacitors that had to sit directly beneath the parts they serve because the front was full. |

## Reproducing these

The 3D views come from pcbnew's **View → 3D Viewer** (`Alt+3`); the layout views
are the PCB editor itself at *Zoom to Fit* and at 8×. The schematic view is the
Schematic Editor at *Zoom to Fit*.

The renders in [`../docs/`](../docs) are a different thing and come from the
command line:

```sh
kicad-cli pcb render --side top --rotate "330,0,340" \
    --width 860 --height 780 --floor --quality high \
    -o docs/board_3d_iso.png DRONE_v2.kicad_pcb

kicad-cli pcb render --side top    --width 1344 --height 1344 --floor --quality high -o docs/board_3d_top.png    DRONE_v2.kicad_pcb
kicad-cli pcb render --side bottom --width 1344 --height 1344 --floor --quality high -o docs/board_3d_bottom.png DRONE_v2.kicad_pcb
```

Note that `kicad-cli` refuses angle values beginning with `-`, so the isometric
rotation is written as `330,0,340` rather than `-30,0,-20`.
