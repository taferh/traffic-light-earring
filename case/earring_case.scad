// =====================================================================
//  US-style traffic-light earrings (ESP32-C3, Bluetooth) + 18650 charging case
//  Parametric OpenSCAD model. All dimensions in mm. Prints: white 9600 resin (painted by hand),
//  lenses in 8001 Translucent (left unpainted).
//
//  part = "assembly" | "earring" | "front_shell" | "back_cover" | "lens_set"
//         "case_base" | "case_lid" | "case_bottom"
//    openscad -D 'part="case_lid"' -o case_lid.stl earring_case.scad
//
//  Coordinates: x = width, y = height (up), z = depth.
//  Earring: origin = centre of the PCB (same frame as board/earring.py), z = 0 back face.
//  Case: origin = midway between the two earring PCB centres, z = 0 top of the bottom plate.
//        No case PCB: pogo pins sit in bosses under the pocket floor and are wired directly.
// =====================================================================

part = "assembly";
$fn = 64;

// ---------------- electronics (must match ../board/earring.py) ----------------
pcb_w = 14.5;  pcb_h = 42.5;  pcb_t = 0.8;
lamp_y    = [5.45, -3.95, -13.35];       // red, yellow, green (9.4 mm pitch)
tube_r    = [3.3, 3.9];                  // light tube around each LED, rests on the PCB
contact_p = [-6.0, -19.45];              // brass pin (1.0 mm), 5 V in
contact_n = [ 6.0, -19.45];              // brass pin, GND
hall_pos  = [-5.5, 9.6];                 // DRV5032 (front of the PCB, left of the chip)
ledge_x   = 3.2;                         // bottom PCB stops only at |x| > this (hall sensor between)

// ---------------- battery: 301230 LiPo on the back, MX1.25 socket on the back at the bottom ----
cell_l = 30.4;  cell_w = 12.3;  cell_t = 3.5;     // back layer: 3.0 mm cell (+0.5), socket 3.4 mm
cell_cy = -0.3;                                   // centre on the back of the PCB

// ---------------- earring body ----------------
wall     = 1.0;
clear    = 0.25;            // PCB to shell inner wall
bot_gap  = 4.5;             // below the PCB: battery plug (enters the back socket from below) + leads
front_t  = 1.0;
led_gap  = 1.5;             // PCB front to front plate (tallest front part 1.1 mm)
back_t   = 1.2;
corner_r = 1.4;

inner_w  = pcb_w + 2*clear;                        // 16.5
in_top   = pcb_h/2 + clear;                        // 25.25
in_bot   = -(pcb_h/2 + clear + bot_gap);           // -29.25
shell_w  = inner_w + 2*wall;                       // 18.5
sh_top   = in_top + wall;
sh_bot   = in_bot - wall;
shell_h  = sh_top - sh_bot;
shell_cy = (sh_top + sh_bot)/2;

shell_z0 = back_t;
pcb_z0   = back_t + cell_t;
pcb_z1   = pcb_z0 + pcb_t;
shell_z1 = pcb_z1 + led_gap + front_t;             // front face, 7.8

// ---------------- lamps, lenses, visors ----------------
lamp_hole_d = 6.6;          // = light-tube bore
lens_fit    = 0.2;
lens_rim_d  = 7.2;
lens_rim_t  = 0.3;
lens_dome   = 0.4;
lens_pipe   = 0.4;          // plug reaches into the tube; stops 0.2 mm above the 0.9 mm LED
visor_len   = 4.0;
visor_t     = 0.9;
visor_ri    = lens_rim_d/2 + 0.3;
visor_open_deg = 110;
visor_cut   = 0.45;

// ---------------- backplate / back cover (removable: battery swap, USB pads) ----------------
bp_border = 1.5;
rim_w     = 1.0;
rim_h     = 1.0;
fit       = 0.12;           // snug push fit; a pry notch at the bottom lifts it off
contact_d = 1.3;            // holes for the 1.0 mm brass pins
post_d    = 1.8;            // posts that hold the PCB top (no cell behind it there)
post_pos  = [[-6.1, 19.7], [6.1, 19.7]];

// ---------------- hanger ----------------
hanger_w = 3.8;  hanger_h = 3.8;  hanger_t = 1.8;  hanger_hole = 1.5;

e_w  = shell_w + 2*bp_border;
e_h  = shell_h + 2*bp_border;
e_r  = corner_r + bp_border;
e_cy = shell_cy;

// ---------------- charging case ----------------
case_wall    = 1.6;
case_r       = 4.0;
pocket_clear = 0.25;
pocket_lead  = 0.6;
pocket_depth = 3.5;
pocket_gap   = 6.0;
margin_x     = 2.0;
margin_y     = 2.0;
hook_ch_w    = 10.0;
notch_d      = 9.0;

pk_w = e_w + 2*pocket_clear;
pk_h = e_h + 2*pocket_clear;
xe   = pk_w/2 + pocket_gap/2;                       // earring PCB centres at x = +-xe, y = 0

// modules taped to the bottom plate in the bay below the pocket floor (no case PCB)
module_h   = 6.0;           // tallest module (03962A with micro-USB ~4.5, SX1308/MT3608-mini ~5)
pogo_len   = 6.0;           // 2 x 6 mm spring pogo pins, pressed into bosses under the floor
pogo_protrude = 1.0;
pogo_hole_d = 2.05;         // press fit for a 2.0 mm barrel (a drop of glue from below)
floor_t    = 1.5;
mag_d = 6.0;  mag_t = 3.0;  mag_cover = 0.8;        // 6 x 3 mm N52 under each pocket (in-case / off)

pcb_top   = 0;              // modules sit on the bottom plate
bay_top   = module_h + 0.5;
floor_top = bay_top + floor_t;                      // 8.0
base_top  = floor_top + pocket_depth;
pogo_z0   = floor_top + pogo_protrude - pogo_len;   // bottom of the pogo barrel (3.0)

// 18650 well beside the pockets (+x side)
cell18_d   = 18.6;
holder_w   = 21.0;  holder_l = 78.0;  holder_h = 21.5;   // plastic 1 x 18650 holder with leads
divider_t  = 4.0;           // also carries the reed switch in a slot at its top (0.8 mm walls)
in_x0 = -(xe + pk_w/2 + margin_x);
div_x0 = xe + pk_w/2 + margin_x;
well_x0 = div_x0 + divider_t;
in_x1 = well_x0 + holder_w + 1.0;
in_y0 = e_cy - pk_h/2 - margin_y;
in_y1 = max(e_cy + pk_h/2 + 15.0, in_y0 + holder_l + 1);   // the 18650 holder sets the length
hook_ch_l = in_y1 - (e_cy + pk_h/2);
case_cx = (in_x0 + in_x1)/2;   case_cy = (in_y0 + in_y1)/2;
case_w  = in_x1 - in_x0 + 2*case_wall;
case_l  = in_y1 - in_y0 + 2*case_wall;

// 03962A: micro-USB at the +y wall
tp_cx = 12.5;  tp_y1 = in_y1 - 1.0;  tp_w = 17.5;  tp_l = 26.0;
usb_z  = pcb_top + 1.0 + 1.0 + 1.5;         // foam tape + module PCB + half the receptacle
usb_recess_w = 11.0;  usb_recess_h = 7.0;
stat_led = [tp_cx, tp_y1 - 13.0];   // 03962A red/blue LEDs: check on your module and adjust
stat_hole_d = 3.0;  stat_win_d = 3.5;
// reed switch (glass, 2 x 14 mm) in the divider top near the +y end, lid magnet above one end
reed_y = in_y1 - 14.0;  reed_l = 21.0;  reed_d = 2.4;    // 14 mm glass + 3.5 mm straight lead each end

lip_h = 1.6;  lid_wall = 1.3;  lid_fit = 0.25;  lid_top_t = 1.2;  lid_headroom = 1.0;
lid_mag_d = 3.0;  lid_mag_t = 2.0;
lid_in_top = max(floor_top + shell_z1 + visor_len + lid_headroom, holder_h + 1.0);
lid_top    = lid_in_top + lid_top_t;
lid_mag_pos = [[0, in_y0 + 8], [0, in_y1 - 4], [in_x0 + 3.5, in_y1 - 4], [div_x0 - 3.5, in_y1 - 4]];  // base top + lid tower
reed_mag    = [div_x0 + divider_t/2, reed_y + 7.0 - 1.5];                // lid tower only, above one glass end
lid_tower_d = 5.0;
key_w = 5.0;  key_d = 1.2;
bottom_t = 2.0;            // JLC3DP: a part must be at least 2 mm in every direction

echo(str("EARRING outline ", e_w, " x ", e_h, " (centre y ", e_cy, "), depth ", shell_z1, " + visors ", visor_len));
echo(str("CASE ", case_w, " x ", case_l, " x ", lid_top + bottom_t, " mm; xe=", xe,
         " inner x ", in_x0, "..", in_x1, " y ", in_y0, "..", in_y1, " floor_top ", floor_top,
         " pogo ", pogo_len, " bay ", bay_top - pcb_top));

// =====================================================================
module rrect(w, h, r) {
    r2 = min(r, w/2 - 0.01, h/2 - 0.01);
    offset(r = r2) square([w - 2*r2, h - 2*r2], center = true);
}
module at_y(cy) translate([0, cy]) children();
module lamp_positions() { for (y = lamp_y) translate([0, y, 0]) children(); }

// ---------------- earring ----------------
module visor() {
    ro = visor_ri + visor_t;
    slope = (visor_len*visor_cut) / (2*ro);
    difference() {
        cylinder(r = ro, h = visor_len);
        translate([0, 0, -0.01]) cylinder(r = visor_ri, h = visor_len + 0.02);
        translate([0, 0, -0.1]) linear_extrude(visor_len + 0.2)
            polygon([[0, 0], [10*cos(270 - visor_open_deg/2), 10*sin(270 - visor_open_deg/2)],
                     [0, -10], [10*cos(270 + visor_open_deg/2), 10*sin(270 + visor_open_deg/2)]]);
        translate([0, 0, visor_len*(1 - visor_cut/2)]) rotate([atan(slope), 0, 0]) translate([-20, -20, 0]) cube(40);
    }
}

// small loop for a jump ring
module hanger() {
    w = hanger_w;  h = hanger_h;  t = hanger_t;  hole = hanger_hole;
    zc = (shell_z0 + shell_z1)/2;
    translate([0, sh_top - 0.4, zc - t/2]) difference() {
        linear_extrude(t) hull() {
            translate([-w/2, 0]) square([w, 0.1]);
            translate([0, h - w/2]) circle(d = w);
        }
        translate([0, h - w/2, -0.1]) cylinder(d = hole, h = t + 0.2);
    }
}

module front_shell() {
    difference() {
        union() {
            translate([0, 0, shell_z0]) linear_extrude(shell_z1 - shell_z0) at_y(shell_cy) rrect(shell_w, shell_h, corner_r);
            lamp_positions() translate([0, 0, shell_z1 - 0.01]) visor();
            hanger();
        }
        translate([0, 0, shell_z0 - 0.01]) linear_extrude(shell_z1 - front_t - shell_z0 + 0.01)
            at_y((in_top + in_bot)/2) rrect(inner_w, in_top - in_bot, max(corner_r - wall, 0.3));
        lamp_positions() translate([0, 0, shell_z1 - front_t - 0.01]) cylinder(d = lamp_hole_d, h = front_t + 0.02);
    }
    // light tubes: one per LED, from the front plate down onto the PCB (the PCB keeps this ring free)
    lamp_positions() translate([0, 0, pcb_z1]) difference() {
        cylinder(r = tube_r[1], h = led_gap + 0.01);
        translate([0, 0, -0.01]) cylinder(r = tube_r[0], h = led_gap + 0.03);
    }
    // PCB stops: across the top edge, and two short blocks at the bottom corners
    // (the hall sensor sits between them, |x| < ledge_x)
    for (s = [-1, 1]) translate([s > 0 ? 2.6 : -inner_w/2, pcb_h/2 - 0.6, pcb_z1])   // clear of the chip antenna
        cube([inner_w/2 - 2.6, 0.6 + clear, led_gap + 0.01]);
    for (s = [-1, 1]) translate([s > 0 ? ledge_x : -inner_w/2, -pcb_h/2 - clear, pcb_z1])
        cube([inner_w/2 - ledge_x, 0.6 + clear, led_gap + 0.01]);
}

module back_cover() {
    difference() {
        union() {
            linear_extrude(back_t) at_y(e_cy) rrect(e_w, e_h, e_r);
            translate([0, 0, back_t]) linear_extrude(rim_h) at_y(shell_cy) difference() {
                rrect(shell_w + 2*(fit + rim_w), shell_h + 2*(fit + rim_w), corner_r + fit + rim_w);
                rrect(shell_w + 2*fit, shell_h + 2*fit, corner_r + fit);
            }
            // posts behind the PCB top end (antenna/ESP zone has no cell behind it)
            for (p = post_pos) translate([p[0], p[1], back_t - 0.01]) cylinder(d = post_d, h = cell_t + 0.01);
        }
        for (c = [contact_p, contact_n]) translate([c[0], c[1], -0.1]) cylinder(d = contact_d, h = back_t + 0.2);
        // pry notch in the rim at the bottom
        translate([-2.5, sh_bot - fit - rim_w - 0.1, back_t - 0.01]) cube([5, rim_w + 0.2, rim_h + 0.02]);
    }
}

module lens() {
    translate([0, 0, pcb_z1 + led_gap - lens_pipe]) {
        cylinder(d = lamp_hole_d - 2*lens_fit, h = front_t + lens_pipe);
        translate([0, 0, lens_pipe + front_t]) cylinder(d = lens_rim_d, h = lens_rim_t);
        if (lens_dome > 0) translate([0, 0, lens_pipe + front_t + lens_rim_t - 0.01])
            scale([1, 1, lens_dome/(lens_rim_d/2)]) difference() {
                sphere(d = lens_rim_d); translate([0, 0, -10]) cube(20, center = true);
            }
    }
}
module lens_set() {   // six lenses on a sprue: enough for one pair
    z_off = -(pcb_z1 + led_gap - lens_pipe);
    for (cx = [-6, 6], cy = [-11, 0, 11]) translate([cx, cy, z_off]) lens();
    translate([-1, -13, 0]) cube([2, 26, 2]);
    for (cx = [-1, 1], cy = [-11, 0, 11]) translate([cx > 0 ? 0.5 : -3.2, cy - 0.5, 0]) cube([2.7, 1, 0.8]);
}

module cell_dummy() { color("silver", 0.9) translate([-cell_w/2, cell_cy - cell_l/2, back_t]) cube([cell_w, cell_l, cell_t - 0.05]); }
module pcb_dummy() {
    color("darkgreen") translate([-pcb_w/2, -pcb_h/2, pcb_z0]) cube([pcb_w, pcb_h, pcb_t]);
    color("black") translate([-2.5, 11.45, pcb_z1]) cube([5, 5, 0.9]);                // ESP32-C3
    color("white") translate([-1.6, 19.05, pcb_z1]) cube([3.2, 1.6, 1.0]);           // chip antenna
    color("beige") translate([-4.3, -21.4, pcb_z0 - 3.4]) cube([8.6, 5.25, 3.4]);    // MX1.25, back
    lamp_positions() color("white") translate([-1, -1, pcb_z1]) cube([2, 2, 0.9]);
}
lens_colors = ["red", "gold", "limegreen"];
module earring(explode = 0, body_color = "gold") {
    color("#202020") back_cover();
    translate([0, 0, explode*1.0]) cell_dummy();
    translate([0, 0, explode*1.6]) pcb_dummy();
    translate([0, 0, explode*2.6]) color(body_color) front_shell();
    for (i = [0:2]) translate([0, lamp_y[i], explode*3.6]) color(lens_colors[i], 0.85) lens();
    for (c = [contact_p, contact_n]) color("goldenrod") translate([c[0], c[1], 0]) cylinder(d = 1.0, h = pcb_z1);
}

// ---------------- charging case ----------------
module pocket_positions() { for (s = [-1, 1]) translate([s*xe, 0, 0]) children(); }
module case_outline(grow = 0) translate([case_cx, case_cy]) rrect(case_w - 2*grow, case_l - 2*grow, max(case_r - grow, 0.5));

module case_base() {
    difference() {
        union() {
            linear_extrude(base_top - lip_h) case_outline();
            linear_extrude(base_top) case_outline(lid_wall + lid_fit);
        }
        // electronics bay under the pockets, open at the bottom
        translate([0, 0, -0.01]) linear_extrude(bay_top + 0.01)
            translate([(in_x0 + div_x0)/2, case_cy]) rrect(div_x0 - in_x0, in_y1 - in_y0, case_r - case_wall);
        // 18650 well, open top and bottom (holder glued to the bottom plate)
        translate([0, 0, -0.01]) linear_extrude(base_top - lip_h + 0.01)
            translate([(well_x0 + in_x1)/2, case_cy]) rrect(in_x1 - well_x0, in_y1 - in_y0, 1.0);
        translate([0, 0, base_top - lip_h - 0.1]) linear_extrude(lip_h + 0.3)     // holder goes in from below
            translate([(well_x0 + in_x1 - 1.2)/2, case_cy]) rrect(in_x1 - well_x0 - 1.2, in_y1 - in_y0 - 2.4, 1.0);
        // lead slot from the well into the bay (low in the divider)
        translate([div_x0 - 0.1, in_y1 - 12, -0.01]) cube([divider_t + 0.2, 8, 4]);
        pocket_positions() {
            translate([0, 0, floor_top]) linear_extrude(pocket_depth + 0.1) at_y(e_cy) rrect(pk_w, pk_h, e_r + pocket_clear);
            hull() {
                translate([0, 0, base_top - pocket_lead]) linear_extrude(0.01) at_y(e_cy) rrect(pk_w, pk_h, e_r + pocket_clear);
                translate([0, 0, base_top]) linear_extrude(0.01) at_y(e_cy)
                    rrect(pk_w + 2*pocket_lead, pk_h + 2*pocket_lead, e_r + pocket_clear + pocket_lead);
            }
            translate([-hook_ch_w/2, e_cy + pk_h/2 - 2, floor_top]) cube([hook_ch_w, hook_ch_l + 2 + 0.1, pocket_depth + 0.1]);
            // pogo pins: pressed into a boss from below, tip 1 mm above the floor
            for (c = [contact_p, contact_n]) translate([c[0], c[1], pogo_z0 - 0.1])
                cylinder(d = pogo_hole_d, h = floor_top - pogo_z0 + 0.2);
            // magnet seat in a boss under the floor, glued in from below
            translate([hall_pos[0], hall_pos[1], floor_top - mag_cover - mag_t - 0.15])
                cylinder(d = mag_d + 0.35, h = mag_t + 0.15 + 0.01);
        }
        // finger notch between the pockets
        translate([0, e_cy, floor_top]) cylinder(d = notch_d, h = pocket_depth + 0.1);
        // micro-USB of the 03962A through the +y wall
        translate([tp_cx - usb_recess_w/2, in_y1 - 0.1, usb_z - usb_recess_h/2]) cube([usb_recess_w, case_wall + 0.2, usb_recess_h]);
        // light hole above the 03962A LEDs (into the right hook channel)
        translate([stat_led[0], stat_led[1], bay_top - 0.1]) cylinder(d = stat_hole_d, h = floor_t + 0.2);
        // reed switch slot in the divider top (glass reed lies flat, leads go down the groove)
        translate([div_x0 + divider_t/2 - reed_d/2, reed_y - reed_l/2, base_top - reed_d - 0.6]) cube([reed_d, reed_l, reed_d + 0.7]);
        translate([div_x0 + divider_t/2 - 0.6, reed_y - reed_l/2 - 0.8, -0.01]) cube([1.2, 1.2, base_top]);   // lead groove
        translate([div_x0 + divider_t/2 - 0.6, reed_y + reed_l/2 - 0.4, -0.01]) cube([1.2, 1.2, base_top]);
        for (m = lid_mag_pos) translate([m[0], m[1], base_top - lid_mag_t - 0.1]) cylinder(d = lid_mag_d + 0.35, h = lid_mag_t + 0.2);
        translate([case_cx - key_w/2 - 0.25, in_y0 - case_wall + lid_wall + lid_fit - 0.1, base_top - lip_h - 0.01])
            cube([key_w + 0.5, key_d + 0.35, lip_h + 0.02]);
    }
    // pogo bosses (the pin's solder tail sticks out below for the wire)
    pocket_positions() for (c = [contact_p, contact_n]) translate([c[0], c[1], pogo_z0]) difference() {
        cylinder(d = 4.4, h = bay_top - pogo_z0 + 0.01);
        translate([0, 0, -0.1]) cylinder(d = pogo_hole_d, h = 20);
    }
    // bosses around the magnet seats (the bay is open below the floor)
    pocket_positions() translate([hall_pos[0], hall_pos[1], floor_top - mag_cover - mag_t - 0.4]) difference() {
        cylinder(d = mag_d + 2.4, h = mag_t + 0.4 + 0.01 - floor_t + mag_cover + 0.0);
        translate([0, 0, -0.01]) cylinder(d = mag_d + 0.35, h = 10);
    }
}

module case_bottom() {
    translate([0, 0, -bottom_t]) difference() {
        linear_extrude(bottom_t) case_outline();
    }
}

module case_lid() {
    z0 = base_top - lip_h;
    difference() {
        translate([0, 0, z0]) linear_extrude(lid_top - z0) case_outline();
        translate([0, 0, z0 - 0.01]) linear_extrude(lid_in_top - z0 + 0.01) case_outline(lid_wall);
        // windows: 03962A LEDs, and each earring's top lamp (it shows its charge state)
        translate([stat_led[0], stat_led[1], lid_in_top - 0.1]) cylinder(d = stat_win_d, h = lid_top_t + 0.2);
        pocket_positions() translate([0, lamp_y[0], lid_in_top - 0.1]) cylinder(d = 4.0, h = lid_top_t + 0.2);
    }
    post_z = floor_top + shell_z1 + 0.2;
    pocket_positions() for (sx = [-1, 1], sy = [-1, 1])
        translate([sx*(shell_w/2 - 1.6), shell_cy + sy*(shell_h/2 - 1.6), post_z]) cylinder(d = 2.2, h = lid_in_top - post_z + 0.01);
    for (m = concat(lid_mag_pos, [reed_mag])) translate([m[0], m[1], base_top + 0.1]) difference() {
        cylinder(d = lid_tower_d, h = lid_in_top - base_top - 0.1 + 0.01);
        translate([0, 0, -0.01]) cylinder(d = lid_mag_d + 0.35, h = lid_mag_t + 0.1);
    }
    translate([case_cx - key_w/2, in_y0 - case_wall + lid_wall - 0.01, base_top - lip_h])
        cube([key_w, key_d + 0.01, lid_in_top - (base_top - lip_h) + 0.01]);
}

module case_dummies() {
    color("royalblue") translate([tp_cx - tp_w/2, tp_y1 - tp_l, pcb_top + 1.0]) cube([tp_w, tp_l, 1.0]);
    color("silver") translate([tp_cx - 4, tp_y1 - 5, pcb_top + 2.0]) cube([8, 6, 3]);
    color("purple") translate([-13 - 8.5, 16, pcb_top + 1.0]) cube([17, 22, 1.0]);   // boost board, clear of the magnet boss
    color("lightblue", 0.9) translate([(well_x0 + in_x1)/2, case_cy - holder_l/2 + 6, cell18_d/2 + 1.2])
        rotate([-90, 0, 0]) cylinder(d = cell18_d, h = 65);
    pocket_positions() for (c = [contact_p, contact_n]) color("gold") translate([c[0], c[1], pogo_z0]) cylinder(d = 2.0, h = pogo_len);
}

// =====================================================================
if (part == "front_shell")      front_shell();
else if (part == "back_cover")  back_cover();
else if (part == "lens_set")    lens_set();
else if (part == "case_base")   case_base();
else if (part == "case_lid")    translate([0, 0, lid_top]) rotate([180, 0, 0]) case_lid();
else if (part == "case_bottom") translate([0, 0, bottom_t]) case_bottom();
else if (part == "earring")     earring(explode = 3);
else if (part == "assembly") {
    color("#3a3a3a") case_bottom();
    case_dummies();
    color("#d8d8d8") case_base();
    pocket_positions() translate([0, 0, floor_top]) earring();
    color("#d8d8d8", 0.35) translate([case_w + 12, 0, 0]) case_lid();
}
