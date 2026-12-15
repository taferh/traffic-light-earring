"""Traffic-light earring board: ESP32-C3FH4 + 3 x SK6805-EC20, 14.5 x 42.5 mm, 0.8 mm,
2 layers, all assembled parts on the front (JLC Economic PCBA).

Layout:
  - 1206 chip antenna (Walsin RFECA3216060A1T) in the middle of the top edge, 8.0 x 3.0 mm
    copper-free area (datasheet "type-1" layout); 0R + two unfitted shunts for tuning.
  - ESP32-C3 directly below it, then three lamps at 9.4 mm pitch. Each lamp gets a printed light
    tube (r 3.3..3.9 mm) that rests on the PCB, so nothing assembled may sit in that ring.
  - Power parts in the side strips and in the pockets between the tubes.
  - Back: 301230 cell (3 x 12 x 30) behind the lamps, the MX1.25 socket at the bottom edge
    (hand-soldered, mouth facing down), service pads above the cell.

Model coordinates: mm, y UP, board centre (0, 0).
Footprints of the assembled parts come from JLC's own EasyEDA data (ee/<LCSC>.json, source:
JLCEDA/EasyEDA official library, https://lceda.cn/ , https://easyeda.com): CPL rotation = KiCad rotation.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(1, os.path.dirname(sys.path[0]))
import check_sizes

check_sizes.check()             # stop here if the case or the jig has other sizes than this board

import pcbnew
from pcbgen import Board, fab, fill_file, mm, pt, OX, OY, stitch_vias
from kicad_project import write_project

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "earring")
os.makedirs(OUT, exist_ok=True)

W, H, R = 14.5, 42.5, 1.0
T = 0.8                                 # board thickness
PITCH = 9.4
LAMP_Y = {"red": 5.45, "yellow": 5.45 - PITCH, "green": 5.45 - 2 * PITCH}
TUBE_R = (3.3, 3.9)                     # printed light tube around each LED (inner, outer radius)
TUBE_FREE = (3.2, 4.0)                  # no assembled part may touch this ring
ANT_ZONE = (-4.0, 18.25, 4.0, H / 2)    # copper-free area around the chip antenna (8.0 x 3.0)
UX, UY = 0.0, 13.95                     # ESP32 centre
CONTACT_P, CONTACT_N = (-6.0, -19.45), (6.0, -19.45)  # brass charge pins (VIN left, GND right)
HALL_POS = (-5.5, 9.6)                  # magnet sensor
CELL = (12.3, 30.4, -0.3)               # 301230 on the back: w, l, centre y  (-15.5 .. 14.9)

P0402C, P0402R = "Capacitor_SMD:C_0402_1005Metric", "Resistor_SMD:R_0402_1005Metric"
P0603C = "Capacitor_SMD:C_0603_1608Metric"

L = dict(ESP32="C2858491", XTAL="C20885029", LED="C2890036", CHG="C32574", LDO="C82942",
         HALL="C140921", CONN="C2905009", PFET="C15127", NFET="C20917", ANT="C127620",
         C100N="C1525", C1U="C52923", C10U="C19702", C18P="C1549", R10K="C25744", R100K="C25741",
         R1M="C26083", R22="C25092", R0="C17168", R20K="C25765", R4K7="C25900")

b = Board(thickness=T, track=0.15, clearance=0.13, via=0.5, drill=0.3)
b.rounded_rect_outline(W, H, R)

def ee_pads(lcsc):
    """Pads of JLC's EasyEDA footprint: [(number, x, y_up, w, h)], origin = footprint origin."""
    d = json.load(open(os.path.join(HERE, "ee", f"{lcsc}.json")))["result"]
    ds = d["packageDetail"]["dataStr"]
    ox, oy = ds["head"]["x"], ds["head"]["y"]
    pads = []
    for s in ds["shape"]:
        if not s.startswith("PAD"):
            continue
        f = s.split("~")
        assert f[1] == "RECT" and f[6] == "1", (lcsc, f[1], f[6])
        x, y = (float(f[2]) - ox) * 0.254, (float(f[3]) - oy) * 0.254
        w, h = float(f[4]) * 0.254, float(f[5]) * 0.254
        rot = float(f[11] or 0) % 180
        if abs(rot - 90) < 1:
            w, h = h, w
        pads.append((f[8], x, -y, w, h))
    return d["packageDetail"]["title"], pads


def jlc(ref, key, x, y, rot, nets, value=None, back=False, assemble=True):
    """Assembled part with JLC's own footprint (origin = JLC origin). nets: {pad_number: net}."""
    title, pads = ee_pads(L[key])
    for n in nets:
        assert any(p[0] == n for p in pads), (ref, n)
    fp = pcbnew.FOOTPRINT(b.b)
    fp.SetReference(ref); fp.SetValue(value or key)
    fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    fp.SetFPID(pcbnew.LIB_ID("jlc", "JLC_" + L[key]))
    b.b.Add(fp)
    for (n, px, py, w, h) in pads:
        p = pcbnew.PAD(fp)
        p.SetNumber(n); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetShape(pcbnew.PAD_SHAPE_RECT)
        p.SetSize(pcbnew.VECTOR2I(mm(w), mm(h))); p.SetLayerSet(p.SMDMask())
        p.SetPosition(pcbnew.VECTOR2I(mm(px), mm(-py)))
        fp.Add(p)
        if nets.get(n):
            p.SetNet(b.net(nets[n]))
    x0 = min(p[1] - p[3]/2 for p in pads) - 0.15; x1 = max(p[1] + p[3]/2 for p in pads) + 0.15
    y0 = min(p[2] - p[4]/2 for p in pads) - 0.15; y1 = max(p[2] + p[4]/2 for p in pads) + 0.15
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for layer in (pcbnew.F_CrtYd, pcbnew.F_Fab):
        for a_, c_ in zip(corners, corners[1:] + corners[:1]):
            ln = pcbnew.PCB_SHAPE(fp); ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
            ln.SetStart(pcbnew.VECTOR2I(mm(a_[0]), mm(-a_[1]))); ln.SetEnd(pcbnew.VECTOR2I(mm(c_[0]), mm(-c_[1])))
            ln.SetLayer(layer); ln.SetWidth(mm(0.05)); fp.Add(ln)
    p1 = [p for p in pads if p[0] == "1"][0]            # pin-1 mark on the fab layer
    dot = pcbnew.PCB_SHAPE(fp); dot.SetShape(pcbnew.SHAPE_T_CIRCLE)
    dot.SetCenter(pcbnew.VECTOR2I(mm(p1[1]), mm(-p1[2]))); dot.SetEnd(pcbnew.VECTOR2I(mm(p1[1] + 0.1), mm(-p1[2])))
    dot.SetLayer(pcbnew.F_Fab); dot.SetWidth(mm(0.05)); fp.Add(dot)
    fp.SetPosition(pt(x, y))
    fp.SetOrientationDegrees(rot)
    if back:
        fp.Flip(fp.GetPosition(), False)
    b.fps[ref] = fp
    if assemble:
        b.bom.append(dict(ref=ref, value=value or key, footprint="JLC_" + L[key], lcsc=L[key], side="top"))
    return fp


def cap(ref, x, y, rot, n1, n2, val="100nF", key="C100N", pkg=P0402C, fit=True):
    return b.add(ref, pkg, x, y, rot, value=val, lcsc=L[key] if fit else "",
                 pads={1: n1, 2: n2}, assemble=fit)


def res(ref, x, y, rot, n1, n2, val, key, fit=True):
    return b.add(ref, P0402R, x, y, rot, value=val, lcsc=L[key] if fit else "",
                 pads={1: n1, 2: n2}, assemble=fit)




def no_paste(fp):
    for p in fp.Pads():
        ls = p.GetLayerSet(); ls.RemoveLayer(pcbnew.F_Paste); p.SetLayerSet(ls)
    return fp


# ---------------------------------------------------------------------------------------------
# ESP32-C3FH4, rot 270: pins 1..8 along the top (pin 1 at the right, under the antenna feed),
# 9..16 down the left side, 17..24 along the bottom (19..24 = in-package flash), 25..32 up the right.
U1 = {"1": "RF_LNA", "2": "+3V3", "3": "+3V3", "6": "STRAP2", "7": "EN", "8": "VIN_SENSE",
      "9": "VBAT_ADC", "10": "HALL", "11": "+3V3", "12": "LED_DIN", "14": "STRAP8",
      "15": "BOOT", "16": "CHRG", "17": "+3V3", "18": "VDD_SPI", "25": "USB_DM", "26": "USB_DP",
      "27": "LED_PWR", "29": "XTAL_N", "30": "XTAL_P", "31": "+3V3", "32": "+3V3", "33": "GND"}
u1 = jlc("U1", "ESP32", UX, UY, 270, U1, "ESP32-C3FH4")
for p in u1.Pads():                      # exposed pad: 5 paste windows (~45 %) clear of the vias
    if p.GetNumber() == "33":
        ls = p.GetLayerSet(); ls.RemoveLayer(pcbnew.F_Paste); p.SetLayerSet(ls)
        ep = p.GetPosition()
for (dx, dy) in [(0, 0), (1.0, 0), (-1.0, 0), (0, 1.0), (0, -1.0)]:
    w = pcbnew.PAD(u1)
    w.SetAttribute(pcbnew.PAD_ATTRIB_SMD); w.SetShape(pcbnew.PAD_SHAPE_RECT)
    w.SetSize(pcbnew.VECTOR2I(mm(1.1), mm(1.1)))
    lsw = pcbnew.LSET(); lsw.AddLayer(pcbnew.F_Paste); w.SetLayerSet(lsw)
    w.SetPosition(pcbnew.VECTOR2I(ep.x + mm(dx), ep.y + mm(dy)))
    u1.Add(w)
for dx in (-0.9, 0.9):
    for dy in (-0.9, 0.9):
        b.via(UX + dx, UY + dy, "GND")

# RF: pin 1 -> R1 (0R) -> chip antenna feed (pad 1, on the right after rot 180); C1/C2 unfitted shunts
jlc("AE1", "ANT", 0.0, 19.85, 180, {"1": "RF_ANT", "2": "ANT_TUNE"}, "RFECA3216060A1T")
# datasheet type-1 layout: pin 2 -> 0.5 mm trace -> 0402 "matching component" -> GND at the far end of
# the clearance. Unfitted (no paste); fit 0R / a small L or C by hand when tuning.
no_paste(cap("C21", -3.9, 19.85, 180, "ANT_TUNE", "GND", "DNP", fit=False))
res("R1", 1.75, 18.1, 90, "RF_LNA", "RF_ANT", "0R", "R0")
no_paste(cap("C1", 2.95, 17.62, 0, "RF_LNA", "GND", "DNP", fit=False))
no_paste(cap("C2", 4.65, 18.6, 0, "RF_ANT", "GND", "DNP", fit=False))

# crystal + load caps (right of the chip), VDDA cap
jlc("Y1", "XTAL", 4.6, 14.7, 270, {"1": "XTAL_P", "3": "XTAL_N", "2": "GND", "4": "GND"}, "40MHz")
cap("C3", 6.45, 15.95, 270, "XTAL_P", "GND", "18pF", "C18P")
cap("C4", 6.45, 13.45, 90, "XTAL_N", "GND", "18pF", "C18P")
cap("C7", 4.7, 17.2, 0, "+3V3", "GND")                       # VDDA 31/32
# decoupling, EN RC, straps (top-left / left / below)
cap("C6", 0.35, 17.75, 90, "+3V3", "GND")                      # VDD3P3 2/3
res("R3", -1.55, 17.75, 90, "EN", "+3V3", "10k", "R10K")
cap("C11", -2.6, 17.75, 90, "EN", "GND", "1uF", "C1U")
res("R4", -0.75, 17.75, 90, "STRAP2", "+3V3", "10k", "R10K")
cap("C8", -3.9, 14.62, 180, "+3V3", "GND")                     # VDD3P3_RTC (11)
res("R6", -5.75, 12.8, 270, "STRAP8", "+3V3", "10k", "R10K")
cap("C9", -2.4, 10.15, 270, "+3V3", "GND")                      # VDD3P3_CPU (17)
cap("C10", -1.2, 10.15, 270, "VDD_SPI", "GND", "1uF", "C1U")    # in-package flash supply
cap("C18", 5.55, 10.95, 0, "+3V3", "GND", "10uF", "C10U", P0603C)   # LDO out / chip bulk

# ---------------------------------------------------------------------------------------------
# lamps: SK6805-EC20 (pads 1 GND, 2 DIN, 3 VDD, 4 DOUT) on VBAT, low-side switched by Q2
din = ["LED_DIN", "LED_D2", "LED_D3"]
dout = ["LED_D2", "LED_D3", None]
for i, (name, ly) in enumerate(LAMP_Y.items(), start=1):
    nets = {"1": "LED_GND", "2": din[i-1], "3": "VBAT"}
    if dout[i-1]:
        nets["4"] = dout[i-1]
    jlc(f"LED{i}", "LED", 0.0, ly, 0, nets, "SK6805-EC20")
    cap(f"C{11+i}", 1.75, ly - 1.55, 0, "VBAT", "LED_GND")     # inside the light tube

MID1 = (LAMP_Y["red"] + LAMP_Y["yellow"]) / 2       # pocket between red and yellow tubes
MID2 = (LAMP_Y["yellow"] + LAMP_Y["green"]) / 2     # pocket between yellow and green tubes

# right side: LDO (pocket 1), VBAT divider (strip at yellow), LED switch (pocket 2)
jlc("U2", "LDO", 5.15, MID1, 90, {"1": "VBAT", "2": "GND", "3": "VBAT", "5": "+3V3"}, "ME6211C33")
cap("C16", 5.6, LAMP_Y["red"] + 1.2, 90, "VBAT", "GND", "10uF", "C10U", P0603C)   # LDO in
jlc("Q2", "NFET", 5.2, MID2, 90, {"1": "LED_PWR", "2": "GND", "3": "LED_GND"}, "AO3400A")
res("R16", 5.6, MID2 - 2.6, 0, "LED_PWR", "GND", "4.7k", "R4K7")

# left side: charger (pocket 1), VIN divider (strip at yellow), reverse-polarity FET (pocket 2)
jlc("U3", "CHG", -5.15, MID1, 90, {"1": "CHRG", "2": "GND", "3": "VBAT", "4": "VIN", "5": "PROG"},
    "TP4054")
res("R10", -5.6, MID1 - 2.4, 0, "PROG", "GND", "20k", "R20K")          # 1000 V / 20k = 50 mA
cap("C15", -5.6, MID1 + 2.55, 0, "VIN", "GND", "1uF", "C1U")
res("R12", -4.85, LAMP_Y["red"] + 1.4, 90, "VBAT", "VBAT_ADC", "1M", "R1M")
res("R13", -6.25, LAMP_Y["red"] + 1.4, 90, "VBAT_ADC", "GND", "1M", "R1M")
cap("C19", -5.55, LAMP_Y["red"] - 0.9, 0, "VBAT_ADC", "GND")
res("R14", -4.85, LAMP_Y["yellow"] + 0.9, 90, "VIN", "VIN_SENSE", "1M", "R1M")
res("R15", -4.85, LAMP_Y["yellow"] - 0.9, 90, "VIN_SENSE", "GND", "1M", "R1M")
cap("C17", -6.3, LAMP_Y["yellow"], 90, "VBAT", "GND", "10uF", "C10U", P0603C)  # charger BAT
cap("C22", -5.6, LAMP_Y["yellow"] - 2.15, 180, "VIN_SENSE", "GND")             # ADC filter (1M source)
jlc("Q1", "PFET", -5.2, MID2, 90, {"1": "GND", "2": "VBAT", "3": "BATT_IN"}, "AO3401A")

# magnet sensor: top-left, next to the chip (the case magnet sits under it, behind the cell)
jlc("U4", "HALL", *HALL_POS, 90, {"1": "+3V3", "2": "HALL", "3": "GND"}, "DRV5032FA")
cap("C20", -3.7, 9.0, 90, "+3V3", "GND")

# ---------------------------------------------------------------------------------------------
# hand-soldered / not assembled
b.add_pad("P1", *CONTACT_P, 1.8, "VIN", drill=1.1)            # 1.0 mm brass pins
b.add_pad("P2", *CONTACT_N, 1.8, "GND", drill=1.1)
j1 = jlc("J1", "CONN", 0.0, -17.65, 0, {"1": "BATT_IN", "2": "GND"}, "MX1.25 2P", back=True, assemble=False)
for p in j1.Pads():                      # hand-soldered: no paste on either side
    ls = p.GetLayerSet(); ls.RemoveLayer(pcbnew.F_Paste); ls.RemoveLayer(pcbnew.B_Paste); p.SetLayerSet(ls)
SERVICE = [(-6.1, 16.55, "BOOT", "B"), (-4.65, 16.55, "EN", "E"), (0.0, 16.55, "GND", "G"),
           (4.65, 16.55, "USB_DM", "-"), (6.1, 16.55, "USB_DP", "+")]
for i, (x, y, net, label) in enumerate(SERVICE, 1):     # back side, above the cell, below the antenna
    b.add_pad(f"TP{i}", x, y, 1.15, net, back=True)

# light-tube rings and cell outline on the fab layers (for checking / the housing)
def ring(cx, cy, r, layer):
    s = pcbnew.PCB_SHAPE(b.b); s.SetShape(pcbnew.SHAPE_T_CIRCLE)
    s.SetCenter(pt(cx, cy)); s.SetEnd(pt(cx + r, cy)); s.SetLayer(layer); s.SetWidth(mm(0.05))
    b.b.Add(s)
for ly in LAMP_Y.values():
    for r in TUBE_R:
        ring(0, ly, r, pcbnew.F_Fab)
cw, cl, cy = CELL
for a_, c_ in [((-cw/2, cy-cl/2), (cw/2, cy-cl/2)), ((cw/2, cy-cl/2), (cw/2, cy+cl/2)),
               ((cw/2, cy+cl/2), (-cw/2, cy+cl/2)), ((-cw/2, cy+cl/2), (-cw/2, cy-cl/2))]:
    s = pcbnew.PCB_SHAPE(b.b); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pt(*a_)); s.SetEnd(pt(*c_)); s.SetLayer(pcbnew.B_Fab); s.SetWidth(mm(0.05)); b.b.Add(s)

# silkscreen
b.text("+", CONTACT_P[0] + 1.9, CONTACT_P[1] + 0.3, size=0.8)
b.text("+", 1.8, -16.2, size=0.7, back=True)             # socket pin 1 = battery + (x +0.625 after the flip)
for x, y, net, label in SERVICE:
    b.text(label, x, y - 1.3, size=0.55, back=True)

# keep tracks/vias 0.35 mm from the board edge
for (x0, y0, x1, y1) in [(-W/2, -H/2, W/2, -H/2 + 0.35), (-W/2, H/2 - 0.35, W/2, H/2),
                         (-W/2, -H/2, -W/2 + 0.35, H/2), (W/2 - 0.35, -H/2, W/2, H/2)]:
    b.keepout(x0, y0, x1, y1, tracks=True, vias=True, pour=False)
# antenna: no pour, tracks or vias in its 8 x 3 mm area (both layers), except the RF corridor
ax0, ay0, ax1, ay1 = ANT_ZONE
b.keepout(ax0, ay0, ax1, ay1, tracks=False, vias=True, pour=True)
b.keepout(ax0, ay0 + 0.5, 1.0, 19.5, tracks=True, vias=True, pour=True)     # below the pin-2 trace
b.keepout(ax0, 20.2, 1.0, ay1, tracks=True, vias=True, pour=True)           # above it
b.keepout(2.7, ay0 + 0.5, ax1, ay1, tracks=True, vias=True, pour=True)


def tube_violations():
    """assembled pads / bodies that touch a light-tube ring"""
    from shapely.geometry import Point, box
    bad = []
    rings = [Point(0, ly).buffer(TUBE_FREE[1]).difference(Point(0, ly).buffer(TUBE_FREE[0]))
             for ly in LAMP_Y.values()]
    for fp in b.b.GetFootprints():
        if fp.IsFlipped() or fp.GetReference().startswith(("P", "TP")):
            continue
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            x0 = pcbnew.ToMM(bb.GetX()) - OX; x1 = x0 + pcbnew.ToMM(bb.GetWidth())
            y1 = OY - pcbnew.ToMM(bb.GetY()); y0 = y1 - pcbnew.ToMM(bb.GetHeight())
            if any(r.intersects(box(x0, y0, x1, y1)) for r in rings):
                bad.append(fp.GetReference()); break
    return bad


def via_in_pad(path):
    """vias whose ring touches a pad of another footprint pad (any net): must be empty"""
    rb = pcbnew.LoadBoard(path)
    bad = []
    for v in rb.GetTracks():
        if v.GetClass() != "PCB_VIA":
            continue
        c = v.GetPosition(); r = v.GetWidth() / 2
        for fp in rb.GetFootprints():
            for p in fp.Pads():
                if fp.GetReference() == "U1" and p.GetNumber() == "33":
                    continue                      # thermal vias in the exposed pad are intended
                bb = p.GetBoundingBox()
                dx = max(bb.GetX() - c.x, 0, c.x - (bb.GetX() + bb.GetWidth()))
                dy = max(bb.GetY() - c.y, 0, c.y - (bb.GetY() + bb.GetHeight()))
                if (dx * dx + dy * dy) ** 0.5 < r + mm(0.05) and p.GetDrillSize().x == 0:
                    bad.append((fp.GetReference(), p.GetNumber(),
                                round(pcbnew.ToMM(c.x) - OX, 3), round(OY - pcbnew.ToMM(c.y), 3)))
    return bad


def post_route_patch(path):
    """The router leaves VDD3P3 pins 2/3 (+ C6, R3, R4) as a +3V3 island: tie it to the VDDA branch
    with one via next to pin 2 and a short bottom-layer track (removing a redundant GND stub there)."""
    from shapely.geometry import LineString
    rb = pcbnew.LoadBoard(path)
    mxy = lambda p: (pcbnew.ToMM(p.x) - OX, OY - pcbnew.ToMM(p.y))
    a, c = (1.0, 16.95), (1.8, 15.418)
    keep = LineString([a, c]).buffer(0.5)
    for t in list(rb.GetTracks()):
        if (t.GetNetname() == "GND" and t.GetClass() == "PCB_TRACK" and t.GetLayer() == pcbnew.B_Cu
                and LineString([mxy(t.GetStart()), mxy(t.GetEnd())]).distance(keep) < 0.01):
            rb.Remove(t)
    net = rb.FindNet("+3V3")
    v = pcbnew.PCB_VIA(rb); v.SetPosition(pt(*a)); v.SetWidth(mm(0.5)); v.SetDrill(mm(0.3))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(net); rb.Add(v)
    tr = pcbnew.PCB_TRACK(rb); tr.SetStart(pt(*a)); tr.SetEnd(pt(*c)); tr.SetWidth(mm(0.15))
    tr.SetLayer(pcbnew.B_Cu); tr.SetNet(net); rb.Add(tr)
    pcbnew.ZONE_FILLER(rb).Fill(rb.Zones())
    rb.Save(path)


if __name__ == "__main__":
    pcbf = os.path.join(OUT, "earring.kicad_pcb")
    print("tube ring violations:", tube_violations())
    if "--fab-only" in sys.argv:          # keep the routed (and patched) board, redo the fab outputs
        print("done", fab(pcbf, os.path.join(OUT, "fab"), b.bom, "earring"))
        sys.exit(0)
    # RF hand routing
    p1 = b.pad_pos("U1", "1")
    r1a, r1b = b.pad_pos("R1", 1), b.pad_pos("R1", 2)
    feed = b.pad_pos("AE1", 1)
    c2a = b.pad_pos("C2", 1)
    b.track(p1, r1a, "RF_LNA", width=0.3)
    b.track(b.pad_pos("U1", "2"), b.pad_pos("U1", "3"), "+3V3", width=0.2)   # VDD3P3 pins 2-3 tied
    # escape via for the pins 2/3 island (replaces the old post-route patch), clear of every pad
    b.via(1.05, 17.10, "+3V3")
    b.track((1.05, 17.10), b.pad_pos("U1", "2"), "+3V3", width=0.2)
    # antenna pin 2 -> matching footprint (datasheet type-1: 0.5 mm trace)
    b.track(b.pad_pos("AE1", 2), b.pad_pos("C21", 1), "ANT_TUNE", width=0.5)
    # XTAL_P on the top layer, Y1 pad 1 -> C3 pad 1, above Y1 pad 4 and below C7
    y1p = b.pad_pos("Y1", "1"); c3p = b.pad_pos("C3", 1)
    b.track(y1p, (y1p[0], c3p[1]), "XTAL_P", width=0.15)
    b.track((y1p[0], c3p[1]), c3p, "XTAL_P", width=0.15)
    b.track(r1b, (r1b[0], feed[1]), "RF_ANT", width=0.3)
    b.track((r1b[0], feed[1]), feed, "RF_ANT", width=0.3)
    b.track(r1b, (c2a[0] - 0.6, r1b[1]), "RF_ANT", width=0.25)
    b.track((c2a[0] - 0.6, r1b[1]), c2a, "RF_ANT", width=0.25)
    b.save(pcbf)
    write_project(pcbf)
    if "--place-only" in sys.argv:
        print("placed", pcbf)
        sys.exit(0)
    b.autoroute(OUT, passes=150)
    b.gnd_pour(W + 1, H + 1)
    b.save(pcbf)
    write_project(pcbf)
    fill_file(pcbf)
    print("stitching vias:", stitch_vias(pcbf, exclude=[(ax0 - 0.4, ay0 - 0.4, ax1 + 0.4, ay1)]))
    # the Freerouting run for the ordered board left HALL and the C17 -> VBAT link open: close them with
    # the small grid router (fix_open.py); it only uses free copper, DRC afterwards = 0 unconnected
    from fix_open import route as close_open
    close_open(pcbf, "HALL", b.pad_pos("U4", "2"), b.pad_pos("U1", "10"), apply=True)
    close_open(pcbf, "VBAT", b.pad_pos("C17", 1), b.pad_pos("Q1", "2"), apply=True)
    print("via-in-pad:", via_in_pad(pcbf))
    z = fab(pcbf, os.path.join(OUT, "fab"), b.bom, "earring")
    print("done", z)
