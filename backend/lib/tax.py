"""GST configuration, GSTIN validation and tax computation (CGST Rule 46 / IGST Act place-of-supply).

Nothing here is invented: supplier details, SAC code and GST rate come only from the admin-edited
`settings` doc {_id: "tax"}. Until `verified` is true, LIVE payments get a plain Payment Receipt
(no GST charged); TEST-mode payments may use the unverified config so the flow can be exercised,
and every such document is watermarked TEST.
"""

import re

from lib.db import db

# GST state codes (first two digits of a GSTIN).
STATES: dict[str, str] = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand",
    "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim",
    "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura", "17": "Meghalaya",
    "18": "Assam", "19": "West Bengal", "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh",
    "24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra", "29": "Karnataka",
    "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh", "97": "Other Territory",
}

GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# Supplier particulars supplied by the owner (Kuriq Technologies). SAC code and rate are left empty on
# purpose — they must be entered and verified in Admin → Tax & invoicing.
SUPPLIER_DEFAULTS = {
    "supplier_legal_name": "KURIQ TECHNOLOGIES",
    "supplier_trade_name": "LumioFlow — by Kuriq Technologies",
    "supplier_address": "B/121, Garden City, Kosamadi, Ankleshwar, District Bharuch, Gujarat 393001",
    "supplier_state_code": "24",
    "supplier_gstin": "24GNHPP0115B1ZK",
    "supplier_email": "support@lumioflow.io",
    "sac_code": "",
    "gst_rate": None,
    "prices_exclusive_of_gst": True,
    "verified": False,
    "verified_by": "",
    "verified_at": None,
}


def gstin_checksum_ok(gstin: str) -> bool:
    """Official GSTIN check digit (mod-36, alternating weights)."""
    total = 0
    for i, ch in enumerate(gstin[:14]):
        v = _CHARS.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return _CHARS[(36 - total % 36) % 36] == gstin[14]


def validate_gstin(gstin: str) -> str | None:
    """Returns an error message, or None when the GSTIN is structurally valid."""
    g = gstin.strip().upper()
    if not GSTIN_RE.match(g):
        return "GSTIN must be 15 characters, e.g. 24ABCDE1234F1Z5."
    if g[:2] not in STATES:
        return "GSTIN starts with an unknown state code."
    if not gstin_checksum_ok(g):
        return "GSTIN check digit doesn't match — please re-check the number."
    return None


async def get_config() -> dict:
    doc = await db.settings.find_one({"_id": "tax"}) or {}
    return {**SUPPLIER_DEFAULTS, **{k: v for k, v in doc.items() if k != "_id"}}


def config_complete(cfg: dict) -> bool:
    return bool(cfg.get("supplier_gstin") and cfg.get("supplier_legal_name") and cfg.get("supplier_address")
                and cfg.get("supplier_state_code") and cfg.get("sac_code") and cfg.get("gst_rate") is not None)


def gst_applies(cfg: dict, test_mode: bool) -> bool:
    """GST is charged + a Tax Invoice issued only with a complete config that is verified (or in TEST mode)."""
    return config_complete(cfg) and (bool(cfg.get("verified")) or test_mode)


def amounts(price_inr: int, cfg: dict, test_mode: bool) -> dict:
    """Paise amounts for a plan. GST is added on top of the listed price when prices are exclusive."""
    base = int(price_inr) * 100
    if not gst_applies(cfg, test_mode):
        return {"taxable_paise": base, "gst_paise": 0, "total_paise": base, "gst_rate": 0.0, "gst_applied": False}
    rate = float(cfg["gst_rate"])
    if cfg.get("prices_exclusive_of_gst", True):
        taxable = base
        gst = round(base * rate / 100)
    else:
        taxable = round(base * 100 / (100 + rate))
        gst = base - taxable
    return {"taxable_paise": taxable, "gst_paise": gst, "total_paise": taxable + gst, "gst_rate": rate, "gst_applied": True}


def split_tax(gst_paise: int, rate: float, supplier_state: str, place_of_supply: str) -> dict:
    """Intra-state → CGST + SGST (half each); inter-state → IGST."""
    if supplier_state == place_of_supply:
        cgst = gst_paise // 2
        return {"supply_type": "intra", "cgst_rate": rate / 2, "sgst_rate": rate / 2, "igst_rate": 0.0,
                "cgst_paise": cgst, "sgst_paise": gst_paise - cgst, "igst_paise": 0}
    return {"supply_type": "inter", "cgst_rate": 0.0, "sgst_rate": 0.0, "igst_rate": rate,
            "cgst_paise": 0, "sgst_paise": 0, "igst_paise": gst_paise}
