# Traffic-light earrings

Two earrings in the shape of a US traffic light, with three colour LEDs each. A phone page controls them over Bluetooth, and a printed case charges them. An AI agent with a shell wrote the design as code. The story is in [Can an agent build the same board twice?](https://taferh.github.io/blog/can-an-agent-build-the-same-board-twice/)

![The earrings in their charging case](pictures/assembly.png)

## What is here

| Folder | Content |
|---|---|
| `board/` | `earring.py` writes the circuit board with KiCad and Freerouting. `board/earring/` holds the finished board and the order files for JLCPCB. |
| `case/` | OpenSCAD files for the earring, the charging case and the programming jig, and the print files in `case/stl/`. |
| `firmware/` | Arduino program for the ESP32-C3 chip. |
| `page/` | The phone page (Web Bluetooth, Chrome on Android). |
| `BUILD_GUIDE.md` | Ordering, assembly and first programming. |

The board is 14.5 x 42.5 mm with 2 copper layers. To build the earrings as they are, you need only the finished files and the build guide.

## Build the files again

- **Print files:** `bash case/build_prints.sh` (needs OpenSCAD and Python).
- **Board:** run `python3 board/get_footprints.py` once, then `python3 board/earring.py`. It needs KiCad 10 with its Python module, the `shapely` package, `xvfb-run`, Java, and Freerouting 1.9.0 at the path set in `board/pcbgen.py`. Freerouting can find other tracks than those on the finished board, so run KiCad's design-rule check again after a new build.

`get_footprints.py` downloads the part data from the EasyEDA library. That data belongs to EasyEDA/LCSC and is not part of this repository. EasyEDA can change it: in December 2026 the pads of the parts C15127 and C140921 were no longer those of the ordered board. The script names every part that differs. The finished board in `board/earring/` is the one that was ordered.

## The size check

The board script, the case file and the jig file each hold their own copy of the sizes they share, such as the board outline and the positions of the lamps. `check_sizes.py` compares them. Both builds run it first and stop when a number differs. It compares numbers only, so it does not prove that a printed part fits. It was added after the boards were ordered; the sizes were equal at that time.

Test it with `python3 -m pytest tests`.

## Before you order

KiCad's design-rule check reports no unconnected pads and 16 overlaps between the keep-clear areas of neighbouring small parts. The real gaps between their pads are at least 0.15 mm. Check stock, prices and the placement preview yourself; they change.

## Licence

MIT, see [LICENSE](LICENSE).
