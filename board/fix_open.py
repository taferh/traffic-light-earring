"""Small 2-layer grid router for the last open connections freerouting leaves behind.

usage: python3 fix_open.py board.kicad_pcb NET x0 y0 x1 y1 [--apply]
(model coordinates: mm, y up, board centre 0,0; start/end = pad centres on F.Cu)
Avoids all other-net copper (pads, tracks, vias, both layers) with CLEAR + half width.
GND pour is ignored (it is refilled afterwards).
"""
import heapq
import math
import sys

import pcbnew
from shapely.geometry import LineString, Point, box as sbox
from shapely.ops import unary_union
from shapely.prepared import prep

from pcbgen import OX, OY, mm, pt

TRACK, VIA, DRILL, CLEAR, EDGE = 0.15, 0.5, 0.3, 0.15, 0.4
STEP = 0.05
VIA_COST = 8.0


def mxy(p):
    return (pcbnew.ToMM(p.x) - OX, OY - pcbnew.ToMM(p.y))


def obstacles(b, net):
    lay = {pcbnew.F_Cu: [], pcbnew.B_Cu: []}
    for t in b.GetTracks():
        if t.GetNetname() == net:
            continue
        if t.GetClass() == "PCB_VIA":
            g = Point(*mxy(t.GetPosition())).buffer(pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2)
            lay[pcbnew.F_Cu].append(g); lay[pcbnew.B_Cu].append(g)
        else:
            g = LineString([mxy(t.GetStart()), mxy(t.GetEnd())]).buffer(pcbnew.ToMM(t.GetWidth()) / 2)
            if t.GetLayer() in lay:
                lay[t.GetLayer()].append(g)
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == net and net:
                continue
            bb = p.GetBoundingBox()
            (x0, y1), (x1, y0) = mxy(bb.GetOrigin()), mxy(bb.GetEnd())
            g = sbox(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            for L in lay:
                if p.IsOnLayer(L):
                    lay[L].append(g)
    # keepout rule areas that forbid tracks
    for z in b.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
            o = z.Outline()
            pts = [mxy(o.CVertex(i)) for i in range(o.TotalVertices())]
            xs = [q[0] for q in pts]; ys = [q[1] for q in pts]
            g = sbox(min(xs), min(ys), max(xs), max(ys))
            for L in lay:
                if z.IsOnLayer(L):
                    lay[L].append(g)
    return {L: unary_union(v) for L, v in lay.items()}


def route(path, net, a, c, apply=False):
    b = pcbnew.LoadBoard(path)
    ob = obstacles(b, net)
    tr = {L: prep(g.buffer(TRACK / 2 + CLEAR)) for L, g in ob.items()}
    vi = {L: prep(g.buffer(VIA / 2 + CLEAR)) for L, g in ob.items()}
    W2, H2 = 14.5 / 2 - EDGE, 42.5 / 2 - EDGE
    Ls = [pcbnew.F_Cu, pcbnew.B_Cu]
    q = lambda v: round(v / STEP)
    start = (q(a[0]), q(a[1]), 0); goal = (q(c[0]), q(c[1]))
    free_cache = {}

    def free(ix, iy, li):
        k = (ix, iy, li)
        if k not in free_cache:
            x, y = ix * STEP, iy * STEP
            free_cache[k] = abs(x) < W2 and abs(y) < H2 and not tr[Ls[li]].contains(Point(x, y))
        return free_cache[k]

    def via_ok(ix, iy):
        x, y = ix * STEP, iy * STEP
        return all(not vi[L].contains(Point(x, y)) for L in Ls) and abs(x) < W2 - 0.1 and abs(y) < H2 - 0.1

    h = lambda n: math.hypot(n[0] - goal[0], n[1] - goal[1]) * STEP
    openq = [(h(start), 0.0, start, None)]
    came, cost = {}, {start: 0.0}
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    found = None
    while openq:
        f, g, n, par = heapq.heappop(openq)
        if n in came:
            continue
        came[n] = par
        if (n[0], n[1]) == goal and n[2] == 0:
            found = n; break
        for dx, dy in dirs:
            m = (n[0] + dx, n[1] + dy, n[2])
            if m in came or not free(*m):
                continue
            ng = g + math.hypot(dx, dy) * STEP
            if ng < cost.get(m, 1e9):
                cost[m] = ng; heapq.heappush(openq, (ng + h(m), ng, m, n))
        m = (n[0], n[1], 1 - n[2])
        if m not in came and free(*m) and via_ok(n[0], n[1]):
            ng = g + VIA_COST
            if ng < cost.get(m, 1e9):
                cost[m] = ng; heapq.heappush(openq, (ng + h(m), ng, m, n))
        if len(came) > 3_000_000:
            break
    if not found:
        print("no path"); return None
    seq = []
    n = found
    while n:
        seq.append(n); n = came[n]
    seq.reverse()
    # compress into segments / vias
    segs, vias = [], []
    cur = [seq[0]]
    for p_ in seq[1:]:
        if p_[2] != cur[-1][2]:
            vias.append((p_[0] * STEP, p_[1] * STEP))
            segs.append(cur); cur = [p_]
        else:
            cur.append(p_)
    segs.append(cur)
    lines = []
    for s in segs:
        pts = [(s[0][0], s[0][1])]
        for i in range(1, len(s) - 1):
            d1 = (s[i][0] - s[i-1][0], s[i][1] - s[i-1][1]); d2 = (s[i+1][0] - s[i][0], s[i+1][1] - s[i][1])
            if d1 != d2:
                pts.append((s[i][0], s[i][1]))
        pts.append((s[-1][0], s[-1][1]))
        lines.append((Ls[s[0][2]], [(x * STEP, y * STEP) for x, y in pts]))
    def clear_seg(L, p0, p1):
        return not trg[L].intersects(LineString([p0, p1]))
    trg = {L: g.buffer(TRACK / 2 + CLEAR - 0.005) for L, g in ob.items()}
    simp = []
    for L, pts in lines:
        out = [pts[0]]; i = 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            while j > i + 1 and not clear_seg(L, pts[i], pts[j]):
                j -= 1
            out.append(pts[j]); i = j
        simp.append((L, out))
    lines = simp
    for L, pts in lines:
        print("F" if L == pcbnew.F_Cu else "B", [(round(x, 2), round(y, 2)) for x, y in pts])
    print("vias", [(round(x, 2), round(y, 2)) for x, y in vias])
    if apply:
        nt = b.FindNet(net)
        lines[0][1][0] = tuple(a); lines[-1][1][-1] = tuple(c)
        for L, pts in lines:
            for p0, p1 in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(b); t.SetStart(pt(*p0)); t.SetEnd(pt(*p1)); t.SetWidth(mm(TRACK))
                t.SetLayer(L); t.SetNet(nt); b.Add(t)
        for x, y in vias:
            v = pcbnew.PCB_VIA(b); v.SetPosition(pt(x, y)); v.SetWidth(mm(VIA)); v.SetDrill(mm(DRILL))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(nt); b.Add(v)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(path)
        print("applied")
    return lines, vias


if __name__ == "__main__":
    a = sys.argv
    route(a[1], a[2], (float(a[3]), float(a[4])), (float(a[5]), float(a[6])), apply="--apply" in a)
