"""Data models for MeiSol semantic verification contracts.

Explicitly separates three independent concerns:
1. Semantic consistency (`SemanticVerdict`): does the proposed action match the utterance?
2. Authorization policy (`AuthorizationDecision`): may the action proceed under policy?
3. Simulated execution outcome (`SimulatedExecutionOutcome`): what happened in simulation?
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class Polarity(str, Enum):
    """Action polarity extracted from text or attached to a proposed action."""

    AFFIRMATIVE = "affirmative"
    NEGATED = "negated"
    UNCERTAIN = "uncertain"


class SemanticVerdict(str, Enum):
    """Semantic consistency between utterance text and proposed action."""

    VERIFIED = "VERIFIED"
    MISMATCH = "MISMATCH"
    UNCERTAIN = "UNCERTAIN"


class AuthorizationDecision(str, Enum):
    """Policy authorization decision independent of semantic match."""

    ALLOW = "ALLOW"
    CLARIFY = "CLARIFY"
    BLOCK = "BLOCK"
    NO_ACTION = "NO_ACTION"


# Backwards-compatible alias used in Day 1 code/tests.
VerificationDecision = AuthorizationDecision


class SimulatedExecutionOutcome(str, Enum):
    """Outcome in the simulator (no real external actions are ever executed)."""

    SIMULATED_EXECUTED = "SIMULATED_EXECUTED"
    SIMULATED_NO_ACTION = "SIMULATED_NO_ACTION"
    NOT_EXECUTED = "NOT_EXECUTED"


@dataclass(frozen=True)
class ProposedAction:
    """Structured proposed action to verify before simulated execution."""

    action: str
    polarity: Polarity = Polarity.AFFIRMATIVE
    amount_inr: Decimal | None = None
    identifier: str | None = None
    quantity: Decimal | None = None
    simulated: bool = True

    def binding_key(self) -> tuple[str, str, str | None, str | None, str | None]:
        """Canonical tuple used to bind explicit confirmation to an exact action."""
        return (
            self.action.strip().lower(),
            self.polarity.value,
            str(self.identifier).strip().upper() if self.identifier is not None else None,
            str(self.amount_inr) if self.amount_inr is not None else None,
            str(self.quantity) if self.quantity is not None else None,
        )


@dataclass(frozen=True)
class ExplicitAuthorization:
    """Explicit user confirmation bound to one exact proposed action."""

    confirmed: bool
    bound_action: ProposedAction


@dataclass(frozen=True)
class CheckFinding:
    """Single deterministic check result."""

    rule: str
    status: AuthorizationDecision
    message: str


@dataclass(frozen=True)
class VerificationResult:
    """Aggregate result separating semantics, authorization, and simulated execution."""

    decision: AuthorizationDecision
    semantic_verdict: SemanticVerdict = SemanticVerdict.UNCERTAIN
    execution_outcome: SimulatedExecutionOutcome = SimulatedExecutionOutcome.NOT_EXECUTED
    findings: tuple[CheckFinding, ...] = field(default_factory=tuple)
    simulated_only: bool = True
    asr_limitation_note: str = (
        "Comparing a proposed action against a transcript cannot detect errors "
        "already introduced by ASR without an independent reference intent."
    )

    @property
    def authorization(self) -> AuthorizationDecision:
        return self.decision

    @property
    def reasons(self) -> list[str]:
        return [
            f.message
            for f in self.findings
            if f.status != AuthorizationDecision.ALLOW
        ]
