"""Write a minimal KiCad 10 project file (.kicad_pro) carrying the JLCPCB design rules, so that
kicad-cli DRC checks against the same rules the board was routed with."""
import json, os

def write_project(board_path, clearance=0.13, track=0.15, via=0.5, drill=0.3, edge=0.3):
    pro = os.path.splitext(board_path)[0] + ".kicad_pro"
    d = {
        "meta": {"filename": os.path.basename(pro), "version": 3},
        "board": {"design_settings": {
            "defaults": {"board_outline_line_width": 0.05, "copper_line_width": 0.2},
            "rules": {
                "min_clearance": 0.127, "min_copper_edge_clearance": edge, "min_track_width": 0.127,
                "min_via_diameter": 0.45, "min_via_annular_width": 0.1, "min_through_hole_diameter": 0.3,
                "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "min_silk_clearance": 0.0,
                "min_text_height": 0.5, "min_text_thickness": 0.08, "solder_mask_to_copper_clearance": 0.0,
                "min_connection": 0.0, "allow_blind_buried_vias": False, "allow_microvias": False,
            },
            "rule_severities": {"lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore",
                                "text_height": "warning", "silk_over_copper": "ignore",
                                "silk_overlap": "ignore", "silk_edge_clearance": "ignore"},
        }},
        "net_settings": {"classes": [{"name": "Default", "clearance": clearance, "track_width": track,
                                       "via_diameter": via, "via_drill": drill, "microvia_diameter": 0.3,
                                       "microvia_drill": 0.1, "diff_pair_width": 0.2, "diff_pair_gap": 0.25,
                                       "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12,
                                       "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
                                       "schematic_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647}],
                         "meta": {"version": 4}},
    }
    json.dump(d, open(pro, "w"), indent=2)
    return pro
