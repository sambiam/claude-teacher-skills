#!/usr/bin/env python3
"""Draft the email that goes with a filled requisition form.

Usage:
    python make_email.py <form>.summary.json [--sam] [--out draft.eml]

Teacher request (default): a short email to Sam listing each item (product
name hyperlinked to the page the price came from), quantity, cost per item
and the total, with the filled form attached.

--sam (the requester is Sam, the Budget Manager): a one-line email straight
to Finance, subject PURCHASE REQUISITION, product names hyperlinked, with the
form attached.

Writes:
  draft.eml   opens in Outlook as an unsent draft with the PDF attached
  draft.html  the same body, to copy and paste into any mail client
"""
import argparse
import html
import json
import os
from email.message import EmailMessage

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(os.path.dirname(HERE), "references", "config.json")


def link(name, url):
    name = html.escape(name)
    return f'<a href="{html.escape(url, quote=True)}">{name}</a>' if url else name


def c(x):
    return f"{float(x):,.2f}"


def join_names(parts):
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def teacher_email(s, cfg):
    req = s.get("requester", {})
    who = req.get("name") or "a staff member"
    sup = html.escape(s["supplier"]["name"])
    td = 'style="border:1px solid #bbb;padding:4px 8px;"'
    tdr = 'style="border:1px solid #bbb;padding:4px 8px;text-align:right;"'
    rows = "".join(
        f"<tr><td {td}>{link(r['name'], r['url'])}</td><td {tdr}>{r['qty']}</td>"
        f"<td {tdr}>${c(r['unit_inc_gst'])}</td><td {tdr}>${c(r['line_inc_gst'])}</td></tr>"
        for r in s["items"])
    notes = f"<p>Note: {html.escape(s['notes'])}</p>" if s.get("notes") else ""
    body = f"""<div style="font-family:Calibri,Arial,sans-serif;font-size:11pt;">
<p>Hi {html.escape(cfg['budget_manager_first_name'])},</p>
<p>Please find attached a requisition form for the following items from {sup}.</p>
<table style="border-collapse:collapse;">
<tr><th {td}>Item</th><th {td}>Qty</th><th {td}>Cost per item (inc GST)</th><th {td}>Line total (inc GST)</th></tr>
{rows}
<tr><td {td} colspan="3"><b>Total (inc GST)</b></td><td {tdr}><b>${c(s['total_inc_gst'])}</b></td></tr>
</table>
<p style="font-size:9pt;color:#555;">Ex GST ${c(s['total_ex_gst'])} + GST ${c(s['gst'])}. Item names link to the product pages so you can check the prices.</p>
{notes}<p>Thanks,<br>{html.escape(who)}</p>
</div>"""
    subject = f"Requisition request: {s['supplier']['name']} (${c(s['total_inc_gst'])} inc GST)"
    return cfg["budget_manager_email"], subject, body, req.get("email", "")


def finance_email(s, cfg):
    names = [link(r["name"], r["url"]) for r in s["items"]]
    if len(names) > 4:
        names = names[:3] + [f"{len(names) - 3} other items"]
    sup = html.escape(s["supplier"]["name"])
    body = f"""<div style="font-family:Calibri,Arial,sans-serif;font-size:11pt;">
<p>Hi Finance,</p>
<p>Please action the attached requisition order from {sup} for {join_names(names)} (${c(s['total_inc_gst'])} inc GST).</p>
<p>Thanks,<br>{html.escape(cfg['budget_manager_name'])}</p>
</div>"""
    return cfg["finance_email"], cfg["finance_subject"], body, cfg["budget_manager_email"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("summary")
    ap.add_argument("--sam", action="store_true", help="requester is Sam: email Finance directly")
    ap.add_argument("--out")
    a = ap.parse_args()
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    s = json.load(open(a.summary, encoding="utf-8"))

    to, subject, body, sender = (finance_email if a.sam else teacher_email)(s, cfg)
    out = a.out or os.path.splitext(s["pdf"])[0] + " email.eml"

    msg = EmailMessage()
    msg["To"] = to
    if sender:
        msg["From"] = sender
    msg["Subject"] = subject
    msg["X-Unsent"] = "1"  # Outlook opens it as a draft ready to send
    msg.set_content("This email needs an HTML-capable mail client.")
    msg.add_alternative(body, subtype="html")
    with open(s["pdf"], "rb") as f:
        msg.add_attachment(f.read(), maintype="application", subtype="pdf",
                           filename=os.path.basename(s["pdf"]))
    with open(out, "wb") as f:
        f.write(bytes(msg))
    hp = os.path.splitext(out)[0] + ".html"
    with open(hp, "w", encoding="utf-8") as f:
        f.write(f"<!-- To: {to} | Subject: {subject} -->\n{body}\n")
    print(json.dumps({"to": to, "subject": subject, "eml": os.path.abspath(out), "html": os.path.abspath(hp)}, indent=2))


if __name__ == "__main__":
    main()
