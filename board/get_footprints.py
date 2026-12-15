#!/usr/bin/env python3
"""Download the part data that earring.py needs (pads and pin names) from the EasyEDA library into ee/.

The data belongs to EasyEDA/LCSC and is therefore not part of this repository. EasyEDA can change it:
the script compares the pads with those of the ordered board and names every part that differs.
"""
import hashlib
import json
import os
import urllib.request

# part number: fingerprint of the pads on the ordered board
PARTS = {
    "C127620": "34ca31456d47",
    "C140921": "00f7007e466e",
    "C15127": "9e9db6667552",
    "C20885029": "d8bb64fe0a32",
    "C20917": "ebed6002157a",
    "C2858491": "eae41d80f002",
    "C2890036": "b8df6202d68d",
    "C2905009": "9518f2ec1ecc",
    "C32574": "0b42408d7f31",
    "C82942": "0b42408d7f31",
}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ee")


def fingerprint(data):
    """Short hash of the pads (number, position, size, rotation) relative to the part's origin."""
    d = data["result"]["packageDetail"]["dataStr"]
    ox, oy = float(d["head"]["x"]), float(d["head"]["y"])
    pads = []
    for s in d["shape"]:
        if s.startswith("PAD"):
            f = s.split("~")
            pads.append([f[8], round(float(f[2]) - ox, 3), round(float(f[3]) - oy, 3),
                         round(float(f[4]), 3), round(float(f[5]), 3), float(f[11] or 0)])
    return hashlib.sha256(json.dumps(sorted(pads)).encode()).hexdigest()[:12]


def main():
    os.makedirs(OUT, exist_ok=True)
    changed = []
    for part, ordered in PARTS.items():
        url = f"https://easyeda.com/api/products/{part}/components?version=6.5.23"
        request = urllib.request.Request(url, headers={"User-Agent": "get_footprints.py (traffic-light-earring)"})
        with urllib.request.urlopen(request, timeout=30) as r:
            data = json.load(r)
        if not data.get("success"):
            raise SystemExit(f"{part}: no data")
        with open(os.path.join(OUT, f"{part}.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        title = data["result"]["title"]
        print(part, title)
        if fingerprint(data) != ordered:
            changed.append(f"{part} {title}")
    if changed:
        print("\nEasyEDA has other pads now than the ordered board for: " + ", ".join(changed)
              + "\nA new build will differ from board/earring/. Check these pads against the datasheets.")


if __name__ == "__main__":
    main()
