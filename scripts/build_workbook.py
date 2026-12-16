"""Build models/hedonic_pricing_model.xlsx: the same model as the Python package, with
every coefficient estimated live by LINEST from the Comps sheet.

Run from the repository root, after scripts/run_model.py:  python scripts/build_workbook.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import hedonic as hp  # noqa: E402

FONT = "Arial"
BLUE, GREEN, BLACK, MUTED = "0000FF", "008000", "000000", "666666"
YELLOW = PatternFill("solid", fgColor="FFFF00")
HEAD = PatternFill("solid", fgColor="1F3864")
SUB = PatternFill("solid", fgColor="D9E1F2")
THIN = Side(style="thin", color="BFBFBF")
GBP = '£#,##0;(£#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
NUM4 = "0.0000"

# X columns in Comps, in order: (header label, key used by the Python model, level value)
XCOLS = [("ln(size)", "ln_size", None), ("New build", "new_build", None)]
for f, levels in hp.LEVELS.items():
    for lv in levels:
        XCOLS.append((str(lv), f"{f}_{str(lv).replace(' ', '')}", lv))
K = len(XCOLS)  # 17


def f(color=BLACK, bold=False, size=10, italic=False):
    return Font(name=FONT, color=color, bold=bold, size=size, italic=italic)


def put(ws, ref, value, font=None, fmt=None, fill=None):
    c = ws[ref] if isinstance(ref, str) else ws.cell(row=ref[0], column=ref[1])
    c.value = value
    c.font = font or f()
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    return c


def header(ws, row, labels, col=1, fill=HEAD, color="FFFFFF"):
    for i, lab in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=lab)
        c.font = Font(name=FONT, bold=True, color=color, size=10)
        c.fill = fill
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def title(ws, text, sub=None):
    put(ws, "A1", text, f(bold=True, size=14))
    if sub:
        put(ws, "A2", sub, f(MUTED, italic=True))


def name(wb, nm, ref):
    wb.defined_names[nm] = DefinedName(nm, attr_text=ref)


def widths(ws, w):
    for i, x in enumerate(w, start=1):
        ws.column_dimensions[L(i)].width = x


def build(out_path: Path) -> None:
    comps = pd.read_csv(ROOT / "data" / "comps_w6_w14.csv")
    scheme = hp.load_scheme(ROOT / "data" / "scheme_255_hammersmith_road_units.csv")
    S = json.loads((ROOT / "outputs" / "summary.json").read_text())
    coef_py = pd.read_csv(ROOT / "outputs" / "coefficients.csv", index_col=0)
    a = hp.Assumptions()
    wb = Workbook()

    # ---------------------------------------------------------------- Read Me
    ws = wb.active
    ws.title = "Read Me"
    title(ws, "Hedonic Pricing Model: 255 Hammersmith Road, W6",
          "Swansea FinTech Society. Coefficients estimated live by LINEST from 1,935 public W6/W14 flat sales.")
    lines = [
        ("What it does", "1. Comps: 1,935 open-market flat sales in W6 and W14, Jan 2022 to Oct 2026 (HM Land Registry"),
        ("", "    prices joined to EPC floor areas, floor levels and build eras). One row per sale."),
        ("", "2. Regression: LINEST estimates ln(price) from ln(size), new build, floor band, build era,"),
        ("", "    postcode sector and sale year. 17 effects plus a constant."),
        ("", "3. Unit Pricing: predicts each of the scheme's 137 flats as a new build in W6 7 in 2026."),
        ("", "4. Summary, Sensitivity and Diagnostics show the value, the risks and the out-of-sample tests."),
        ("", ""),
        ("Pricing formula", "Price = EXP(const + b_size x ln(size) + floor band + new build + era + sector + year)"),
        ("", "            x Smear x (1 + LevelAdj)"),
        ("", "Each effect is a log premium against the base category: mid floor, built 1930-2006, W6 7, 2022."),
        ("", ""),
        ("How to use", "Edit only blue cells on Inputs. Yellow cells are the key assumptions."),
        ("", "To add sales, insert rows inside the Comps table (rows 3 to 1937) so the LINEST ranges expand."),
        ("", ""),
        ("Colour code", "Blue text = input or pasted value. Black = formula. Green = link to another sheet."),
        ("", "Yellow fill = key assumption."),
        ("", ""),
        ("Estimated vs assumed", "Every effect on the Regression sheet is ESTIMATED from the sales. The only judgements are on"),
        ("", "Inputs: the scheme's sector, era, sale year and LevelAdj (for example an office-conversion discount)."),
        ("", ""),
        ("Python twin", "hedonic/ and scripts/ rebuild the dataset, reproduce every number here and add robust standard"),
        ("", "errors, 10-fold cross-validation and the coefficient-uncertainty range used on Sensitivity."),
    ]
    for i, (k, v) in enumerate(lines, start=4):
        put(ws, (i, 1), k, f(bold=True))
        put(ws, (i, 2), v)
    widths(ws, [22, 112])

    # ---------------------------------------------------------------- Inputs
    ws = wb.create_sheet("Inputs")
    title(ws, "Inputs and assumptions", "Single source of truth. Edit blue cells only.")
    header(ws, 4, ["Input", "Value", "Unit", "Source / note"])
    inputs = [
        ("SchemeSector", "Scheme postcode sector", a.sector, "", "@", True,
         "255 Hammersmith Road. Neighbouring Hammersmith Road addresses (200s) are W6 7 in the EPC register. "
         "Confirm against the planning file; W6 8 is tested on Sensitivity."),
        ("SchemeEra", "Scheme build era", a.era, "", "@", True,
         "Conversion completing after 2007, so a new dwelling on its EPC. Options: 2007plus, 1930to2006, pre1930."),
        ("SchemeNB", "Sold as new build (1 = yes)", a.new_build, "", "0", False, "First sales of the scheme."),
        ("SchemeYear", "Sale-year price level", a.year, "", "0", True,
         "2026 is the latest year in the data (sales to October 2026). Options: 2022 to 2026."),
        ("LevelAdj", "Level adjustment", a.level_adj, "%", PCT, True,
         "0% base. A judgement for anything the data cannot see, e.g. -5% to -10% if office conversions sell "
         "below purpose-built new blocks. Tested on Sensitivity."),
        ("NBBias", "Model overprice of 2007+ new builds (cross-validation)", S["cv_new_build_2007plus"]["mean_error"],
         "%", PCT, False, "From scripts/run_model.py: average out-of-sample error on 195 new-build sales in "
                          "post-2007 blocks. Used on Sensitivity only."),
        ("GroundLabel", "Floor number used for ground in schedule", 1, "floor no.", "0", False,
         "The schedule numbers floors 1-8. Floor 1 = ground band, floor 8 = top band, others = mid."),
        ("Rounding", "Price rounding (display only)", 5000, "£", GBP, False,
         "Valuers quote to the nearest £5,000. GDV uses unrounded prices."),
        ("AnchorPsf", "Cross-check: asking-price anchor", a.anchor_psf, "£ psf", GBP, False,
         "Earlier method, kept as a cross-check. W6 new-build one-bed asking evidence, 2026: 562 sq ft listed at "
         "£635,000 (PrimeLocation, 22/04/2026); Artisi, King Street W6, £1,115-£1,152 psf (Savills)."),
        ("AnchorSize", "Cross-check: anchor unit size", a.anchor_size_sqft, "sq ft", "#,##0", False,
         "Size of the 562 sq ft listing above, treated as a mid-floor flat."),
    ]
    for i, (nm, lab, val, unit, fmt, key, note) in enumerate(inputs, start=5):
        put(ws, (i, 1), lab)
        put(ws, (i, 2), val, f(BLUE), fmt, YELLOW if key else None)
        put(ws, (i, 3), unit, f(MUTED))
        c = put(ws, (i, 4), note, f(MUTED))
        c.alignment = Alignment(wrap_text=True, vertical="top")
        for cc in range(1, 4):
            ws.cell(row=i, column=cc).alignment = Alignment(vertical="top")
        ws.row_dimensions[i].height = 28
        name(wb, nm, f"Inputs!$B${i}")
    dv_s = DataValidation(type="list", formula1='"W6 0,W6 7,W6 8,W6 9,W14 0,W14 8,W14 9"', allow_blank=False)
    dv_e = DataValidation(type="list", formula1='"2007plus,1930to2006,pre1930"', allow_blank=False)
    dv_y = DataValidation(type="list", formula1='"2022,2023,2024,2025,2026"', allow_blank=False)
    for dv, ref in ((dv_s, "B5"), (dv_e, "B6"), (dv_y, "B8")):
        ws.add_data_validation(dv)
        dv.add(ref)
    widths(ws, [46, 12, 10, 100])

    # ---------------------------------------------------------------- Comps
    ws = wb.create_sheet("Comps")
    n = len(comps)
    r0, r1 = 3, 2 + n
    base_cols = ["Sector", "Sale month", "Price (£)", "Size (sq ft)", "Floor band", "Era", "New build", "Year",
                 "ln(price)"]
    groups = ([("Data (Land Registry + EPC)", 1, 7), ("Derived", 8, 9), ("Regression X block (LINEST)", 10, 9 + K),
               ("Fit", 10 + K, 13 + K)])
    for label, c1, c2 in groups:
        ws.merge_cells(start_row=1, start_column=c1, end_row=1, end_column=c2)
        put(ws, (1, c1), label, Font(name=FONT, bold=True, color="FFFFFF"), fill=HEAD)
        ws.cell(row=1, column=c1).alignment = Alignment(horizontal="center")
    header(ws, 2, base_cols + [x[0] for x in XCOLS] + ["Fitted ln(price)", "Fitted price (£)", "Residual", "£ psf"],
           fill=SUB, color="000000")
    # header row 2 values of the dummy columns are the level labels the IF formulas compare against
    for j, (_, key, lv) in enumerate(XCOLS):
        if lv is not None:
            ws.cell(row=2, column=10 + j, value=lv)
    xc = {key: 10 + j for j, (_, key, _) in enumerate(XCOLS)}
    first_x, last_x = L(10), L(9 + K)
    for i, row in enumerate(comps.itertuples(), start=r0):
        for col, val, fmt in [(1, row.sector, "@"), (2, row.sale_month, "@"), (3, row.price_gbp, GBP),
                              (4, row.size_sqft, "#,##0.0"), (5, row.floor_band, "@"), (6, row.era, "@"),
                              (7, row.new_build, "0")]:
            put(ws, (i, col), val, f(BLUE), fmt)
        put(ws, (i, 8), f"=VALUE(LEFT(B{i},4))", fmt="0")
        put(ws, (i, 9), f"=LN(C{i})", fmt=NUM4)
        put(ws, (i, xc["ln_size"]), f"=LN(D{i})", fmt=NUM4)
        put(ws, (i, xc["new_build"]), f"=G{i}", fmt="0")
        for fct, src in (("floor_band", "E"), ("era", "F"), ("sector", "A"), ("year", "H")):
            for lv in hp.LEVELS[fct]:
                col = xc[f"{fct}_{str(lv).replace(' ', '')}"]
                put(ws, (i, col), f"=IF(${src}{i}={L(col)}$2,1,0)", fmt="0")
        put(ws, (i, 10 + K), f"=b_const+SUMPRODUCT({first_x}{i}:{last_x}{i},CoefRow)", fmt=NUM4)
        put(ws, (i, 11 + K), f"=EXP({L(10 + K)}{i})*Smear", fmt=GBP)
        put(ws, (i, 12 + K), f"=I{i}-{L(10 + K)}{i}", fmt=NUM4)
        put(ws, (i, 13 + K), f"=C{i}/D{i}", fmt=GBP)
    put(ws, (r1 + 2, 1),
        "Source: HM Land Registry Price Paid Data (W6, W14 flats, standard sales, Jan 2022 to Oct 2026) joined by "
        "address to MHCLG EPC certificates. De-identified: no addresses, full postcodes or sale IDs. "
        "See data/README.md for the cleaning steps.", f(MUTED, italic=True))
    widths(ws, [8, 9, 11, 10, 9, 10, 8, 6, 9] + [8] * K + [11, 12, 9, 8])
    ws.freeze_panes = "B3"
    Y = f"Comps!$I${r0}:$I${r1}"
    X = f"Comps!${first_x}${r0}:${last_x}${r1}"

    # ---------------------------------------------------------------- Regression
    ws = wb.create_sheet("Regression")
    title(ws, "Hedonic regression (live LINEST on the Comps sheet)",
          "ln(price) = const + b_size x ln(size) + new build + floor band + era + sector + year. "
          "Base: mid floor, 1930-2006, W6 7, 2022.")
    put(ws, "A4", "LINEST output (columns in reverse order of the X block; last column is the constant)", f(bold=True))
    raw_labels = [x[0] for x in XCOLS][::-1] + ["Constant"]
    header(ws, 5, ["Row"] + raw_labels)
    for r, lab in enumerate(["Coefficient", "Std error", "R² | σ", "F | df", "SS reg | SS resid"], start=1):
        put(ws, (5 + r, 1), lab)
        for c in range(1, K + 2):
            if r >= 3 and c > 2:
                continue
            put(ws, (5 + r, 1 + c), f"=INDEX(LINEST({Y},{X},TRUE,TRUE),{r},{c})", fmt="0.000000")

    put(ws, "A13", "Coefficients", f(bold=True))
    header(ws, 14, ["Variable", "Coefficient", "Std error", "t-stat", "p-value", "Robust SE (HC1, Python)",
                    "Premium vs base", "Reads as"])
    table_rows = [("Constant", "const", K + 2)] + [(lab, key, K + 2 - (j + 1)) for j, (lab, key, _) in enumerate(XCOLS)]
    pretty = {"ln_size": "ln(size): size elasticity", "new_build": "New build (vs resale)"}
    for fct, levels in hp.LEVELS.items():
        b = hp.BASE[fct]
        for lv in levels:
            pretty[f"{fct}_{str(lv).replace(' ', '')}"] = {
                "floor_band": f"Floor: {lv} (vs {b})", "era": f"Built {lv} (vs {b})",
                "sector": f"Sector {lv} (vs {b})", "year": f"Year {lv} (vs {b})"}[fct]
    coef_cell = {}
    for i, (lab, key, raw_col) in enumerate(table_rows, start=15):
        col = L(raw_col)
        put(ws, (i, 1), pretty.get(key, lab))
        put(ws, (i, 2), f"={col}6", fmt="0.000000")
        put(ws, (i, 3), f"={col}7", fmt="0.000000")
        put(ws, (i, 4), f"=B{i}/C{i}", fmt="0.00")
        put(ws, (i, 5), f"=TDIST(ABS(D{i}),DFresid,2)", fmt="0.0000")
        c = put(ws, (i, 6), round(float(coef_py.loc[key, "se_robust_hc1"]), 6), f(BLUE), "0.000000")
        c.comment = Comment("Pasted from outputs/coefficients.csv (statsmodels HC1). Re-run "
                            "scripts/run_model.py after changing the comps.", "model")
        if key == "const":
            pass
        elif key == "ln_size":
            put(ws, (i, 8), f'="+10% size = "&TEXT(1.1^B{i}-1,"+0.0%")&" price"')
        else:
            put(ws, (i, 7), f"=EXP(B{i})-1", fmt='+0.0%;-0.0%;0.0%')
        coef_cell[key] = f"Regression!$B${i}"
    last_coef_row = 14 + len(table_rows)
    name(wb, "b_const", coef_cell["const"])
    name(wb, "b_size", coef_cell["ln_size"])
    name(wb, "b_nb", coef_cell["new_build"])

    # model fit
    fr = last_coef_row + 2
    put(ws, (fr, 1), "Model fit", f(bold=True))
    fit_rows = [("Observations (n)", f"=COUNT({Y})", "#,##0", "N"),
                ("Residual df", "=C9", "#,##0", "DFresid"),
                ("R²", "=B8", "0.000", None),
                ("Adjusted R²", f"=1-(1-C{fr + 3})*(C{fr + 1}-1)/C{fr + 2}", "0.000", None),
                ("σ, residual std error (log points)", "=C8", "0.0000", "Sigma"),
                ("F-statistic", "=B9", "0.0", None),
                ("Smearing factor, mean of EXP(residual)",
                 f"=SUMPRODUCT(EXP(Comps!${L(12 + K)}${r0}:${L(12 + K)}${r1}))/C{fr + 1}", "0.0000", "Smear")]
    for k, (lab, formula, fmt, nm) in enumerate(fit_rows, start=fr + 1):
        put(ws, (k, 1), lab)
        put(ws, (k, 3), formula, fmt=fmt)
        if nm:
            name(wb, nm, f"Regression!$C${k}")

    # coefficient row in X order (for SUMPRODUCT in Comps)
    cr = fr + len(fit_rows) + 3
    put(ws, (cr - 1, 1), "Coefficients in X-block order (used by Comps fitted values)", f(bold=True))
    for j, (lab, key, _) in enumerate(XCOLS):
        put(ws, (cr - 0, 2 + j), lab, f(MUTED))
        put(ws, (cr + 1, 2 + j), f"={coef_cell[key].split('!')[1]}", fmt="0.0000")
    name(wb, "CoefRow", f"Regression!${L(2)}${cr + 1}:${L(1 + K)}${cr + 1}")

    # lookup tables for pricing
    lr_ = cr + 4
    put(ws, (lr_, 1), "Lookup tables for pricing (base category = 0)", f(bold=True))
    col = 1
    for fct, title_ in (("floor_band", "Floor band"), ("era", "Era"), ("sector", "Sector"), ("year", "Year")):
        header(ws, lr_ + 1, [title_, "Coefficient"], col=col, fill=SUB, color="000000")
        levels = [hp.BASE[fct]] + hp.LEVELS[fct]
        for k, lv in enumerate(levels):
            rr = lr_ + 2 + k
            put(ws, (rr, col), lv, fmt="@" if fct != "year" else "0")
            if k == 0:
                put(ws, (rr, col + 1), 0, f(BLUE), "0.0000")
            else:
                key = f"{fct}_{str(lv).replace(' ', '')}"
                put(ws, (rr, col + 1), f"={coef_cell[key].split('!')[1]}", fmt="0.0000")
        rng_end = lr_ + 1 + len(levels)
        nm = {"floor_band": "Band", "era": "Era", "sector": "Sector", "year": "Year"}[fct]
        name(wb, f"{nm}Name", f"Regression!${L(col)}${lr_ + 2}:${L(col)}${rng_end}")
        name(wb, f"{nm}Coef", f"Regression!${L(col + 1)}${lr_ + 2}:${L(col + 1)}${rng_end}")
        col += 3
    sr = lr_ + 11
    put(ws, (sr, 1), "Scheme shift (new build + era + sector + year, from Inputs)", f(bold=True))
    put(ws, (sr, 3), "=b_nb*SchemeNB+INDEX(EraCoef,MATCH(SchemeEra,EraName,0))"
                     "+INDEX(SectorCoef,MATCH(SchemeSector,SectorName,0))+INDEX(YearCoef,MATCH(SchemeYear,YearName,0))",
        fmt="0.0000")
    name(wb, "SchemeShift", f"Regression!$C${sr}")
    put(ws, (sr + 2, 1), "Classic standard errors come from LINEST. Residual variance is not constant (Breusch-Pagan "
                         "p < 0.001), so read significance from the robust (HC1) column. Residuals are fat-tailed: treat "
                         "p-values as approximate.", f(MUTED, italic=True))
    widths(ws, [40] + [12] * (K + 1))

    # ---------------------------------------------------------------- Unit Pricing
    ws = wb.create_sheet("Unit Pricing")
    cols = ["Floor", "Unit", "Plan type", "Class (plan type)", "Class (schedule)", "Aspect", "Area (sq ft)",
            "Area (sqm)", "Floor band", "ln(size)", "Band effect", "Predicted ln(price)", "Price (£)",
            "Price, rounded (£)", "£ psf", "80% band low (£)", "80% band high (£)", "v1 flat price (£)",
            "Change vs v1 (£)"]
    header(ws, 1, cols)
    m_ = len(scheme)
    u1 = m_ + 1
    for i, row in enumerate(scheme.itertuples(), start=2):
        for col, val, fmt in [(1, row.floor, "0"), (2, row.unit, "0"), (3, row.plan_type, "@"),
                              (4, row.unit_class, "@"), (5, row.unit_class_schedule, "@"), (6, row.aspect, "@"),
                              (7, row.area_sqft, "#,##0"), (8, row.area_sqm, "0.0"), (18, row.v1_flat_price_gbp, GBP)]:
            put(ws, (i, col), val, f(BLUE), fmt)
        put(ws, (i, 9), f'=IF(A{i}=GroundLabel,"ground",IF(A{i}=MAX($A$2:$A${u1}),"top","mid"))', fmt="@")
        put(ws, (i, 10), f"=LN(G{i})", fmt=NUM4)
        put(ws, (i, 11), f"=INDEX(BandCoef,MATCH(I{i},BandName,0))", fmt=NUM4)
        put(ws, (i, 12), f"=b_const+b_size*J{i}+K{i}+SchemeShift", fmt=NUM4)
        put(ws, (i, 13), f"=EXP(L{i})*Smear*(1+LevelAdj)", fmt=GBP)
        put(ws, (i, 14), f"=ROUND(M{i}/Rounding,0)*Rounding", fmt=GBP)
        put(ws, (i, 15), f"=M{i}/G{i}", fmt=GBP)
        put(ws, (i, 16), f"=M{i}*EXP(-1.2816*Sigma)", fmt=GBP)
        put(ws, (i, 17), f"=M{i}*EXP(1.2816*Sigma)", fmt=GBP)
        put(ws, (i, 19), f"=M{i}-R{i}", fmt=GBP)
    tot = u1 + 1
    put(ws, (tot, 1), "Total", f(bold=True))
    for col, formula, fmt in [(7, f"=SUM(G2:G{u1})", "#,##0"), (13, f"=SUM(M2:M{u1})", GBP),
                              (14, f"=SUM(N2:N{u1})", GBP), (15, f"=M{tot}/G{tot}", GBP),
                              (18, f"=SUM(R2:R{u1})", GBP), (19, f"=SUM(S2:S{u1})", GBP)]:
        c = put(ws, (tot, col), formula, f(bold=True), fmt)
        c.border = Border(top=THIN)
    put(ws, (tot + 2, 1), "80% band = price x EXP(±1.2816 x σ): how far single sales scatter around the model. "
                          "It is a per-unit range; scheme-level uncertainty is on Sensitivity.", f(MUTED, italic=True))
    put(ws, (tot + 3, 1), "Class (plan type) matches the planning application (13 / 103 / 21). The schedule's own class "
                          "column disagrees for units 102, 109, 204, 304 and 404.", f(MUTED, italic=True))
    widths(ws, [6, 6, 9, 10, 10, 8, 9, 9, 9, 9, 9, 11, 12, 13, 8, 13, 13, 13, 13])
    ws.freeze_panes = "A2"
    U = lambda c: f"'Unit Pricing'!${c}$2:${c}${u1}"  # noqa: E731
    name(wb, "GDV", f"'Unit Pricing'!$M${tot}")

    # ---------------------------------------------------------------- Summary
    ws = wb.create_sheet("Summary")
    title(ws, "Valuation summary (live)")
    header(ws, 3, ["Class", "Units", "Avg area (sq ft)", "Min price (£)", "Avg price (£)", "Max price (£)",
                   "Avg £ psf", "GDV (£)"])
    for i, cls in enumerate(["1B1P", "1B2P", "2B3P"], start=4):
        put(ws, (i, 1), cls)
        for c, formula, fmt in [
            (2, f"=COUNTIF({U('D')},$A{i})", "0"),
            (3, f"=AVERAGEIF({U('D')},$A{i},{U('G')})", "#,##0"),
            (4, f"=_xlfn.MINIFS({U('M')},{U('D')},$A{i})", GBP),
            (5, f"=AVERAGEIF({U('D')},$A{i},{U('M')})", GBP),
            (6, f"=_xlfn.MAXIFS({U('M')},{U('D')},$A{i})", GBP),
            (7, f"=H{i}/SUMIF({U('D')},$A{i},{U('G')})", GBP),
            (8, f"=SUMIF({U('D')},$A{i},{U('M')})", GBP)]:
            put(ws, (i, c), formula, fmt=fmt)
    put(ws, (7, 1), "Total", f(bold=True))
    for c, formula, fmt in [(2, "=SUM(B4:B6)", "0"), (3, f"=SUM({U('G')})/B7", "#,##0"), (4, "=MIN(D4:D6)", GBP),
                            (5, "=H7/B7", GBP), (6, "=MAX(F4:F6)", GBP), (7, f"=H7/SUM({U('G')})", GBP),
                            (8, "=SUM(H4:H6)", GBP)]:
        cell = put(ws, (7, c), formula, f(bold=True), fmt)
        cell.border = Border(top=THIN)
    put(ws, "A9", "GDV comparison", f(bold=True))
    comp = [("Hedonic model GDV (this workbook)", "=H7", f(), GBP),
            ("Downside: office-conversion discount -10% (Sensitivity)", "=Sensitivity!E10", f(GREEN), GBP),
            ("v1 flat prices on the same unit list", f"='Unit Pricing'!R{tot}", f(GREEN), GBP),
            ("Hedonic vs v1", "=B10/B12-1", f(), PCT)]
    for i, (lab, val, ft, fmt) in enumerate(comp, start=10):
        put(ws, (i, 1), lab)
        put(ws, (i, 2), val, ft, fmt)
    put(ws, "A15", "Average price by floor (£)", f(bold=True))
    header(ws, 16, ["Floor", "Band", "Units", "Avg price (£)", "Avg £ psf", "1B1P avg (£)", "1B2P avg (£)",
                    "2B3P avg (£)"])
    for j, fl in enumerate(range(1, 9)):
        r = 17 + j
        put(ws, (r, 1), fl)
        cells = [(2, f'=INDEX({U("I")},MATCH(A{r},{U("A")},0))', "@"),
                 (3, f"=COUNTIF({U('A')},A{r})", "0"),
                 (4, f"=AVERAGEIF({U('A')},A{r},{U('M')})", GBP),
                 (5, f"=SUMIF({U('A')},A{r},{U('M')})/SUMIF({U('A')},A{r},{U('G')})", GBP)]
        for k, cls in enumerate(["1B1P", "1B2P", "2B3P"]):
            cells.append((6 + k, f'=IF(COUNTIFS({U("A")},$A{r},{U("D")},"{cls}")=0,"-",'
                                 f'AVERAGEIFS({U("M")},{U("A")},$A{r},{U("D")},"{cls}"))', GBP))
        for c, formula, fmt in cells:
            cell = put(ws, (r, c), formula, fmt=fmt)
            cell.alignment = Alignment(horizontal="right")
    widths(ws, [52, 16, 16, 14, 14, 14, 14, 16])

    # ---------------------------------------------------------------- Sensitivity
    ws = wb.create_sheet("Sensitivity")
    title(ws, "GDV sensitivity (live: reprices all 137 units)", "One judgement moved at a time.")
    header(ws, 4, ["Scenario", "Sector", "Sale year", "Level adj", "GDV (£)", "vs base"])
    unit_sum = f"SUMPRODUCT(EXP(b_size*{U('J')}+{U('K')}))"
    era_nb = "b_nb*SchemeNB+INDEX(EraCoef,MATCH(SchemeEra,EraName,0))"
    scen = [("Base case", "=SchemeSector", "=SchemeYear", "=LevelAdj"),
            ("Sector W6 8 instead of W6 7", "W6 8", "=SchemeYear", "=LevelAdj"),
            ("Remove model's new-build overprice (cross-validation)", "=SchemeSector", "=SchemeYear", "=LevelAdj-NBBias"),
            ("2025 price level", "=SchemeSector", 2025, "=LevelAdj"),
            ("Office-conversion discount -5%", "=SchemeSector", "=SchemeYear", "=LevelAdj-0.05"),
            ("Office-conversion discount -10%", "=SchemeSector", "=SchemeYear", "=LevelAdj-0.1")]
    for i, (lab, sec, yr, adj) in enumerate(scen, start=5):
        put(ws, (i, 1), lab)
        put(ws, (i, 2), sec, f(BLUE) if not str(sec).startswith("=") else f(GREEN), "@")
        put(ws, (i, 3), yr, f(BLUE) if not str(yr).startswith("=") else f(GREEN), "0")
        put(ws, (i, 4), adj, f(GREEN), PCT)
        put(ws, (i, 5), f"=Smear*(1+D{i})*EXP(b_const+{era_nb}+INDEX(SectorCoef,MATCH(B{i},SectorName,0))"
                        f"+INDEX(YearCoef,MATCH(C{i},YearName,0)))*{unit_sum}", fmt=GBP)
        put(ws, (i, 6), f"=E{i}/$E$5-1", fmt='+0.0%;-0.0%;0.0%')
    i = 5 + len(scen)
    lo, hi = S["gdv_80pct_coefficient_range"]
    for lab, val in (("Coefficient uncertainty, 80% range: low", lo), ("Coefficient uncertainty, 80% range: high", hi)):
        put(ws, (i, 1), lab)
        c = put(ws, (i, 5), round(val), f(BLUE), GBP)
        c.comment = Comment("From scripts/run_model.py: 5,000 draws of all coefficients from their robust "
                            "covariance, base-case inputs. Not live.", "model")
        put(ws, (i, 6), f"=E{i}/$E$5-1", fmt='+0.0%;-0.0%;0.0%')
        i += 1
    put(ws, (i, 1), "Cross-check: asking-price anchor (Inputs)")
    put(ws, (i, 5), f"=AnchorPsf*AnchorSize*SUMPRODUCT(({U('G')}/AnchorSize)^b_size*EXP({U('K')}))", fmt=GBP)
    put(ws, (i, 6), f"=E{i}/$E$5-1", fmt='+0.0%;-0.0%;0.0%')
    put(ws, (i + 2, 1), "Check: base case equals Unit Pricing total", f(MUTED))
    put(ws, (i + 2, 5), "=E5-GDV", f(MUTED), GBP)
    put(ws, (i + 4, 1), "Moving one coefficient alone (e.g. size elasticity ± 2 SE) is not shown: the constant is "
                        "estimated jointly with it, so the coefficient range above is the honest measure.",
        f(MUTED, italic=True))
    widths(ws, [56, 10, 10, 10, 16, 10])

    # ---------------------------------------------------------------- Diagnostics
    ws = wb.create_sheet("Diagnostics")
    title(ws, "Data, validation and diagnostics",
          "Static results from scripts/build_dataset.py and scripts/run_model.py. Re-run after changing data.")
    fn = S["data_funnel"]
    rows = [
        ("Data funnel", None, None),
        ("Standard flat sales in W6/W14, Hammersmith & Fulham and Kensington & Chelsea", fn["sales"], "#,##0"),
        ("No EPC certificate in the sale's postcode", -fn["no_epc_in_postcode"], "#,##0"),
        ("No address match", -fn["no_match"], "#,##0"),
        ("Ambiguous match (candidate floor areas disagree)", -fn["ambiguous"], "#,##0"),
        ("Matched", fn["matched"], "#,##0"),
        ("Several flats sold in one transaction", -fn["bulk_sales"], "#,##0"),
        ("£psf outside the 1st-99th percentile, or size outside 20-250 sqm",
         -(fn["matched"] - fn["bulk_sales"] - fn["non_round_prices"] - fn["final"]), "#,##0"),
        ("Non-round prices (shared ownership and other part-sales)", -fn["non_round_prices"], "#,##0"),
        ("Used in the model", fn["final"], "#,##0"),
        ("Out-of-sample accuracy (10-fold cross-validation)", None, None),
        ("Mean absolute error, hedonic model", S["cv_mape_hedonic"], PCT),
        ("Median absolute error, hedonic model", S["cv_median_abs_err_hedonic"], PCT),
        ("Mean absolute error, sector median £psf x size", S["cv_mape_sector_psf"], PCT),
        ("New builds in 2007+ blocks: number of sales", S["cv_new_build_2007plus"]["n"], "#,##0"),
        ("New builds in 2007+ blocks: mean error (+ = model too high)", S["cv_new_build_2007plus"]["mean_error"], PCT),
        ("New builds in 2007+ blocks: mean absolute error", S["cv_new_build_2007plus"]["mape"], PCT),
        ("Regression diagnostics", None, None),
        ("Breusch-Pagan p (constant variance if > 0.05)", S["diagnostics"]["breusch_pagan_p"], "0.000"),
        ("Jarque-Bera p (normal residuals if > 0.05)", S["diagnostics"]["jarque_bera_p"], "0.000"),
        ("Largest VIF (collinearity concern if > 5)", S["diagnostics"]["max_vif"], "0.00"),
    ]
    for i, (lab, val, fmt) in enumerate(rows, start=4):
        put(ws, (i, 1), lab, f(bold=val is None))
        if val is not None:
            put(ws, (i, 2), val, f(BLUE), fmt)
    notes = [
        "Main limitations:",
        "- The scheme is an office-to-residential conversion. The data cannot tell conversions from purpose-built",
        "  new blocks, so any conversion discount is a judgement (LevelAdj; tested at -5% and -10%).",
        "- Single-unit predictions are rough (median error 13%). Scheme totals are steadier because errors partly cancel.",
        "- Floor level is a band (basement / ground / mid / top): new-build EPCs do not record the exact storey.",
        "- 28% of sales could not be matched to a certificate. Matched sales may differ from unmatched ones.",
        "- Sales run to October 2026; the 2026 effect reflects ten months of data.",
    ]
    for i, t in enumerate(notes, start=27):
        put(ws, (i, 1), t, f(bold=t.endswith(":")))
    widths(ws, [74, 14])

    for sheet in wb.worksheets:
        sheet.sheet_view.showGridLines = sheet.title in ("Comps", "Unit Pricing")
    wb.save(out_path)


if __name__ == "__main__":
    out = ROOT / "models" / "hedonic_pricing_model.xlsx"
    out.parent.mkdir(exist_ok=True)
    build(out)
    print(out)
