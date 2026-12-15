#!/usr/bin/env python3
"""Compare the sizes that the board script, the case file and the jig file share.

The three files each hold their own copy of these numbers. The board build (board/earring.py) and the
print build (case/build_prints.sh) both run this check first and stop when any number differs.
Needs OpenSCAD, not KiCad. Run it alone with: python3 check_sizes.py
"""
import ast
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(ROOT, "board", "earring.py")
CASE = os.path.join(ROOT, "case", "earring_case.scad")
JIG = os.path.join(ROOT, "case", "programming_jig.scad")
TOLERANCE = 0.001  # mm


def board_values(path=BOARD):
    """The constants of the board script, read without running it (running it needs KiCad)."""
    env = {}
    for node in ast.parse(open(path, encoding="utf-8").read()).body:
        if isinstance(node, ast.Assign):
            try:
                exec(compile(ast.Module([node], []), path, "exec"), {"__builtins__": {}}, env)
            except Exception:
                pass  # not a plain constant
    return env


def scad_values(path, names):
    """The values OpenSCAD itself computes for these names; None for a name the file does not set."""
    with tempfile.TemporaryDirectory() as tmp:
        probe, out = os.path.join(tmp, "probe.scad"), os.path.join(tmp, "probe.echo")
        with open(probe, "w", encoding="utf-8") as f:
            f.write(f"include <{path}>\n")
            f.writelines(f'echo("SIZE", "{n}", {n});\n' for n in names)
        subprocess.run(["openscad", "-o", out, probe], check=True, capture_output=True)
        values = {}
        for line in open(out, encoding="utf-8"):
            if line.startswith('ECHO: "SIZE", '):
                name, value = ast.literal_eval("[" + line[len('ECHO: "SIZE", '):].replace("undef", "None") + "]")
                values[name] = value
        return values


def flat(value):
    if isinstance(value, (list, tuple)):
        return [x for v in value for x in flat(v)]
    return [value]


def same(a, b):
    a, b = flat(a), flat(b)
    return len(a) == len(b) and all(
        isinstance(x, (int, float)) and isinstance(y, (int, float)) and abs(x - y) <= TOLERANCE
        for x, y in zip(a, b))


def expected(v):
    """{file: {name in that file: value in the board script}}"""
    return {
        CASE: {"pcb_w": v["W"], "pcb_h": v["H"], "pcb_t": v["T"],
               "lamp_y": list(v["LAMP_Y"].values()), "tube_r": v["TUBE_R"],
               "contact_p": v["CONTACT_P"], "contact_n": v["CONTACT_N"], "hall_pos": v["HALL_POS"],
               "cell_w": v["CELL"][0], "cell_l": v["CELL"][1], "cell_cy": v["CELL"][2]},
        JIG: {"pcb_w": v["W"], "pcb_h": v["H"], "pcb_r": v["R"], "pcb_t": v["T"],
              "tp_y": v["SERVICE"][0][1], "brass": [v["CONTACT_P"], v["CONTACT_N"]],
              "qfn": (v["UX"], v["UY"])},
    }


def differences():
    bad = []
    for path, wanted in expected(board_values()).items():
        found = scad_values(path, wanted)
        for name, value in wanted.items():
            if not same(found.get(name), value):
                bad.append(f"{name}: {os.path.relpath(path, ROOT)} has {found.get(name)}, "
                           f"board/earring.py has {value}")
    return bad


def check():
    bad = differences()
    if bad:
        sys.exit("The board and the printed parts do not have the same sizes:\n  " + "\n  ".join(bad))
    print("sizes: the board script, the case file and the jig file agree")


if __name__ == "__main__":
    check()
