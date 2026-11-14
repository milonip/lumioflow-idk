"""GST Tax Invoices, Payment Receipts and Credit Notes (PDF via fpdf2).

Numbering: one atomic counter per (document type, mode, Indian financial year) in `counters`
({_id: "invoice:live:2026-27", seq}). `$inc` on a single document is atomic in MongoDB, so concurrent
payments can never get the same number; `invoices.number` and `invoices.payment_id` are unique indexes
so a number is never reused and a payment is never invoiced twice.
  live Tax Invoice  LF/2026-27/0001      test Tax Invoice  TLF/2026-27/0001
  live Receipt      LF-R/2026-27/0001    test Receipt      TLF-R/2026-27/0001
  live Credit Note  LF-CN/2026-27/0001   test Credit Note  TLF-CN/2026-27/0001
TEST documents (Razorpay test keys) never touch the live sequences.
"""

import logging
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from fpdf import FPDF
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from lib import payments
from lib.auth import utcnow
from lib.db import db
from lib.tax import STATES, get_config, gst_applies, split_tax

logger = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")
PREFIX = {("invoice", "live"): "LF", ("invoice", "test"): "TLF", ("receipt", "live"): "LF-R",
          ("receipt", "test"): "TLF-R", ("credit_note", "live"): "LF-CN", ("credit_note", "test"): "TLF-CN"}
TITLE = {"invoice": "TAX INVOICE", "receipt": "PAYMENT RECEIPT", "credit_note": "CREDIT NOTE"}


def mode() -> str:
    return "test" if (payments.key_id() or "").startswith("rzp_test_") else "live"


def financial_year(at: datetime) -> str:
    local = at.astimezone(IST)
    start = local.year if local.month >= 4 else local.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


async def next_number(doc_type: str, doc_mode: str, at: datetime) -> str:
    fy = financial_year(at)
    counter = await db.counters.find_one_and_update(
        {"_id": f"{doc_type}:{doc_mode}:{fy}"}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    return f"{PREFIX[(doc_type, doc_mode)]}/{fy}/{counter['seq']:04d}"


def _rupees(paise: int) -> str:
    return f"{paise / 100:,.2f}"


async def issue_for_payment(user: dict, plan: dict, record: dict, payment_id: str) -> dict | None:
    """Create the invoice (or receipt) for a server-verified payment, exactly once per payment."""
    existing = await db.invoices.find_one({"payment_id": payment_id})
    if existing:
        return existing
    cfg, doc_mode, now = await get_config(), mode(), utcnow()
    taxed = bool(record.get("gst_applied")) and gst_applies(cfg, doc_mode == "test")
    doc_type = "invoice" if taxed else "receipt"
    profile = record.get("billing_profile") or user.get("billing_profile") or {}
    pos = profile.get("state_code") or cfg["supplier_state_code"]
    taxable = int(record.get("taxable_paise") or record.get("amount_inr", plan["price_inr"]) * 100)
    gst = int(record.get("gst_paise") or 0) if taxed else 0
    tax = split_tax(gst, float(record.get("gst_rate") or 0), cfg["supplier_state_code"], pos) if taxed else split_tax(0, 0, "x", "y")
    doc = {
        "id": str(uuid.uuid4()), "user_id": user["id"], "payment_id": payment_id, "plan_id": plan["id"], "type": doc_type,
        "mode": doc_mode, "issued_at": now, "financial_year": financial_year(now),
        "supplier": {k: cfg[k] for k in ("supplier_legal_name", "supplier_trade_name", "supplier_address", "supplier_state_code",
                                          "supplier_gstin", "supplier_email")},
        "config_verified": bool(cfg.get("verified")), "sac_code": cfg.get("sac_code") if taxed else "",
        "recipient": {"name": profile.get("company_name") or profile.get("name") or user.get("name", ""),
                      "contact": profile.get("name") or user.get("name", ""), "email": user["email"],
                      "address": ", ".join(x for x in (profile.get("address"), profile.get("city"), profile.get("pin")) if x),
                      "state_code": pos, "gstin": (profile.get("gstin") or "").upper(),
                      "registered": bool(profile.get("gstin"))},
        "place_of_supply": f"{STATES.get(pos, pos)} ({pos})",
        "description": f"LumioFlow {plan['name']} - {'monthly subscription' if plan['kind'] == 'recurring' else 'one-time package'}",
        "taxable_paise": taxable, "gst_rate": float(record.get("gst_rate") or 0) if taxed else 0.0, **tax,
        "total_paise": taxable + gst, "razorpay_payment_id": payment_id,
        "razorpay_ref": record.get("razorpay_order_id") or record.get("razorpay_subscription_id"),
    }
    for _ in range(3):
        doc["number"] = await next_number(doc_type, doc_mode, now)
        try:
            await db.invoices.insert_one(doc)
            return doc
        except DuplicateKeyError as exc:
            if "payment_id" in str(exc):
                return await db.invoices.find_one({"payment_id": payment_id})
    logger.error("Could not allocate invoice number for %s", payment_id)
    return None


async def issue_credit_note(invoice: dict, refund_id: str, refund_paise: int) -> dict | None:
    """Credit note against a Tax Invoice for a refund (proportional tax reversal)."""
    existing = await db.invoices.find_one({"refund_id": refund_id})
    if existing:
        return existing
    now, total = utcnow(), max(1, invoice["total_paise"])
    share = min(1.0, refund_paise / total)
    cn = {**{k: invoice[k] for k in ("user_id", "plan_id", "mode", "supplier", "config_verified", "sac_code", "recipient",
                                      "place_of_supply", "description", "gst_rate")},
          "id": str(uuid.uuid4()), "type": "credit_note", "issued_at": now, "financial_year": financial_year(now),
          "refund_id": refund_id, "payment_id": f"refund:{refund_id}", "original_invoice": invoice["number"],
          "razorpay_payment_id": invoice["razorpay_payment_id"], "razorpay_ref": refund_id}
    for key in ("taxable_paise", "cgst_paise", "sgst_paise", "igst_paise"):
        cn[key] = round(invoice.get(key, 0) * share)
    cn.update({k: invoice.get(k, 0.0) for k in ("cgst_rate", "sgst_rate", "igst_rate")})
    cn["total_paise"] = cn["taxable_paise"] + cn["cgst_paise"] + cn["sgst_paise"] + cn["igst_paise"]
    cn["number"] = await next_number("credit_note", invoice["mode"], now)
    try:
        await db.invoices.insert_one(cn)
    except DuplicateKeyError:
        return await db.invoices.find_one({"refund_id": refund_id})
    return cn


class _Pdf(FPDF):
    def multi_cell(self, w, h=None, text="", *args, **kwargs):  # always return to the left margin on a new line
        kwargs.setdefault("new_x", "LMARGIN")
        kwargs.setdefault("new_y", "NEXT")
        return super().multi_cell(w, h, text, *args, **kwargs)

    def footer(self):
        self.set_y(-14)
        self.set_font("Helvetica", "", 7)
        self.set_text_color(120)
        self.cell(0, 5, "LumioFlow - by Kuriq Technologies  |  support@lumioflow.io  |  lumioflow.io", align="C")


def _t(s: str) -> str:
    return (s or "").replace("—", "-").replace("–", "-").replace("₹", "INR ").encode("latin-1", "replace").decode("latin-1")


def render_pdf(inv: dict) -> bytes:
    pdf = _Pdf(format="A4")
    pdf.set_auto_page_break(True, 18)
    pdf.add_page()
    s, r = inv["supplier"], inv["recipient"]
    pdf.set_fill_color(229, 255, 0)
    pdf.rect(0, 0, 210, 6, "F")
    pdf.set_y(12)
    pdf.set_font("Helvetica", "B", 18)
    title = TITLE[inv["type"]] + (" (TEST - NOT VALID FOR TAX)" if inv["mode"] == "test" else "")
    pdf.cell(0, 9, _t(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    if inv["type"] == "receipt":
        pdf.multi_cell(0, 4.5, "This is a payment receipt, not a GST tax invoice. No GST was charged on this payment.")
    if inv["mode"] == "test":
        pdf.set_text_color(180, 30, 30)
        pdf.multi_cell(0, 4.5, "Razorpay TEST MODE document - no real money moved. Uses the separate TEST numbering sequence.")
        pdf.set_text_color(0)
    if inv["type"] != "receipt" and not inv.get("config_verified"):
        pdf.set_text_color(180, 30, 30)
        pdf.multi_cell(0, 4.5, "Tax configuration (SAC code / GST rate) not yet verified by the supplier.")
        pdf.set_text_color(0)
    pdf.ln(2)
    y0 = pdf.get_y()
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(95, 5, _t(s["supplier_legal_name"]), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8.5)
    pdf.multi_cell(95, 4.2, _t(f"{s['supplier_trade_name']}\n{s['supplier_address']}\nState: {STATES.get(s['supplier_state_code'], '')} "
                                f"({s['supplier_state_code']})\nGSTIN: {s['supplier_gstin']}\nEmail: {s['supplier_email']}"))
    pdf.set_xy(115, y0)
    no_label = {"invoice": "Invoice No.", "receipt": "Receipt No.", "credit_note": "Credit Note No."}[inv["type"]]
    meta = [(no_label, inv["number"]), ("Date", inv["issued_at"].astimezone(IST).strftime("%d %b %Y")),
            ("Place of supply", inv["place_of_supply"]), ("Reverse charge", "No"),
            ("Payment ref.", inv["razorpay_payment_id"])]
    if inv.get("original_invoice"):
        meta.append(("Against invoice", inv["original_invoice"]))
    for k, v in meta:
        pdf.set_x(115)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.cell(30, 4.8, _t(k))
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 4.8, _t(str(v)), new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(max(pdf.get_y(), y0 + 30) + 4)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(0, 5, "Bill to " + ("(Registered recipient - B2B)" if r["registered"] else "(Unregistered recipient - B2C)"),
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8.5)
    lines = [r["name"], r["address"], f"State: {STATES.get(r['state_code'], '')} ({r['state_code']})", r["email"]]
    if r["gstin"]:
        lines.append(f"GSTIN: {r['gstin']}")
    pdf.multi_cell(0, 4.2, _t("\n".join(x for x in lines if x)))
    pdf.ln(4)
    widths = (82, 22, 12, 36, 38)
    pdf.set_fill_color(11, 11, 11)
    pdf.set_text_color(255)
    pdf.set_font("Helvetica", "B", 8.5)
    for w, h in zip(widths, ("Description", "SAC", "Qty", "Taxable value (INR)", "Amount (INR)")):
        pdf.cell(w, 7, h, border=1, fill=True)
    pdf.ln()
    pdf.set_text_color(0)
    pdf.set_font("Helvetica", "", 8.5)
    row = (_t(inv["description"])[:60], inv.get("sac_code") or "-", "1", _rupees(inv["taxable_paise"]), _rupees(inv["taxable_paise"]))
    for w, v in zip(widths, row):
        pdf.cell(w, 7, v, border=1)
    pdf.ln(9)
    totals = [("Taxable value", inv["taxable_paise"])]
    if inv["type"] != "receipt":
        if inv["igst_paise"] or inv["igst_rate"]:
            totals.append((f"IGST @ {inv['igst_rate']:g}%", inv["igst_paise"]))
        else:
            totals += [(f"CGST @ {inv['cgst_rate']:g}%", inv["cgst_paise"]), (f"SGST @ {inv['sgst_rate']:g}%", inv["sgst_paise"])]
    totals.append(("Total" + (" (incl. GST)" if inv["type"] != "receipt" else ""), inv["total_paise"]))
    for i, (k, v) in enumerate(totals):
        pdf.set_x(110)
        pdf.set_font("Helvetica", "B" if i == len(totals) - 1 else "", 9)
        pdf.cell(52, 6, _t(k), border="B")
        pdf.cell(38, 6, _rupees(v), border="B", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)
    pdf.set_font("Helvetica", "", 8)
    pdf.multi_cell(0, 4, "This is a computer-generated document issued electronically. "
                   f"For {_t(s['supplier_legal_name'])} - Authorised Signatory.")
    return bytes(pdf.output())
