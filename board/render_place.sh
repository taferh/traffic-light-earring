#!/bin/bash
# render_place.sh <board> <out.png> : front copper + fab + edge, and back fab, side by side
B=$1; O=$2; T=$(mktemp -d)
kicad-cli pcb export svg --layers F.Cu,F.Fab,F.SilkS,Edge.Cuts --mode-single --fit-page-to-board -o $T/f.svg $B >/dev/null 2>&1
kicad-cli pcb export svg --layers B.Cu,B.Fab,B.SilkS,Edge.Cuts --mode-single --fit-page-to-board --mirror -o $T/b.svg $B >/dev/null 2>&1
rsvg-convert -z 16 -b white $T/f.svg -o $T/f.png; rsvg-convert -z 16 -b white $T/b.svg -o $T/b.png
python3 -c "
from PIL import Image
a,b=Image.open('$T/f.png'),Image.open('$T/b.png'); o=Image.new('RGB',(a.width+b.width+30,max(a.height,b.height)),'white'); o.paste(a,(0,0)); o.paste(b,(a.width+30,0)); o.save('$O')"
