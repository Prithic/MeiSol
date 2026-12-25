"""Data models for MeiSol semantic verification contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class Polarity(str, Enum):
    """Action polarity extracted from text or attached to a proposed action."""

    AFFIRMATIVE = "affirmative"
    NEGATED = "negated"
    UNCERTAIN = "uncertain"


class VerificationDecision(str, Enum):
    """Decision returned by the deterministic semantic-contract checker.

    All downstream actions in MeiSol are simulated only.
    """

    ALLOW = "ALLOW"
    CLARIFY = "CLARIFY"
    BLOCK = "BLOCK"


@dataclass(frozen=True)
class ProposedAction:
    """Structured proposed action to verify before simulated execution."""

    action: str
    polarity: Polarity = Polarity.AFFIRMATIVE
    amount_inr: Decimal | None = None
    identifier: str | None = None
    quantity: Decimal | None = None
    simulated: bool = True


@dataclass(frozen=True)
class CheckFinding:
    """Single deterministic check result."""

    rule: str
    status: VerificationDecision
    message: str


@dataclass(frozen=True)
class VerificationResult:
    """Aggregate result of deterministic semantic-contract checks."""

    decision: VerificationDecision
    findings: tuple[CheckFinding, ...] = field(default_factory=tuple)
    simulated_only: bool = True
    asr_limitation_note: str = (
        "Comparing a proposed action against a transcript cannot detect errors "
        "already introduced by ASR without an independent reference intent."
    )

    @property
    def reasons(self) -> list[str]:
        return [
            f.message
            for f in self.findings
            if f.status != VerificationDecision.ALLOW
        ]
