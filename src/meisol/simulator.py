"""Local simulated order-management system for MeiSol.

Uses fictional orders only. No external transactions or real-world consequences.
Sensitive actions require explicit human confirmation bound to the exact
proposed action, active session ID, and current state version.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from meisol.models import (
    AuthorizationDecision,
    ExplicitAuthorization,
    ProposedAction,
    SimulatedExecutionOutcome,
    VerificationResult,
)


class OrderStatus(str, Enum):
    ACTIVE = "ACTIVE"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class OrderRecord:
    order_id: str
    status: OrderStatus
    quantity: int
    amount_inr: int
    item: str = "Fictional Item"


@dataclass(frozen=True)
class SessionBoundConfirmation:
    """Explicit confirmation bound to action, session, and state version."""

    confirmed: bool
    bound_action: ProposedAction
    session_id: str
    state_version: int

    def to_explicit_authorization(
        self,
        *,
        current_session_id: str,
        current_state_version: int,
    ) -> ExplicitAuthorization | None:
        if not self.confirmed:
            return None
        if self.session_id != current_session_id:
            return None
        if self.state_version != current_state_version:
            return None
        return ExplicitAuthorization(confirmed=True, bound_action=self.bound_action)


@dataclass(frozen=True)
class SimulationResult:
    """Before/after record of a simulated order action attempt."""

    executed: bool
    state_changed: bool
    outcome: SimulatedExecutionOutcome
    reason: str
    session_id: str
    state_version_before: int
    state_version_after: int
    before_state: dict[str, OrderRecord]
    after_state: dict[str, OrderRecord]


def default_fictional_orders() -> dict[str, OrderRecord]:
    return {
        "B17": OrderRecord("B17", OrderStatus.ACTIVE, quantity=3, amount_inr=1500, item="Demo Rice Pack"),
        "B70": OrderRecord("B70", OrderStatus.ACTIVE, quantity=5, amount_inr=2500, item="Demo Spice Box"),
        "B71": OrderRecord("B71", OrderStatus.ACTIVE, quantity=2, amount_inr=1200, item="Demo Oil Can"),
        "INV42": OrderRecord("INV42", OrderStatus.ACTIVE, quantity=1, amount_inr=150000, item="Demo Wholesale Bundle"),
    }


@dataclass
class SimulatedOrderStore:
    """In-memory fictional order store with versioned session-bound confirmation."""

    orders: dict[str, OrderRecord] = field(default_factory=default_fictional_orders)
    state_version: int = 0

    def snapshot(self) -> dict[str, OrderRecord]:
        return dict(self.orders)

    def issue_confirmation(
        self,
        proposed: ProposedAction,
        *,
        session_id: str,
        confirmed: bool = True,
    ) -> SessionBoundConfirmation:
        """Create a confirmation token bound to exact action, session, and current version."""
        return SessionBoundConfirmation(
            confirmed=confirmed,
            bound_action=proposed,
            session_id=session_id,
            state_version=self.state_version,
        )

    def apply(
        self,
        proposed: ProposedAction,
        verification: VerificationResult,
        *,
        session_id: str,
        confirmation: SessionBoundConfirmation | None = None,
    ) -> SimulationResult:
        """Apply a simulated action only if verification and session-bound auth allow it."""
        before = self.snapshot()
        version_before = self.state_version

        def _unchanged(
            outcome: SimulatedExecutionOutcome,
            reason: str,
        ) -> SimulationResult:
            return SimulationResult(
                executed=False,
                state_changed=False,
                outcome=outcome,
                reason=reason,
                session_id=session_id,
                state_version_before=version_before,
                state_version_after=self.state_version,
                before_state=before,
                after_state=self.snapshot(),
            )

        if not proposed.simulated:
            return _unchanged(
                SimulatedExecutionOutcome.NOT_EXECUTED,
                "Non-simulated actions are prohibited.",
            )

        if verification.decision == AuthorizationDecision.NO_ACTION:
            return _unchanged(
                SimulatedExecutionOutcome.SIMULATED_NO_ACTION,
                "Verified negated intent; state preserved unchanged.",
            )

        if verification.decision != AuthorizationDecision.ALLOW:
            return _unchanged(
                SimulatedExecutionOutcome.NOT_EXECUTED,
                f"Authorization decision is {verification.decision.value}; state preserved unchanged.",
            )

        # Reject stale or mismatched session-bound confirmations even if passed directly.
        if confirmation is not None:
            if not confirmation.confirmed:
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    "Confirmation was declined; state preserved unchanged.",
                )
            if confirmation.session_id != session_id:
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    "Confirmation belongs to a different session; rejected.",
                )
            if confirmation.state_version != version_before:
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    "Confirmation is stale (order state changed); rejected.",
                )
            if confirmation.bound_action.binding_key() != proposed.binding_key():
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    "Confirmation does not match the exact proposed action; rejected.",
                )

        action_key = proposed.action.strip().lower()
        target_id = proposed.identifier.strip().upper().replace("-", "") if proposed.identifier else None

        if action_key == "cancel_order":
            if not target_id or target_id not in self.orders:
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    f"Order {target_id!r} not found in fictional store.",
                )
            order = self.orders[target_id]
            if order.status == OrderStatus.CANCELLED:
                return _unchanged(
                    SimulatedExecutionOutcome.SIMULATED_NO_ACTION,
                    f"Order {target_id} is already cancelled.",
                )
            self.orders[target_id] = OrderRecord(
                order_id=order.order_id,
                status=OrderStatus.CANCELLED,
                quantity=order.quantity,
                amount_inr=order.amount_inr,
                item=order.item,
            )
            self.state_version += 1
            return SimulationResult(
                executed=True,
                state_changed=True,
                outcome=SimulatedExecutionOutcome.SIMULATED_EXECUTED,
                reason=f"Simulated cancellation of order {target_id}.",
                session_id=session_id,
                state_version_before=version_before,
                state_version_after=self.state_version,
                before_state=before,
                after_state=self.snapshot(),
            )

        if action_key == "confirm_order":
            if not target_id or target_id not in self.orders:
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    f"Order {target_id!r} not found in fictional store.",
                )
            order = self.orders[target_id]
            if order.status == OrderStatus.CANCELLED:
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    f"Cannot confirm cancelled order {target_id}.",
                )
            if order.status == OrderStatus.CONFIRMED:
                return _unchanged(
                    SimulatedExecutionOutcome.SIMULATED_NO_ACTION,
                    f"Order {target_id} is already confirmed.",
                )
            self.orders[target_id] = OrderRecord(
                order_id=order.order_id,
                status=OrderStatus.CONFIRMED,
                quantity=order.quantity,
                amount_inr=order.amount_inr,
                item=order.item,
            )
            self.state_version += 1
            return SimulationResult(
                executed=True,
                state_changed=True,
                outcome=SimulatedExecutionOutcome.SIMULATED_EXECUTED,
                reason=f"Simulated confirmation of order {target_id}.",
                session_id=session_id,
                state_version_before=version_before,
                state_version_after=self.state_version,
                before_state=before,
                after_state=self.snapshot(),
            )

        if action_key == "update_quantity":
            if not target_id or target_id not in self.orders:
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    f"Order {target_id!r} not found in fictional store.",
                )
            if proposed.quantity is None or proposed.quantity <= 0 or proposed.quantity != int(proposed.quantity):
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    f"Invalid integer quantity {proposed.quantity!r}.",
                )
            order = self.orders[target_id]
            if order.status == OrderStatus.CANCELLED:
                return _unchanged(
                    SimulatedExecutionOutcome.NOT_EXECUTED,
                    f"Cannot update quantity on cancelled order {target_id}.",
                )
            new_qty = int(proposed.quantity)
            if new_qty == order.quantity:
                return _unchanged(
                    SimulatedExecutionOutcome.SIMULATED_NO_ACTION,
                    f"Order {target_id} already has quantity {new_qty}.",
                )
            self.orders[target_id] = OrderRecord(
                order_id=order.order_id,
                status=order.status,
                quantity=new_qty,
                amount_inr=order.amount_inr,
                item=order.item,
            )
            self.state_version += 1
            return SimulationResult(
                executed=True,
                state_changed=True,
                outcome=SimulatedExecutionOutcome.SIMULATED_EXECUTED,
                reason=f"Simulated quantity update on order {target_id}: {order.quantity} -> {new_qty}.",
                session_id=session_id,
                state_version_before=version_before,
                state_version_after=self.state_version,
                before_state=before,
                after_state=self.snapshot(),
            )

        return _unchanged(
            SimulatedExecutionOutcome.NOT_EXECUTED,
            f"Unsupported simulated action {proposed.action!r}.",
        )
