"""Parsers for Google Shopping (udm=28) pages as a replayed identity receives
them (desktop layout, hl=en). Verified 2026-09-26 against live pages.

Results pages (search / deals / department browse / the shopping home)
----------------------------------------------------------------------
Product cards are DOM-only (no JSON): `div[data-cid][data-oid]` carrying
five ids (data-cid catalogid, data-pid productid, data-gid gpcid, data-oid
headline offer docid, data-iid image docid; offer-only listings have an
empty data-cid). No card carries a link — the product viewer is opened by
JS; parsers build the viewer link from the ids. Text hooks (obfuscated
class names of that day): .gkQHve title, .lmQWe price, .DoCHT compare-at
price ("Was $190" / "$190") or typical price ("Usually $35"), .NkyFue
discount badge, .YOpUbb other badges ("LOW PRICE"), .WJMUdc seller,
.Ludoze "& more", .ybnj7e delivery, .l9Ycjb returns, .W0uRhb condition,
.yi40Hd rating, .RDApEe review count. Thumbnails: the first few are inline
data URIs (`var s='data:…';var ii=[…]`), the rest https URLs in
`google.ldi={id: url}`.

The filter rail is a list of groups (heading `span[jsname=r4nke]`) of chip
links `/search?q=<rewritten>&udm=28&shoprs=<token>`; see tokens.py.

Product viewer (/search?…&ibp=oshop&prds=…)
--------------------------------------------
The whole product state is ONE jsdata map `(function(){var m={…}` whose
largest entry is [ …, [6] = ProductDetailsResult ] — the same positional
message the offers XHR (/async/oapv) answers. Positions used (P = that
message):
  P[0] title  P[2] brand  P[11] ids [imageDocid, catalogid, productid,
  headlineOfferDocid, _, gpcid, mid, …, {"43": oapvfc, "44": xsrf}]
  P[50] / P[68] related shelves ("More options" / "Lower-priced options"),
        items [.., [12] = card message]
  P[61][0]{…}[5] full-size images [[url, w, h], …]
  P[70][0][0] discussions & forums threads
  P[71] variants [[name, [[label, selected, available, _, token, _, [thumb…]]…]]…]
  P[81][0] offers block: [0] offers, [4] total offer count,
        [19] price insights: [0] ["$109", "$208", axis_lo, typical_lo,
        typical_hi, axis_hi, …] micros, [6][0] base64 price history
        (one series per store), [6][1] currency, [6][9] base64 events
  P[93][0][1][0] description
Offer (P[81][0][0][i], 88 positions): [0] docid, [1] [merchant, merchant id],
[2][0] merchant URL, [8] favicon block, [24] merchant rating block,
[26][0] offer details ([9] price micros, [10] currency, [27] strike price,
[28] title, [47][0] attributes), [48] price texts, [49]/[51] availability /
delivery / returns, [60][0] payment methods, [61] discount, [82] badge.

The product's own star rating is not in the model: it is read from the
`data-attrid="product_rating"` aria-label when Google renders it (most
product viewers no longer do, 2026-09-26).

Store pages (/storepages?q=<domain>&c=<CC>&v=19)
------------------------------------------------
AF_initDataCallback blocks: ds:2 return policy, ds:4 badge + third-party
ratings, ds:6 rating / name / socials / site / logo, ds:7 star
histogram, ds:9 trending products, ds:10 topic insights, ds:11 highlighted
reviews, ds:12 the store's social videos, ds:13 video reviews, ds:14
Google-sourced reviews ([1] next cursor, [2] reviews), ds:15 AI summary,
ds:17 web mentions (Reddit…) ([1] cursor, [2] items). Review pages come
from the IJk5Wc batchexecute RPC ([1] next cursor, [2] items).
"""
import re
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from google_search.shared import at, to_int

SITE = "https://www.google.com"

# ---- money -------------------------------------------------------------------------------------

COUNTRY_CURRENCY = {
    "US": "USD", "CA": "CAD", "AU": "AUD", "NZ": "NZD", "GB": "GBP", "IE": "EUR", "DE": "EUR", "FR": "EUR",
    "ES": "EUR", "IT": "EUR", "NL": "EUR", "BE": "EUR", "AT": "EUR", "PT": "EUR", "FI": "EUR", "GR": "EUR",
    "LU": "EUR", "SK": "EUR", "SI": "EUR", "EE": "EUR", "LV": "EUR", "LT": "EUR", "IN": "INR", "JP": "JPY",
    "KR": "KRW", "BR": "BRL", "MX": "MXN", "CH": "CHF", "SE": "SEK", "NO": "NOK", "DK": "DKK", "PL": "PLN",
    "TR": "TRY", "ZA": "ZAR", "SG": "SGD", "HK": "HKD", "MY": "MYR", "ID": "IDR", "PH": "PHP", "TH": "THB",
    "VN": "VND", "AE": "AED", "SA": "SAR", "IL": "ILS", "CZ": "CZK", "HU": "HUF", "RO": "RON", "AR": "ARS",
    "CL": "CLP", "CO": "COP", "PE": "PEN", "TW": "TWD", "UA": "UAH", "EG": "EGP", "NG": "NGN", "PK": "PKR",
}
_SYMBOLS = [("US$", "USD"), ("CA$", "CAD"), ("C$", "CAD"), ("AU$", "AUD"), ("A$", "AUD"), ("NZ$", "NZD"),
            ("HK$", "HKD"), ("S$", "SGD"), ("R$", "BRL"), ("MX$", "MXN"), ("NT$", "TWD"), ("£", "GBP"),
            ("€", "EUR"), ("¥", "JPY"), ("₹", "INR"), ("Rs", "INR"), ("₩", "KRW"), ("₽", "RUB"), ("₺", "TRY"),
            ("₱", "PHP"), ("₫", "VND"), ("฿", "THB"), ("₪", "ILS"), ("zł", "PLN"), ("Kč", "CZK"),
            ("Ft", "HUF"), ("lei", "RON"), ("CHF", "CHF"), ("RM", "MYR"), ("Rp", "IDR"), ("AED", "AED"),
            ("SAR", "SAR"), ("kr", None), ("$", None)]
_ISO_RE = re.compile(r"\b([A-Z]{3})\b")
_NUM_RE = re.compile(r"\d[\d.,   ]*")


def parse_amount(value):
    """'$1,234.56' | '1.234,56 €' | '₹ 12,499' | 'Free' -> float (Free -> 0.0)."""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    s = str(value)
    if s.strip().lower() == "free":
        return 0.0
    m = _NUM_RE.search(s)
    if not m:
        return None
    num = re.sub(r"[   ]", "", m.group(0)).rstrip(".,")
    if "," in num and "." in num:
        dec = "," if num.rfind(",") > num.rfind(".") else "."
        num = num.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in num:
        tail = num.rsplit(",", 1)[1]
        num = num.replace(",", ".") if len(tail) in (1, 2) and num.count(",") == 1 else num.replace(",", "")
    elif num.count(".") > 1 or (num.count(".") == 1 and len(num.rsplit(".", 1)[1]) == 3 and s.strip()[-1:] in "€ "):
        num = num.replace(".", "")
    try:
        return float(num)
    except ValueError:
        return None


def currency_of(value, country=None):
    """ISO currency of a price string; a bare "$" / "kr" follows `country`."""
    s = str(value or "")
    iso = _ISO_RE.search(s)
    if iso and iso.group(1) not in ("OFF", "USA"):
        return iso.group(1)
    for symbol, code in _SYMBOLS:
        if symbol in s:
            return code or COUNTRY_CURRENCY.get((country or "US").upper())
    return None




def micros(value):
    """Google price micros (104970000) -> 104.97."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return round(value / 1e6, 2)








# ---- links ----------------------------------------------------------------------------------







def strip_tracking(url):
    """Merchant links carry Google's click-tracking `srsltid` param: drop it."""
    if not url or "srsltid" not in url:
        return url
    parsed = urlparse(url)
    query = [(k, v) for k, v in parse_qs(parsed.query, keep_blank_values=True).items() if k != "srsltid"]
    return urlunparse(parsed._replace(query=urlencode([(k, x) for k, vs in query for x in vs])))






# ---- results pages: cards ---------------------------------------------------------------------













# ---- results pages: filter rail ----------------------------------------------------------------











# ---- product viewer -----------------------------------------------------------------------------





























# ---- price insights / history --------------------------------------------------------------------









# ---- related shelves / discussions -------------------------------------------------------------------





def discussions(model):
    out = []
    threads = at(model, 70, 0, 0)
    if not isinstance(at(threads, 0, 2, 0), str):     # tolerate one level less nesting
        threads = at(model, 70, 0)
    for thread in (threads or []):
        title, link = at(thread, 2, 0), at(thread, 2, 1)
        if not isinstance(title, str):
            continue
        comments = []
        for c in (at(thread, 8) or []):
            body = at(c, 1, 0)
            if isinstance(body, str) and body:
                comments.append({"text": body.strip(), "link": at(c, 1, 1), "votes": to_int(at(c, 2)),
                                 "is_top_answer": at(c, 0) == 1})
        out.append({
            "title": title,
            "link": link,
            "source": {"name": at(thread, 3, 0), "domain": at(thread, 3, 1)},
            "community": {"name": at(thread, 5, 0), "link": at(thread, 5, 1)} if at(thread, 5, 0) else None,
            "age": at(thread, 9) if isinstance(at(thread, 9), str) else None,
            "votes": to_int(at(thread, 6)),
            "comment_count": to_int(at(thread, 7)),
            "top_comments": comments,
        })
    return out








# ---- store pages ----------------------------------------------------------------------------------















# ---- home -------------------------------------------------------------------------------------------





