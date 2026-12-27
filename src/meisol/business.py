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
SCHEMA = {"type":"object","properties":{"order_id":{"type":"string"},"customer":{"type":"string"},
          "authorized_quantity":{"type":"integer"}},"required":["order_id","customer","authorized_quantity"]}


class DeskError(ValueError):
    """Operator-safe validation message."""


def validate_po(fields):
    code, name, qty = (fields.get(k) for k in SCHEMA["required"])
    if not isinstance(code, str) or not re.fullmatch(ID, code):
        raise DeskError("Check the order ID. Use letters followed by digits, for example B17.")
    if not isinstance(name, str) or not 2 <= len(name.strip()) <= 70 or not name.isprintable():
        raise DeskError("A buyer name is required.")
    if type(qty) not in (int,float) or not 1 <= qty <= 999999 or int(qty) != qty:
        raise DeskError("The PO must specify a whole number of pieces.")
    return dict(code=code, customer=name.strip(), total=int(qty))


def extract_po(client, pdf):
    import io
    opts = {"timeout_in_seconds": 10, "max_retries": 0}
    job = client.doc_ai.extract(file=[("order.pdf",io.BytesIO(pdf),"application/pdf")],
        schema=json.dumps(SCHEMA), output_format="json", request_options=opts,
        instructions="Extract buyer as customer, order_id and authorized_quantity in pieces. Do not infer missing fields.")
    for _ in range(10):
        time.sleep(1)
        status = client.doc_ai.get_status(job.job_id, request_options=opts).status
        if status == "completed":
            res = client.doc_ai.get_results(job.job_id, format="json", request_options=opts)
            return validate_po(res.model_dump()["result"])
        if status in ("failed","error"):
            break
    raise DeskError("Extraction incomplete. Review the PDF and try again.")


@dataclass
class Desk:
    orders: dict = field(default_factory=lambda: {
        "B17": dict(customer="MeiSol Demo Retail",total=200,sent=40,item="Cotton T-shirts"),
        "B70": dict(customer="Nila Textiles",total=120,sent=0,item="Rib knit tops"),
        "B71": dict(customer="Kaveri Stores",total=80,sent=60,item="Cotton shirts")})
    history: list = field(default_factory=list)
    version: int = 0
    pending: dict | None = None
    speech: str = ""

    def view(self, message=""):
        return dict(ok=True, orders=self.orders, history=self.history, version=self.version,
                    review=self.pending, message=message)

    def stage(self, data):
        self.pending = dict(data, token=secrets.token_urlsafe(24), version=self.version, at=time.monotonic())
        return self.view(data["text"])

    def operate(self, op, body, sid, ttl):
        if op == "state":
            return self.view()
        if op == "decision":
            p = self.pending
            if not p or body.get("token") != p["token"] or type(body.get("approve")) is not bool:
                raise DeskError("This receipt is no longer current. Review the order again.")
            self.pending = None
            if p["version"] != self.version or time.monotonic()-p["at"] > ttl:
                raise DeskError("Receipt expired. Please repeat the instruction.")
            if not body["approve"]:
                return self.view("Declined. No order changed.")
            code = p["code"]
            if p["kind"] == "dispatch":
                order = self.orders[code]
                action = ProposedAction("dispatch_order",identifier=code,quantity=Decimal(p["qty"]))
                auth = SessionBoundConfirmation(True,action,sid,p["version"]).to_explicit_authorization(
                    current_session_id=sid,current_state_version=self.version)
                verdict = verify_action(p["instruction"], action, explicit_authorization=auth)
                if verdict.decision != AuthorizationDecision.ALLOW or order["sent"]+p["qty"] > order["total"]:
                    raise DeskError("Dispatch could not be authorized.")
                order["sent"] += p["qty"]
                msg = f'Order {code}: {p["qty"]} pieces dispatched. {order["total"]-order["sent"]} pieces remaining.'
            else:
                self.orders[code] = p["record"]
                msg = f'Purchase order {code} saved for {p["record"]["total"]} pieces.'
            self.version += 1
            self.history.insert(0, dict(text=msg,kind=p["kind"],version=self.version,code=code))
            del self.history[30:]
            return self.view(msg)
        self.pending = None
        if op == "note":
            for item in self.history:
                if item["kind"] == "dispatch" and item["version"] == body.get("version"):
                    return {**self.view("Hello. " + item["text"] + " Thank you."), "note":True}
            raise DeskError("Choose a completed dispatch.")
        if op == "po":
            code = body["code"]
            old = self.orders.get(code,{})
            if (old and old["customer"] != body["customer"]) or body["total"] < old.get("sent",0):
                raise DeskError("Buyer mismatch or quantity below previous dispatches.")
            if not old and len(self.orders)>=30:
                raise DeskError("This demo holds 30 orders.")
            record = dict(customer=body["customer"],total=body["total"],sent=old.get("sent",0),item=old.get("item","Pieces"))
            return self.stage(dict(kind="po",code=code,record=record,
                text=f'{body["origin"]} · {code} · {record["customer"]} · {record["total"]} authorized, {record["sent"]} already sent.'))
        text = body.get("text")
        if not isinstance(text,str) or not 1 <= len(text.strip()) <= 300:
            raise DeskError("Enter a short order instruction.")
        text = text.strip().rstrip(".?!").strip()
        if re.search(r"pending|outstanding|நிலுவை|बाकी",text,re.I):
            rows = [f'{k}, {v["total"]-v["sent"]} pieces' for k,v in self.orders.items() if v["sent"]<v["total"]]
            return self.view(f"{len(rows)} pending orders. " + ". ".join(rows))
        if re.search(r"don't|do not|never|pannadheenga|vendam|வேண்டாம்|मत",text,re.I):
            return self.view("No dispatch. The instruction was negative.")
        match = re.fullmatch(rf"(?:please )?(?:dispatch|ship) ([1-9][0-9]{{0,5}}) pieces? (?:for )?(?:order )?({ID})",text,re.I|re.ASCII)
        if match:
            qty,code = match.groups()
        else:
            match = re.fullmatch(rf"({ID}) (?:order(?:-la| la)? )?([1-9][0-9]{{0,5}}) pieces? dispatch(?: pannunga)?",text,re.I|re.ASCII)
            if not match:
                return self.view("Please give one order and one quantity. Try “Dispatch 15 pieces for B17”.")
            code,qty = match.groups()
        code,qty = code.upper(),int(qty)
        if code not in self.orders:
            return self.view("Order not found. Review its purchase order first.")
        instruction = f"Dispatch {qty} pieces for order {code}."
        action = ProposedAction("dispatch_order",identifier=code,quantity=Decimal(qty))
        verdict = verify_action(instruction,action)
        if verdict.semantic_verdict.value != "VERIFIED" or verdict.decision != AuthorizationDecision.CLARIFY:
            return self.view("Please clarify the dispatch details.")
        order = self.orders[code]
        left = order["total"]-order["sent"]
        if qty > left:
            return self.view(f"Dispatch blocked. Only {left} pieces remain on {code}. No changes made.")
        return self.stage(dict(kind="dispatch",code=code,qty=qty,instruction=instruction,
            text=f"Dispatch {qty} pieces for order {code}? {left-qty} pieces will remain."))
