import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

from meisol.models import Polarity, ProposedAction


def _load_server_mod():
    spec = importlib.util.spec_from_file_location(
        "serve_inspector_rc",
        Path(__file__).resolve().parent.parent / "scripts" / "serve_inspector.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["serve_inspector_rc"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_po_constraint_blocks_quantity_over_authorized_limit() -> None:
    mod = _load_server_mod()
    over = ProposedAction(
        action="update_quantity",
        polarity=Polarity.AFFIRMATIVE,
        identifier="B17",
        quantity=Decimal("500"),
    )
    msg = mod._check_po_constraint(over)
    assert msg is not None and "200" in msg

    within = ProposedAction(
        action="update_quantity",
        polarity=Polarity.AFFIRMATIVE,
        identifier="B17",
        quantity=Decimal("150"),
    )
    assert mod._check_po_constraint(within) is None


def test_rate_limit_enforces_cap() -> None:
    mod = _load_server_mod()
    mod._IP_HITS.clear()
    ip = "198.51.100.10"
    for _ in range(mod.RATE_LIMIT_PER_MIN):
        assert mod._check_rate_limit(ip) is True
    assert mod._check_rate_limit(ip) is False


def test_server_generated_session_tokens_are_unique() -> None:
    mod = _load_server_mod()
    s1 = mod._get_or_create_session(None)
    s2 = mod._get_or_create_session(None)
    assert s1.session_id != s2.session_id
    assert len(s1.session_id) >= 12
