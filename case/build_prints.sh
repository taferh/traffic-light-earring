#!/bin/bash
# Builds every print file, after checking the shared sizes against the board script.
set -e
cd "$(dirname "$0")"
python3 ../check_sizes.py
mkdir -p stl
for p in front_shell back_cover lens_set case_base case_lid case_bottom; do
    openscad -q -D "part=\"$p\"" -o "stl/$p.stl" earring_case.scad
done
for p in base lid gauge; do
    openscad -q -D "part=\"$p\"" -o "stl/jig_$p.stl" programming_jig.scad
done
