// Programming jig for the earring board (board/earring.py), board lying FRONT UP.
// Five pogo pins press on the back service pads (BOOT, EN, GND, D-, D+ at y = 16.55),
// a presser lid holds the board down on its ledge (boss on the ESP32 + two corner posts),
// four 6x3 mm magnets pull the lid down. Two 6x6 tactile switches: BOOT and EN to GND.
// Wiring from below (open bottom): a cut USB data cable (GND, D+, D-) through the top-end hole,
// held with a blob of hot glue; the cell powers the board.
// Model coordinates = board coordinates (mm, y up, board centre 0,0); z up, table at z = 0.
$fn = 48;
part = "assembly";            // base | lid | gauge | assembly

// ---- board ----
pcb_w = 14.5; pcb_h = 42.5; pcb_r = 1.0; pcb_t = 0.8;
tp_y = 16.55;
// pins sit 0.25 mm outboard of the pad centres (pads 1.15 mm round) so that the 1.1 mm holes keep
// a 0.85 mm web between BOOT/EN and D-/D+ (pad pitch is only 1.45 mm)
pins = [[-6.35, tp_y, "BOOT"], [-4.40, tp_y, "EN"], [0, tp_y, "GND"], [4.40, tp_y, "D-"], [6.35, tp_y, "D+"]];
brass = [[-6.0, -19.45], [6.0, -19.45]];      // charge pins sticking out of the back (~5 mm)
qfn = [0, 13.95];                             // ESP32-C3, 5 x 5 x 0.75
posts = [[-6.1, 19.8], [6.3, 19.8]];          // bare front corners above the antenna area
tall = 1.1;                                   // tallest front part

// ---- pogo pins: P75-B1 (1.02 mm barrel, 16.5 mm long, ~2.5 mm travel) ----
pin_hole = 1.1;
pin_len = 16.5;
pin_up = 1.3;                                 // tip above the ledge before the board goes in

// ---- base geometry ----
clr = 0.1;                                    // board to pocket wall
ledge = 0.7;                                  // board rests on a 0.7 mm rim
z_ledge = 18.0;
z_top = 22.0;
plate = 1.6;                                  // top plate
wall = 1.6;
floor_z = 11.0;                               // under-board cavity floor (top)
floor_t = 1.6;
col_y0 = 15.1;                                // pin column covers the top end of the pocket
bx = 24; by0 = -27; by1 = 27;                 // base outline (x +-24, y -27..27)
mag_d = 6.2; mag_h = 3.0;
mags = [[-12, 20], [12, 20], [-12, -20], [12, -20]];
btn = [[18.9, 6, "B"], [18.9, -6, "E"]];      // 6x6x7 mm tactile switches, glued under the plate
btn_hole = 4.0;
slot_w = 9.0;                                 // battery plug + leads leave through the bottom end

module rrect(w, h, r) { offset(r) square([w - 2*r, h - 2*r], center = true); }
module pocket2d(extra = 0) { rrect(pcb_w + 2*(clr + extra), pcb_h + 2*(clr + extra), pcb_r + clr + extra); }

module base() {
    difference() {
        union() {
            // outer shell, open bottom
            difference() {
                translate([-bx, by0, 0]) cube([2*bx, by1 - by0, z_top]);
                translate([-bx + wall, by0 + wall, -0.01]) cube([2*bx - 2*wall, by1 - by0 - 2*wall, z_top - plate + 0.01]);
            }
            // pocket tub hanging from the top plate
            translate([0, 0, floor_z - floor_t]) linear_extrude(z_top - floor_z + floor_t) pocket2d(wall);
            // magnet bosses
            for (m = mags) translate([m[0], m[1], z_top - mag_h - 1.2]) cylinder(d = mag_d + 3.2, h = mag_h + 1.2);
            // button cradles (keep the switch square under its hole)
            for (b = btn) translate([b[0], b[1], z_top - plate - 1.0]) linear_extrude(1.0)
                difference() { square(8.8, center = true); square(6.6, center = true); }
        }
        // board pocket + ledge
        translate([0, 0, z_ledge]) linear_extrude(z_top) pocket2d();
        // under-board cavity (J1 + plug, brass pins), inset by the ledge; the pin column stays solid
        translate([0, 0, floor_z]) linear_extrude(z_ledge - floor_z + 0.01) intersection() {
            pocket2d(-ledge);
            translate([-20, -40]) square([40, col_y0 + 40]);
        }
        // column top 0.5 mm below the ledge (only the pins touch the board there)
        translate([0, 0, z_ledge - 0.5]) linear_extrude(1) intersection() {
            pocket2d(-ledge);
            translate([-20, col_y0 - 0.01]) square([40, 20]);
        }
        // pogo pin holes, all the way through
        for (p = pins) translate([p[0], p[1], -1]) cylinder(d = pin_hole, h = z_top + 2);
        // brass charge pins: clear holes through the ledge zone
        for (c = brass) translate([c[0], c[1], floor_z]) cylinder(d = 1.9, h = z_top);
        // plug / lead exit at the bottom end
        translate([-slot_w/2, by0 - 1, floor_z]) cube([slot_w, -by0 - pcb_h/2 + 1 + 3, z_top]);
        // magnet seats (flush, glue)
        for (m = mags) translate([m[0], m[1], z_top - mag_h]) cylinder(d = mag_d, h = mag_h + 1);
        // buttons
        for (b = btn) translate([b[0], b[1], z_top - plate - 1]) cylinder(d = btn_hole, h = plate + 2);
        // labels
        for (b = btn) translate([b[0], b[1] + (b[1] > 0 ? 5.2 : -5.2), z_top - 0.5]) linear_extrude(1)
            text(b[2], size = 3.2, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
        // cable hole in the top end wall
        translate([0, by1 + 1, 4.5]) rotate([90, 0, 0]) cylinder(d = 5, h = wall + 2);
    }
}

// presser lid: flange on the base top, a plug in the pocket for registration
lid_t = 4.0;
lid_w = 32; lid_y0 = -25; lid_y1 = 25;
z_pcb_top = z_ledge + pcb_t;                  // 18.8
module lid() {
    difference() {
        union() {
            translate([-lid_w/2, lid_y0, z_top]) cube([lid_w, lid_y1 - lid_y0, lid_t]);
            // registration plug: inside the pocket, underside clear of all parts
            translate([0, 0, z_pcb_top + tall + 0.4]) linear_extrude(z_top - z_pcb_top - tall - 0.4 + 0.01)
                pocket2d(-0.15);
            // boss on the ESP32 (presses the QFN body, 3.5 mm square)
            translate([qfn[0] - 1.75, qfn[1] - 1.75, z_pcb_top + 0.75]) cube([3.5, 3.5, z_top - z_pcb_top - 0.75 + 0.01]);
            // corner posts on bare board
            for (p = posts) translate([p[0], p[1], z_pcb_top]) cylinder(d = 1.4, h = z_top - z_pcb_top + 0.01);
        }
        for (m = mags) translate([m[0], m[1], z_top - 0.01]) cylinder(d = mag_d, h = mag_h + 0.01);
        // window over the three lamps: see them light after flashing
        translate([0, -4, z_ledge]) linear_extrude(lid_t + 10) rrect(8, 26, 2);
        // finger notch
        translate([0, lid_y0 - 1, z_top + lid_t]) rotate([-90, 0, 0]) cylinder(d = 6, h = 6);
    }
}

// pin-setting gauge: sits on the ledge in place of a board; pins are pushed up from below until
// they touch its 1.3 mm-deep recess ceiling, then glued from below
module gauge() {
    difference() {
        translate([0, 0, z_ledge]) linear_extrude(2.4) intersection() {
            pocket2d(-0.05);
            translate([-20, col_y0 - 3]) square([40, 20]);
        }
        translate([-7.5, tp_y - 1.2, z_ledge - 0.01]) cube([15, 2.4, pin_up + 0.01]);
    }
}

module board_dummy() { color("green", 0.6) translate([0, 0, z_ledge]) linear_extrude(pcb_t) rrect(pcb_w, pcb_h, pcb_r); }
module pins_dummy() { color("gold") for (p = pins) translate([p[0], p[1], z_ledge + pin_up - pin_len]) cylinder(d = 1.02, h = pin_len); }

echo(str("JIG base ", 2*bx, " x ", by1 - by0, " x ", z_top, " mm; lid ", lid_w, " x ", lid_y1 - lid_y0, " x ", lid_t,
         "; pin bottoms at z = ", z_ledge + pin_up - pin_len));

if (part == "base") base();
else if (part == "lid") translate([0, 0, z_top + lid_t]) rotate([180, 0, 0]) lid();
else if (part == "gauge") gauge();
else if (part == "lid_model") lid();
else { base(); board_dummy(); pins_dummy(); %lid(); }
