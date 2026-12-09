#!/usr/bin/env python3
"""Fill the 2027 BPIHS Requisition Form from an order JSON file.

Usage:
    python fill_requisition.py order.json [--out filled.pdf]

Everything except the signatures and the Budget Manager's "Funds Available"
tick is filled in. Line totals, GST and totals are calculated with the same
rounding as the form's own Acrobat scripts, so the numbers match when the
form is opened in Acrobat (which recalculates on open).

The script also writes <out>.summary.json next to the PDF with the computed
figures, which make_email.py uses to draft the email.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
from decimal import Decimal, ROUND_HALF_UP

try:
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import NameObject, BooleanObject, TextStringObject
except ImportError:  # install on the fly in a fresh sandbox
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "pypdf"])
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import NameObject, BooleanObject, TextStringObject

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
FORM = os.path.join(SKILL, "assets", "2027 Blank Requisition Form.pdf")
CONFIG = os.path.join(SKILL, "references", "config.json")
MAX_ROWS = 16


def d(x):
    return Decimal(str(x))


def cents(v):
    """Round a Decimal amount to whole cents (half up), returned as int cents."""
    return int((d(v) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def money(c):
    return f"{Decimal(c) / 100:.2f}"


def fmt_price(p):
    """Price as the form stores it: 2 dp, or 4 dp when needed (ex-GST conversions)."""
    p = d(p).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    s = f"{p:.4f}"
    return s[:-2] if s.endswith("00") else s


def risk_outcome(r):
    h = r.get("hazard_level", "")

    def manage():
        e = r.get("existing_procedures", "")
        if not e:
            return "Not finished: answer page 2, step 4"
        if e == "Yes":
            return "PROCEED WITH PURCHASE"
        c = r.get("changed_procedures", "")
        if not c:
            return "Not finished: answer page 2, step 5"
        return "PURCHASE / HIRE ONLY WITH NEW CONTROL MEASURES" if c == "Yes" else "DO NOT PURCHASE / HIRE"

    if not h:
        return "Not finished: choose a hazard level (page 2, step 2)"
    if h == "None":
        return "PROCEED WITH PURCHASE"
    if h == "MediumLow":
        return manage()
    e = r.get("item_essential", "")
    if not e:
        return "Not finished: answer page 2, step 3"
    if e == "No":
        return "DO NOT PURCHASE / HIRE"
    if not r.get("safer_alternatives"):
        return "Not finished: answer page 2, step 3"
    return manage()


def set_button(writer, name, state):
    """Set a checkbox or radio group (by field name) to an appearance state, or Off."""
    state = state or "Off"
    found = False
    for page in writer.pages:
        for annot in page.get("/Annots", []) or []:
            a = annot.get_object()
            parent = a.get("/Parent")
            parent = parent.get_object() if parent is not None else None
            t = a.get("/T") if "/T" in a else (parent.get("/T") if parent else None)
            if t != name:
                continue
            found = True
            states = list(a["/AP"]["/N"].keys()) if "/AP" in a else []
            on = "/" + state
            a[NameObject("/AS")] = NameObject(on if on in states else "/Off")
            target = parent if (parent is not None and "/T" not in a) else a
            target[NameObject("/V")] = NameObject("/" + state)
    if not found:
        raise KeyError(f"Form field not found: {name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("order")
    ap.add_argument("--out")
    args = ap.parse_args()

    cfg = json.load(open(CONFIG, encoding="utf-8"))
    order = json.load(open(args.order, encoding="utf-8"))
    items = order["items"]
    if not items:
        sys.exit("No items in the order.")
    if len(items) > MAX_ROWS:
        sys.exit(f"{len(items)} items: the form holds {MAX_ROWS}. Split the order into two forms.")

    date = order.get("date") or dt.date.today().strftime("%d/%m/%Y")
    code_key = order.get("budget_code", "consumables")
    budget_code = cfg["budget_codes"].get(code_key, code_key)
    supplier = order["supplier"]
    gst_rate = d(cfg["gst_rate"])

    text = {
        "Date": date,
        "Name": cfg["budget_manager_name"],
        "LearningArea": cfg["learning_area"],
        "BudgetCode": budget_code,
        "SupplierName": supplier["name"],
        "SupplierContact": supplier.get("contact", ""),
        "CompanyEmail": cfg["company_email"],
        "Notes": order.get("notes", ""),
    }
    buttons = {}

    rows, total_c, gst_base_c = [], 0, 0
    for i, it in enumerate(items, start=1):
        qty = d(it["qty"])
        if "unit_price_ex_gst" in it:
            ex = d(it["unit_price_ex_gst"])
        else:
            inc = d(it["unit_price_inc_gst"])
            ex = inc / (1 + gst_rate) if it.get("gst", True) else inc
        ex = d(fmt_price(ex))
        gst = bool(it.get("gst", True))
        line_c = cents(qty * ex)
        total_c += line_c
        if gst:
            gst_base_c += line_c
        qty_s = str(qty.normalize()) if qty == qty.to_integral() else str(qty)
        if "E" in qty_s:
            qty_s = str(int(qty))
        text[f"Qty{i}"] = qty_s
        text[f"ItemNo{i}"] = it.get("item_no", "") or "-"
        text[f"Description{i}"] = it["description"]
        text[f"Price{i}"] = fmt_price(ex)
        text[f"Line{i}"] = money(line_c)
        buttons[f"GST{i}"] = "Yes" if gst else "Off"
        unit_inc = ex * (1 + gst_rate) if gst else ex
        rows.append({
            "qty": qty_s,
            "name": it.get("name") or it["description"],
            "description": it["description"],
            "item_no": it.get("item_no", ""),
            "url": it.get("url", ""),
            "gst": gst,
            "unit_ex_gst": fmt_price(ex),
            "unit_inc_gst": f"{unit_inc.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}",
            "line_ex_gst": money(line_c),
            "line_inc_gst": money(cents(qty * unit_inc)),
            "price_note": it.get("price_note", ""),
        })
    for i in range(len(items) + 1, MAX_ROWS + 1):
        buttons[f"GST{i}"] = "Yes"  # blank form default

    gst_c = int((Decimal(gst_base_c) / 10).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    text["TotalExGST"] = money(total_c)
    text["TotalGST"] = money(gst_c)
    text["TotalIncGST"] = money(total_c + gst_c)

    # Safety and approval / risk assessment
    risk = order.get("risk", {})
    text["IdentifyItem"] = risk.get("identify_item") or "; ".join(
        f"{r['qty']} x {r['name']}" for r in rows)[:300]
    text["RiskOutcome"] = risk_outcome(risk)
    text["ChangeOtherDetail"] = risk.get("change_other", "")
    buttons["MSDS"] = order.get("msds", "NA")
    buttons["HazardLevel"] = risk.get("hazard_level", "")
    buttons["ItemEssential"] = risk.get("item_essential", "")
    buttons["SaferAlternatives"] = risk.get("safer_alternatives", "")
    buttons["ExistingProcedures"] = risk.get("existing_procedures", "")
    buttons["ChangedProcedures"] = risk.get("changed_procedures", "")
    for n in range(1, 10):
        buttons[f"Consider{n}"] = "Yes" if n in risk.get("consider", []) else "Off"
    for n in range(1, 11):
        buttons[f"Change{n}"] = "Yes" if n in risk.get("change", []) else "Off"
    # "FundsAvailable" is left for the Budget Manager to tick when signing.

    reader = PdfReader(FORM)
    writer = PdfWriter(clone_from=reader)
    for page in writer.pages:
        names = set()
        for annot in page.get("/Annots", []) or []:
            a = annot.get_object()
            p = a.get("/Parent")
            names.add(a.get("/T") if "/T" in a else (p.get_object().get("/T") if p else None))
        vals = {k: v for k, v in text.items() if k in names}
        if vals:
            writer.update_page_form_field_values(page, vals, auto_regenerate=False)
    for k, v in buttons.items():
        set_button(writer, k, v)
    writer._root_object["/AcroForm"][NameObject("/NeedAppearances")] = BooleanObject(True)

    out = args.out or order.get("output") or f"Requisition {supplier['name']} {date.replace('/', '-')}.pdf"
    with open(out, "wb") as f:
        writer.write(f)

    summary = {
        "date": date,
        "requester": order.get("requester", {}),
        "supplier": supplier,
        "budget_code": budget_code,
        "notes": order.get("notes", ""),
        "items": rows,
        "total_ex_gst": money(total_c),
        "gst": money(gst_c),
        "total_inc_gst": money(total_c + gst_c),
        "risk_outcome": text["RiskOutcome"],
        "pdf": os.path.abspath(out),
    }
    sp = os.path.splitext(out)[0] + ".summary.json"
    json.dump(summary, open(sp, "w", encoding="utf-8"), indent=2)
    print(json.dumps({k: summary[k] for k in ("total_ex_gst", "gst", "total_inc_gst", "risk_outcome", "pdf")}, indent=2))
    print("summary:", os.path.abspath(sp))


if __name__ == "__main__":
    main()
