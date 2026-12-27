"""Session-local fictional dispatch ledger. Call operations under the session lock."""
import json
import re
import secrets
import time
from dataclasses import dataclass, field
from decimal import Decimal

from meisol.contracts import verify_action
from meisol.models import AuthorizationDecision, ProposedAction
from meisol.simulator import SessionBoundConfirmation

ID = r"[A-Z]{1,4}[0-9]{1,6}"
SCHEMA = {
    "type": "object",
    "properties": {
        "order_id": {"type": "string"},
        "customer": {"type": "string"},
        "authorized_quantity": {"type": "integer"},
    },
    "required": ["order_id", "customer", "authorized_quantity"],
}

_PENDING_RE = re.compile(
    r"pending|outstanding|remaining|remain|left|evlo|how\s+many|status|நிலுவை|மீதி|பார்க்க|enna\s+orders|बाकी|baki|పెండింగ్|ಬಾಕಿ|ബാക്കി",
    re.IGNORECASE,
)

_NEGATION_RE = re.compile(
    r"(?:\b(?:don'?t|do\s+not|didn'?t|never|stop|cancel|pannadheenga|pannathinga|"
    r"vendam|vendaam|venam|mat|nahi|nahin)\b"
    r"|வேண்டாம்|வேணாம்|பண்ணாதீங்க|அனுப்பாதீங்க|இல்லை|मत|नहीं"
    r"|చేయకండి|వద్దు|ಮಾಡಬೇಡಿ|ಮಾಡ್ಬೇಡಿ|ಬೇಡ|ചെയ്യരുത്|വേണ്ട)",
    re.IGNORECASE,
)

# Leading ("Not 50, send 15...") or trailing (", not 50") contrastive corrections.
_LEADING_CONTRAST_RE = re.compile(
    r"^\s*not\s+\d+(?:\.\d+)?(?:\s*(?:pieces?|pcs|பீஸ்|पीस))?\s*[,;]\s*",
    re.IGNORECASE,
)
_TRAILING_CONTRAST_RE = re.compile(
    r",\s*not\s+\d+(?:\.\d+)?(?:\s*(?:pieces?|pcs|பீஸ்|पीस))?\s*,?",
    re.IGNORECASE,
)

_DISPATCH_VERB_RE = re.compile(
    r"(?:\b(?:dispatch|ship|send|deliver|bhejo|bhej|pannunga|anuppunga)\b"
    r"|அனுப்புங்க|அனுப்பு|டிஸ்பாட்ச்|भेजो|भेज|डिस्पैच)",
    re.IGNORECASE,
)

_CONTEXT_REF_RE = re.compile(
    r"(?:\b(?:athula|adhula|athil|from\s+that|from\s+it|that\s+order|same\s+order|usme\s+se|isme\s+se)\b"
    r"|அதுல|அதில்|उसमें\s*से)",
    re.IGNORECASE,
)

_ORDER_ID_RE = re.compile(r"\b([A-Za-z]{1,4})-?([0-9]{1,6})\b")
_DISALLOWED_UNIT_RE = re.compile(
    r"(?<![A-Za-z0-9.\-])\d+(?:\.\d+)?\s*(?:box(?:es)?|packs?|packets?|cartons?|bundles?|dozens?|kg|g|grams?|litres?|liters?)\b",
    re.IGNORECASE,
)
_BARE_QTY_RE = re.compile(r"(?<![A-Za-z0-9.\-])(-?\d+(?:\.\d+)?)(?![A-Za-z0-9])")


class DeskError(ValueError):
    """Operator-safe validation message."""


def validate_po(fields):
    code, name, qty = (fields.get(k) for k in SCHEMA["required"])
    if not isinstance(code, str) or not re.fullmatch(ID, code):
        raise DeskError("Check the order ID. Use letters followed by digits, for example B17.")
    if not isinstance(name, str) or not 2 <= len(name.strip()) <= 70 or not name.isprintable():
        raise DeskError("A buyer name is required.")
    if type(qty) not in (int, float) or not 1 <= qty <= 999999 or int(qty) != qty:
        raise DeskError("The PO must specify a whole number of pieces.")
    return dict(code=code, customer=name.strip(), total=int(qty))


def extract_po(client, pdf):
    import io
    opts = {"timeout_in_seconds": 10, "max_retries": 0}
    job = client.doc_ai.extract(
        file=[("order.pdf", io.BytesIO(pdf), "application/pdf")],
        schema=json.dumps(SCHEMA),
        output_format="json",
        request_options=opts,
        instructions="Extract buyer as customer, order_id and authorized_quantity in pieces. Do not infer missing fields.",
    )
    for _ in range(10):
        time.sleep(1)
        status = client.doc_ai.get_status(job.job_id, request_options=opts).status
        if status == "completed":
            res = client.doc_ai.get_results(job.job_id, format="json", request_options=opts)
            return validate_po(res.model_dump()["result"])
        if status in ("failed", "error"):
            break
    raise DeskError("Extraction incomplete. Review the PDF and try again.")


def _extract_order_ids(text: str) -> tuple[list[str], str]:
    ids_found: list[str] = []
    scrubbed = text
    for m in _ORDER_ID_RE.finditer(text):
        prefix = m.group(1).upper()
        if prefix in ("RS", "INR", "NO", "PCS"):
            continue
        code = f"{prefix}{m.group(2)}"
        if code not in ids_found:
            ids_found.append(code)
        scrubbed = scrubbed.replace(m.group(0), " ")
    return ids_found, scrubbed


def _parse_dispatch_command(
    text: str,
    *,
    active_order: str | None = None,
) -> tuple[str, int, str | None, bool] | str:
    """Parse a constrained multilingual dispatch instruction deterministically.

    Returns `(code, qty, rejected_note, used_context)` on an unambiguous request,
    or an operator-safe message when negated, ambiguous, or unsupported.
    """
    rejected_note = None
    active_text = text

    lead = _LEADING_CONTRAST_RE.search(active_text)
    if lead:
        rejected_note = lead.group(0).strip(" ,;")
        active_text = _LEADING_CONTRAST_RE.sub("", active_text, count=1)
    else:
        trail = _TRAILING_CONTRAST_RE.search(active_text)
        if trail:
            rejected_note = trail.group(0).strip(" ,;")
            active_text = _TRAILING_CONTRAST_RE.sub(" ", active_text, count=1)

    if _NEGATION_RE.search(active_text):
        return "No dispatch. The instruction was negative."

    if not _DISPATCH_VERB_RE.search(active_text):
        return 'Please give one order and one quantity. Try “Dispatch 15 pieces for B17”.'

    if _DISALLOWED_UNIT_RE.search(active_text):
        return "Unit mismatch: orders are tracked in pieces only. Please specify the quantity in pieces."

    ids_found, scrubbed = _extract_order_ids(active_text)
    used_context = False
    if len(ids_found) > 1:
        return f"Multiple orders mentioned ({', '.join(ids_found)}). Please specify one order ID."
    if not ids_found:
        if _CONTEXT_REF_RE.search(active_text) or rejected_note is not None:
            if active_order:
                ids_found = [active_order]
                used_context = True
            else:
                return "No active order selected. Please specify the order ID (for example, B17)."
        else:
            return 'Please include one order ID, for example “Dispatch 15 pieces for B17”.'

    raw_qtys = [m.group(1) for m in _BARE_QTY_RE.finditer(scrubbed)]
    if len(raw_qtys) > 1:
        return f"Multiple quantities mentioned ({', '.join(raw_qtys)}). Please specify one quantity."
    if not raw_qtys:
        return 'Please give one order and one quantity. Try “Dispatch 15 pieces for B17”.'

    raw_q = raw_qtys[0]
    if "." in raw_q or raw_q.startswith("-"):
        return "Quantity must be a positive whole number of pieces."
    qty = int(raw_q)
    if not 1 <= qty <= 999999:
        return "Quantity must be between 1 and 999,999 pieces."

    return ids_found[0], qty, rejected_note, used_context


@dataclass
class Desk:
    orders: dict = field(
        default_factory=lambda: {
            "B17": dict(customer="MeiSol Demo Retail", total=200, sent=40, item="Cotton T-shirts"),
            "B70": dict(customer="Nila Textiles", total=120, sent=0, item="Rib knit tops"),
            "B71": dict(customer="Kaveri Stores", total=80, sent=60, item="Cotton shirts"),
        }
    )
    history: list = field(default_factory=list)
    version: int = 0
    pending: dict | None = None
    active_order: str | None = None
    speech: str = ""

    def view(self, message=""):
        return dict(
            ok=True,
            orders=self.orders,
            history=self.history,
            version=self.version,
            active_order=self.active_order,
            review=self.pending,
            message=message,
        )

    def stage(self, data):
        self.pending = dict(data, token=secrets.token_urlsafe(24), version=self.version, at=time.monotonic())
        return self.view(data["text"])

    def export_receipts(self) -> dict:
        return {
            "service": "MeiSol Business Verified Voice Receipts",
            "simulated_only": True,
            "confidential_data_included": False,
            "state_version": self.version,
            "active_order": self.active_order,
            "orders": self.orders,
            "receipts": self.history,
        }

    def operate(self, op, body, sid, ttl):
        if op == "state":
            return self.view()
        if op == "decision":
            p = self.pending
            if not p or body.get("token") != p["token"] or type(body.get("approve")) is not bool:
                raise DeskError("This receipt is no longer current. Review the order again.")
            self.pending = None
            if p["version"] != self.version or time.monotonic() - p["at"] > ttl:
                raise DeskError("Receipt expired. Please repeat the instruction.")
            if not body["approve"]:
                return self.view("Declined. No order changed.")
            code = p["code"]
            if p["kind"] == "dispatch":
                order = self.orders[code]
                action = ProposedAction("dispatch_order", identifier=code, quantity=Decimal(p["qty"]))
                auth = SessionBoundConfirmation(True, action, sid, p["version"]).to_explicit_authorization(
                    current_session_id=sid, current_state_version=self.version
                )
                verdict = verify_action(p["instruction"], action, explicit_authorization=auth)
                if verdict.decision != AuthorizationDecision.ALLOW or order["sent"] + p["qty"] > order["total"]:
                    raise DeskError("Dispatch could not be authorized.")
                before_sent = order["sent"]
                order["sent"] += p["qty"]
                remaining = order["total"] - order["sent"]
                msg = f'Order {code}: {p["qty"]} pieces dispatched. {remaining} pieces remaining.'
                detail = f'{before_sent}/{order["total"]} → {order["sent"]}/{order["total"]}'
                self.active_order = code
            else:
                self.orders[code] = p["record"]
                msg = f'Purchase order {code} saved for {p["record"]["total"]} pieces.'
                detail = f'{p["record"]["sent"]}/{p["record"]["total"]} authorized'
                self.active_order = code
            self.version += 1
            self.history.insert(
                0, dict(text=msg, detail=detail, kind=p["kind"], version=self.version, code=code)
            )
            del self.history[30:]
            return self.view(msg)
        self.pending = None
        if op == "note":
            for item in self.history:
                if item["kind"] == "dispatch" and item["version"] == body.get("version"):
                    return {**self.view("Hello. " + item["text"] + " Thank you."), "note": True}
            raise DeskError("Choose a completed dispatch.")
        if op == "po":
            code = body["code"]
            old = self.orders.get(code, {})
            if (old and old["customer"] != body["customer"]) or body["total"] < old.get("sent", 0):
                raise DeskError("Buyer mismatch or quantity below previous dispatches.")
            if not old and len(self.orders) >= 30:
                raise DeskError("This demo holds 30 orders.")
            record = dict(
                customer=body["customer"],
                total=body["total"],
                sent=old.get("sent", 0),
                item=old.get("item", "Pieces"),
            )
            self.active_order = code
            return self.stage(
                dict(
                    kind="po",
                    code=code,
                    record=record,
                    text=f'{body["origin"]} · {code} · {record["customer"]} · {record["total"]} authorized, {record["sent"]} already sent.',
                )
            )
        text = body.get("text")
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 300:
            raise DeskError("Enter a short order instruction.")
        text = text.strip().rstrip(".?!।").strip()

        if _PENDING_RE.search(text) and not _DISPATCH_VERB_RE.search(text):
            ids_in_q, _ = _extract_order_ids(text)
            if len(ids_in_q) == 1:
                code = ids_in_q[0]
                if code not in self.orders:
                    return self.view("Order not found. Review its purchase order first.")
                o = self.orders[code]
                left = o["total"] - o["sent"]
                self.active_order = code
                return self.view(
                    f'Order {code} ({o["customer"]}): {o["sent"]} of {o["total"]} dispatched, {left} pieces remaining.'
                )
            # Multi-order query does not pick a single active order.
            self.active_order = None
            rows = [f'{k}, {v["total"]-v["sent"]} pieces' for k, v in self.orders.items() if v["sent"] < v["total"]]
            return self.view(f"{len(rows)} pending orders. " + ". ".join(rows))

        parsed = _parse_dispatch_command(text, active_order=self.active_order)
        if isinstance(parsed, str):
            return self.view(parsed)
        code, qty, rejected_note, used_context = parsed
        if code not in self.orders:
            return self.view("Order not found. Review its purchase order first.")
        self.active_order = code
        instruction = f"Dispatch {qty} pieces for order {code}."
        action = ProposedAction("dispatch_order", identifier=code, quantity=Decimal(qty))
        verdict = verify_action(instruction, action)
        if verdict.semantic_verdict.value != "VERIFIED" or verdict.decision != AuthorizationDecision.CLARIFY:
            return self.view("Please clarify the dispatch details.")
        order = self.orders[code]
        left = order["total"] - order["sent"]
        if qty > left:
            return self.view(f"Dispatch blocked. Only {left} pieces remain on {code}. No changes made.")
        notes = []
        if used_context:
            notes.append(f"from active order {code}")
        if rejected_note:
            notes.append(f"ignored: {rejected_note}")
        extra = f" ({'; '.join(notes)})" if notes else ""
        return self.stage(
            dict(
                kind="dispatch",
                code=code,
                qty=qty,
                instruction=instruction,
                text=f"Dispatch {qty} pieces for order {code}? {left - qty} pieces will remain.{extra}",
            )
        )
