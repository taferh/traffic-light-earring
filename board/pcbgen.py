"""Small helper layer over KiCad 7's pcbnew API to build, autoroute and export boards.

Model coordinates are mm with y pointing UP and the board centre at (0, 0);
they are converted to KiCad's y-down page coordinates around (OX, OY).
"""
import math
import os
import re
import subprocess

import pcbnew

FP_LIB = "/usr/share/kicad/footprints"
OX, OY = 100.0, 100.0
FREEROUTING = "/opt/freerouting/freerouting-1.9.0.jar"


def default_netclass(ds):
    ns = ds.m_NetSettings
    return ns.GetDefaultNetclass() if hasattr(ns, "GetDefaultNetclass") else ns.m_DefaultNetClass


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    """model (y up) -> KiCad VECTOR2I"""
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY - y))


class Board:
    def __init__(self, thickness=1.6, track=0.2, clearance=0.2, via=0.6, drill=0.3):
        self.b = pcbnew.BOARD()
        self.b.SetCopperLayerCount(2)
        ds = self.b.GetDesignSettings()
        ds.SetBoardThickness(mm(thickness))
        ds.m_TrackMinWidth = mm(0.127)
        ds.m_ViasMinSize = mm(0.5)
        ds.m_MinThroughDrill = mm(0.3)
        ds.m_CopperEdgeClearance = mm(0.25)
        ds.m_HoleClearance = mm(0.2)          # JLCPCB: via hole to track 0.2 mm
        ds.m_MinClearance = mm(0.127)
        nc = default_netclass(ds)
        nc.SetTrackWidth(mm(track))
        nc.SetClearance(mm(clearance))
        nc.SetViaDiameter(mm(via))
        nc.SetViaDrill(mm(drill))
        self.nets = {}
        self.fps = {}
        self.bom = []          # (ref, value, footprint, lcsc, side, x, y, rot)

    # ---------- nets ----------
    def net(self, name):
        if name not in self.nets:
            ni = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.nets[name] = ni
        return self.nets[name]

    # ---------- outline ----------
    def rounded_rect_outline(self, w, h, r, cx=0.0, cy=0.0):
        def seg(a, b):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(pt(*a)); s.SetEnd(pt(*b))
            s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.05))
            self.b.Add(s)

        def arc(c, a0):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_ARC)
            s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.05))
            st = (c[0] + r*math.cos(math.radians(a0)), c[1] + r*math.sin(math.radians(a0)))
            md = (c[0] + r*math.cos(math.radians(a0+45)), c[1] + r*math.sin(math.radians(a0+45)))
            en = (c[0] + r*math.cos(math.radians(a0+90)), c[1] + r*math.sin(math.radians(a0+90)))
            s.SetArcGeometry(pt(*st), pt(*md), pt(*en))
            self.b.Add(s)

        x, y = w/2, h/2
        S = lambda a, b: seg((a[0] + cx, a[1] + cy), (b[0] + cx, b[1] + cy))
        A = lambda c, a0: arc((c[0] + cx, c[1] + cy), a0)
        S((-x + r, -y), (x - r, -y)); S((x, -y + r), (x, y - r))
        S((x - r, y), (-x + r, y));   S((-x, y - r), (-x, -y + r))
        A((x - r, -y + r), 270); A((x - r, y - r), 0)
        A((-x + r, y - r), 90);  A((-x + r, -y + r), 180)

    # ---------- footprints ----------
    def add(self, ref, lib_fp, x, y, rot=0, back=False, value="", pads=None, lcsc="", assemble=True):
        lib, name = lib_fp.split(":")
        fp = pcbnew.FootprintLoad(os.path.join(FP_LIB, lib + ".pretty"), name)
        assert fp is not None, lib_fp
        fp.SetReference(ref)
        fp.SetValue(value or name)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        self.b.Add(fp)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        if back:
            fp.Flip(fp.GetPosition(), False)
        for pnum, netname in (pads or {}).items():
            hit = [p for p in fp.Pads() if p.GetNumber() == str(pnum)]
            assert hit, (ref, pnum)
            for p in hit:
                p.SetNet(self.net(netname))
        self.fps[ref] = fp
        if assemble:
            self.bom.append(dict(ref=ref, value=value, footprint=name, lcsc=lcsc,
                                 side="bottom" if back else "top"))
        return fp

    def add_pad(self, ref, x, y, size, net, back=False, drill=None, shape="circle", solid=False,
                paste=False):
        """single-pad footprint: SMD test pad / battery pad, or plated through-hole"""
        fp = pcbnew.FOOTPRINT(self.b)
        fp.SetReference(ref)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        self.b.Add(fp)
        p = pcbnew.PAD(fp)
        p.SetNumber("1")
        if isinstance(size, (int, float)):
            size = (size, size)
        p.SetSize(pcbnew.VECTOR2I(mm(size[0]), mm(size[1])))
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE if shape == "circle" else pcbnew.PAD_SHAPE_RECT)
        if drill:
            p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            p.SetDrillSize(pcbnew.VECTOR2I(mm(drill), mm(drill)))
            p.SetLayerSet(p.PTHMask())
        else:
            p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            ls = p.SMDMask()
            if not paste:   # hand-soldered / test pads: no solder paste
                ls.RemoveLayer(pcbnew.F_Paste)
            p.SetLayerSet(ls)
        if solid:
            (p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL) if hasattr(p, "SetLocalZoneConnection") else p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL))
        fp.Add(p)
        p.SetNet(self.net(net))
        fp.SetPosition(pt(x, y))
        if back:
            fp.Flip(fp.GetPosition(), False)
        self.fps[ref] = fp
        return fp

    def add_custom(self, ref, pads, x, y, rot=0, back=False, value="", lcsc="", fpname="custom",
                   assemble=True, courtyard=None):
        """pads: list of (number, lx, ly, shape, sx, sy, net) in local top-view mm, y up."""
        fp = pcbnew.FOOTPRINT(self.b)
        fp.SetReference(ref); fp.SetValue(value)
        fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        fp.SetFPID(pcbnew.LIB_ID("custom", fpname))
        self.b.Add(fp)
        for num, lx, ly, shape, sx, sy, net in pads:
            p = pcbnew.PAD(fp)
            p.SetNumber(str(num))
            p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            p.SetShape(pcbnew.PAD_SHAPE_CIRCLE if shape == "circle" else pcbnew.PAD_SHAPE_RECT)
            p.SetSize(pcbnew.VECTOR2I(mm(sx), mm(sy)))
            p.SetLayerSet(p.SMDMask())
            p.SetPosition(pcbnew.VECTOR2I(mm(lx), mm(-ly)))
            p.SetPos0(pcbnew.VECTOR2I(mm(lx), mm(-ly))) if hasattr(p, "SetPos0") else None
            fp.Add(p)
            if net:
                p.SetNet(self.net(net))
        if courtyard:
            w, h = courtyard
            for (a, b_) in [((-w/2, -h/2), (w/2, -h/2)), ((w/2, -h/2), (w/2, h/2)),
                            ((w/2, h/2), (-w/2, h/2)), ((-w/2, h/2), (-w/2, -h/2))]:
                for layer in (pcbnew.F_CrtYd, pcbnew.F_Fab):
                    ln = pcbnew.FP_SHAPE(fp) if hasattr(pcbnew, "FP_SHAPE") else pcbnew.PCB_SHAPE(fp)
                    ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
                    ln.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(-a[1]))); ln.SetEnd(pcbnew.VECTOR2I(mm(b_[0]), mm(-b_[1])))
                    if hasattr(ln, "SetStart0"):
                        ln.SetStart0(ln.GetStart()); ln.SetEnd0(ln.GetEnd())
                    ln.SetLayer(layer); ln.SetWidth(mm(0.05))
                    fp.Add(ln)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        if back:
            fp.Flip(fp.GetPosition(), False)
        self.fps[ref] = fp
        if assemble:
            self.bom.append(dict(ref=ref, value=value, footprint=fpname, lcsc=lcsc,
                                 side="bottom" if back else "top"))
        return fp

    def via(self, x, y, net):
        ds = default_netclass(self.b.GetDesignSettings())
        v = pcbnew.PCB_VIA(self.b); v.SetPosition(pt(x, y))
        v.SetWidth(ds.GetViaDiameter()); v.SetDrill(ds.GetViaDrill())
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(self.net(net))
        self.b.Add(v)

    def keepout(self, x0, y0, x1, y1, tracks=True, vias=True, pour=True):
        """copper keep-out on both layers; pads/footprints allowed"""
        z = pcbnew.ZONE(self.b)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); (z.SetDoNotAllowZoneFills(pour) if hasattr(z, "SetDoNotAllowZoneFills") else z.SetDoNotAllowCopperPour(pour))
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls)
        ol = z.Outline(); ol.NewOutline()
        for (x, y) in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
            ol.Append(mm(OX + x), mm(OY - y))
        self.b.Add(z)

    def pad_pos(self, ref, num):
        fp = self.fps[ref]
        for p in fp.Pads():
            if p.GetNumber() == str(num):
                q = p.GetPosition()
                return (pcbnew.ToMM(q.x) - OX, OY - pcbnew.ToMM(q.y))

    def track(self, a, b, net, layer="F", width=0.25):
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetWidth(mm(width))
        t.SetLayer(pcbnew.F_Cu if layer == "F" else pcbnew.B_Cu); t.SetNet(self.net(net))
        self.b.Add(t)

    def text(self, s, x, y, size=0.8, back=False, thick=0.15):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetPosition(pt(x, y))
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(thick))
        t.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS)
        if back:
            t.SetMirrored(True)
        self.b.Add(t)

    def keepout_tracks(self, *a):
        pass

    # ---------- zones ----------
    def gnd_pour(self, w, h, net="GND", margin=0.0, cx=0.0, cy=0.0):
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            z = pcbnew.ZONE(self.b)
            z.SetLayer(layer)
            z.SetNet(self.net(net))
            z.SetLocalClearance(mm(0.2))
            z.SetMinThickness(mm(0.15))
            z.SetThermalReliefGap(mm(0.2))
            z.SetThermalReliefSpokeWidth(mm(0.2))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)   # SMD solid, THT thermal
            z.SetIsRuleArea(False)
            z.SetAssignedPriority(0)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            ol = z.Outline()
            ol.NewOutline()
            for (x, y) in [(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)]:
                ol.Append(mm(OX + x + cx), mm(OY - y - cy))
            self.b.Add(z)

    def fill(self):
        pass   # zones are filled in fill_file() after a save/reload


    # ---------- autorouting ----------
    def autoroute(self, workdir, passes=40):
        dsn = os.path.join(workdir, "route.dsn")
        ses = os.path.join(workdir, "route.ses")
        if os.path.exists(ses):
            os.remove(ses)
        assert pcbnew.ExportSpecctraDSN(self.b, dsn)
        cmd = ["xvfb-run", "-a", "java", "-Djava.awt.headless=false", "-jar", FREEROUTING,
               "-de", dsn, "-do", ses, "-mp", str(passes), "-dct", "0"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=2400)
        if not os.path.exists(ses):
            print(r.stdout[-3000:], r.stderr[-3000:])
            raise RuntimeError("freerouting produced no SES")
        self.import_ses(ses)

    def import_ses(self, ses):
        txt = open(ses).read()
        m = re.search(r"\(resolution\s+(\w+)\s+(\d+)\)", txt)
        unit, res = m.group(1), int(m.group(2))
        scale = {"um": 0.001, "mm": 1.0, "mil": 0.0254, "inch": 25.4}[unit] / res
        # padstack name -> (dia, drill) from the SES library_out section if present
        via_sizes = {}
        for vm in re.finditer(r"\(padstack\s+\"?([^\s\")]+)\"?\s*\(shape\s+\(circle\s+\S+\s+(\d+)", txt):
            via_sizes[vm.group(1)] = int(vm.group(2)) * scale
        ds = self.b.GetDesignSettings()
        nc = default_netclass(ds)
        default_via = pcbnew.ToMM(nc.GetViaDiameter())
        default_drill = pcbnew.ToMM(nc.GetViaDrill())
        # the SES carries all wiring, including anything pre-placed: start clean
        for t in list(self.b.GetTracks()):
            self.b.Remove(t)
        n_tracks = n_vias = 0
        net_blocks = re.split(r"\(net\s+", txt.split("network_out", 1)[1])[1:]
        for blk in net_blocks:
            name = re.match(r"\"?([^\s\"]+)\"?", blk).group(1)
            net = self.nets.get(name)
            if net is None:
                continue
            for wm in re.finditer(r"\(path\s+(\S+)\s+(\d+)\s+([-\d\s]+)\)", blk):
                layer = pcbnew.F_Cu if wm.group(1) in ("F.Cu", "\"F.Cu\"") else pcbnew.B_Cu
                width = int(wm.group(2)) * scale
                nums = [int(v) for v in wm.group(3).split()]
                pts = [(nums[i]*scale, nums[i+1]*scale) for i in range(0, len(nums), 2)]
                for a, b in zip(pts, pts[1:]):
                    t = pcbnew.PCB_TRACK(self.b)
                    t.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(-a[1])))
                    t.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(-b[1])))
                    t.SetWidth(mm(width)); t.SetLayer(layer); t.SetNet(net)
                    self.b.Add(t); n_tracks += 1
            for vm in re.finditer(r"\(via\s+\"?([^\s\")]+)\"?\s+(-?\d+)\s+(-?\d+)", blk):
                v = pcbnew.PCB_VIA(self.b)
                v.SetPosition(pcbnew.VECTOR2I(mm(int(vm.group(2))*scale), mm(-int(vm.group(3))*scale)))
                v.SetWidth(mm(via_sizes.get(vm.group(1), default_via)))
                v.SetDrill(mm(default_drill))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(net)
                self.b.Add(v); n_vias += 1
        print(f"imported {n_tracks} track segments, {n_vias} vias")

    def bridge_pads(self, ref, pa, pb, drop=2.0):
        """Join two pads of one footprint: short F.Cu stubs down to vias, then a B.Cu track."""
        fp = self.fps[ref]
        pads = {p.GetNumber(): p for p in fp.Pads()}
        a, bb = pads[pa].GetPosition(), pads[pb].GetPosition()
        net = pads[pa].GetNet()
        ds = default_netclass(self.b.GetDesignSettings())
        y = max(a.y, bb.y) + mm(drop)
        pts = [pcbnew.VECTOR2I(a.x, y), pcbnew.VECTOR2I(bb.x, y)]
        for p0, p1 in ((a, pts[0]), (bb, pts[1])):
            t = pcbnew.PCB_TRACK(self.b); t.SetStart(p0); t.SetEnd(p1)
            t.SetWidth(ds.GetTrackWidth()); t.SetLayer(pcbnew.F_Cu); t.SetNet(net); self.b.Add(t)
            v = pcbnew.PCB_VIA(self.b); v.SetPosition(p1); v.SetWidth(ds.GetViaDiameter())
            v.SetDrill(ds.GetViaDrill()); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(net)
            self.b.Add(v)
        t = pcbnew.PCB_TRACK(self.b); t.SetStart(pts[0]); t.SetEnd(pts[1])
        t.SetWidth(ds.GetTrackWidth()); t.SetLayer(pcbnew.B_Cu); t.SetNet(net); self.b.Add(t)

    def save(self, path):
        self.b.Save(path)


# ---------------- fabrication outputs (JLCPCB) ----------------
# Rotation to ADD to the KiCad angle so JLCPCB's own footprint (EasyEDA, 0 deg) lands the same
# way. Checked part by part against JLCPCB/EasyEDA footprint data.
# First match wins, so specific names come before general ones.
JLC_ROT = [
    (r"^SOT-23-5", 270),          # MCP73831: KiCad pins 1-3 in a left column, JLC in a bottom row
    (r"^SOT-23$", 180),           # AO3400A, DRV5032, XC6206: KiCad pin 1 top-left, JLC bottom-right
    (r"^VQFN-20-1EP_3x3mm", 270), # ATtiny1616-MNR
    (r"^USB_C_Receptacle_HRO", 0),
    (r"^SOIC-", 270),
]
# Offset (mm, in the footprint's own KiCad frame, y down) from KiCad's footprint origin to
# JLCPCB's footprint origin.
JLC_OFFSET = {
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": (0.0, -1.424),
}


def jlc_rotation(fpname, rot, side):
    corr = 0
    for pat, c in JLC_ROT:
        if re.match(pat, fpname):
            corr = c
            break
    if side == "bottom":
        # JLCPCB wants bottom-side rotations as seen from the bottom (as in kicad-jlcpcb-tools)
        return (180 - rot + corr) % 360
    return (rot + corr) % 360


def fab(board_file, outdir, bom, name):
    import math
    os.makedirs(outdir, exist_ok=True)
    gdir = os.path.join(outdir, "gerbers")
    if os.path.isdir(gdir):
        for f in os.listdir(gdir):
            os.remove(os.path.join(gdir, f))
    os.makedirs(gdir, exist_ok=True)
    layers = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
    subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "-o", gdir + "/", "-l", layers,
                    "--subtract-soldermask", "--no-x2", board_file], check=True, capture_output=True)
    subprocess.run(["kicad-cli", "pcb", "export", "drill", "-o", gdir + "/", "--format", "excellon",
                    "--excellon-units", "mm", "--excellon-separate-th", board_file],
                   check=True, capture_output=True)
    import zipfile
    zpath = os.path.join(outdir, f"{name}_gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gdir)):
            z.write(os.path.join(gdir, f), f)
    # Placement in the SAME frame as the Gerbers: KiCad absolute coordinates, y flipped
    # (Gerber Y = -KiCad y). JLCPCB matches the CPL against the Gerber copper.
    b = pcbnew.LoadBoard(board_file)
    pos = {}
    for fp in b.GetFootprints():
        p = fp.GetPosition()
        rot = fp.GetOrientationDegrees() % 360
        fpn = fp.GetFPID().GetLibItemName().wx_str()
        x, y = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)          # KiCad frame, y down
        if fpn in JLC_OFFSET:
            lx, ly = JLC_OFFSET[fpn]
            t = math.radians(rot)
            x += lx*math.cos(t) + ly*math.sin(t)
            y += -lx*math.sin(t) + ly*math.cos(t)
        pos[fp.GetReference()] = (x, -y, rot, "bottom" if fp.IsFlipped() else "top", fpn)
    # BOM grouped by value + footprint + LCSC
    groups = {}
    for it in bom:
        k = (it["value"], it["footprint"], it["lcsc"])
        groups.setdefault(k, []).append(it["ref"])
    with open(os.path.join(outdir, f"{name}_BOM.csv"), "w") as f:
        f.write("Comment,Designator,Footprint,LCSC Part #\n")
        for (val, fpn, lcsc), refs in groups.items():
            f.write(f"\"{val}\",\"{','.join(sorted(refs))}\",\"{fpn}\",\"{lcsc}\"\n")
    with open(os.path.join(outdir, f"{name}_CPL.csv"), "w") as f:
        f.write("Designator,Mid X,Mid Y,Layer,Rotation\n")
        for it in bom:
            x, y, rot, side, fpn = pos[it["ref"]]
            r = jlc_rotation(fpn, rot, side)
            f.write(f"{it['ref']},{x:.3f}mm,{y:.3f}mm,{'Top' if side == 'top' else 'Bottom'},{r:.0f}\n")
    return zpath


def fill_file(path):
    """Reload a saved board and fill its zones (filling an in-memory board crashes in KiCad 7)."""
    b = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)


def stitch_vias(path, net="GND", pitch=2.0, via=0.5, drill=0.3, clearance=0.18, edge=0.7,
                exclude=(), max_vias=200):
    """After routing: drop GND vias on a grid wherever no other-net copper is near (both layers),
    then refill. exclude: list of (x0, y0, x1, y1) model-coordinate boxes to keep free (antenna)."""
    from shapely.geometry import LineString, Point, Polygon, box as sbox
    from shapely.ops import unary_union
    b = pcbnew.LoadBoard(path)
    def mxy(p):
        return (pcbnew.ToMM(p.x) - OX, OY - pcbnew.ToMM(p.y))
    obst, vias_xy = [], []
    for t in b.GetTracks():
        if t.GetNetname() == net:
            if t.GetClass() == "PCB_VIA":
                vias_xy.append(mxy(t.GetPosition()))
            continue
        if t.GetClass() == "PCB_VIA":
            obst.append(Point(*mxy(t.GetPosition())).buffer(pcbnew.ToMM(t.GetWidth()) / 2))
        else:
            obst.append(LineString([mxy(t.GetStart()), mxy(t.GetEnd())]).buffer(pcbnew.ToMM(t.GetWidth()) / 2))
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == net and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                bb = p.GetBoundingBox()
                (x0, y1), (x1, y0) = mxy(bb.GetOrigin()), mxy(bb.GetEnd())
                obst.append(sbox(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))  # no via in pads
                continue
            bb = p.GetBoundingBox()
            (x0, y1), (x1, y0) = mxy(bb.GetOrigin()), mxy(bb.GetEnd())
            obst.append(sbox(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
        # footprint copper graphics (antenna)
        for g in fp.GraphicalItems():
            if g.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
                bb = g.GetBoundingBox()
                (x0, y1), (x1, y0) = mxy(bb.GetOrigin()), mxy(bb.GetEnd())
                obst.append(sbox(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    for (x0, y0, x1, y1) in exclude:
        obst.append(sbox(x0, y0, x1, y1))
    blocked = unary_union(obst).buffer(via / 2 + clearance)
    edges = [mxy(d.GetStart()) for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    xs = [e[0] for e in edges]; ys = [e[1] for e in edges]
    bx0, bx1, by0, by1 = min(xs) + edge, max(xs) - edge, min(ys) + edge, max(ys) - edge
    nc = b.GetDesignSettings()
    n = 0
    y = by0
    while y <= by1 and n < max_vias:
        x = bx0
        while x <= bx1 and n < max_vias:
            pnt = Point(x, y)
            if not blocked.contains(pnt) and all((x - vx)**2 + (y - vy)**2 > pitch**2 * 0.8 for vx, vy in vias_xy):
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(mm(OX + x), mm(OY - y)))
                v.SetWidth(mm(via)); v.SetDrill(mm(drill))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(b.FindNet(net))
                b.Add(v); vias_xy.append((x, y)); n += 1
            x += pitch / 2
        y += pitch / 2
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    return n
