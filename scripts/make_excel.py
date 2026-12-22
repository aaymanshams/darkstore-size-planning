"""Write results/size_plan.xlsx. Planning columns are live formulas driven by the Assumptions sheet."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

from sizeplan.config import HISTORY_DAYS as H, RESULTS, SIZES, Config
from sizeplan.inventory import lead_stats
from sizeplan.sizes import category_mix, size_gaps
from sizeplan.snapshot import build

HEAD, INPUT = PatternFill("solid", fgColor="1F3A5F"), PatternFill("solid", fgColor="FFF6D6")
RED, AMBER, GREEN = (PatternFill("solid", bgColor=c, fgColor=c) for c in ("F8CBC6", "FFE8B3", "D5EBD3"))
THIN = Border(bottom=Side(style="thin", color="E3E3E3"))
BOLD = Font(bold=True)
A = "Assumptions!"
PLAN = "'Style-Size Plan'!"
ROOM_ROW = 24  # Summary row with the free space


def title(ws, text, note):
    ws["A1"], ws["A2"] = text, note
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"].font = Font(italic=True, color="666666")


def header(ws, row, labels, widths=None, height=32):
    for c, label in enumerate(labels, 1):
        cell = ws.cell(row, c, label)
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if c == 1 else "center")
        if widths:
            ws.column_dimensions[L(c)].width = widths[c - 1]
    ws.row_dimensions[row].height = height


def assumptions(ws, cfg):
    title(ws, "Assumptions", "Yellow cells drive the formulas in this workbook. Demand and stock come from the simulation and do not change.")
    header(ws, 4, ["Class", "Target service level", "Days of cover per order", "z value", "", "Cut-off"], [30, 18, 18, 14, 32, 12])
    cuts = [("A up to (share of revenue)", 0.80), ("B up to (share of revenue)", 0.95), ("X below (weekly CV)", 0.5), ("Y below (weekly CV)", 1.0)]
    for r, (k, s) in enumerate(cfg.service, 5):
        ws.cell(r, 1, k)
        ws.cell(r, 2, s).number_format = "0%"
        ws.cell(r, 3, dict(cfg.cover_days)[k])
        ws.cell(r, 4, f"=NORMSINV(B{r})").number_format = "0.000"
        ws.cell(r, 2).fill = ws.cell(r, 3).fill = INPUT
    for r, (k, v) in enumerate(cuts, 5):
        ws.cell(r, 5, k)
        ws.cell(r, 6, v).fill = INPUT
        ws.cell(r, 6).number_format = "0%" if v < 1 and r < 7 else "0.0"
    header(ws, 10, ["Supply route", "Lead time, days", "Lead time spread (sd)"])
    for r, route in enumerate(("warehouse", "outlet"), 11):
        m, s = lead_stats(route)
        for c, v in enumerate((route, m, round(s, 4)), 1):
            ws.cell(r, c, v)
        ws.cell(r, 2).fill = ws.cell(r, 3).fill = INPUT
    ws["A14"], ws["B14"] = "Days between stock checks", cfg.review_days
    ws["A15"], ws["B15"] = "Store capacity, units", cfg.capacity
    ws["C14"], ws["D14"] = "Fill store to", cfg.plan_to
    ws["C15"], ws["D15"] = "Outlet has size", cfg.outlet_has_size
    ws["E15"], ws["F15"] = "Customer accepts slower delivery", cfg.customer_waits
    for c in ("B14", "B15", "D14", "D15", "F15"):
        ws[c].fill = INPUT
    for c in ("D14", "D15", "F15"):
        ws[c].number_format = "0%"
    for c in ("C14", "C15"):
        ws[c].alignment = Alignment(horizontal="left", indent=1)
    header(ws, 17, ["Simulation setting", "Value", "Note"])
    notes = [
        ("Data", "synthetic", "No real company or customer data. See ASSUMPTIONS.md"),
        ("Styles / sizes", f"{cfg.styles} / {len(SIZES)}", ""),
        ("Average demand, units a day", cfg.units_per_day, ""),
        ("Return rate", "24-36% by category", "About 30% overall"),
        ("Hours from return to shelf", 24 * cfg.processing_days, "Compared with 24 and 48 on Returns Impact"),
        ("Returns fit to resell", cfg.sellable_share, ""),
        ("Results averaged over", "20 worlds", "Seeds 101-120, eight weeks each"),
        ("Style-Size Plan shows", "seed 101", "First day of the eight-week test period"),
    ]
    for r, row in enumerate(notes, 18):
        for c, v in enumerate(row, 1):
            ws.cell(r, c, v)
        ws.cell(r, 2).alignment = Alignment(horizontal="right")
        ws.cell(r, 3).alignment = Alignment(horizontal="left", indent=1)
    for r in range(5, 16):
        ws.cell(r, 5).alignment = Alignment(horizontal="left", indent=1)


def abc_sheet(ws, styles, plan_last):
    title(ws, "ABC-XYZ", "A styles earn most of the revenue. X sells steadily, Z swings a lot. Store space goes to the styles with the most margin at risk per unit held.")
    header(ws, 4, ["Style", "Category", "Brand", "Supply route", "Yearly revenue (Rs)", "Revenue share before this style",
                   "ABC", "Weekly variation (CV)", "XYZ", "Class", "Stock in store?", "Demand a day", "Margin per unit (Rs)",
            "Store units needed", "Margin at risk per unit of space a day (Rs)"],
           [20, 18, 12, 12, 15, 15, 8, 12, 8, 8, 10, 10, 10, 10, 16], 60)
    d = styles.sort_values("revenue", ascending=False, kind="stable")
    first, last = 5, 4 + len(d)
    for r, s in enumerate(d.itertuples(), first):
        before = "0" if r == first else f"SUM(E${first}:E{r - 1})/SUM(E${first}:E${last})"
        row = [s.style, s.category, s.brand, s.route, round(s.revenue), f"={before}",
               f'=IF(F{r}<{A}$F$5,"A",IF(F{r}<{A}$F$6,"B","C"))', round(s.cv, 4),
               f'=IF(H{r}<{A}$F$7,"X",IF(H{r}<{A}$F$8,"Y","Z"))', f"=G{r}&I{r}",
               f'=IF(SUMIF(O${first}:O${last},">"&O{r},N${first}:N${last})+N{r}<={A}$B$15*{A}$D$14,"Yes",IF(D{r}="outlet","Outlet","No"))',
               f"=SUMIF({PLAN}$A$5:$A${plan_last},A{r},{PLAN}$G$5:$G${plan_last})", float(s.margin),
               f"=(SUMIF({PLAN}$A$5:$A${plan_last},A{r},{PLAN}$M$5:$M${plan_last})"
               f"+SUMIF({PLAN}$A$5:$A${plan_last},A{r},{PLAN}$N$5:$N${plan_last}))/2",
               f'=L{r}*M{r}*(1-IF(D{r}="outlet",{A}$D$15*{A}$F$15,0))/N{r}']
        for c, v in enumerate(row, 1):
            ws.cell(r, c, v)
        ws.cell(r, 5).number_format = "#,##0"
        ws.cell(r, 6).number_format = "0.0%"
        ws.cell(r, 8).number_format = ws.cell(r, 12).number_format = ws.cell(r, 15).number_format = "0.00"
        for c in range(6, 16):
            ws.cell(r, c).alignment = Alignment(horizontal="center")
    ws.freeze_panes = "B5"
    ws.auto_filter.ref = f"A4:O{last}"
    rng = lambda c: f"${c}${first}:${c}${last}"
    ws.column_dimensions["P"].width = 3
    for c, w in zip("QRSTUV", (9, 8, 8, 8, 11, 44)):
        ws.column_dimensions[c].width = w
    for c, v in enumerate(["Styles", "X", "Y", "Z", "Revenue", "What to do"], 17):
        cell = ws.cell(4, c, v)
        cell.font, cell.fill, cell.alignment = Font(bold=True, color="FFFFFF"), HEAD, Alignment(horizontal="center", vertical="center")
    advice = {"A": "Keep every size in store, check daily", "B": "Keep in store, smaller safety stock",
              "C": "Hold only if it earns its space; otherwise outlet"}
    for r, k in enumerate("ABC", 5):
        ws.cell(r, 17, k).font = BOLD
        for c, x in enumerate("XYZ", 18):
            ws.cell(r, c, f'=COUNTIFS({rng("G")},"{k}",{rng("I")},"{x}")')
        ws.cell(r, 21, f'=SUMIF({rng("G")},"{k}",{rng("E")})/SUM({rng("E")})').number_format = "0.0%"
        ws.cell(r, 22, advice[k])
    return last


def plan_sheet(ws, styles, sku, abc_last):
    title(ws, "Style-Size Plan", "One row per style and size. Red rows are at or below the reorder point.")
    cols = ["Style", "Size", "Category", "Supply route", "Class", "In store?", "Demand a day", "Demand spread (sd)", "Lead time",
            "Lead spread", "z", "Safety stock", "Reorder point", "Order up to", "On hand", "On order", "Position",
            "Status", "Order wanted", "Days of cover", "Order today, within space", "Unit cost (Rs)", "Order value (Rs)"]
    header(ws, 4, cols, [9, 7, 16, 12, 7, 9, 9, 9, 8, 8, 7, 9, 9, 9, 9, 9, 9, 10, 9, 9, 12, 10, 12], 46)
    info = styles.set_index("style")
    last = 4 + len(sku)
    look = lambda r, col: f"INDEX('ABC-XYZ'!${col}$5:${col}${abc_last},MATCH(A{r},'ABC-XYZ'!$A$5:$A${abc_last},0))"
    for r, p in enumerate(sku.itertuples(), 5):
        s = info.loc[p.style]
        cls = f"MATCH(E{r},{A}$A$5:$A$7,0)"
        route = f"MATCH(D{r},{A}$A$11:$A$12,0)"
        row = [
            p.style, p.size, s.category, s.route, f"={look(r, 'G')}", f"={look(r, 'K')}",
            round(p.daily_demand, 5), round(p.demand_sd, 5),
            f"=INDEX({A}$B$11:$B$12,{route})", f"=INDEX({A}$C$11:$C$12,{route})", f"=INDEX({A}$D$5:$D$7,{cls})",
            f"=K{r}*SQRT((I{r}+{A}$B$14)*H{r}^2+G{r}^2*J{r}^2)",
            f"=ROUNDUP(G{r}*(I{r}+{A}$B$14)+L{r},0)",
            f"=ROUNDUP(M{r}+MAX(G{r}*INDEX({A}$C$5:$C$7,{cls}),1),0)",
            int(p.on_hand), int(p.on_order), f"=O{r}+P{r}",
            f'=IF(F{r}<>"Yes",F{r},IF(Q{r}<=M{r},"Reorder","OK"))',
            f'=IF(R{r}="Reorder",N{r}-Q{r},0)',
            f"=Q{r}/MAX(G{r},0.000001)+ROW()/1000000000",  # the tiny row term breaks ties
            f'=IF(S{r}=0,0,MIN(S{r},MAX(0,Summary!$B${ROOM_ROW}-SUMIF(T$5:T${last},"<"&T{r},S$5:S${last}))))',
            float(s.cost), f"=U{r}*V{r}",
        ]
        for c, v in enumerate(row, 1):
            ws.cell(r, c, v)
        for c, f in {7: "0.00", 8: "0.00", 9: "0.0", 10: "0.0", 11: "0.00", 12: "0.0", 20: '[>999]">999";0.0', 22: "#,##0", 23: "#,##0"}.items():
            ws.cell(r, c).number_format = f
        for c in range(5, 24):
            ws.cell(r, c).alignment = Alignment(horizontal="center")
    ws.conditional_formatting.add(f"A5:W{last}", FormulaRule(formula=['$R5="Reorder"'], fill=RED))
    ws.conditional_formatting.add(f"O5:O{last}", FormulaRule(formula=['AND($R5="OK",$O5=0)'], fill=AMBER))
    ws.freeze_panes = "C5"
    ws.auto_filter.ref = f"A4:W{last}"
    return last


def size_sheet(ws, styles, mix, gaps, broken):
    title(ws, "Size Curve Fix", "Share of units to buy in each size. Today every style is bought in a 1-2-3-3-2-1 pack.")
    header(ws, 4, ["Category"] + [f"{z} today" for z in SIZES] + [f"{z} new" for z in SIZES] + [f"{z} change" for z in SIZES],
           [18] + [9] * 18, 32)
    for r, (c, g) in enumerate(mix.groupby("category"), 5):
        ws.cell(r, 1, c)
        for i, row in enumerate(g.itertuples()):
            ws.cell(r, 2 + i, row.current_pct / 100).number_format = "0%"
            ws.cell(r, 8 + i, row.recommended_pct / 100).number_format = "0%"
            ws.cell(r, 14 + i, f"=({L(8 + i)}{r}-{L(2 + i)}{r})*100").number_format = '+0;-0;0'
    end = r
    ws.conditional_formatting.add(f"N5:S{end}", CellIsRule(operator="greaterThan", formula=["1.5"], fill=GREEN))
    ws.conditional_formatting.add(f"N5:S{end}", CellIsRule(operator="lessThan", formula=["-1.5"], fill=RED))
    ws.cell(end + 1, 1, "Change is in percentage points.").font = Font(italic=True, color="666666")

    r0 = end + 4
    ws.cell(r0 - 1, 1, "Styles losing most to sold-out sizes, last 26 weeks (estimated). Broken days: one size out while another has 28+ days of stock").font = BOLD
    header(ws, r0, ["Style", "Class", "Broken days", "Worst size", "Days out, worst size", "Est. units lost", "Est. sales lost (Rs)", "Excess units held", "Excess at cost (Rs)"], height=46)
    g = gaps.groupby("style", sort=False)
    top = pd.DataFrame({"lost": g.est_lost_units.sum(), "rs": g.est_lost_rs.sum(), "ex": g.excess_units.sum(), "exrs": g.excess_rs.sum()})
    top["broken"] = broken
    worst = gaps.loc[g.est_lost_units.idxmax()].set_index("style")
    info = styles.set_index("style")
    top = top.sort_values("rs", ascending=False).head(25)
    for r, (name, t) in enumerate(top.iterrows(), r0 + 1):
        vals = [name, info.abc[name] + info.xyz[name], t.broken, worst["size"][name], int(worst.days_out[name]), t.lost, t.rs, t.ex, t.exrs]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(r, c, v)
            cell.number_format = {3: "0%", 6: "#,##0", 7: "#,##0", 8: "0.0", 9: "#,##0"}.get(c, "General")
            if c > 1:
                cell.alignment = Alignment(horizontal="center")
    ws.cell(r + 1, 1, "Top 25").font = BOLD
    for c in (6, 7, 8, 9):
        ws.cell(r + 1, c, f"=SUM({L(c)}{r0 + 1}:{L(c)}{r})").number_format = "#,##0"
        ws.cell(r + 1, c).font = BOLD
        ws.cell(r + 1, c).alignment = Alignment(horizontal="center")
    for c, w in zip("FGHI", (11, 13, 11, 12)):
        ws.column_dimensions[c].width = w
    ws.freeze_panes = "B5"


def returns_sheet(ws):
    title(ws, "Returns Impact", "What faster processing of returned items does. Simulated, average of 20 worlds, eight weeks each.")
    header(ws, 4, ["Policy", "Hours back to shelf", "Units stuck in returns", "Filled from store", "Filled incl. outlet",
                   "Size-days out of stock", "Units lost", "Sales lost (Rs)", "Units saved against 72 h", "Sales saved against 72 h (Rs)"],
           [16, 12, 13, 12, 12, 13, 11, 14, 14, 16], 46)
    d = pd.read_csv(RESULTS / "returns.csv").sort_values(["case", "hours"])
    for r, t in enumerate(d.itertuples(), 5):
        base = 7 if r < 8 else 10
        row = [t.case, t.hours, t.processing_units, t.fill_60min_pct / 100, t.fill_total_pct / 100,
               t.stockout_pct_stocked / 100, t.lost_units, t.lost_sales_rs, f"=G${base}-G{r}", f"=H${base}-H{r}"]
        for c, v in enumerate(row, 1):
            cell = ws.cell(r, c, v)
            cell.number_format = {3: "0", 4: "0.0%", 5: "0.0%", 6: "0.0%"}.get(c, "#,##0" if c > 6 else "General")
            cell.border = THIN
            if c > 1:
                cell.alignment = Alignment(horizontal="center")


def summary_sheet(ws, last):
    title(ws, "Dark store size plan", "Synthetic data. Top table: simulated results. Lower tables: live counts from the Style-Size Plan.")
    d = pd.read_csv(RESULTS / "policy.csv").set_index("case")
    cases = ["Current", "Current, 10 days of cover",
             "Current, 10 days, topped up daily + outlet fallback", "Recommended", "Recommended, same stock value as current"]
    header(ws, 4, ["Eight-week simulation", "Current policy", "Current rule, 10 days of cover", "Same, topped up daily, with outlets", "Recommended",
                   "Recommended, same stock value", "Recommended against current"], [38, 16, 18, 19, 18, 18, 18], 46)
    rows = [("Filled from the store within 60 min", "fill_60min_pct", 100, "0.0%", "pp"),
            ("Filled including partner outlets", "fill_total_pct", 100, "0.0%", "pp"),
            ("Size-days out of stock, styles kept in store", "stockout_pct_stocked", 100, "0.0%", "pp"),
            ("Units lost", "lost_units", 1, "#,##0", "%"),
            ("Sales lost (Rs)", "lost_sales_rs", 1, "#,##0", "%"),
            ("Average stock at cost (Rs)", "avg_stock_value_rs", 1, "#,##0", "%"),
            ("Days of cover", "days_of_cover", 1, "0.0", "%"),
            ("Styles kept in store", "styles_stocked", 1, "0", "%")]
    for r, (label, col, div, fmt, kind) in enumerate(rows, 5):
        ws.cell(r, 1, label)
        for c, case in enumerate(cases, 2):
            ws.cell(r, c, d.loc[case, col] / div).number_format = fmt
        ws.cell(r, 7, f"=(E{r}-B{r})*100" if kind == "pp" else f"=E{r}/B{r}-1").number_format = (
            '+0.0" pts";-0.0" pts"' if kind == "pp" else "+0%;-0%")
    r = 15
    ws.cell(r - 1, 1, "To order today").font = BOLD
    header(ws, r, ["Class", "Sizes in store", "At or below reorder point", "Units wanted", "Units that fit today", "Value of what fits (Rs)"])
    col = lambda c: f"{PLAN}${c}$5:${c}${last}"
    for i, k in enumerate("ABC", r + 1):
        ws.cell(i, 1, k)
        ws.cell(i, 2, f'=COUNTIFS({col("E")},A{i},{col("F")},"Yes")')
        ws.cell(i, 3, f'=COUNTIFS({col("E")},A{i},{col("R")},"Reorder")')
        ws.cell(i, 4, f'=SUMIF({col("E")},A{i},{col("S")})')
        ws.cell(i, 5, f'=SUMIF({col("E")},A{i},{col("U")})')
        ws.cell(i, 6, f'=SUMIF({col("E")},A{i},{col("W")})')
    t = r + 4
    ws.cell(t, 1, "Total")
    for c in "BCDEF":
        ws[f"{c}{t}"] = f"=SUM({c}{r + 1}:{c}{t - 1})"
    for i in range(r + 1, t + 1):
        for c in "BCDEF":
            ws[f"{c}{i}"].number_format = "#,##0"
        if i == t:
            for c in "ABCDEF":
                ws[f"{c}{i}"].font = BOLD
    s = t + 2
    assert s + 3 == ROOM_ROW
    ws.cell(s, 1, "Space check").font = BOLD
    for i, (label, f) in enumerate([
        ("Store capacity, units", f"={A}$B$15"),
        ("On hand and on order now", f"=SUM({col('Q')})"),
        ("Free space", f"=MAX(0,B{s + 1}-B{s + 2})"),
        ("After today's orders", f"=B{s + 2}+E{t}"),
    ], s + 1):
        ws.cell(i, 1, label)
        ws.cell(i, 2, f).number_format = "#,##0"
    ws.cell(s + 6, 1, "When orders do not all fit, the sizes with the fewest days of cover go first.").font = Font(italic=True, color="666666")
    for row in ws.iter_rows(min_row=5, max_row=s + 4, min_col=1, max_col=7):
        for cell in row:
            if cell.column > 1 and cell.fill.fgColor.rgb != HEAD.fgColor.rgb:
                cell.alignment = Alignment(horizontal="center")
            if cell.value is not None:
                cell.border = THIN


def main():
    cfg = Config()
    world, past, est, styles, sku = build(cfg)
    gaps, broken = size_gaps(world.styles, past.sales, past.closing, est, H - 182, H)
    mix = category_mix(world.styles, est, past.demand, H - 182, H)
    mix["size"] = pd.Categorical(mix["size"], SIZES)
    wb = Workbook()
    names = ["Summary", "Style-Size Plan", "ABC-XYZ", "Size Curve Fix", "Returns Impact", "Assumptions"]
    ws = {n: (wb.active if i == 0 else wb.create_sheet(n)) for i, n in enumerate(names)}
    ws["Summary"].title = "Summary"
    assumptions(ws["Assumptions"], cfg)
    abc_last = abc_sheet(ws["ABC-XYZ"], styles, 4 + len(sku))
    last = plan_sheet(ws["Style-Size Plan"], styles, sku, abc_last)
    size_sheet(ws["Size Curve Fix"], styles, mix, gaps, pd.Series(broken, index=styles["style"]))
    returns_sheet(ws["Returns Impact"])
    summary_sheet(ws["Summary"], last)
    for n, sheet in ws.items():
        sheet.sheet_view.showGridLines = False
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.paperSize = 9
        sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.oddFooter.center.text = f"{n} - page &P of &N"
        if n in ("Style-Size Plan", "ABC-XYZ"):
            sheet.print_title_rows = "4:4"
    wb.save(RESULTS / "size_plan.xlsx")


if __name__ == "__main__":
    main()
