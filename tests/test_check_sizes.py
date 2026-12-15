"""The size check must pass on the real files and fail when any one shared size changes in any file."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BOARD, CASE, JIG = "board/earring.py", "case/earring_case.scad", "case/programming_jig.scad"


@pytest.fixture
def project(tmp_path):
    shutil.copy(ROOT / "check_sizes.py", tmp_path)
    for d in ("board", "case"):
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("stl", "earring", "ee", "__pycache__"))
    return tmp_path


def run(project, *cmd):
    r = subprocess.run(cmd or (sys.executable, "check_sizes.py"), cwd=project, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def change(project, file, old, new):
    p = project / file
    text = p.read_text()
    assert text.count(old) == 1, (file, old)
    p.write_text(text.replace(old, new))


def test_real_files_agree(project):
    code, out = run(project)
    assert code == 0, out


@pytest.mark.parametrize("file, old, new, name", [
    (CASE, "pcb_w = 14.5;", "pcb_w = 15.0;", "pcb_w"),
    (CASE, "pcb_h = 42.5;", "pcb_h = 43.0;", "pcb_h"),
    (CASE, "pcb_t = 0.8;", "pcb_t = 1.0;", "pcb_t"),
    (CASE, "[5.45, -3.95, -13.35]", "[5.45, -3.95, -13.0]", "lamp_y"),
    (CASE, "= [3.3, 3.9];", "= [3.3, 4.1];", "tube_r"),
    (CASE, "contact_p = [-6.0,", "contact_p = [-5.8,", "contact_p"),
    (CASE, "contact_n = [ 6.0,", "contact_n = [ 5.8,", "contact_n"),
    (CASE, "hall_pos  = [-5.5, 9.6]", "hall_pos  = [-5.5, 9.0]", "hall_pos"),
    (CASE, "cell_w = 12.3;", "cell_w = 12.0;", "cell_w"),
    (CASE, "cell_l = 30.4;", "cell_l = 25.4;", "cell_l"),
    (CASE, "cell_cy = -0.3;", "cell_cy = 0;", "cell_cy"),
    (JIG, "pcb_w = 14.5;", "pcb_w = 14.0;", "pcb_w"),
    (JIG, "pcb_h = 42.5;", "pcb_h = 42.0;", "pcb_h"),
    (JIG, "pcb_r = 1.0;", "pcb_r = 1.5;", "pcb_r"),
    (JIG, "pcb_t = 0.8;", "pcb_t = 1.6;", "pcb_t"),
    (JIG, "tp_y = 16.55;", "tp_y = 16.0;", "tp_y"),
    (JIG, "brass = [[-6.0,", "brass = [[-5.0,", "brass"),
    (JIG, "qfn = [0, 13.95]", "qfn = [0, 13.0]", "qfn"),
    (BOARD, "W, H, R = 14.5,", "W, H, R = 15.0,", "pcb_w"),
    (BOARD, "PITCH = 9.4", "PITCH = 9.0", "lamp_y"),
    (BOARD, "HALL_POS = (-5.5, 9.6)", "HALL_POS = (-5.5, 9.0)", "hall_pos"),
    (BOARD, "CELL = (12.3, 30.4, -0.3)", "CELL = (12.3, 25.4, -0.3)", "cell_l"),
])
def test_one_changed_size_fails(project, file, old, new, name):
    change(project, file, old, new)
    code, out = run(project)
    assert code == 1 and re.search(rf"\b{name}\b", out), out


def test_formula_with_the_same_value_passes(project):
    change(project, CASE, "pcb_w = 14.5;", "pcb_w = 29/2;")
    assert run(project)[0] == 0


def test_missing_size_fails(project):
    change(project, CASE, "cell_cy = -0.3;", "cell_mid = -0.3;")
    code, out = run(project)
    assert code == 1 and "cell_cy" in out, out


def test_board_script_stops_before_it_draws(project):
    change(project, CASE, "pcb_w = 14.5;", "pcb_w = 15.0;")
    code, out = run(project, "/usr/bin/python3", "board/earring.py", "--place-only")
    assert code == 1 and "pcb_w" in out, out
    assert not (project / "board/earring").exists()


def test_print_build_stops_before_it_writes(project):
    change(project, BOARD, "W, H, R = 14.5,", "W, H, R = 15.0,")
    code, out = run(project, "bash", "case/build_prints.sh")
    assert code == 1 and "pcb_w" in out, out
    assert not (project / "case/stl").exists()
