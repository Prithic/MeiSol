"""Deterministic semantic-contract verification engine for MeiSol.

Important limitation: comparing a proposed action against a transcript cannot
detect errors already introduced by ASR. Pass an independently annotated
reference text or intent when evaluating end-to-end speech accuracy.

All downstream actions represented here are simulated only.
"""

from __future__ import annotations

import re

from meisol.models import (
    CheckFinding,
    Polarity,
    ProposedAction,
    VerificationDecision,
    VerificationResult,
)
from meisol.normalize import (
    extract_identifiers,
    extract_inr_amounts,
    extract_quantities,
    normalize_identifier,
    normalize_inr_amount,
    normalize_quantity,
)

# Negation markers spanning English, Tamil/Tanglish, and Hindi/Hinglish.
_NEGATION_RE = re.compile(
    r"(?:\b(?:don'?t|do\s+not|didn'?t|did\s+not|never|not|no|stop|avoid|cancel\s+no|"
    r"vendam|vendaam|venam|illai|illa|mat|nahi|nahin|naa?)\b"
    r"|வேண்டாம்|வேணாம்|இல்லை|मत|नहीं|न)",
    re.IGNORECASE,
)

_UNCERTAINTY_RE = re.compile(
    r"\b(?:maybe|perhaps|wait|actually|not\s+sure|unsure|i\s+think|probably|"
    r"cancel\s+or\s+keep|should\s+i)\b",
    re.IGNORECASE,
)


def detect_polarity(text: str) -> Polarity:
    """Detect whether an utterance expresses affirmative, negated, or uncertain intent."""
    if not text or not text.strip():
        return Polarity.UNCERTAIN

    negation_hits = list(_NEGATION_RE.finditer(text))
    if _UNCERTAINTY_RE.search(text):
        return Polarity.UNCERTAIN
    if len(negation_hits) >= 2:
        # Multiple negations (e.g. double negation) require human clarification.
        return Polarity.UNCERTAIN
    if len(negation_hits) == 1:
        return Polarity.NEGATED
    return Polarity.AFFIRMATIVE


def _aggregate_decision(findings: list[CheckFinding]) -> VerificationDecision:
    if any(f.status == VerificationDecision.BLOCK for f in findings):
        return VerificationDecision.BLOCK
    if any(f.status == VerificationDecision.CLARIFY for f in findings):
        return VerificationDecision.CLARIFY
    return VerificationDecision.ALLOW


def verify_action(
    transcript: str,
    proposed: ProposedAction,
) -> VerificationResult:
    """Check a proposed simulated action against a transcript using deterministic rules.

    Rules verified:
    1. Simulation guard: non-simulated actions are blocked.
    2. Negation / action polarity mismatch.
    3. Indian monetary amount equivalence vs mismatch.
    4. Order / bundle identifier preservation.
    5. Quantity mismatch detection.
    """
    findings: list[CheckFinding] = []

    if not proposed.simulated:
        findings.append(
            CheckFinding(
                rule="simulation_only",
                status=VerificationDecision.BLOCK,
                message="Non-simulated downstream actions are prohibited in MeiSol.",
            )
        )

    # 1. Negation and action polarity
    utterance_polarity = detect_polarity(transcript)
    if utterance_polarity == Polarity.UNCERTAIN:
        findings.append(
            CheckFinding(
                rule="polarity",
                status=VerificationDecision.CLARIFY,
                message="Utterance polarity is uncertain or contains hesitation/multiple negations.",
            )
        )
    elif utterance_polarity != proposed.polarity:
        findings.append(
            CheckFinding(
                rule="polarity",
                status=VerificationDecision.BLOCK,
                message=(
                    f"Polarity mismatch: text is {utterance_polarity.value!r}, "
                    f"but proposed action {proposed.action!r} is {proposed.polarity.value!r}."
                ),
            )
        )
    else:
        findings.append(
            CheckFinding(
                rule="polarity",
                status=VerificationDecision.ALLOW,
                message=f"Polarity matches ({utterance_polarity.value}).",
            )
        )

    # 2. Indian monetary amount normalization & mismatch
    transcript_amounts = extract_inr_amounts(transcript)
    if proposed.amount_inr is not None:
        target_amount = normalize_inr_amount(proposed.amount_inr)
        if not transcript_amounts:
            findings.append(
                CheckFinding(
                    rule="amount_inr",
                    status=VerificationDecision.CLARIFY,
                    message=(
                        f"Proposed amount INR {target_amount} was not explicitly found "
                        "in the transcript."
                    ),
                )
            )
        elif target_amount in transcript_amounts:
            findings.append(
                CheckFinding(
                    rule="amount_inr",
                    status=VerificationDecision.ALLOW,
                    message=f"Amount matches normalized INR {target_amount}.",
                )
            )
        else:
            rendered = ", ".join(str(a) for a in transcript_amounts)
            findings.append(
                CheckFinding(
                    rule="amount_inr",
                    status=VerificationDecision.BLOCK,
                    message=(
                        f"Amount mismatch: transcript contains INR [{rendered}], "
                        f"but proposed action has INR {target_amount}."
                    ),
                )
            )
    elif transcript_amounts:
        rendered = ", ".join(str(a) for a in transcript_amounts)
        findings.append(
            CheckFinding(
                rule="amount_inr",
                status=VerificationDecision.CLARIFY,
                message=(
                    f"Transcript mentions INR [{rendered}], but proposed action omits amount_inr."
                ),
            )
        )

    # 3. Order / bundle identifier preservation
    transcript_ids = extract_identifiers(transcript)
    if proposed.identifier is not None:
        target_id = normalize_identifier(proposed.identifier)
        if not transcript_ids:
            findings.append(
                CheckFinding(
                    rule="identifier",
                    status=VerificationDecision.CLARIFY,
                    message=f"Proposed identifier {target_id!r} was not found in the transcript.",
                )
            )
        elif target_id in transcript_ids:
            findings.append(
                CheckFinding(
                    rule="identifier",
                    status=VerificationDecision.ALLOW,
                    message=f"Identifier preserved ({target_id}).",
                )
            )
        else:
            findings.append(
                CheckFinding(
                    rule="identifier",
                    status=VerificationDecision.BLOCK,
                    message=(
                        f"Identifier mismatch: transcript has {transcript_ids}, "
                        f"but proposed action targets {target_id!r}."
                    ),
                )
            )
    elif transcript_ids:
        findings.append(
            CheckFinding(
                rule="identifier",
                status=VerificationDecision.CLARIFY,
                message=(
                    f"Transcript mentions identifier(s) {transcript_ids}, "
                    "but proposed action omits identifier."
                ),
            )
        )

    # 4. Quantity mismatch detection
    transcript_quantities = extract_quantities(transcript)
    if proposed.quantity is not None:
        target_qty = normalize_quantity(proposed.quantity)
        if not transcript_quantities:
            findings.append(
                CheckFinding(
                    rule="quantity",
                    status=VerificationDecision.CLARIFY,
                    message=f"Proposed quantity {target_qty} was not explicitly found in the transcript.",
                )
            )
        elif target_qty in transcript_quantities:
            findings.append(
                CheckFinding(
                    rule="quantity",
                    status=VerificationDecision.ALLOW,
                    message=f"Quantity matches ({target_qty}).",
                )
            )
        else:
            rendered = ", ".join(str(q) for q in transcript_quantities)
            findings.append(
                CheckFinding(
                    rule="quantity",
                    status=VerificationDecision.BLOCK,
                    message=(
                        f"Quantity mismatch: transcript has [{rendered}], "
                        f"but proposed action has {target_qty}."
                    ),
                )
            )
    elif transcript_quantities:
        rendered = ", ".join(str(q) for q in transcript_quantities)
        findings.append(
            CheckFinding(
                rule="quantity",
                status=VerificationDecision.CLARIFY,
                message=(
                    f"Transcript mentions quantity [{rendered}], but proposed action omits quantity."
                ),
            )
        )

    return VerificationResult(
        decision=_aggregate_decision(findings),
        findings=tuple(findings),
        simulated_only=True,
    )
