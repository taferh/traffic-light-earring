"""Print every IC/transistor/LED/connector pin: symbol pin name (JLC/EasyEDA library) vs net on the board."""
import json, re, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
def pinnames(lcsc):
    d = json.load(open(f'ee/{lcsc}.json'))['result']
    s = d['dataStr']; shapes = s['shape'] if isinstance(s, dict) else json.loads(s)['shape']
    out = {}
    for sh in shapes:
        if sh.startswith('P~'):
            parts = sh.split('^^')
            num = parts[0].split('~')[3]
            name = None
            for p in parts[1:]:
                f = p.split('~')
                if len(f) > 4 and f[0] in ('1', '0') and re.match(r'^-?[\d.]+$', f[1] or 'x'):
                    if f[4] and f[4] != num and name is None and not re.match(r'^[\d.]+$', f[4]):
                        name = f[4]
            out[num] = name
    return out
for fp in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
    m = re.search(r'JLC_(C\d+)', fp.GetFPIDAsString())
    if not m: continue
    lc = m.group(1)
    try: names = pinnames(lc)
    except FileNotFoundError: continue
    print(f'--- {fp.GetReference()} {fp.GetValue()} {lc}')
    for p in sorted(fp.Pads(), key=lambda p: int(re.sub(r'\D', '', p.GetNumber()) or 0)):
        print(f'   {p.GetNumber():>3} {str(names.get(p.GetNumber())):<14} {p.GetNetname()}')
