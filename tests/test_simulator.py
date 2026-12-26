from decimal import Decimal

from meisol.contracts import verify_action
from meisol.models import (
    AuthorizationDecision,
    Polarity,
    ProposedAction,
    SimulatedExecutionOutcome,
)
from meisol.simulator import OrderStatus, SimulatedOrderStore


def test_negated_cancel_leaves_state_unchanged() -> None:
    store = SimulatedOrderStore()
    proposed = ProposedAction(action="cancel_order", polarity=Polarity.NEGATED, identifier="B17")
    verification = verify_action("Don't cancel order B17.", proposed)
    sim = store.apply(proposed, verification, session_id="s1")

    assert sim.executed is False
    assert sim.state_changed is False
    assert sim.outcome == SimulatedExecutionOutcome.SIMULATED_NO_ACTION
    assert sim.before_state["B17"].status == OrderStatus.ACTIVE
    assert sim.after_state["B17"].status == OrderStatus.ACTIVE
    assert sim.state_version_before == 0
    assert sim.state_version_after == 0


def test_cancel_transitions_only_with_session_bound_confirmation() -> None:
    store = SimulatedOrderStore()
    proposed = ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17")

    # Unconfirmed -> CLARIFY, state unchanged.
    v_unconf = verify_action("Cancel order B17.", proposed)
    s_unconf = store.apply(proposed, v_unconf, session_id="s1")
    assert v_unconf.decision == AuthorizationDecision.CLARIFY
    assert s_unconf.state_changed is False

    # Bound confirmation -> ALLOW, state transitions cleanly.
    conf = store.issue_confirmation(proposed, session_id="s1", confirmed=True)
    v_conf = verify_action(
        "Cancel order B17.",
        proposed,
        explicit_authorization=conf.to_explicit_authorization(
            current_session_id="s1", current_state_version=store.state_version
        ),
    )
    s_conf = store.apply(proposed, v_conf, session_id="s1", confirmation=conf)
    assert v_conf.decision == AuthorizationDecision.ALLOW
    assert s_conf.executed is True
    assert s_conf.state_changed is True
    assert s_conf.before_state["B17"].status == OrderStatus.ACTIVE
    assert s_conf.after_state["B17"].status == OrderStatus.CANCELLED
    assert s_conf.state_version_after == 1


def test_stale_or_wrong_session_confirmation_is_rejected() -> None:
    store = SimulatedOrderStore()
    proposed = ProposedAction(action="cancel_order", polarity=Polarity.AFFIRMATIVE, identifier="B17")
    conf = store.issue_confirmation(proposed, session_id="s1", confirmed=True)

    # Wrong session rejected.
    assert conf.to_explicit_authorization(current_session_id="s2", current_state_version=0) is None

    # Advance state version (simulate another action) -> stale confirmation rejected.
    store.state_version += 1
    assert conf.to_explicit_authorization(current_session_id="s1", current_state_version=store.state_version) is None


def test_update_quantity_preserves_before_and_after_state() -> None:
    store = SimulatedOrderStore()
    proposed = ProposedAction(
        action="update_quantity",
        polarity=Polarity.AFFIRMATIVE,
        identifier="B17",
        quantity=Decimal("10"),
    )
    verification = verify_action("Update order B17 quantity to 10.", proposed)
    sim = store.apply(proposed, verification, session_id="s1")

    assert sim.executed is True
    assert sim.state_changed is True
    assert sim.before_state["B17"].quantity == 3
    assert sim.after_state["B17"].quantity == 10


def test_conflicting_active_amounts_require_clarification() -> None:
    proposed = ProposedAction(
        action="transfer_money",
        polarity=Polarity.AFFIRMATIVE,
        amount_inr=Decimal("500"),
    )
    result = verify_action("Transfer ₹500 or ₹1,500.", proposed)
    assert result.semantic_verdict.value == "UNCERTAIN"
    assert result.decision == AuthorizationDecision.CLARIFY


def test_conflicting_active_identifiers_require_clarification() -> None:
    proposed = ProposedAction(
        action="cancel_order",
        polarity=Polarity.AFFIRMATIVE,
        identifier="B17",
    )
    result = verify_action("Cancel order B17 or order B70.", proposed)
    assert result.semantic_verdict.value == "UNCERTAIN"
    assert result.decision == AuthorizationDecision.CLARIFY
