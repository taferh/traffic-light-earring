"""Placement check before routing: courtyard overlaps and pad clearance between different nets."""
import sys, subprocess, json
board = sys.argv[1]
subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "-o", "/tmp/place_drc.json", board],
               capture_output=True)
d = json.load(open("/tmp/place_drc.json"))
bad = [v for v in d["violations"] if v["type"] in ("courtyards_overlap", "clearance", "shorting_items",
                                                     "solder_mask_bridge", "copper_edge_clearance")]
for v in bad:
    print(v["type"], " | ".join(i["description"] for i in v["items"]))
print(len(bad), "placement problems")
