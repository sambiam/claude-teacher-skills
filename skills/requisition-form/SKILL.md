---
name: requisition-form
description: Complete the 2027 BPIHS Maths requisition form from a list of items a teacher wants to buy. Checks or finds prices, fills every section except signatures, and drafts the email to Sam (or to Finance when Sam is ordering). Use for 'requisition', 'purchase order', 'order these', 'can we buy'.
---

# Maths requisition form (2027)

Turns a teacher's shopping list into a completed 2027 Banksia Park International
High School Requisition Form (PDF) plus a ready-to-send email. Everything needed
is bundled in this skill, so no access to the faculty budget folder is required.

Bundled files:
- `assets/2027 Blank Requisition Form.pdf`: the official fillable form.
- `references/config.json`: fixed details (Budget Manager name and email, Finance
  email, learning area, budget codes, known suppliers).
- `references/budget-codes.md`: which budget code to use.
- `scripts/fill_requisition.py`: fills the form from an order JSON.
- `scripts/make_email.py`: drafts the email (.eml draft + .html body).

## Fixed rules (never change these)

- **Name** on the form is always **Sam Bowler**.
- **Company Email** is always the `company_email` in `config.json`.
- **Learning Area** is always **Mathematics**.
- **Notes for Finance** stays **blank** unless something genuinely matters to
  Finance: a quote number, freight or delivery instructions, a deadline, a
  split order. Price checks and budget-code doubts go in the email, not here.
- Leave every **signature** box and the Budget Manager's **Funds Available**
  tick empty. Fill every other field.
- Prices on the form are **ex GST**. Untick GST only for genuinely GST-free
  items (for example some overseas digital subscriptions). Books, stationery,
  calculators and Australian software all carry GST.

## Workflow

### 1. Get the request
Ask only for what is missing:
- Who is ordering (name, and email if they want it as the sender). If the
  person is Sam Bowler, follow the **Sam** path in step 5.
- The items: name or link, quantity, and supplier or price if they have one.

### 2. Verify or find every price
For each item, use web search / web fetch (or the browser if available) on the
supplier's Australian site:
- **Price given:** open the product page and confirm it. If the current price
  differs, use the current price and tell the user (and Sam in the email) the
  old vs new figure.
- **No price given:** find the item. Prefer the school's usual suppliers:
  Winc and Officeworks for stationery, Haese/Jacaranda/St George's Books for
  texts, the publisher or vendor for subscriptions. Pick the best-value
  equivalent that matches what was asked for, keep one supplier per form
  where possible, and say which product you chose.
- Record for each item: product page URL (needed for the email hyperlinks),
  item number / SKU / ISBN, whether the shown price is inc or ex GST, and the
  pack size. Australian retail prices are normally **inc GST**; the script
  converts to ex GST (4 decimal places, as Finance expects).
- Some supplier sites (Officeworks, Winc) load prices with JavaScript, so a
  plain page fetch may show the product but no price. Then try, in order: a
  browser tool if you have one, the price shown in search-result snippets or
  a shopping comparison listing, then the user's figure.
- If a price cannot be confirmed online (quote-only items, login-only
  catalogues), use the user's figure, and say clearly that it was not verified.
- One form = one supplier, max 16 lines. Different suppliers need separate
  forms and separate emails.

### 3. Decide the remaining fields
- **Budget code:** read `references/budget-codes.md`. Default `consumables`.
- **Supplier Contact Details:** only if the supplier is not in
  `known_suppliers` in `config.json`. Then give website, phone and/or sales
  email (and ABN if easily found).
- **Risk assessment (page 2):**
  - `identify_item`: a short list of the items (the script builds one if
    omitted).
  - `hazard_level`: `None` for stationery, books, software, subscriptions,
    competitions, calculators. `MediumLow` for furniture, heavy or bulky
    items, electrical equipment: then set `existing_procedures: "Yes"` and
    tick the relevant `consider` boxes (numbers below). `ExtremeHigh` only for
    hazardous substances or machinery: ask the user before going further.
  - Consider boxes: 1 Staff training, 2 Safe operating procedures,
    3 Ventilation, 4 Lighting/storage/workspace, 5 MSDS, 6 Protective clothing,
    7 Mechanical aids, 8 Electrical supply, 9 Ergonomics.
  - Change boxes (step 5, only if existing procedures = No): 1 Staff training,
    2 New SOP, 3 Dust/fume extraction, 4 Lighting, 5 Storage/workspace,
    6 Protective clothing, 7 Mechanical aids, 8 Electrical supply,
    9 Ergonomic furniture, 10 Other (`change_other` text).
- **MSDS:** `NA` unless the order includes a hazardous substance (then `Yes`
  once the safety data sheet is obtained, otherwise `No` and flag it).

### 4. Fill the form
Write the order JSON, then run the script (adjust the skill path as needed):

```json
{
  "requester": {"name": "Jane Citizen", "email": "jane.citizen@schools.sa.edu.au"},
  "budget_code": "consumables",
  "supplier": {"name": "Officeworks", "contact": ""},
  "items": [
    {"qty": 4, "item_no": "BI8178", "name": "BIC Cristal Pens Blue 12 Pack",
     "description": "BIC Cristal Ballpoint Pens Medium Blue 12 Pack",
     "unit_price_inc_gst": 4.50, "gst": true,
     "url": "https://www.officeworks.com.au/shop/officeworks/p/..."}
  ],
  "notes": "",
  "msds": "NA",
  "risk": {"hazard_level": "None"}
}
```

Use `unit_price_ex_gst` instead of `unit_price_inc_gst` when the supplier
quotes ex GST. `name` is the short product name shown (hyperlinked) in the
email; `description` goes on the form.

```bash
python scripts/fill_requisition.py order.json --out "<Supplier> requisition <dd-mm-yyyy>.pdf"
```

It prints the totals and writes `<name>.summary.json`. Check the totals look
right. If you can render PDFs, look at page 1 to confirm nothing is cut off.
(Acrobat recalculates on open; the figures will match.)

### 5. Draft the email
- **Teacher (default):** email to Sam listing each item (hyperlinked name),
  quantity, cost per item and total, with the form attached:
  ```bash
  python scripts/make_email.py "<name>.summary.json"
  ```
- **Sam is the requester:** one-line email straight to Finance
  (`dl.1117.finance@schools.sa.edu.au`, subject PURCHASE REQUISITION), e.g.
  "Please action the attached requisition order from Officeworks for ...":
  ```bash
  python scripts/make_email.py "<name>.summary.json" --sam
  ```

Outputs: `... email.eml` (opens in Outlook as an unsent draft with the PDF
attached, and every product name is a clickable link) and `... email.html`
(the same body to paste into any mail client).

### 6. Hand over
Give the user the PDF and the .eml (and show the email text in chat with the
links). Tell them in a sentence or two: the total inc GST, any price that
changed or could not be verified, the budget code chosen, and that the form
still needs signing (Sam signs as Budget Manager). Do not send any email
yourself.

## Changing the fixed details
Edit `references/config.json` (email addresses, names, codes, known
suppliers). For a new year's form, replace the PDF in `assets/` and check the
field names still match (`pypdf` `get_fields()`).
