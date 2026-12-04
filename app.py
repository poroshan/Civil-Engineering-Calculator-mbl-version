"""
Nepal Civil Engineer Toolkit - phone-style desktop app (tkinter, standard library only).

Run:  python civil_toolkit_ui.py        (one file, nothing to install)

Section A = calculation engine (no GUI).  Section B = the screens.
IMPORTANT: results are estimates. Verify against drawings, NBC / IS codes and office norms.
"""
import json
import math
import os
import re
import tkinter as tk
from tkinter import ttk

# =====================================================================
# SECTION A - CALCULATION ENGINE
# =====================================================================
SQFT_M2 = 0.09290304  # 1 square foot in square metres

# every number = "how many base units in 1 of this unit"
UNIT_TABLE = {
    "Length": {  # base: metre
        "m": 1.0, "cm": 0.01, "mm": 0.001, "km": 1000.0,
        "inch": 0.0254, "foot": 0.3048, "yard": 0.9144, "mile": 1609.344,
    },
    "Area": {  # base: square metre
        "m²": 1.0, "cm²": 1e-4, "mm²": 1e-6,
        "ft²": SQFT_M2, "in²": 0.00064516, "yd²": 0.83612736,
        "hectare": 10000.0, "acre": 4046.8564224,
        # Hilly region system: 1 ropani = 16 aana = 64 paisa = 256 dam
        "ropani": 5476 * SQFT_M2, "aana": 342.25 * SQFT_M2,
        "paisa": 85.5625 * SQFT_M2, "dam": 21.390625 * SQFT_M2,
        # Terai system: 1 bigha = 20 kattha = 400 dhur
        "bigha": 72900 * SQFT_M2, "kattha": 3645 * SQFT_M2,
        "dhur": 182.25 * SQFT_M2,
    },
    "Volume": {  # base: cubic metre
        "m³": 1.0, "litre": 0.001, "cm³": 1e-6, "in³": 1.6387064e-5,
        "ft³ (cft)": 0.028316846592, "yd³": 0.764554857984,
        "brass (100 cft)": 2.8316846592,
    },
    "Weight / Mass": {  # base: kg
        "kg": 1.0, "gram": 0.001, "quintal": 100.0, "tonne": 1000.0,
        "lb": 0.45359237, "cement bag (50 kg)": 50.0,
    },
    "Force": {  # base: kN
        "kN": 1.0, "N": 0.001, "kgf": 0.00980665, "tonne-force": 9.80665,
        "lbf": 0.00444822, "kip": 4.44822,
    },
    "Stress / Pressure": {  # base: MPa (= N/mm²)
        "MPa (N/mm²)": 1.0, "kPa (kN/m²)": 0.001, "kg/cm²": 0.0980665,
        "tonne/m²": 0.00980665, "psi": 0.00689476, "bar": 0.1,
    },
    "Unit weight": {  # base: kN/m³
        "kN/m³": 1.0, "kg/m³": 0.00980665, "tonne/m³": 9.80665,
        "lb/ft³": 0.157087,
    },
}

DEFAULT_PAIR = {  # sensible starting "from -> to" for each category
    "Length": ("foot", "m"), "Area": ("ft²", "m²"), "Volume": ("ft³ (cft)", "m³"),
    "Weight / Mass": ("kg", "quintal"), "Force": ("kgf", "kN"),
    "Stress / Pressure": ("kg/cm²", "MPa (N/mm²)"), "Unit weight": ("kg/m³", "kN/m³"),
}


def convert(value, category, from_unit, to_unit):
    t = UNIT_TABLE[category]
    return value * t[from_unit] / t[to_unit]


def parse_feet_inches(text):
    """Turn 12'6", 12' 6", 12ft 6in, 12-6, 12 6, 66", 12.5 into decimal FEET."""
    t = text.strip().lower()
    for a, b in (("’", "'"), ("′", "'"), ("”", '"'), ("″", '"'), ("feet", "'"),
                 ("foot", "'"), ("ft", "'"), ("inches", '"'), ("inch", '"'), ("in", '"')):
        t = t.replace(a, b)
    num = r"(\d+(?:\.\d+)?)"
    m = re.fullmatch(num + r"\s*'\s*[- ]?\s*(?:" + num + r"\s*\"?)?", t)
    if m:
        return float(m.group(1)) + (float(m.group(2)) / 12 if m.group(2) else 0.0)
    m = re.fullmatch(num + r"\s*\"", t)
    if m:
        return float(m.group(1)) / 12
    m = re.fullmatch(num + r"\s*[- ]\s*" + num, t)
    if m:
        return float(m.group(1)) + float(m.group(2)) / 12
    m = re.fullmatch(num, t)
    if m:
        return float(m.group(1))
    raise ValueError("Cannot read length '%s'. Try 12'6\" or 12-6 or 12.5" % text)


def sqm_to_hill(sqm):
    """m² -> (ropani, aana, paisa, dam)."""
    dams = round(sqm / UNIT_TABLE["Area"]["dam"], 2)
    ropani, rem = divmod(dams, 256)
    aana, rem = divmod(rem, 16)
    paisa, dam = divmod(rem, 4)
    return int(ropani), int(aana), int(paisa), round(dam, 2)


def sqm_to_terai(sqm):
    """m² -> (bigha, kattha, dhur)."""
    dhur = round(sqm / UNIT_TABLE["Area"]["dhur"], 2)
    bigha, rem = divmod(dhur, 400)
    kattha, dhur = divmod(rem, 20)
    return int(bigha), int(kattha), round(dhur, 2)


# =====================================================================
# 2. CONCRETE & MORTAR
# =====================================================================
CEMENT_BAG_KG = 50.0
CEMENT_DENSITY = 1440.0  # kg/m³

MIXES = {  # nominal mixes (IS 456 / common Nepali practice)
    "M5  (1:5:10)": (1, 5, 10),
    "M7.5 (1:4:8)": (1, 4, 8),
    "M10 (1:3:6)": (1, 3, 6),
    "M15 (1:2:4)": (1, 2, 4),
    "M20 (1:1.5:3)": (1, 1.5, 3),
    "M25 (1:1:2)": (1, 1, 2),
}
MORTAR_RATIOS = {"1:2": (1, 2), "1:3": (1, 3), "1:4": (1, 4), "1:5": (1, 5), "1:6": (1, 6)}


def concrete_materials(volume_m3, ratio, wc=0.5, wastage_pct=5.0, dry_factor=1.54):
    c, s, a = ratio
    total = c + s + a
    dry = volume_m3 * dry_factor * (1 + wastage_pct / 100.0)
    cement_kg = dry * c / total * CEMENT_DENSITY
    return {
        "cement_bags": cement_kg / CEMENT_BAG_KG, "cement_kg": cement_kg,
        "sand_m3": dry * s / total, "aggregate_m3": dry * a / total,
        "water_l": wc * cement_kg, "dry_volume_m3": dry,
    }


def mortar_materials(volume_m3, ratio, wc=0.55, wastage_pct=10.0, dry_factor=1.27):
    c, s = ratio
    total = c + s
    dry = volume_m3 * dry_factor * (1 + wastage_pct / 100.0)
    cement_kg = dry * c / total * CEMENT_DENSITY
    return {
        "cement_bags": cement_kg / CEMENT_BAG_KG, "cement_kg": cement_kg,
        "sand_m3": dry * s / total, "aggregate_m3": 0.0,
        "water_l": wc * cement_kg, "dry_volume_m3": dry,
    }


def add_materials(*parts):
    keys = ("cement_bags", "cement_kg", "sand_m3", "aggregate_m3", "water_l")
    return {k: sum(p.get(k, 0.0) for p in parts) for k in keys}


# =====================================================================
# 3. MASONRY, PLASTER, TILES, EARTHWORK
# =====================================================================
def brick_masonry(length_m, height_m, thick_mm, opening_m2, brick=(230, 110, 55),
                  joint=10, ratio=(1, 4), brick_wastage=5.0, wc=0.55,
                  dry_factor=1.27, mortar_wastage=10.0):
    net_area = max(length_m * height_m - opening_m2, 0.0)
    vol = net_area * thick_mm / 1000.0
    nominal = (brick[0] + joint) * (brick[1] + joint) * (brick[2] + joint) / 1e9
    actual = brick[0] * brick[1] * brick[2] / 1e9
    n_net = vol / nominal
    mortar_vol = max(vol - n_net * actual, 0.0)
    mat = mortar_materials(mortar_vol, ratio, wc, mortar_wastage, dry_factor)
    mat.update({"net_area_m2": net_area, "volume_m3": vol, "mortar_m3": mortar_vol,
                "bricks": math.ceil(n_net * (1 + brick_wastage / 100.0)),
                "bricks_per_m3": 1.0 / nominal})
    return mat


def plaster_materials(area_m2, thick_mm=12, ratio=(1, 4), wc=0.55,
                      wastage_pct=10.0, dry_factor=1.33):
    vol = area_m2 * thick_mm / 1000.0
    mat = mortar_materials(vol, ratio, wc, wastage_pct, dry_factor)
    mat["volume_m3"] = vol
    return mat


def tile_flooring(area_m2, tile_l_mm, tile_w_mm, wastage_pct=10.0, bed_mm=25,
                  ratio=(1, 4), wc=0.55, dry_factor=1.27, mortar_wastage=10.0):
    tiles = area_m2 / (tile_l_mm * tile_w_mm / 1e6) * (1 + wastage_pct / 100.0)
    bed = mortar_materials(area_m2 * bed_mm / 1000.0, ratio, wc, mortar_wastage, dry_factor)
    bed["tiles"] = math.ceil(tiles)
    bed["bed_volume_m3"] = area_m2 * bed_mm / 1000.0
    return bed


def excavation(L, B, depth, working_space=0.15, slope=0.0, nos=1,
               swell_pct=25.0, tipper_m3=3.5, structure_m3=0.0):
    """All lengths in metres. slope = horizontal run per 1 m depth (0 = vertical)."""
    Lb, Bb = L + 2 * working_space, B + 2 * working_space
    Lt, Bt = Lb + 2 * slope * depth, Bb + 2 * slope * depth
    a1, a2 = Lb * Bb, Lt * Bt
    am = (Lb + slope * depth) * (Bb + slope * depth)
    one = depth / 6.0 * (a1 + 4 * am + a2)  # prismoidal formula
    vol = one * nos
    loose = vol * (1 + swell_pct / 100.0)
    backfill = max(vol - structure_m3, 0.0)
    return {"vol_each_m3": one, "vol_m3": vol, "loose_m3": loose,
            "trips": math.ceil(loose / tipper_m3) if tipper_m3 > 0 else 0,
            "backfill_m3": backfill, "top_L": Lt, "top_B": Bt}


# =====================================================================
# 4. REINFORCEMENT
# =====================================================================
BOND_STRESS = {"M15": 1.0, "M20": 1.2, "M25": 1.4, "M30": 1.5, "M35": 1.7, "M40": 1.9}
STD_DIAS = [6, 8, 10, 12, 16, 20, 25, 28, 32, 36, 40]


def bar_weight_per_m(d):
    """kg per metre, d in mm  (d²/162)."""
    return d * d / 162.0


def bar_area(d):
    return math.pi * d * d / 4.0


def dev_length(d, fy, grade, deformed=True, compression=False):
    """IS 456 cl. 26.2.1:  Ld = 0.87 fy d / (4 tau_bd).  Returns mm."""
    tau = BOND_STRESS[grade] * (1.6 if deformed else 1.0) * (1.25 if compression else 1.0)
    return 0.87 * fy * d / (4.0 * tau)


def lap_length(d, fy, grade, compression=False, deformed=True):
    ld = dev_length(d, fy, grade, deformed, compression)
    return max(ld, (24 if compression else 30) * d)


# ---------- bar bending schedule helpers ----------
def _r5(x):
    return int(math.ceil(x / 5.0) * 5)  # cutting lengths rounded UP to 5 mm


def _row(gid, member, mark, desc, dia, n_per, cl_mm, members=1):
    nos = int(round(n_per * members))
    cl = _r5(cl_mm)
    total_m = nos * cl / 1000.0
    return {"gid": gid, "member": member, "mark": mark, "desc": desc, "dia": int(dia),
            "nos": nos, "cl": cl, "total_m": total_m,
            "weight": total_m * bar_weight_per_m(dia)}


def stirrup_cl(b, D, cover, d, hook_f, hook_min):
    """Closed stirrup with two 135° hooks:  2(a+b) + 2*hook_extension,
    where a, b are the INSIDE dimensions of the stirrup."""
    a = b - 2 * cover - 2 * d
    h = D - 2 * cover - 2 * d
    ext = max(hook_f * d, hook_min)
    return 2 * (a + h) + 2 * ext


def stirrup_count(clear, zone, s_end, s_mid, first=50):
    zone = min(zone, clear / 2.0)
    n_end = int((zone - first) // s_end) + 1
    mid = clear - 2 * zone
    n_mid = max(0, math.ceil(mid / s_mid) - 1) if mid > 0 else 0
    return 2 * n_end + n_mid


def bbs_beam(p, gid, name):
    """p (all mm): members, clear, b, D, col, cover, bot_d, bot_n, top_d, top_n,
    ext_d, ext_n, ext_frac, leg_f, st_d, st_end, st_mid, zone_f, hook_f, hook_min"""
    rows, n = [], int(p["members"])
    c, clear, col = p["cover"], p["clear"], p["col"]

    def straight(dia):  # bar anchored into both end supports with 90° bends
        return clear + 2 * (col - c) + 2 * p["leg_f"] * dia - 4 * dia

    if p["bot_n"] > 0:
        rows.append(_row(gid, name, "B1", "Bottom main bars", p["bot_d"], p["bot_n"], straight(p["bot_d"]), n))
    if p["top_n"] > 0:
        rows.append(_row(gid, name, "B2", "Top (hanger) bars", p["top_d"], p["top_n"], straight(p["top_d"]), n))
    if p["ext_n"] > 0:
        cl = p["ext_frac"] * clear + (col - c) + p["leg_f"] * p["ext_d"] - 2 * p["ext_d"]
        rows.append(_row(gid, name, "B3", "Extra top bars at supports (both ends)", p["ext_d"], p["ext_n"] * 2, cl, n))
    if p["st_d"] > 0:
        cl = stirrup_cl(p["b"], p["D"], c, p["st_d"], p["hook_f"], p["hook_min"])
        cnt = stirrup_count(clear, p["zone_f"] * p["D"], p["st_end"], p["st_mid"])
        rows.append(_row(gid, name, "B4", "Stirrups (135° hooks)", p["st_d"], cnt, cl, n))
    vol = n * p["b"] * p["D"] * clear / 1e9
    return rows, vol


def bbs_column(p, gid, name):
    """p (mm): members, b, D, H, storeys, cover, c_d, c_n, m_d, m_n, lap_f, fdepth,
    fcover, leg, tie_d, s_end, s_mid, x_n, hook_f, hook_min"""
    rows, n, st = [], int(p["members"]), int(p["storeys"])
    H = p["H"]

    def group(mark, tag, dia, nb):
        if nb <= 0 or dia <= 0:
            return
        embed = p["fdepth"] - p["fcover"] + p["leg"] - 2 * dia  # L-bend into footing
        lap = p["lap_f"] * dia
        if st == 1:
            rows.append(_row(gid, name, mark, tag + " (footing to top)", dia, nb, embed + H, n))
        else:
            rows.append(_row(gid, name, mark, tag + " - ground lift", dia, nb, embed + H + lap, n))
            if st > 2:
                rows.append(_row(gid, name, mark + "a", tag + " - typical lift x%d" % (st - 2),
                                 dia, nb, H + lap, n * (st - 2)))
            rows.append(_row(gid, name, mark + "b", tag + " - top lift", dia, nb, H, n))

    group("C1", "Corner bars", p["c_d"], p["c_n"])
    group("C2", "Intermediate bars", p["m_d"], p["m_n"])

    if p["tie_d"] > 0:
        l0 = max(max(p["b"], p["D"]), H / 6.0, 450.0)  # confining zone length
        if H <= 2 * l0:
            cnt = math.ceil(H / p["s_end"])
        else:
            cnt = 2 * math.ceil(l0 / p["s_end"]) + max(0, math.ceil((H - 2 * l0) / p["s_mid"]) - 1)
        cl = stirrup_cl(p["b"], p["D"], p["cover"], p["tie_d"], p["hook_f"], p["hook_min"])
        rows.append(_row(gid, name, "C3", "Lateral ties (135° hooks)", p["tie_d"], cnt * st, cl, n))
        if p["x_n"] > 0:
            ext = max(p["hook_f"] * p["tie_d"], p["hook_min"])
            xcl = (p["b"] - 2 * p["cover"]) + 2 * ext
            rows.append(_row(gid, name, "C4", "Cross ties", p["tie_d"], cnt * st * p["x_n"], xcl, n))
    vol = n * st * p["b"] * p["D"] * H / 1e9
    return rows, vol


def bbs_slab(p, gid, name):
    """p (mm): members, lx, ly, sup, t, cover, d1, s1, crank(0/1), d2, s2,
    top_d, top_s, top_long, top_short, ext_frac"""
    rows, n = [], int(p["members"])
    lx, ly, sup, t, c = p["lx"], p["ly"], p["sup"], p["t"], p["cover"]

    n1 = int((ly - 2 * c) // p["s1"]) + 1          # bars running along lx
    len1 = lx + 2 * (sup - c)
    if p["crank"] and n1 > 1:
        n_straight = math.ceil(n1 / 2.0)
        n_crank = n1 - n_straight
        rise = max(t - 2 * c - p["d1"], 0)
        rows.append(_row(gid, name, "S1", "Short-span bars - straight", p["d1"], n_straight, len1, n))
        rows.append(_row(gid, name, "S1a", "Short-span bars - cranked alternate", p["d1"], n_crank,
                         len1 + 2 * 0.42 * rise, n))
    else:
        rows.append(_row(gid, name, "S1", "Short-span bottom bars", p["d1"], n1, len1, n))

    n2 = int((lx - 2 * c) // p["s2"]) + 1          # bars running along ly
    rows.append(_row(gid, name, "S2", "Long-span bottom bars", p["d2"], n2, ly + 2 * (sup - c), n))

    if p["top_d"] > 0 and (p["top_long"] + p["top_short"]) > 0:
        cl = p["ext_frac"] * lx + (sup - c) + (t - 2 * c) - 2 * p["top_d"]
        cnt = 0
        cnt += p["top_long"] * (int((ly - 2 * c) // p["top_s"]) + 1)
        cnt += p["top_short"] * (int((lx - 2 * c) // p["top_s"]) + 1)
        rows.append(_row(gid, name, "S3", "Top bars at continuous edges", p["top_d"], cnt, cl, n))
    vol = n * lx * ly * t / 1e9
    return rows, vol


def bbs_footing(p, gid, name):
    """p (mm): members, Lf, Bf, depth, cover, dx, sx, dy, sy"""
    rows, n, c = [], int(p["members"]), p["cover"]
    nx = int((p["Bf"] - 2 * c) // p["sx"]) + 1
    ny = int((p["Lf"] - 2 * c) // p["sy"]) + 1
    rows.append(_row(gid, name, "F1", "Bars along length", p["dx"], nx, p["Lf"] - 2 * c, n))
    rows.append(_row(gid, name, "F2", "Bars along width", p["dy"], ny, p["Bf"] - 2 * c, n))
    vol = n * p["Lf"] * p["Bf"] * p["depth"] / 1e9
    return rows, vol


def summarize_bbs(rows, wastage_pct=3.0, bar_len_m=12.0):
    by_dia = {}
    for r in rows:
        d = by_dia.setdefault(r["dia"], {"length_m": 0.0, "weight": 0.0})
        d["length_m"] += r["total_m"]
        d["weight"] += r["weight"]
    for d in by_dia.values():
        d["bars"] = math.ceil(d["length_m"] * (1 + wastage_pct / 100.0) / bar_len_m)
    total = sum(d["weight"] for d in by_dia.values())
    return by_dia, total, total * (1 + wastage_pct / 100.0)


# =====================================================================
# 5. RATES & COST
# =====================================================================
MATERIAL_UNITS = {
    "Cement": "bag", "Sand": "m³", "Aggregate": "m³", "Water": "litre",
    "Brick": "nos", "Steel": "kg", "Tile": "nos", "Earth excavation": "m³",
}
# PLACEHOLDER rates in NPR - replace with your local market / district rates!
DEFAULT_RATES = {
    "Cement": 900.0, "Sand": 2800.0, "Aggregate": 3200.0, "Water": 0.4,
    "Brick": 16.0, "Steel": 105.0, "Tile": 60.0, "Earth excavation": 400.0,
}


def aggregate_boq(boq):
    agg = {}
    for e in boq:
        a = agg.setdefault(e["material"], {"unit": e["unit"], "qty": 0.0})
        a["qty"] += e["qty"]
    return agg


def cost_summary(agg, rates, overhead_pct=0.0, contingency_pct=5.0, vat_pct=0.0):
    lines, sub = [], 0.0
    for m, a in agg.items():
        rate = rates.get(m, 0.0)
        amt = a["qty"] * rate
        lines.append((m, a["qty"], a["unit"], rate, amt))
        sub += amt
    oh = sub * overhead_pct / 100.0
    cont = sub * contingency_pct / 100.0
    base = sub + oh + cont
    vat = base * vat_pct / 100.0
    return {"lines": lines, "subtotal": sub, "overhead": oh,
            "contingency": cont, "vat": vat, "total": base + vat}



# =====================================================================
# SECTION B - THE APP WINDOW (phone-style layout, tkinter)
# =====================================================================
RATES_FILE = os.path.join(os.path.expanduser("~"), ".nepal_civil_toolkit_rates.json")

BG, SURF, INK, MUTED, LINE = "#EEF0EE", "#FFFFFF", "#1C2430", "#566170", "#D5DAD6"
ACC, ACC_DARK, TINT, TLINE, FIELD, RED = "#B5442B", "#9A3722", "#F9EBE6", "#EBC9BE", "#F7F8F7", "#B3261E"
FONT = "Segoe UI"


def F(size=10, bold=False):
    return (FONT, size, "bold" if bold else "normal")


def fnum(x, nd=4):
    s = "%.*f" % (nd, x)
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def nice(x):
    """A number for display: thousands commas, no useless zeros, small values keep digits."""
    if x == 0:
        return "0"
    if abs(x) < 1:
        return "%.6g" % x
    s = format(x, ",.4f")
    return s.rstrip("0").rstrip(".")


def money(x):
    return "Rs " + format(round(x), ",.0f")


def cost_of(items, rates):
    return sum(q * rates.get(m, 0.0) for m, q in items)


def mat_items(m):
    return [("Cement", m["cement_bags"]), ("Sand", m["sand_m3"]),
            ("Aggregate", m["aggregate_m3"]), ("Water", m["water_l"])]


def mat_rows(m):
    rows = [("Cement", "%s bags" % fnum(m["cement_bags"], 2),
             "%s kg · buy %d bags" % (fnum(m["cement_kg"], 0), math.ceil(m["cement_bags"]))),
            ("Sand", "%s m³" % fnum(m["sand_m3"], 3), "%s cft" % fnum(m["sand_m3"] / 0.0283168, 1))]
    if m["aggregate_m3"] > 0:
        rows.append(("Aggregate", "%s m³" % fnum(m["aggregate_m3"], 3),
                     "%s cft" % fnum(m["aggregate_m3"] / 0.0283168, 1)))
    rows.append(("Water", "%s litre" % fnum(m["water_l"], 0), "mixing only, curing extra"))
    return rows


# ---------------------------------------------------------------- small widgets
def card(parent, tint=False):
    return tk.Frame(parent, bg=TINT if tint else SURF, bd=0, highlightthickness=1,
                    highlightbackground=TLINE if tint else LINE)


def button(parent, text, command, primary=False, small=False):
    bg, fg, abg = (ACC, "white", ACC_DARK) if primary else (SURF, INK, "#E8ECE9")
    return tk.Button(parent, text=text, command=command, bg=bg, fg=fg, activebackground=abg,
                     activeforeground=fg, relief="flat", bd=0, highlightthickness=1,
                     highlightbackground=ACC if primary else LINE, font=F(10, primary),
                     cursor="hand2", padx=12, pady=5 if small else 9)


class Field(tk.Frame):
    """A small grey label above an entry box (or a drop-down when `values` is given)."""

    def __init__(self, parent, text, var, values=None, big=False, width=6):
        super().__init__(parent, bg=parent.cget("bg"))
        tk.Label(self, text=text, bg=parent.cget("bg"), fg=MUTED, font=F(8), anchor="w").pack(anchor="w")
        if values is not None:
            self.widget = ttk.Combobox(self, textvariable=var, values=values, state="readonly", font=F(10))
            self.widget.pack(fill="x", ipady=4)
        else:
            self.widget = tk.Entry(self, textvariable=var, bg=FIELD, fg=INK, relief="flat", width=width,
                                   highlightthickness=1, highlightbackground=LINE, highlightcolor=ACC,
                                   insertbackground=INK, font=F(15 if big else 11, True))
            self.widget.pack(fill="x", ipady=7)


class ChipBar(tk.Frame):
    """A row of pill buttons; exactly one is selected."""

    def __init__(self, parent, options, command=None, selected=None, cols=4):
        super().__init__(parent, bg=parent.cget("bg"))
        self.command, self.value, self.btns = command, selected or options[0], {}
        for i, o in enumerate(options):
            b = tk.Button(self, text=o, command=lambda o=o: self.select(o), relief="flat", bd=0,
                          highlightthickness=1, cursor="hand2", padx=6, pady=6, font=F(10))
            b.grid(row=i // cols, column=i % cols, sticky="ew", padx=3, pady=3)
            self.btns[o] = b
        for c in range(cols):
            self.columnconfigure(c, weight=1, uniform="chip")
        self.paint()

    def select(self, o):
        self.value = o
        self.paint()
        if self.command:
            self.command(o)

    def paint(self):
        for o, b in self.btns.items():
            on = o == self.value
            b.configure(bg=ACC if on else SURF, fg="white" if on else INK, font=F(10, on),
                        activebackground=ACC_DARK if on else "#E8ECE9",
                        activeforeground="white" if on else INK,
                        highlightbackground=ACC if on else LINE)


class ScrollFrame(tk.Frame):
    """A vertically scrolling page. Put widgets in .body"""

    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=BG)
        self.win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.win, width=e.width))


class ResultCard(tk.Frame):
    """The tinted result box."""

    def __init__(self, parent):
        super().__init__(parent, bg=TINT, bd=0, highlightthickness=1, highlightbackground=TLINE)
        self.inner = tk.Frame(self, bg=TINT)
        self.inner.pack(fill="x", padx=14, pady=12)

    def _clear(self):
        for w in self.inner.winfo_children():
            w.destroy()

    def _sep(self):
        tk.Frame(self.inner, bg=TLINE, height=1).pack(fill="x", pady=6)

    def error(self, msg):
        self._clear()
        tk.Label(self.inner, text=msg, bg=TINT, fg=RED, font=F(10), wraplength=330, justify="left").pack(anchor="w")

    def show(self, head, big, rows, foot=None):
        self._clear()
        top = tk.Frame(self.inner, bg=TINT)
        top.pack(fill="x")
        tk.Label(top, text=big, bg=TINT, fg=INK, font=F(15, True)).pack(side="right", anchor="n")
        tk.Label(top, text=head, bg=TINT, fg=MUTED, font=F(9), wraplength=230, justify="left",
                 anchor="w").pack(side="left", anchor="n")
        if rows:
            self._sep()
        for name, val, sub in rows:
            r = tk.Frame(self.inner, bg=TINT)
            r.pack(fill="x", pady=4)
            tk.Label(r, text=name, bg=TINT, fg=INK, font=F(10, True)).pack(side="left", anchor="n")
            right = tk.Frame(r, bg=TINT)
            right.pack(side="right")
            tk.Label(right, text=val, bg=TINT, fg=INK, font=F(13, True)).pack(anchor="e")
            if sub:
                tk.Label(right, text=sub, bg=TINT, fg=MUTED, font=F(8)).pack(anchor="e")
        if foot:
            self._sep()
            r = tk.Frame(self.inner, bg=TINT)
            r.pack(fill="x")
            tk.Label(r, text=foot[0], bg=TINT, fg=INK, font=F(10, True)).pack(side="left")
            tk.Label(r, text=foot[1], bg=TINT, fg=ACC, font=F(14, True)).pack(side="right")


def cells(parent, captions, size=16):
    """A row of big numbers with small captions. Returns the number labels."""
    bg = parent.cget("bg")
    row = tk.Frame(parent, bg=bg)
    row.pack(fill="x")
    labs = []
    for i, c in enumerate(captions):
        row.columnconfigure(i, weight=1, uniform="cells")
        cell = tk.Frame(row, bg=bg)
        cell.grid(row=0, column=i, sticky="w")
        v = tk.Label(cell, text="-", bg=bg, fg=INK, font=F(size, True))
        v.pack(anchor="w")
        tk.Label(cell, text=c.upper(), bg=bg, fg=MUTED, font=F(7)).pack(anchor="w")
        labs.append(v)
    return labs


# ---------------------------------------------------------------- a live-calculating form
class LiveTool(tk.Frame):
    """Form + result card + 'Add to cost list'. Recalculates on every keystroke.
    fields = [(key, label, default, kind)]  kind: None = number, 'text', or a list for a drop-down."""

    def __init__(self, app, parent, fields, compute, pre=None):
        super().__init__(parent, bg=BG)
        self.app, self.fields, self.compute = app, fields, compute
        self.vars, self.extra, self.last = {}, {}, None
        box = card(self)
        box.pack(fill="x", pady=(0, 10))
        inner = tk.Frame(box, bg=SURF)
        inner.pack(fill="x", padx=12, pady=12)
        if pre:
            pre(self, inner)
        grid = tk.Frame(inner, bg=SURF)
        grid.pack(fill="x")
        for c in range(3):
            grid.columnconfigure(c, weight=1, uniform="f")
        row = col = 0
        for key, label, default, kind in fields:
            var = tk.StringVar(value=str(default))
            self.vars[key] = var
            f = Field(grid, label, var, kind if isinstance(kind, list) else None)
            if kind == "text":
                if col:
                    row, col = row + 1, 0
                f.grid(row=row, column=0, columnspan=3, sticky="ew", padx=3, pady=4)
                row += 1
            else:
                f.grid(row=row, column=col, sticky="ew", padx=3, pady=4)
                col += 1
                if col == 3:
                    row, col = row + 1, 0
            var.trace_add("write", lambda *a: self.recalc())
        self.result = ResultCard(self)
        self.result.pack(fill="x", pady=(0, 10))
        button(self, "Add to cost list", self.add, primary=True).pack(fill="x")
        self.recalc()

    def values(self):
        p = {}
        for key, label, default, kind in self.fields:
            s = self.vars[key].get().strip()
            if kind == "text" or isinstance(kind, list):
                p[key] = s
            else:
                try:
                    p[key] = float(s.replace(",", ""))
                except ValueError:
                    raise ValueError("'%s' must be a number" % label)
        p.update(self.extra)
        return p

    def recalc(self):
        try:
            out = self.compute(self.values(), self.app.rates)
        except (ValueError, KeyError, ZeroDivisionError) as e:
            self.last = None
            self.result.error(str(e) if isinstance(e, ValueError) and str(e) else "Check the numbers you typed.")
            return
        self.last = out
        self.result.show(out["head"], out["big"], out["rows"], out.get("foot"))

    def add(self):
        if self.last:
            self.app.add_boq(self.last["desc"], self.last["items"])
            self.app.toast("Added to the cost list")


# ---------------------------------------------------------------- quantity formulas
CONC_KEYS = {k.split()[0]: k for k in MIXES}


def compute_concrete(p, rates):
    key = CONC_KEYS[p["mix"]]
    if p["vol"] > 0:
        vol, how = p["vol"], "direct volume"
    else:
        vol = p["L"] * p["B"] * p["H"] * p["nos"]
        how = "%s × %s × %s m × %s" % (fnum(p["L"]), fnum(p["B"]), fnum(p["H"]), fnum(p["nos"]))
    m = concrete_materials(vol, MIXES[key], p["wc"], p["wast"], 1.54)
    items = mat_items(m)
    ratio = key[key.index("(") + 1:-1]
    return {"desc": p["desc"], "items": items, "head": "%s, %s\nMix %s (%s)" % (p["desc"], how, p["mix"], ratio),
            "big": "%s m³" % fnum(vol, 3), "rows": mat_rows(m),
            "foot": ("Material cost", money(cost_of(items, rates)))}


def compute_masonry(p, rates):
    b = brick_masonry(p["L"], p["H"], p["thick"], p["open"], (230, 110, 55), 10,
                      MORTAR_RATIOS[p["ratio"]], 5, 0.55, 1.27, 10)
    pa = b["net_area_m2"] * p["faces"]
    pl = plaster_materials(pa, p["pthick"], MORTAR_RATIOS[p["pratio"]], 0.55, 10)
    tot = add_materials(b, pl)
    items = [("Brick", b["bricks"])] + mat_items(tot)
    rows = [("Bricks", "%d nos" % b["bricks"], "incl. 5%% wastage · about %d per m³" % round(b["bricks_per_m3"])),
            ("Plaster area", "%s m²" % fnum(pa, 2), "%s faces, %s mm" % (fnum(p["faces"]), fnum(p["pthick"])))] + mat_rows(tot)
    return {"desc": p["desc"], "items": items,
            "head": "%s\nNet wall %s m², brick mortar %s" % (p["desc"], fnum(b["net_area_m2"], 2), p["ratio"]),
            "big": "%s m³" % fnum(b["volume_m3"], 3), "rows": rows,
            "foot": ("Material cost", money(cost_of(items, rates)))}


def compute_tiles(p, rates):
    area = p["L"] * p["B"] * p["nos"]
    r = tile_flooring(area, p["tl"], p["tw"], p["wast"], p["bed"], MORTAR_RATIOS[p["ratio"]])
    items = [("Tile", r["tiles"])] + mat_items(r)
    rows = [("Tiles", "%d nos" % r["tiles"], "%s × %s mm, %s%% wastage" % (fnum(p["tl"]), fnum(p["tw"]), fnum(p["wast"]))),
            ("Bedding mortar", "%s m³" % fnum(r["bed_volume_m3"], 3), "%s mm thick" % fnum(p["bed"]))] + mat_rows(r)
    return {"desc": p["desc"], "items": items, "head": "%s\n%s ft²" % (p["desc"], fnum(area / SQFT_M2, 1)),
            "big": "%s m²" % fnum(area, 2), "rows": rows, "foot": ("Material cost", money(cost_of(items, rates)))}


def compute_earth(p, rates):
    r = excavation(p["L"], p["B"], p["D"], p["work"], p["slope"], int(p["nos"]), p["swell"], p["tip"], p["struct"])
    items = [("Earth excavation", r["vol_m3"])]
    rows = [("Per pit", "%s m³" % fnum(r["vol_each_m3"], 2), "top %s × %s m" % (fnum(r["top_L"], 2), fnum(r["top_B"], 2))),
            ("Loose soil", "%s m³" % fnum(r["loose_m3"], 2), "about %d tipper trips" % r["trips"]),
            ("Backfill", "%s m³" % fnum(r["backfill_m3"], 2), None)]
    return {"desc": p["desc"], "items": items, "head": "%s\nExcavation in place" % p["desc"],
            "big": "%s m³" % fnum(r["vol_m3"], 2), "rows": rows,
            "foot": ("Excavation cost", money(cost_of(items, rates)))}


def conc_pre(tool, inner):
    tool.extra["mix"] = "M20"
    tk.Label(inner, text="Concrete mix", bg=SURF, fg=MUTED, font=F(8)).pack(anchor="w")
    ChipBar(inner, list(CONC_KEYS), lambda o: (tool.extra.__setitem__("mix", o), tool.recalc()),
            selected="M20", cols=6).pack(fill="x", pady=(0, 8))


RATIOS = list(MORTAR_RATIOS)
CONC_FIELDS = [("desc", "Work description", "Column concrete", "text"), ("vol", "Direct m³ (0 = sizes)", 0, None),
               ("L", "Length (m)", 3, None), ("B", "Width (m)", 0.3, None), ("H", "Depth (m)", 0.3, None),
               ("nos", "Members", 1, None), ("wast", "Wastage %", 5, None), ("wc", "Water / cement", 0.5, None)]
MAS_FIELDS = [("desc", "Work description", "Ground floor walls", "text"), ("L", "Wall length (m)", 10, None),
              ("H", "Wall height (m)", 3, None), ("thick", "Thickness (mm)", 230, None),
              ("open", "Openings (m²)", 4, None), ("ratio", "Brick mortar", "1:4", RATIOS),
              ("faces", "Plaster faces", 2, None), ("pthick", "Plaster (mm)", 12, None),
              ("pratio", "Plaster mortar", "1:4", RATIOS)]
TIL_FIELDS = [("desc", "Work description", "Living room tiles", "text"), ("L", "Room length (m)", 4.5, None),
              ("B", "Room width (m)", 3.6, None), ("nos", "Rooms", 1, None), ("tl", "Tile length (mm)", 600, None),
              ("tw", "Tile width (mm)", 600, None), ("wast", "Wastage %", 10, None),
              ("bed", "Bedding (mm)", 25, None), ("ratio", "Bed mortar", "1:4", RATIOS)]
EAR_FIELDS = [("desc", "Work description", "Footing pits", "text"), ("L", "Length (m)", 1.5, None),
              ("B", "Width (m)", 1.5, None), ("D", "Depth (m)", 1.5, None), ("work", "Working space (m)", 0.15, None),
              ("slope", "Side slope", 0, None), ("nos", "Pits", 12, None), ("swell", "Swell %", 25, None),
              ("tip", "Tipper (m³)", 3.5, None), ("struct", "Structure (m³)", 0, None)]

# ---------------------------------------------------------------- bar bending forms (all sizes in mm)
HOOK = [("hook_f", "Hook (× dia)", 10, None), ("hook_min", "Hook min (mm)", 75, None)]
BBS_SPECS = {
    "Beam": (bbs_beam, [("name", "Member name", "B1", "text"), ("members", "Number of beams", 1, None),
                        ("clear", "Clear span (mm)", 3000, None), ("b", "Width (mm)", 230, None),
                        ("D", "Depth (mm)", 300, None), ("col", "Support width (mm)", 230, None),
                        ("cover", "Cover (mm)", 25, None), ("bot_d", "Bottom dia (mm)", 16, None),
                        ("bot_n", "Bottom bars", 3, None), ("top_d", "Top dia (mm)", 12, None),
                        ("top_n", "Top bars", 2, None), ("ext_d", "Extra top dia", 12, None),
                        ("ext_n", "Extra bars / support", 2, None), ("ext_frac", "Extra length × span", 0.3, None),
                        ("leg_f", "End leg (× dia)", 12, None), ("st_d", "Stirrup dia (mm)", 8, None),
                        ("st_end", "Stirrup @ ends", 100, None), ("st_mid", "Stirrup @ middle", 150, None),
                        ("zone_f", "End zone (× depth)", 2, None)] + HOOK),
    "Column": (bbs_column, [("name", "Member name", "C1", "text"), ("members", "Number of columns", 4, None),
                            ("b", "Width (mm)", 230, None), ("D", "Depth (mm)", 300, None),
                            ("H", "Storey height (mm)", 3000, None), ("storeys", "Storeys", 1, None),
                            ("cover", "Cover (mm)", 40, None), ("c_d", "Corner dia (mm)", 16, None),
                            ("c_n", "Corner bars", 4, None), ("m_d", "Other dia (mm)", 12, None),
                            ("m_n", "Other bars", 4, None), ("lap_f", "Lap (× dia)", 50, None),
                            ("fdepth", "Footing depth (mm)", 450, None), ("fcover", "Footing cover (mm)", 50, None),
                            ("leg", "L-bend leg (mm)", 300, None), ("tie_d", "Tie dia (mm)", 8, None),
                            ("s_end", "Tie @ ends", 100, None), ("s_mid", "Tie @ middle", 150, None),
                            ("x_n", "Cross ties", 0, None)] + HOOK),
    "Slab": (bbs_slab, [("name", "Member name", "S1", "text"), ("members", "Number of slabs", 1, None),
                        ("lx", "Short span (mm)", 3000, None), ("ly", "Long span (mm)", 4000, None),
                        ("sup", "Support width (mm)", 230, None), ("t", "Thickness (mm)", 125, None),
                        ("cover", "Cover (mm)", 20, None), ("d1", "Short dia (mm)", 10, None),
                        ("s1", "Short spacing", 150, None), ("crank", "Crank alternate?", "Yes", ["Yes", "No"]),
                        ("d2", "Long dia (mm)", 8, None), ("s2", "Long spacing", 200, None),
                        ("top_d", "Top dia (0 = none)", 8, None), ("top_s", "Top spacing", 150, None),
                        ("top_long", "Continuous long edges", 2, None), ("top_short", "Continuous short edges", 0, None),
                        ("ext_frac", "Top extent × span", 0.3, None)]),
    "Footing": (bbs_footing, [("name", "Member name", "F1", "text"), ("members", "Number of footings", 4, None),
                              ("Lf", "Length (mm)", 1500, None), ("Bf", "Width (mm)", 1500, None),
                              ("depth", "Thickness (mm)", 300, None), ("cover", "Cover (mm)", 50, None),
                              ("dx", "Dia along length", 12, None), ("sx", "Spacing", 150, None),
                              ("dy", "Dia along width", 12, None), ("sy", "Spacing", 150, None)]),
}
BBS_SUMMARY = {
    "Beam": [("Clear span", "{clear} mm"), ("Size", "{b} × {D} mm"), ("Bottom bars", "{bot_n} – {bot_d} mm"),
             ("Top bars", "{top_n} – {top_d} mm"), ("Stirrups", "{st_d} mm @ {st_end} / {st_mid}"), ("Clear cover", "{cover} mm")],
    "Column": [("Size", "{b} × {D} mm"), ("Storey height", "{H} mm"), ("Corner bars", "{c_n} – {c_d} mm"),
               ("Other bars", "{m_n} – {m_d} mm"), ("Ties", "{tie_d} mm @ {s_end} / {s_mid}"), ("Storeys", "{storeys}")],
    "Slab": [("Spans", "{lx} × {ly} mm"), ("Thickness", "{t} mm"), ("Short bars", "{d1} mm @ {s1}"),
             ("Long bars", "{d2} mm @ {s2}"), ("Top bars", "{top_d} mm @ {top_s}"), ("Clear cover", "{cover} mm")],
    "Footing": [("Size", "{Lf} × {Bf} mm"), ("Thickness", "{depth} mm"), ("Along length", "{dx} mm @ {sx}"),
                ("Along width", "{dy} mm @ {sy}"), ("Clear cover", "{cover} mm"), ("Footings", "{members}")],
}
PROFILES = {"Nepal · hook 10d, min 75 mm": (10, 75), "India · hook 6d, min 65 mm": (6, 65)}


class _Fmt(dict):
    def __missing__(self, key):
        return "?"


CAT_LABELS = {"Length": "Length", "Area": "Area", "Volume": "Volume", "Weight": "Weight / Mass",
              "Force": "Force", "Stress": "Stress / Pressure", "Unit wt": "Unit weight"}
TITLES = {"Convert": ("Nepal Civil Toolkit", "Unit converter"),
          "Quantity": ("Quantity estimate", "Cement, sand, aggregate and water"),
          "Bars": ("Bar bending schedule", "NBC 105 and IS 456 detailing"),
          "Cost": ("Cost estimate", "Materials from the items you added")}
NAV = [("Convert", "⇄"), ("Quantity", "▣"), ("Bars", "☰"), ("Cost", "₨")]


# ---------------------------------------------------------------- the app
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Nepal Civil Toolkit")
        self.geometry("430x860")
        self.minsize(380, 620)
        self.configure(bg=BG)
        self.rates = dict(DEFAULT_RATES)
        self._load_rates()
        self.boq, self._aid = [], 0
        self.bbs_rows, self.bbs_groups, self._gid = [], [], 0
        self.current = "Convert"
        self._style()

        head = tk.Frame(self, bg=BG)
        head.pack(side="top", fill="x", padx=16, pady=(14, 8))
        self.title_var, self.sub_var = tk.StringVar(), tk.StringVar()
        tk.Label(head, textvariable=self.title_var, bg=BG, fg=INK, font=F(16, True), anchor="w").pack(anchor="w")
        tk.Label(head, textvariable=self.sub_var, bg=BG, fg=MUTED, font=F(9), anchor="w").pack(anchor="w")

        navwrap = tk.Frame(self, bg=SURF)
        navwrap.pack(side="bottom", fill="x")
        tk.Frame(navwrap, bg=LINE, height=1).pack(fill="x")
        nav = tk.Frame(navwrap, bg=SURF)
        nav.pack(fill="x")
        self.nav_btns = {}
        for i, (name, icon) in enumerate(NAV):
            nav.columnconfigure(i, weight=1, uniform="nav")
            cell = tk.Frame(nav, bg=SURF)
            cell.grid(row=0, column=i, sticky="nsew")
            bar = tk.Frame(cell, bg=SURF, height=3)
            bar.pack(fill="x")
            b = tk.Button(cell, text=icon + "\n" + name, command=lambda n=name: self.show(n), relief="flat",
                          bd=0, bg=SURF, activebackground=SURF, font=F(9), cursor="hand2", pady=6)
            b.pack(fill="both", expand=True)
            self.nav_btns[name] = (bar, b)

        self.container = tk.Frame(self, bg=BG)
        self.container.pack(fill="both", expand=True)
        self.screens = {}
        for name, builder in (("Convert", self.build_convert), ("Quantity", self.build_quantity),
                              ("Bars", self.build_bars), ("Cost", self.build_cost)):
            sf = ScrollFrame(self.container)
            self.screens[name] = sf
            pad = tk.Frame(sf.body, bg=BG)
            pad.pack(fill="x", padx=14, pady=(0, 14))
            builder(pad)
        self.bind_all("<MouseWheel>", self._wheel)
        self.refresh_cost()
        self.show("Convert")

    # -------------------------------------------------- plumbing
    def _style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("TCombobox", fieldbackground=FIELD, background=FIELD, bordercolor=LINE,
                     lightcolor=LINE, darkcolor=LINE, arrowcolor=INK, padding=4)
        st.map("TCombobox", fieldbackground=[("readonly", FIELD)], selectbackground=[("readonly", FIELD)],
               selectforeground=[("readonly", INK)])

    def _wheel(self, e):
        sf = self.screens.get(self.current)
        if sf:
            sf.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def show(self, name):
        self.current = name
        for n, sf in self.screens.items():
            sf.pack_forget()
        sf = self.screens[name]
        sf.pack(fill="both", expand=True)
        sf.canvas.yview_moveto(0)
        t, s = TITLES[name]
        self.title_var.set(t)
        self.sub_var.set(s)
        for n, (bar, b) in self.nav_btns.items():
            on = n == name
            bar.configure(bg=ACC if on else SURF)
            b.configure(fg=ACC if on else MUTED, font=F(9, on))

    def toast(self, msg):
        self.sub_var.set(msg)
        name = self.current
        self.after(2500, lambda: self.sub_var.set(TITLES[name][1]) if self.current == name else None)

    def copy_text(self, text, what):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.toast("%s copied. Paste it into Excel." % what)

    def _load_rates(self):
        try:
            with open(RATES_FILE) as fh:
                self.rates.update(json.load(fh))
        except (OSError, ValueError):
            pass

    def add_boq(self, source, items):
        self._aid += 1
        for material, qty in items:
            if qty and qty > 0:
                self.boq.append({"aid": self._aid, "source": source, "material": material,
                                 "unit": MATERIAL_UNITS[material], "qty": float(qty)})
        self.refresh_cost()

    # ===================================================== CONVERT
    def build_convert(self, body):
        self.cv_chip = ChipBar(body, list(CAT_LABELS), self._cv_cat, selected="Area", cols=4)
        self.cv_chip.pack(fill="x", pady=(0, 8))
        box = card(body)
        box.pack(fill="x", pady=(0, 10))
        inner = tk.Frame(box, bg=SURF)
        inner.pack(fill="x", padx=12, pady=12)
        self.cv_val, self.cv_from, self.cv_to = tk.StringVar(value="1.5"), tk.StringVar(), tk.StringVar()
        Field(inner, "Value", self.cv_val, big=True).pack(fill="x")
        row = tk.Frame(inner, bg=SURF)
        row.pack(fill="x", pady=(8, 0))
        row.columnconfigure(0, weight=1, uniform="u")
        row.columnconfigure(2, weight=1, uniform="u")
        ff = Field(row, "From", self.cv_from, values=[])
        ff.grid(row=0, column=0, sticky="ew")
        button(row, "⇄", self._cv_swap, small=True).grid(row=0, column=1, padx=6, sticky="s")
        tf = Field(row, "To", self.cv_to, values=[])
        tf.grid(row=0, column=2, sticky="ew")
        self.cv_from_w, self.cv_to_w = ff.widget, tf.widget

        res = card(body, tint=True)
        res.pack(fill="x", pady=(0, 10))
        ri = tk.Frame(res, bg=TINT)
        ri.pack(fill="x", padx=14, pady=12)
        self.cv_l1 = tk.Label(ri, text="", bg=TINT, fg=MUTED, font=F(9), anchor="w")
        self.cv_l1.pack(anchor="w")
        self.cv_big = tk.Label(ri, text="", bg=TINT, fg=INK, font=F(22, True), anchor="w")
        self.cv_big.pack(anchor="w")
        self.cv_sub = tk.Label(ri, text="", bg=TINT, fg=MUTED, font=F(9), anchor="w", wraplength=340, justify="left")
        self.cv_sub.pack(anchor="w")

        land = card(body)
        land.pack(fill="x", pady=(0, 10))
        li = tk.Frame(land, bg=SURF)
        li.pack(fill="x", padx=14, pady=12)
        tk.Label(li, text="Land units", bg=SURF, fg=INK, font=F(11, True)).pack(anchor="w")
        tk.Label(li, text="Hill system", bg=SURF, fg=MUTED, font=F(8)).pack(anchor="w", pady=(8, 0))
        self.cv_hill = cells(li, ["Ropani", "Aana", "Paisa", "Dam"], 18)
        tk.Frame(li, bg=LINE, height=1).pack(fill="x", pady=8)
        tk.Label(li, text="Terai system", bg=SURF, fg=MUTED, font=F(8)).pack(anchor="w")
        self.cv_terai = cells(li, ["Bigha", "Kattha", "Dhur"], 18)
        self.cv_note = tk.Label(li, text="", bg=SURF, fg=MUTED, font=F(8))
        self.cv_note.pack(anchor="w", pady=(6, 0))

        fi = card(body)
        fi.pack(fill="x", pady=(0, 10))
        fii = tk.Frame(fi, bg=SURF)
        fii.pack(fill="x", padx=14, pady=12)
        tk.Label(fii, text="Feet and inches", bg=SURF, fg=INK, font=F(11, True)).pack(anchor="w")
        self.fi_val = tk.StringVar(value="12'6\"")
        Field(fii, "Type 12'6\", 12-6 or 12.5", self.fi_val).pack(fill="x", pady=(6, 8))
        self.fi_err = tk.Label(fii, text="", bg=SURF, fg=RED, font=F(8))
        self.fi_err.pack(anchor="w")
        self.fi_cells = cells(fii, ["ft", "m", "cm", "mm"], 14)

        pl = card(body)
        pl.pack(fill="x", pady=(0, 10))
        pli = tk.Frame(pl, bg=SURF)
        pli.pack(fill="x", padx=14, pady=12)
        tk.Label(pli, text="Plot calculator", bg=SURF, fg=INK, font=F(11, True)).pack(anchor="w")
        g = tk.Frame(pli, bg=SURF)
        g.pack(fill="x", pady=(6, 6))
        for c in range(3):
            g.columnconfigure(c, weight=1, uniform="p")
        self.pl_l, self.pl_w, self.pl_u = tk.StringVar(value="50'"), tk.StringVar(value="30'"), tk.StringVar(value="feet / feet-inch")
        Field(g, "Length", self.pl_l).grid(row=0, column=0, sticky="ew", padx=3)
        Field(g, "Width", self.pl_w).grid(row=0, column=1, sticky="ew", padx=3)
        Field(g, "Entered in", self.pl_u, values=["feet / feet-inch", "metres"]).grid(row=0, column=2, sticky="ew", padx=3)
        self.pl_res = tk.Label(pli, text="", bg=SURF, fg=INK, font=F(10), justify="left", anchor="w")
        self.pl_res.pack(anchor="w")

        tk.Label(body, text="Designed by Roshan Pokhrel", bg=BG, fg=MUTED, font=F(8)).pack(pady=(4, 0))

        for v in (self.cv_val, self.cv_from, self.cv_to):
            v.trace_add("write", lambda *a: self.cv_update())
        self.fi_val.trace_add("write", lambda *a: self.fi_update())
        for v in (self.pl_l, self.pl_w, self.pl_u):
            v.trace_add("write", lambda *a: self.pl_update())
        self._cv_cat("Area")
        self.fi_update()
        self.pl_update()

    def _cv_cat(self, label):
        cat = CAT_LABELS[label]
        units = list(UNIT_TABLE[cat])
        self.cv_from_w.configure(values=units)
        self.cv_to_w.configure(values=units)
        a, b = ("ropani", "ft²") if cat == "Area" else DEFAULT_PAIR[cat]
        self.cv_from.set(a)
        self.cv_to.set(b)
        self.cv_update()

    def _cv_swap(self):
        a, b = self.cv_from.get(), self.cv_to.get()
        self.cv_from.set(b)
        self.cv_to.set(a)

    def cv_update(self):
        cat = CAT_LABELS[self.cv_chip.value]
        fr, to = self.cv_from.get(), self.cv_to.get()
        if fr not in UNIT_TABLE[cat] or to not in UNIT_TABLE[cat]:
            return
        try:
            v = float(self.cv_val.get().replace(",", ""))
        except ValueError:
            self.cv_l1.config(text="Type a number in the Value box")
            self.cv_big.config(text="")
            self.cv_sub.config(text="")
            return
        self.cv_l1.config(text="%s %s equals" % (fnum(v), fr))
        self.cv_big.config(text="%s %s" % (nice(convert(v, cat, fr, to)), to))
        others = ["m²", "hectare", "acre"] if cat == "Area" else [u for u in UNIT_TABLE[cat] if u not in (fr, to)][:3]
        self.cv_sub.config(text=" · ".join("%s %s" % (nice(convert(v, cat, fr, u)), u) for u in others if u != fr))
        if cat == "Area":
            sqm = convert(v, cat, fr, "m²")
            for lab, val in zip(self.cv_hill, sqm_to_hill(sqm)):
                lab.config(text=fnum(val, 2))
            for lab, val in zip(self.cv_terai, sqm_to_terai(sqm)):
                lab.config(text=fnum(val, 2))
            self.cv_note.config(text="")
        else:
            for lab in self.cv_hill + self.cv_terai:
                lab.config(text="-")
            self.cv_note.config(text="Pick the Area type to see land units.")

    def fi_update(self):
        try:
            ft = parse_feet_inches(self.fi_val.get())
        except ValueError as e:
            self.fi_err.config(text=str(e))
            return
        self.fi_err.config(text="")
        m = ft * 0.3048
        for lab, val in zip(self.fi_cells, (fnum(ft, 3), fnum(m, 3), fnum(m * 100, 1), format(round(m * 1000), ","))):
            lab.config(text=val)

    def pl_update(self):
        try:
            if self.pl_u.get() == "metres":
                l, w = float(self.pl_l.get()) / 0.3048, float(self.pl_w.get()) / 0.3048
            else:
                l, w = parse_feet_inches(self.pl_l.get()), parse_feet_inches(self.pl_w.get())
        except ValueError as e:
            self.pl_res.config(text=str(e) if "Cannot read" in str(e) else "Type numbers for length and width")
            return
        sqft = l * w
        sqm = sqft * SQFT_M2
        r, a, p, d = sqm_to_hill(sqm)
        b, k, dh = sqm_to_terai(sqm)
        self.pl_res.config(text="%s ft²  ·  %s m²  ·  %s hectare\nHill: %d Ropani %d Aana %d Paisa %s Dam\nTerai: %d Bigha %d Kattha %s Dhur" % (
            fnum(sqft, 1), fnum(sqm, 2), fnum(sqm / 10000, 5), r, a, p, fnum(d, 2), b, k, fnum(dh, 2)))

    # ===================================================== QUANTITY
    def build_quantity(self, body):
        ChipBar(body, ["Concrete", "Brick & plaster", "Tiles", "Earthwork"], self._q_show,
                selected="Concrete", cols=4).pack(fill="x", pady=(0, 8))
        holder = tk.Frame(body, bg=BG)
        holder.pack(fill="x")
        self.q_tools = {
            "Concrete": LiveTool(self, holder, CONC_FIELDS, compute_concrete, pre=conc_pre),
            "Brick & plaster": LiveTool(self, holder, MAS_FIELDS, compute_masonry),
            "Tiles": LiveTool(self, holder, TIL_FIELDS, compute_tiles),
            "Earthwork": LiveTool(self, holder, EAR_FIELDS, compute_earth),
        }
        self._q_show("Concrete")

    def _q_show(self, name):
        for t in self.q_tools.values():
            t.pack_forget()
        self.q_tools[name].pack(fill="x")

    # ===================================================== BARS
    def build_bars(self, body):
        self.bbs_kind = "Beam"
        self.bbs_open = False
        self.bbs_vars, self.bbs_forms = {}, {}
        ChipBar(body, list(BBS_SPECS), self._bbs_kind, selected="Beam", cols=4).pack(fill="x", pady=(0, 8))

        box = card(body)
        box.pack(fill="x", pady=(0, 10))
        inner = tk.Frame(box, bg=SURF)
        inner.pack(fill="x", padx=14, pady=12)
        top = tk.Frame(inner, bg=SURF)
        top.pack(fill="x")
        self.bbs_title = tk.Label(top, text="", bg=SURF, fg=INK, font=F(11, True))
        self.bbs_title.pack(side="left")
        self.bbs_edit_btn = button(top, "Edit sizes", self._bbs_toggle, small=True)
        self.bbs_edit_btn.pack(side="right")
        self.bbs_sum_grid = tk.Frame(inner, bg=SURF)
        self.bbs_sum_grid.pack(fill="x", pady=(10, 4))
        for c in range(2):
            self.bbs_sum_grid.columnconfigure(c, weight=1, uniform="s")
        self.bbs_prof = tk.StringVar(value=list(PROFILES)[0])
        Field(inner, "Detailing defaults", self.bbs_prof, values=list(PROFILES)).pack(fill="x", pady=(6, 0))
        self.bbs_prof.trace_add("write", lambda *a: self._bbs_profile())
        self.bbs_form_area = tk.Frame(inner, bg=SURF)
        self.bbs_form_area.pack(fill="x")

        for kind, (fn, fields) in BBS_SPECS.items():
            fr = tk.Frame(self.bbs_form_area, bg=SURF)
            for c in range(3):
                fr.columnconfigure(c, weight=1, uniform="b")
            vars_ = {}
            row = col = 0
            for key, label, default, k in fields:
                var = tk.StringVar(value=str(default))
                vars_[key] = var
                f = Field(fr, label, var, k if isinstance(k, list) else None)
                if k == "text":
                    f.grid(row=row, column=0, columnspan=3, sticky="ew", padx=3, pady=4)
                    row += 1
                else:
                    f.grid(row=row, column=col, sticky="ew", padx=3, pady=4)
                    col += 1
                    if col == 3:
                        row, col = row + 1, 0
                var.trace_add("write", lambda *a: self._bbs_summary())
            self.bbs_vars[kind], self.bbs_forms[kind] = vars_, fr

        button(body, "Add to schedule", self.bbs_add, primary=True).pack(fill="x", pady=(0, 10))

        sch = card(body)
        sch.pack(fill="x", pady=(0, 10))
        self.bbs_list = tk.Frame(sch, bg=SURF)
        self.bbs_list.pack(fill="x", padx=14, pady=12)

        tot = card(body, tint=True)
        tot.pack(fill="x", pady=(0, 10))
        self.bbs_tot = tk.Frame(tot, bg=TINT)
        self.bbs_tot.pack(fill="x", padx=14, pady=12)

        row = tk.Frame(body, bg=BG)
        row.pack(fill="x")
        for c in range(2):
            row.columnconfigure(c, weight=1, uniform="r")
        button(row, "Copy schedule", self.bbs_copy).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        button(row, "Add steel to cost", self.bbs_to_cost, primary=True).grid(row=0, column=1, sticky="ew", padx=(4, 0))
        row2 = tk.Frame(body, bg=BG)
        row2.pack(fill="x", pady=(8, 0))
        for c in range(2):
            row2.columnconfigure(c, weight=1, uniform="r")
        button(row2, "Remove last member", self.bbs_undo, small=True).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        button(row2, "Clear schedule", self.bbs_clear, small=True).grid(row=0, column=1, sticky="ew", padx=(4, 0))
        self._bbs_summary()
        self.bbs_refresh()

    def _bbs_kind(self, kind):
        self.bbs_kind = kind
        self._bbs_summary()
        self._bbs_form_show()

    def _bbs_toggle(self):
        self.bbs_open = not self.bbs_open
        self.bbs_edit_btn.configure(text="Hide sizes" if self.bbs_open else "Edit sizes")
        self._bbs_form_show()

    def _bbs_form_show(self):
        for f in self.bbs_forms.values():
            f.pack_forget()
        if self.bbs_open:
            self.bbs_forms[self.bbs_kind].pack(fill="x", pady=(6, 0))

    def _bbs_profile(self):
        hf, hm = PROFILES[self.bbs_prof.get()]
        for vars_ in self.bbs_vars.values():
            if "hook_f" in vars_:
                vars_["hook_f"].set(str(hf))
                vars_["hook_min"].set(str(hm))

    def _bbs_summary(self):
        if not hasattr(self, "bbs_sum_grid"):
            return
        for w in self.bbs_sum_grid.winfo_children():
            w.destroy()
        kind = self.bbs_kind
        vals = _Fmt({k: v.get() for k, v in self.bbs_vars[kind].items()})
        self.bbs_title.config(text="%s %s · %s nos" % (kind, vals["name"], vals["members"]))
        for i, (cap, tmpl) in enumerate(BBS_SUMMARY[kind]):
            cell = tk.Frame(self.bbs_sum_grid, bg=SURF)
            cell.grid(row=i // 2, column=i % 2, sticky="w", pady=4)
            tk.Label(cell, text=cap.upper(), bg=SURF, fg=MUTED, font=F(7)).pack(anchor="w")
            tk.Label(cell, text=tmpl.format_map(vals), bg=SURF, fg=INK, font=F(10, True)).pack(anchor="w")

    def bbs_add(self):
        kind = self.bbs_kind
        fn, fields = BBS_SPECS[kind]
        p, name = {}, kind
        try:
            for key, label, default, k in fields:
                s = self.bbs_vars[kind][key].get().strip()
                if key == "name":
                    name = s or kind
                elif isinstance(k, list):
                    p[key] = 1 if s == "Yes" else 0
                else:
                    try:
                        p[key] = float(s.replace(",", ""))
                    except ValueError:
                        raise ValueError("'%s' must be a number" % label)
            self._gid += 1
            rows, vol = fn(p, self._gid, name)
        except (ValueError, KeyError, ZeroDivisionError) as e:
            self.toast(str(e) if str(e) else "Check the numbers you typed")
            return
        self.bbs_rows += rows
        self.bbs_groups.append({"gid": self._gid, "name": name, "kind": kind, "vol": vol})
        self.bbs_refresh()
        self.toast("Added %s %s to the schedule" % (kind.lower(), name))

    def bbs_refresh(self):
        for w in self.bbs_list.winfo_children():
            w.destroy()
        tk.Label(self.bbs_list, text="Schedule", bg=SURF, fg=INK, font=F(11, True)).pack(anchor="w")
        if not self.bbs_rows:
            tk.Label(self.bbs_list, text="Nothing yet. Press Add to schedule.", bg=SURF, fg=MUTED,
                     font=F(9)).pack(anchor="w", pady=(6, 0))
        for r in self.bbs_rows:
            tk.Frame(self.bbs_list, bg=LINE, height=1).pack(fill="x", pady=(8, 0))
            row = tk.Frame(self.bbs_list, bg=SURF)
            row.pack(fill="x", pady=(6, 0))
            tk.Label(row, text="%.2f kg" % r["weight"], bg=SURF, fg=INK, font=F(11, True)).pack(side="right")
            left = tk.Frame(row, bg=SURF)
            left.pack(side="left")
            tk.Label(left, text="%s · %s · %s" % (r["member"], r["mark"], r["desc"]), bg=SURF, fg=INK,
                     font=F(10, True), wraplength=250, justify="left", anchor="w").pack(anchor="w")
            tk.Label(left, text="%d nos × %d mm × %s mm" % (r["nos"], r["dia"], format(r["cl"], ",")), bg=SURF,
                     fg=MUTED, font=F(8)).pack(anchor="w")
        for w in self.bbs_tot.winfo_children():
            w.destroy()
        if not self.bbs_rows:
            tk.Label(self.bbs_tot, text="Totals appear here once you add a member.", bg=TINT, fg=MUTED,
                     font=F(9)).pack(anchor="w")
            return
        by, total, total_w = summarize_bbs(self.bbs_rows, 3.0)
        top = tk.Frame(self.bbs_tot, bg=TINT)
        top.pack(fill="x")
        left = tk.Frame(top, bg=TINT)
        left.pack(side="left")
        tk.Label(left, text="Total steel, with 3% wastage", bg=TINT, fg=MUTED, font=F(9)).pack(anchor="w")
        tk.Label(left, text="%s kg" % fnum(total_w, 1), bg=TINT, fg=INK, font=F(20, True)).pack(anchor="w")
        right = tk.Frame(top, bg=TINT)
        right.pack(side="right")
        tk.Label(right, text="Steel per m³", bg=TINT, fg=MUTED, font=F(9)).pack(anchor="e")
        vol = sum(g["vol"] for g in self.bbs_groups)
        tk.Label(right, text="%s kg" % (fnum(total / vol, 0) if vol > 0 else "-"), bg=TINT, fg=INK,
                 font=F(14, True)).pack(anchor="e")
        tk.Label(self.bbs_tot, text="12 m bars to buy: " + " · ".join(
            "%d mm × %d" % (d, by[d]["bars"]) for d in sorted(by)), bg=TINT, fg=MUTED, font=F(9),
            wraplength=340, justify="left").pack(anchor="w", pady=(6, 0))

    def bbs_undo(self):
        if self.bbs_groups:
            g = self.bbs_groups.pop()
            self.bbs_rows = [r for r in self.bbs_rows if r["gid"] != g["gid"]]
            self.bbs_refresh()

    def bbs_clear(self):
        self.bbs_rows, self.bbs_groups = [], []
        self.bbs_refresh()

    def bbs_copy(self):
        if not self.bbs_rows:
            return self.toast("Add a member first")
        lines = ["Member\tMark\tDescription\tDia mm\tNos\tCut length mm\tTotal m\tWeight kg"]
        for r in self.bbs_rows:
            lines.append("\t".join(str(x) for x in (r["member"], r["mark"], r["desc"], r["dia"], r["nos"], r["cl"],
                                                    fnum(r["total_m"], 2), fnum(r["weight"], 2))))
        self.copy_text("\n".join(lines), "Schedule")

    def bbs_to_cost(self):
        if not self.bbs_rows:
            return self.toast("Add a member first")
        self.add_boq("Reinforcement (bar bending)", [("Steel", summarize_bbs(self.bbs_rows, 3.0)[2])])
        self.toast("Steel added to the cost list")

    # ===================================================== COST
    def build_cost(self, body):
        self.cost_list = card(body)
        self.cost_list.pack(fill="x", pady=(0, 10))
        pc = card(body)
        pc.pack(fill="x", pady=(0, 10))
        g = tk.Frame(pc, bg=SURF)
        g.pack(fill="x", padx=12, pady=12)
        for c in range(3):
            g.columnconfigure(c, weight=1, uniform="pc")
        self.oh, self.ct, self.vat = tk.StringVar(value="0"), tk.StringVar(value="5"), tk.StringVar(value="0")
        for i, (lab, var) in enumerate((("Overhead %", self.oh), ("Contingency %", self.ct), ("VAT %", self.vat))):
            Field(g, lab, var).grid(row=0, column=i, sticky="ew", padx=3)
        self.cost_tot = card(body, tint=True)
        self.cost_tot.pack(fill="x", pady=(0, 10))
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x")
        for c in range(3):
            row.columnconfigure(c, weight=1, uniform="cb")
        button(row, "Copy cost sheet", self.cost_copy, primary=True).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        button(row, "Undo last add", self.cost_undo).grid(row=0, column=1, sticky="ew", padx=3)
        button(row, "Clear all", self.cost_clear).grid(row=0, column=2, sticky="ew", padx=(3, 0))

        self.rates_open = False
        self.rates_btn = button(body, "Material rates (Rs)  ▸", self._rates_toggle)
        self.rates_btn.pack(fill="x", pady=(10, 0))
        self.rates_box = card(body)
        rg = tk.Frame(self.rates_box, bg=SURF)
        rg.pack(fill="x", padx=12, pady=12)
        for c in range(2):
            rg.columnconfigure(c, weight=1, uniform="rt")
        tk.Label(rg, text="Placeholder prices. Replace them with today's local rates.", bg=SURF, fg=MUTED,
                 font=F(8)).grid(row=0, column=0, columnspan=2, sticky="w", padx=3, pady=(0, 4))
        self.rate_vars = {}
        for i, (m, unit) in enumerate(MATERIAL_UNITS.items()):
            var = tk.StringVar(value=fnum(self.rates.get(m, 0)))
            self.rate_vars[m] = var
            Field(rg, "%s (per %s)" % (m, unit), var).grid(row=1 + i // 2, column=i % 2, sticky="ew", padx=3, pady=4)
            var.trace_add("write", lambda *a, m=m: self._rate_edit(m))
        button(rg, "Save rates", self._rates_save, primary=True, small=True).grid(
            row=10, column=0, columnspan=2, sticky="ew", padx=3, pady=(6, 0))
        for v in (self.oh, self.ct, self.vat):
            v.trace_add("write", lambda *a: self.refresh_cost())

    def _rates_toggle(self):
        self.rates_open = not self.rates_open
        if self.rates_open:
            self.rates_box.pack(fill="x", pady=(6, 0))
        else:
            self.rates_box.pack_forget()
        self.rates_btn.configure(text="Material rates (Rs)  " + ("▾" if self.rates_open else "▸"))

    def _rate_edit(self, m):
        try:
            self.rates[m] = float(self.rate_vars[m].get())
        except ValueError:
            return
        self.refresh_cost()

    def _rates_save(self):
        try:
            with open(RATES_FILE, "w") as fh:
                json.dump(self.rates, fh, indent=2)
            self.toast("Rates saved")
        except OSError as e:
            self.toast("Could not save: %s" % e)

    def _pct(self, var):
        try:
            return float(var.get())
        except ValueError:
            return 0.0

    def refresh_cost(self):
        if not hasattr(self, "cost_tot"):
            return
        for w in self.cost_list.winfo_children():
            w.destroy()
        inner = tk.Frame(self.cost_list, bg=SURF)
        inner.pack(fill="x", padx=14, pady=12)
        tk.Label(inner, text="Materials", bg=SURF, fg=INK, font=F(11, True)).pack(anchor="w")
        agg = aggregate_boq(self.boq)
        s = cost_summary(agg, self.rates, self._pct(self.oh), self._pct(self.ct), self._pct(self.vat))
        self._cost = s
        if not s["lines"]:
            tk.Label(inner, text="Nothing added yet. Use Add to cost list on the Quantity and Bars screens.",
                     bg=SURF, fg=MUTED, font=F(9), wraplength=330, justify="left").pack(anchor="w", pady=(6, 0))
        for m, q, u, rate, amt in s["lines"]:
            tk.Frame(inner, bg=LINE, height=1).pack(fill="x", pady=(8, 0))
            row = tk.Frame(inner, bg=SURF)
            row.pack(fill="x", pady=(6, 0))
            tk.Label(row, text=format(round(amt), ","), bg=SURF, fg=INK, font=F(11, True)).pack(side="right")
            left = tk.Frame(row, bg=SURF)
            left.pack(side="left")
            tk.Label(left, text=m, bg=SURF, fg=INK, font=F(10, True)).pack(anchor="w")
            tk.Label(left, text="%s %s × Rs %s" % (fnum(q, 2), u, fnum(rate, 2)), bg=SURF, fg=MUTED,
                     font=F(8)).pack(anchor="w")
        for w in self.cost_tot.winfo_children():
            w.destroy()
        ti = tk.Frame(self.cost_tot, bg=TINT)
        ti.pack(fill="x", padx=14, pady=12)
        for lab, val in (("Material subtotal", s["subtotal"]), ("Overhead & profit", s["overhead"]),
                         ("Contingency", s["contingency"]), ("VAT", s["vat"])):
            r = tk.Frame(ti, bg=TINT)
            r.pack(fill="x", pady=2)
            tk.Label(r, text=lab, bg=TINT, fg=MUTED, font=F(9)).pack(side="left")
            tk.Label(r, text=money(val), bg=TINT, fg=INK, font=F(10, True)).pack(side="right")
        tk.Frame(ti, bg=TLINE, height=1).pack(fill="x", pady=6)
        r = tk.Frame(ti, bg=TINT)
        r.pack(fill="x")
        tk.Label(r, text="Total estimate", bg=TINT, fg=INK, font=F(10, True)).pack(side="left")
        tk.Label(r, text=money(s["total"]), bg=TINT, fg=ACC, font=F(18, True)).pack(side="right")
        tk.Label(ti, text="Labour, transport, formwork and finishes are not included.", bg=TINT, fg=MUTED,
                 font=F(8)).pack(anchor="w", pady=(4, 0))

    def cost_undo(self):
        if self.boq:
            last = max(e["aid"] for e in self.boq)
            self.boq = [e for e in self.boq if e["aid"] != last]
            self.refresh_cost()

    def cost_clear(self):
        self.boq = []
        self.refresh_cost()

    def cost_copy(self):
        s = self._cost
        if not s["lines"]:
            return self.toast("Nothing to copy yet")
        lines = ["Material\tQuantity\tUnit\tRate\tAmount"]
        lines += ["\t".join((m, fnum(q, 2), u, fnum(r, 2), str(round(a)))) for m, q, u, r, a in s["lines"]]
        lines += ["%s\t\t\t\t%d" % (k.title(), round(s[k])) for k in ("subtotal", "overhead", "contingency", "vat", "total")]
        self.copy_text("\n".join(lines), "Cost sheet")


if __name__ == "__main__":
    try:  # sharper text on Windows
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()
