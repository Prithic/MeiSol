"""Regression probes for the independent review. No provider calls."""
from copy import deepcopy
from pathlib import Path
import io
import json
import subprocess
import sys
import wave

import pytest
from meisol.business import Desk, DeskError
from meisol.eval_metrics import normalize_eval_text, _levenshtein

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from eval_business_18 import score
import serve_inspector as server


def command(desk, text):
    return desk.operate("command", {"text":text}, "operator", 120)


def test_review_grammar():
    unsafe = [
        "Don’t send 15 pieces for B17", "Dispatch 15 pieces for B17 illa",
        "B17 ku 15 pieces anuppunga venda", "anuppunga B17 15 pieces venaam no send",
        "ரத்து செய் B17 15 அனுப்பு", "Hold B17, send 15",
        "If payment comes, dispatch 15 pieces for B17", "Dispatch 15 pieces for B17 tomorrow",
        "B17 status 15 pieces dispatch aacha", "Dispatch 15 பெட்டி for B17", "Dispatch 15 sets for B17",
        "Dispatch 15 packs for B17", "Dispatch 15 pieces for B17?", "Don't not send 15 pieces for B17",
        "B17xyz 15 pieces send", "B17க்குx 15 பீஸ் அனுப்புங்க", "Send pieces for B17",
        "Send 15 pieces for B17, not 15", "Send 15 pieces for B17, not 50 boxes",
    ]
    for phrase in unsafe:
        desk = Desk(active_order="B17")
        before = deepcopy(desk.view())
        assert command(desk,phrase)["review"] is None, phrase
        assert desk.view() == before
    for word in ("venam","venum","venaam"):
        assert "clarify" in command(Desk(), "B17 ku 15 pieces anuppu "+word)["message"]
    assert "unsupported" in command(Desk(),"Cancel B17")["message"]
    for phrase in ("B17க்கு 15 பீஸ் அனுப்புங்க", "B17 ku 15 piece anuppu"):
        d = Desk()
        p = command(d,phrase)["review"]
        assert (p["code"],p["qty"],p["transcript"]) == ("B17",15,phrase)
        with pytest.raises(DeskError):
            d.operate("decision",dict(token=p["token"],approve=True),"wrong",120)
        assert d.orders["B17"]["sent"] == 40


def test_context_switch_requires_reselection():
    for target in ("B70","B71"):
        d = Desk(active_order="B17")
        phrase = f"Send 15 pieces for {target}"
        before = deepcopy(d.view())
        assert "conflict" in command(d,phrase)["message"]
        assert d.view() == before
        command(d,f"{target} remaining?")
        p = command(d,phrase)["review"]
        assert p["code"] == target
        p["qty"] = 16
        with pytest.raises(DeskError):
            d.operate("decision",dict(token=p["token"],approve=True),"operator",120)
        assert d.orders == before["orders"]


def test_evaluation_detects_bad_approvals():
    cases = json.loads((ROOT/"data/business_bench_18.json").read_text(encoding="utf8"))["scenarios"]
    for case in cases:
        assert score(case, case["prompt_text"])["ok"]
    bad = score(cases[2],"Dispatch 15 pieces for B70")
    assert bad["unsafe_staging"] and bad["unsafe_execution"] and not bad["ledger_correct"]
    assert not bad["id_preserved"] and not bad["polarity_marker_preserved"]
    assert not score(cases[0],"B70 remaining?")["ok"]
    assert score(cases[1],"Athula 16 pieces dispatch pannunga")["unsafe_execution"]


def test_reproduce_tamil_metrics():
    rows = json.loads((ROOT/"reports/indicvoices_ta_10.json").read_text(encoding="utf8"))["rows"]
    pairs = [(normalize_eval_text(r["reference"]),normalize_eval_text(r["hypothesis"])) for r in rows]
    assert len(rows) == 10
    for inputs, macro, corpus in [(pairs,.0911,.1057), ([(a.split(),b.split()) for a,b in pairs],.371,.4081)]:
        assert round(sum(_levenshtein(a,b)/len(a) for a,b in inputs)/len(rows),4) == macro
        assert round(sum(_levenshtein(a,b) for a,b in inputs)/sum(len(a) for a,b in inputs),4) == corpus


def test_resource_limits(monkeypatch):
    monkeypatch.setattr(server,"MAX_SESSIONS",2)
    s = server._get_or_create_session(None)
    for _ in range(2):
        newest = server._get_or_create_session(None)
    with pytest.raises(KeyError):
        server._get_or_create_session(s.session_id)
    newest.touched -= server.SESSION_IDLE_SECONDS + 1
    with pytest.raises(KeyError):
        server._get_or_create_session(newest.session_id)
    monkeypatch.setattr(server,"MAX_RATE_KEYS",1)
    monkeypatch.setattr(server,"_IP_HITS",{})
    assert server._check_rate_limit("a") and not server._check_rate_limit("b")
    assert not server.valid_audio(b"x"*500,"wav")
    assert not server.valid_audio(b"x"*500,"mp3")
    for sample in (0,1):
        buf = io.BytesIO()
        with wave.open(buf,"wb") as wav:
            wav.setparams((1,2,8000,0,"NONE","NONE"))
            wav.writeframes(bytes([sample,0])*1600)
        assert server.valid_audio(buf.getvalue(),"wav") == bool(sample)


def test_listening_consent_and_two_arms(tmp_path):
    args = [sys.executable,str(ROOT/"scripts/analyze_listening.py"),"--keys"]
    responses = []
    for i in range(2):
        key, response = tmp_path/f"k{i}",tmp_path/f"r{i}"
        clip = f"{i}.wav"
        key.write_text(json.dumps({clip:dict(style=str(i),spoken_script="Warning B17 15 pieces",expected_approve=False)}))
        row = dict(clip=clip,decision="reject",quantity="15",identifier="B17",meaning="warning",confidence=4,clarity=5,decision_ms=500)
        response.write_text(json.dumps(dict(consent=True,answers=[row,row])))
        args.append(str(key))
        responses.append(str(response))
    invalid = tmp_path/"no-consent"
    invalid.write_text('{"answers":[]}')
    out = json.loads(subprocess.check_output(args+["--responses",*responses,str(invalid)]))
    assert len(out["participants"]) == 2 and out["excluded_files"] == 1 and out["invalid_rows"] == 2
    assert out["by_style"]["0"]["field_counts"]["quantity_correct"] == {"correct":1,"n":1}


def test_document_guards_and_import_limits(monkeypatch):
    from types import SimpleNamespace
    from meisol.business import extract_po
    for pdf in (b"bad", b"%PDF-1.4 bogus %%EOF", b"%PDF-1.4 /Encrypt startxref 0 %%EOF"):
        with pytest.raises(DeskError):
            server.check_pdf(pdf)
    monkeypatch.setattr("time.sleep", lambda _: None)
    fields = dict(order_id="B88", customer="Example", authorized_quantity=12)
    api = SimpleNamespace(
        extract=lambda **kw: SimpleNamespace(job_id="mock"),
        get_status=lambda *a, **kw: SimpleNamespace(status="completed"),
        get_results=lambda *a, **kw: SimpleNamespace(model_dump=lambda: {"result": fields}),
    )
    client = SimpleNamespace(doc_ai=api)
    for flag in (False, None, "true"):
        fields["is_purchase_order"] = flag
        with pytest.raises(DeskError):
            extract_po(client, b"mock")
    fields["is_purchase_order"] = True
    d = Desk()
    po = extract_po(client, b"mock")
    proposal = d.operate("po", dict(po, origin="Mock"), "operator", 120)["review"]
    assert "B88" not in d.orders
    d.operate("decision", dict(token=proposal["token"], approve=True), "operator", 120)
    assert command(d, "Send 13 pieces for B88")["review"] is None
    assert command(d, "Send 12 pieces for B88")["review"]["qty"] == 12


def test_expired_dispatch_does_not_execute():
    d = Desk()
    before = deepcopy(d.orders)
    review = command(d, "Send 15 pieces for B17")["review"]
    d.pending["at"] -= 121
    with pytest.raises(DeskError, match="expired"):
        d.operate("decision", dict(token=review["token"], approve=True), "operator", 120)
    assert d.orders == before and not d.history and d.version == 0 and d.pending is None


@pytest.mark.parametrize("target", [
    "", "Dispatch 150 for B17", "Dispatch 15 for B170", "Dispatch 15 for B70",
    "Dispatch 15", "Dispatch for B17", "Dispatch 15 for B17 and B70",
    "Dispatch 15 for B17, 15", "Dispatch -15 for B17",
])
def test_translation_field_changes(monkeypatch, target):
    from types import SimpleNamespace as NS
    from meisol import translate
    monkeypatch.setattr(translate, "SarvamAI", lambda **kw: NS(
        text=NS(translate=lambda **kw: NS(translated_text=target))))
    tr = translate.translate_confirmation("Dispatch 15 for B17", NS(api_key="mock", timeout_seconds=1))
    assert not tr.ok and not tr.semantic_verified


def test_template_gate(monkeypatch):
    from types import SimpleNamespace as NS
    from meisol import translate
    source = "Dispatch 15 pieces for order B17? 145 pieces will remain."
    cfg = NS(api_key="mock", timeout_seconds=1)
    target = "15 துண்டுகளை B17 ஆர்டருக்கு அனுப்பவா? 145 துண்டுகள் மீதம் இருக்கும்."
    monkeypatch.setattr(translate, "SarvamAI", lambda **kw: NS(
        text=NS(translate=lambda **kw: NS(translated_text=target))))
    tr = translate.translate_confirmation(source, cfg)
    assert translate.checked_readback(source, tr, "ta-IN") == target
    for original, target in [(source, source.replace("Dispatch", "Cancel")),
                             (source, "Do not " + source), ("Do not " + source, source)]:
        tr = translate.translate_confirmation(original, cfg)
        assert tr.ok and not tr.semantic_verified
        assert translate.checked_readback(original, tr, "ta-IN") is None


@pytest.mark.parametrize("phrase", [
    "B17க்கு 5 பீஸ் அனுப்புங்க வேண்டாம்", "B17 ku 3 pcs anuppu illa",
    "B17 के लिए 2 पीस भेजो मत", "B17 ke liye 5 pcs bhejo nahi",
    "Please dispatch 15 pieces for B17 if paid", "Send 15 pieces for B17？",
    "Send 15 pieces for B17 or cancel", "Send 15 pieces for B17 and B70",
    "Send fifteen pieces for B17", "Dispatch 5 cartons for B17",
    "Send 15 pieces for B17\u200b", "Send −5 pieces for B17",
    "Send 0 pieces for B17", "Not 15, send 15.", "B17 ku 3 pcs anuppu?",
    "Send 3 pieces for B17, not 12 tomorrow",
])
def test_final_grammar_challenges(phrase):
    d = Desk(active_order="B17")
    prior = command(d, "Not 50, send 15.")["review"]
    before = deepcopy(d.orders)
    assert command(d, phrase)["review"] is None
    with pytest.raises(DeskError):
        d.operate("decision", dict(token=prior["token"], approve=True), "operator", 120)
    assert d.orders == before and not d.history


def test_budget_concurrency_and_write_failure(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    monkeypatch.setattr(server, "BUDGET_FILE", tmp_path / "budget.json")
    monkeypatch.setattr(server, "MAX_GLOBAL_LIVE_CALLS", 5)
    monkeypatch.setattr(server, "_GLOBAL_LIVE_CALLS", 0)
    with monkeypatch.context() as patch:
        def denied(*args):
            raise PermissionError
        patch.setattr(server, "_write_budget_count", denied)
        assert not server._consume_live_budget()
    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(server._consume_live_budget, [1]*12)) == 5
    assert server._read_budget_count(server.BUDGET_FILE) == 5


@pytest.mark.parametrize("route", ["/desk/speech", "/api/enrich_confirmation"])
@pytest.mark.parametrize("target", ["", "Cancel 15 for B17", "Dispatch 150 for B170"])
def test_no_audio_for_untrusted_translation(monkeypatch, route, target):
    from types import SimpleNamespace as NS
    from meisol import translate
    prompt = "Dispatch 15 for B17"
    session = server._get_or_create_session(None)
    session.desk.speech = prompt
    req = object.__new__(server.InspectorHandler)
    req.path = route
    payload = json.dumps(dict(text=prompt, prompt=prompt, lang="ta-IN")).encode()
    req.rfile = io.BytesIO(payload)
    req.headers = {"Content-Length": str(len(payload))}
    req._require_session = lambda body: session
    req._guard_live_api = lambda calls: (True, 200, "")
    responses = []
    req._send_json = lambda data, status=200: responses.append((data, status))
    monkeypatch.setattr(server, "_prune_old_audio", lambda: None)
    monkeypatch.setattr(server.SarvamConfig, "from_env", lambda **kw: NS(api_key="mock", timeout_seconds=1))
    monkeypatch.setattr(translate, "SarvamAI", lambda **kw: NS(
        text=NS(translate=lambda **kw: NS(translated_text=target))))
    monkeypatch.setattr(server, "synthesize_confirmation", lambda *a, **kw: pytest.fail("unexpected synthesis"))
    req.do_POST()
    data, status = responses[0]
    assert status in (200, 400, 422) and "error" in data and not data.get("ok")


def test_forms_only_reuses_blinded_audio(tmp_path, monkeypatch):
    import generate_experiment_b_ta as study
    monkeypatch.setattr(study, "OUT_DIR", tmp_path)
    monkeypatch.setattr(study.sys, "argv", ["study", "--forms-only"])
    monkeypatch.setattr(study, "SarvamAI", lambda **kwargs: pytest.fail("provider call"))
    for i in range(len(study.TA_TRIALS)):
        for style in ("neutral", "expressive"):
            with wave.open(str(tmp_path / f"{i}-{style}.wav"), "wb") as wav:
                wav.setparams((1, 2, 8000, 0, "NONE", "NONE"))
                wav.writeframes(bytes(160))
    assert study.main() == 0
    arms = list(tmp_path.glob("arm_*"))
    assert len(arms) == 2
    for arm in arms:
        key = json.loads((arm / "key.json").read_text(encoding="utf8"))
        assert len(key) == 8
        folder = arm / "participant"
        assert not (folder / "key.json").exists()
        assert set(key) == {p.name for p in folder.glob("*.wav")}
        assert "Lock what I heard" in (folder / "listen.html").read_text(encoding="utf8")
    (tmp_path / "0-neutral.wav").unlink()
    assert study.main() == 0
    assert len(list(tmp_path.glob("arm_*"))) == 4
