# Traffic-light earrings: ordering and build guide (2 pairs, 2 cases)

## 1. Order: one JLC cart, so everything ships together

Start on JLC3DP, then add the PCB order from its PCB/PCBA menu, and pay both in the cart. You can also order in the JLCONE desktop app, which is cheaper.

**JLC3DP prints:**
- **9600 resin, white, General sanding:**
  - `front_shell.stl` ×4
  - `back_cover.stl` ×4
  - `case_base.stl`, `case_lid.stl`, `case_bottom.stl` ×2 each
  - programming jig: `jig_base.stl`, `jig_lid.stl` ×1 each, `jig_gauge.stl` ×1 (no sanding: JLC can't sand parts under 1 cm)
- **8001 resin, Translucent, Fine sanding:** `lens_set.stl` ×2. One set has 6 lenses: enough for one pair.

**JLCPCB board** (`board/earring/fab/earring_gerbers.zip`):
- 2 layers, 14.5 × 42.5 mm, **qty 5** (the smallest order; four are used), **0.8 mm**, LeadFree HASL, green.
- PCB Assembly:
  - Economic, top side, **PCBA qty 5**.
  - **Confirm Parts Placement: Yes.**
  - Upload `earring_BOM.csv` and `earring_CPL.csv`. All 18 parts should match.

**Shipping and checkout:**
- At checkout, compare the shipping methods; the cart may default to DHL Express, the most expensive one.
- Confirm the parts placement within 72 h. Check:
  - the LEDs (the pin-1 dot is the GND pad)
  - U1
  - the antenna
  - the crystal

**AliExpress** (rough prices):

| Qty | Item | Search for | Est. |
|---|---|---|---|
| 6 | LiPo 301230 3.7 V (~70–80 mAh, max 3 × 12 × 30 mm) with an **MX1.25 / Molex PicoBlade-compatible** 2-pin plug, **not JST-GH** ("JST 1.25" listings are often GH, which doesn't mate) | "301230 lipo MX1.25" | €8 |
| 5 | MX1.25 (PicoBlade) 2-pin SMD right-angle sockets matching LCSC C2905009: signal pads at 1.25 mm pitch, mounting tabs at ±3.2 mm | "MX1.25 2P SMD horizontal" | €1 |
| 10 | MX1.25 2-pin pre-crimped pigtails | "Molex 1.25 2pin pigtail" | €2 |
| 2 | Mini boost board ≤ 5.5 mm tall including parts (SX1308 or MT3608 "mini"; the bay is 6.5 mm with 1 mm foam tape) | "SX1308 boost module" | €2 |
| 2 | 18650 holder with leads | "18650 battery holder wire" | €1.5 |
| 5 | Glass reed switch NO 2 × 14 mm | "reed switch 2x14" | €1.5 |
| 10 | Pogo pins 2 mm, 6 mm tall, with a solder tail, at least 1 mm travel | "pogo pin 2x6mm" | €2 |
| 4 + 4 | Ear hooks and jump rings (hanger hole 1.5 mm) | "earring hooks jump rings" | €1.5 |
| 14 | N52 magnets 6 × 3 mm (4 case pockets + tap wand + 8 for the programming jig) | "N52 6x3" | €3 |
| 20 | N52 magnets 3 × 2 mm (lid closure + over the reed) | "N52 3x2" | €1.5 |
| 1 | Brass rod 1.0 mm | "brass rod 1mm" | €1.5 |
| 5 | 1206 PTC fuse 0.5 A (one per case, inline with the + wire) | "1206 PTC 0.5A" | €1 |
| 10 | Pogo pins P75-B1 (1.02 mm barrel, 16.5 mm, pointed tip), for the programming jig | "P75-B1 pogo pin" | €2 |
| 2 | Tactile switch 6 × 6 × 7 mm, through-hole (BOOT, EN on the jig) | "tactile switch 6x6x7" | €1 |
| 1 | USB data cable to cut (USB-A or USB-C to your laptop), if no spare one at home | | €1 |

The JLC-assembled board does not include the battery socket. Solder the socket by hand, onto the back.

## 2. Earring assembly
1. **Socket:** solder the MX1.25 socket on the **back** at the bottom edge, mouth facing the edge. Pin 1 = "+".
2. **Brass pins:**
   - Cut two 1.0 mm brass pins, about 6 mm long.
   - Push them through P1/P2 from the front and solder them on the front.
   - They stick out at the back through the cell layer (3.5 mm) and the back cover (1.2 mm): 0.8 + 3.5 + 1.2 = 5.5 mm. After a dry fit, trim them to about **0.2 mm proud** of the back cover (not flush), so the case pogo tips always reach them.
3. **Flash:** see section 4.
4. **Cell:** meter every cell's polarity before plugging it in. The red (+) lead goes to the socket pin marked "+" on the back silkscreen. Lay the cell on the back, leads down. Loop the plug under the board edge into the socket.
5. **Housing:**
   - Paint the shells.
   - Fit the lenses from the front.
   - Put in the board (its LEDs centre in the light tubes).
   - Push the back cover on over the brass pins.

## 3. Charging case (no PCB)
1. **Boost board:** before wiring, set its output to 5.0 V (max 5.1 V) and lock the trimmer.
2. **Pogo pins:** press them into the bosses from below (ream the 2.05 mm holes first if a pin won't go in), tip about 1 mm above the pocket floor, with a drop of glue. Per pocket, "+" is the left pin as seen from above.
3. **Wiring:**
   - Push the 18650 holder in from below and glue it against the **outer** wall (the lid's reed tower overlaps the divider side of the well by 0.75 mm). Then the 18650 holder → 03962A B+ / B−.
   - 03962A OUT+ → reed switch → boost IN+. Leave out the reed and join the wires if you want the case always on.
   - 03962A OUT− → boost IN−.
   - Boost OUT+ → PTC → both "+" pogo pins. Boost OUT− → both "−" pogo pins.
4. **Mounting:**
   - Tape the 03962A (USB to the wall opening) and the boost board (left half, front of the case) to the bottom plate.
   - The reed switch lies in the divider-top slot, with its leads down the grooves.
5. **Magnets:**
   - 6 × 3 mm magnets into the seats under the pockets.
   - 3 × 2 mm magnets into the base top and lid towers (attracting), plus one in the lid tower above the reed.
6. **Close up:** glue or tape the bottom plate on.
7. **Test:**
   - Lid closed: 5 V on the pogo pins.
   - Lid open: 0 V.
   - An earring in the pocket lights its top lamp dim red while charging.

## 4. Firmware
- **Arduino IDE settings:**
  - Package: esp32 3.x. Library: NimBLE-Arduino 2.x.
  - Board: ESP32C3 Dev Module. USB CDC On Boot: Enabled. CPU: 80 MHz.
  - Partition scheme: Minimal SPIFFS (1.9 MB app with OTA).
- **Secrets:** copy `secrets_example.h` to `secrets.h` and fill it in.
- **Programming jig** (build once, `case/programming_jig.scad`):
  1. **Pins:** push the 5 pogo pins into the holes from below. Put the gauge on the ledge where a board would sit, and hold it down with a finger (not the lid). Push each pin up until it touches the gauge, then glue it from below with CA. That leaves the tips 1.3 mm above the ledge.
  2. **Buttons:** glue the two 6 × 6 × 7 switches into the square cradles under the plate, buttons poking up through the holes marked B and E.
  3. **Magnets:** glue 4 magnets flush into the base and 4 into the lid. Check the polarity first, so lid and base attract.
  4. **Wiring** (from below). Turn the jig over with the cable hole pointing away from you; the buttons are then on your left. The pins, left to right, are D+, D−, GND, EN, BOOT.
     - BOOT pin → switch B → GND
     - EN pin → switch E → GND
     - GND pin → cable black + both switches
     - D− pin → cable white
     - D+ pin → cable green
     - Cable red (5 V): insulate it; it isn't used.
     - Hot-glue the cable where it enters through the end hole.
- **First flash with the jig** (before the back cover goes on):
  1. Plug a charged cell into the board. The charger is set to 50 mA, too little to run the chip from 5 V alone.
  2. Lay the board front up in the jig (if it doesn't drop in, file the pocket walls slightly: JLC's board outline tolerance is ±0.2 mm), battery socket towards the slot, and lead the plug wires out through the slot. Put the lid on; the magnets hold the board down on the pins.
  3. Plug the cable into the laptop. If the port doesn't appear, hold B, tap E, then release B.
  4. Upload. When the lamps light (visible through the lid window), it's done.
  5. Later USB uploads usually reset by themselves (USB CDC on boot); use B/E only if the port doesn't appear.
- **Later updates:** on the phone page, "Update firmware", then upload to `earring-xxxx` over the network.
- **Fallback:** if light sleep causes flicker or missed taps, set `LIGHT_SLEEP = false`.
- **Antenna tuning (only if range is poor):** C21 (next to the antenna, pin-2 side) is empty. Try a 0R there first, then the C1/C2 shunt pads (0.5–1.5 pF).

## 5. Phone page
- Put `page/index.html` on any https address, for example GitHub Pages. Web Bluetooth does not work from a file on the phone.
- To connect: double-tap each earring with a magnet, then tap "Connect" once per device.
