"""Deterministic semantic-contract verification engine for MeiSol.

Separates:
1. Semantic consistency (`SemanticVerdict`: VERIFIED | MISMATCH | UNCERTAIN)
2. Authorization policy (`AuthorizationDecision`: ALLOW | CLARIFY | BLOCK | NO_ACTION)
3. Simulated execution outcome (`SimulatedExecutionOutcome`: SIMULATED_EXECUTED |
   SIMULATED_NO_ACTION | NOT_EXECUTED)

Important limitation: comparing a proposed action against a transcript cannot
detect errors already introduced by ASR. Pass an independently annotated
reference intent when evaluating end-to-end speech accuracy.

All downstream actions represented here are simulated only.
"""

from __future__ import annotations

import re
from decimal import Decimal

from meisol.models import (
    AuthorizationDecision,
    CheckFinding,
    ExplicitAuthorization,
    Polarity,
    ProposedAction,
    SemanticVerdict,
    SimulatedExecutionOutcome,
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

# Narrower negation markers (avoids false positives like "order no 17", "no problem").
# Covers English, Tamil/Tanglish, and Hindi/Hinglish common imperatives.
_BENIGN_NO_RE = re.compile(
    r"\b(?:order|bundle|invoice|ticket|ref|reference|id)\s+no\.?(?=\s|\d|[A-Za-z]|$)"
    r"|\bno\s+(?:problem|worries|issue|issues|rush|hurry)\b",
    re.IGNORECASE,
)

_NEGATION_RE = re.compile(
    r"(?:\b(?:don'?t|do\s+not|didn'?t|did\s+not|never|not|stop|avoid|"
    r"vendam|vendaam|venam|illai|illa|pannadheenga|pannathinga|pannadha|"
    r"seyya\s+vendam|seiyyadheenga|mat|nahi|nahin|naa|no)\b"
    r"|வேண்டாம்|வேணாம்|இல்லை|பண்ணாதீங்க|मत|नहीं"
    r"|చేయకండి|వద్దు|ಮಾಡಬೇಡಿ|ಮಾಡ್ಬೇಡಿ|ಬೇಡ|ചെയ്യരുത്|വേണ്ട"
    r"|করবেন\s*না|না|નહીં|नका|नाही|ନାହିଁ|ਨਹੀਂ|ਨਾ\s*ਕਰੋ)",
    re.IGNORECASE,
)

_UNCERTAINTY_RE = re.compile(
    r"\b(?:maybe|perhaps|wait|not\s+sure|unsure|i\s+think|probably|"
    r"cancel\s+or\s+keep|should\s+i)\b",
    re.IGNORECASE,
)

# Explicit action verb hints for deterministic action-type checking.
_ACTION_KEYWORDS: dict[str, re.Pattern[str]] = {
    "cancel_order": re.compile(r"\b(?:cancel|cancellation|abort|रद्द|ரத்து)\b", re.IGNORECASE),
    "confirm_order": re.compile(r"\b(?:confirm|approve|accept|verify)\b", re.IGNORECASE),
    "transfer_money": re.compile(r"\b(?:transfer|pay|send\s+(?:money|rs|inr|rupees?)|₹|rs\.?|inr|rupees?)\b", re.IGNORECASE),
    "pay_invoice": re.compile(r"\b(?:pay|settle|transfer|invoice)\b", re.IGNORECASE),
    "pay_order": re.compile(r"\b(?:pay|settle|transfer)\b", re.IGNORECASE),
    "dispatch_order": re.compile(r"\b(?:dispatch|ship|send)\b", re.IGNORECASE),
    "update_quantity": re.compile(r"\b(?:make\s+it|set|update|change|quantity|qty)\b", re.IGNORECASE),
}

# Actions that require explicit bound authorization before simulated execution.
SENSITIVE_ACTIONS = frozenset(
    {"cancel_order", "transfer_money", "pay_invoice", "pay_order", "dispatch_order"}
)

# Required fields per action (fail closed if missing).
_REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "cancel_order": ("identifier",),
    "confirm_order": ("identifier",),
    "transfer_money": ("amount_inr",),
    "pay_invoice": ("amount_inr", "identifier"),
    "pay_order": ("amount_inr", "identifier"),
    "dispatch_order": ("identifier", "quantity"),
    "update_quantity": ("quantity",),
}

# Explicit contrastive correction splitters (e.g. "X, not Y" or "not X; Y instead").
# Negative lookbehind prevents splitting auxiliary negation ("do not", "did not", "will not").
_INLINE_NOT_RE = re.compile(
    r"(?<!\bdo)(?<!\bdid)(?<!\bwill)(?<!\bwould)(?<!\bcould)(?<!\bshould)(?<!\bcan)(?<!\bis)(?<!\bare)(?<!\bwas)(?<!\bwere),?\s*\bnot\b\s+",
    re.IGNORECASE,
)


def _strip_benign_no(text: str) -> str:
    return _BENIGN_NO_RE.sub(" ", text)


def _split_contrastive_clauses(text: str) -> tuple[str, str]:
    """Return `(active_text, rejected_text)` for explicit contrastive constructions.

    Examples:
        "Transfer ₹1,500, not ₹15,000." -> ("Transfer ₹1,500", "₹15,000")
        "Don't cancel B17; cancel B70 instead." -> ("cancel B70", "Don't cancel B17")
    If no unambiguous contrastive pattern exists, returns `(text, "")`.
    """
    cleaned = text.strip()
    if not cleaned:
        return "", ""

    # Multi-clause: "Don't cancel B17; cancel B70 instead."
    if ";" in cleaned or re.search(r"\binstead\b", cleaned, re.IGNORECASE):
        raw_parts = [p.strip() for p in re.split(r"[;]", cleaned) if p.strip()]
        if len(raw_parts) >= 2:
            active_parts: list[str] = []
            rejected_parts: list[str] = []
            for part in raw_parts:
                if _NEGATION_RE.search(_strip_benign_no(part)):
                    rejected_parts.append(part)
                else:
                    active_parts.append(part)
            if active_parts and rejected_parts:
                return " ; ".join(active_parts), " ; ".join(rejected_parts)

    # Inline correction: "Transfer ₹1,500, not ₹15,000." / "Cancel B17, not B70."
    # Require a preceding comma or explicit value/id before "not" to avoid auxiliary negation.
    if re.search(r",\s*not\s+", cleaned, re.IGNORECASE):
        parts = _INLINE_NOT_RE.split(cleaned, maxsplit=1)
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            return parts[0].strip(), parts[1].strip()

    return cleaned, ""


def detect_polarity(text: str) -> Polarity:
    """Detect whether an utterance expresses affirmative, negated, or uncertain intent."""
    if not text or not text.strip():
        return Polarity.UNCERTAIN

    active_text, rejected_text = _split_contrastive_clauses(text)
    if rejected_text:
        # An explicit correction like "Cancel B17, not B70" or
        # "Don't cancel B17; cancel B70 instead" has affirmative active intent.
        active_cleaned = _strip_benign_no(active_text)
        if not _NEGATION_RE.search(active_cleaned) and not _UNCERTAINTY_RE.search(active_cleaned):
            return Polarity.AFFIRMATIVE

    cleaned = _strip_benign_no(text)
    if _UNCERTAINTY_RE.search(cleaned):
        return Polarity.UNCERTAIN

    negation_hits = list(_NEGATION_RE.finditer(cleaned))
    if len(negation_hits) >= 2:
        return Polarity.UNCERTAIN
    if len(negation_hits) == 1:
        return Polarity.NEGATED
    return Polarity.AFFIRMATIVE


def _infer_action_types(text: str) -> set[str]:
    matched: set[str] = set()
    for action_name, pattern in _ACTION_KEYWORDS.items():
        if pattern.search(text):
            matched.add(action_name)
    return matched


def _is_bound_authorized(
    proposed: ProposedAction,
    explicit_authorization: ExplicitAuthorization | None,
) -> bool:
    if explicit_authorization is None or not explicit_authorization.confirmed:
        return False
    return explicit_authorization.bound_action.binding_key() == proposed.binding_key()


def _validate_positive_decimal(
    field_name: str,
    raw_value: Decimal | int | float | str | None,
    normalizer,
) -> tuple[Decimal | None, CheckFinding | None]:
    if raw_value is None:
        return None, None
    try:
        normalized = normalizer(raw_value)
    except ValueError as exc:
        return None, CheckFinding(
            rule=field_name,
            status=AuthorizationDecision.BLOCK,
            message=f"Invalid {field_name}: {exc}",
        )
    if not normalized.is_finite() or normalized <= 0:
        return None, CheckFinding(
            rule=field_name,
            status=AuthorizationDecision.BLOCK,
            message=f"Invalid {field_name}: must be a positive finite value (got {normalized}).",
        )
    return normalized, None


def verify_action(
    transcript: str,
    proposed: ProposedAction,
    *,
    explicit_authorization: ExplicitAuthorization | None = None,
    require_confirmation: bool = False,
) -> VerificationResult:
    """Verify a proposed simulated action against a transcript.

    Returns explicit, separated:
    - `semantic_verdict`: `VERIFIED`, `MISMATCH`, or `UNCERTAIN`
    - `decision` (`authorization`): `ALLOW`, `CLARIFY`, `BLOCK`, or `NO_ACTION`
    - `execution_outcome`: `SIMULATED_EXECUTED`, `SIMULATED_NO_ACTION`, or `NOT_EXECUTED`
    """
    findings: list[CheckFinding] = []
    has_mismatch = False
    has_uncertain = False

    # 0. Simulation-only hard guard.
    if not proposed.simulated:
        findings.append(
            CheckFinding(
                rule="simulation_only",
                status=AuthorizationDecision.BLOCK,
                message="Non-simulated downstream actions are prohibited in MeiSol.",
            )
        )
        return VerificationResult(
            decision=AuthorizationDecision.BLOCK,
            semantic_verdict=SemanticVerdict.MISMATCH,
            execution_outcome=SimulatedExecutionOutcome.NOT_EXECUTED,
            findings=tuple(findings),
            simulated_only=True,
        )

    # 1. Empty utterance fails closed.
    if not transcript or not transcript.strip():
        findings.append(
            CheckFinding(
                rule="transcript",
                status=AuthorizationDecision.CLARIFY,
                message="Utterance is empty; cannot verify proposed action.",
            )
        )
        return VerificationResult(
            decision=AuthorizationDecision.CLARIFY,
            semantic_verdict=SemanticVerdict.UNCERTAIN,
            execution_outcome=SimulatedExecutionOutcome.NOT_EXECUTED,
            findings=tuple(findings),
            simulated_only=True,
        )

    active_text, rejected_text = _split_contrastive_clauses(transcript)

    # 2. Required fields validation (fail closed).
    action_key = proposed.action.strip().lower()
    required = _REQUIRED_FIELDS.get(action_key, ())
    for req_field in required:
        if getattr(proposed, req_field, None) is None:
            has_uncertain = True
            findings.append(
                CheckFinding(
                    rule="required_field",
                    status=AuthorizationDecision.CLARIFY,
                    message=f"Proposed action {proposed.action!r} is missing required field {req_field!r}.",
                )
            )

    # 3. Action-type verification against explicit utterance keywords.
    inferred_actions = _infer_action_types(active_text)
    if action_key not in _ACTION_KEYWORDS:
        has_uncertain = True
        findings.append(
            CheckFinding(
                rule="action_type",
                status=AuthorizationDecision.CLARIFY,
                message=f"Unsupported action type {proposed.action!r}; requires clarification.",
            )
        )
    elif not inferred_actions:
        has_uncertain = True
        findings.append(
            CheckFinding(
                rule="action_type",
                status=AuthorizationDecision.CLARIFY,
                message="Utterance does not match any supported action contract.",
            )
        )
    elif action_key not in inferred_actions:
        # Check narrow equivalent payment aliases (pay_order / pay_invoice / transfer_money).
        pay_group = {"transfer_money", "pay_invoice", "pay_order"}
        if not (action_key in pay_group and inferred_actions & pay_group):
            has_mismatch = True
            findings.append(
                CheckFinding(
                    rule="action_type",
                    status=AuthorizationDecision.BLOCK,
                    message=(
                        f"Action mismatch: utterance suggests {sorted(inferred_actions)}, "
                        f"but proposed action is {action_key!r}."
                    ),
                )
            )
        else:
            findings.append(
                CheckFinding(
                    rule="action_type",
                    status=AuthorizationDecision.ALLOW,
                    message=f"Action type compatible ({action_key}).",
                )
            )
    else:
        findings.append(
            CheckFinding(
                rule="action_type",
                status=AuthorizationDecision.ALLOW,
                message=f"Action type matches ({action_key}).",
            )
        )

    # 4. Polarity verification.
    utterance_polarity = detect_polarity(transcript)
    if utterance_polarity == Polarity.UNCERTAIN:
        has_uncertain = True
        findings.append(
            CheckFinding(
                rule="polarity",
                status=AuthorizationDecision.CLARIFY,
                message="Utterance polarity is uncertain or contains hesitation/multiple negations.",
            )
        )
    elif utterance_polarity != proposed.polarity:
        has_mismatch = True
        findings.append(
            CheckFinding(
                rule="polarity",
                status=AuthorizationDecision.BLOCK,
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
                status=AuthorizationDecision.ALLOW,
                message=f"Polarity matches ({utterance_polarity.value}).",
            )
        )

    # 5. Indian monetary amount normalization, validation & contrastive correction check.
    target_amount, amount_err = _validate_positive_decimal(
        "amount_inr", proposed.amount_inr, normalize_inr_amount
    )
    if amount_err is not None:
        has_mismatch = True
        findings.append(amount_err)
    else:
        active_amounts = extract_inr_amounts(active_text)
        rejected_amounts = extract_inr_amounts(rejected_text) if rejected_text else []
        if target_amount is not None:
            if target_amount in rejected_amounts and target_amount not in active_amounts:
                has_mismatch = True
                findings.append(
                    CheckFinding(
                        rule="amount_inr",
                        status=AuthorizationDecision.BLOCK,
                        message=(
                            f"Amount INR {target_amount} was explicitly rejected in the utterance."
                        ),
                    )
                )
            elif not active_amounts:
                has_uncertain = True
                findings.append(
                    CheckFinding(
                        rule="amount_inr",
                        status=AuthorizationDecision.CLARIFY,
                        message=(
                            f"Proposed amount INR {target_amount} was not explicitly found "
                            "in the active clause."
                        ),
                    )
                )
            elif len(set(active_amounts)) > 1:
                rendered = ", ".join(str(a) for a in active_amounts)
                has_uncertain = True
                findings.append(
                    CheckFinding(
                        rule="amount_inr",
                        status=AuthorizationDecision.CLARIFY,
                        message=(
                            f"Ambiguous multiple active amounts in utterance: INR [{rendered}]."
                        ),
                    )
                )
            elif target_amount in active_amounts:
                findings.append(
                    CheckFinding(
                        rule="amount_inr",
                        status=AuthorizationDecision.ALLOW,
                        message=f"Amount matches normalized INR {target_amount}.",
                    )
                )
            else:
                rendered = ", ".join(str(a) for a in active_amounts)
                has_mismatch = True
                findings.append(
                    CheckFinding(
                        rule="amount_inr",
                        status=AuthorizationDecision.BLOCK,
                        message=(
                            f"Amount mismatch: active clause contains INR [{rendered}], "
                            f"but proposed action has INR {target_amount}."
                        ),
                    )
                )
        elif active_amounts:
            rendered = ", ".join(str(a) for a in active_amounts)
            has_uncertain = True
            findings.append(
                CheckFinding(
                    rule="amount_inr",
                    status=AuthorizationDecision.CLARIFY,
                    message=(
                        f"Utterance mentions INR [{rendered}], but proposed action omits amount_inr."
                    ),
                )
            )

    # 6. Order / bundle identifier preservation & contrastive correction check.
    include_bare_ids = bool(rejected_text)
    active_ids = extract_identifiers(active_text, include_bare=include_bare_ids)
    rejected_ids = extract_identifiers(rejected_text, include_bare=True) if rejected_text else []
    if proposed.identifier is not None:
        try:
            target_id = normalize_identifier(proposed.identifier)
        except ValueError as exc:
            has_mismatch = True
            findings.append(
                CheckFinding(
                    rule="identifier",
                    status=AuthorizationDecision.BLOCK,
                    message=f"Invalid identifier: {exc}",
                )
            )
        else:
            if target_id in rejected_ids and target_id not in active_ids:
                has_mismatch = True
                findings.append(
                    CheckFinding(
                        rule="identifier",
                        status=AuthorizationDecision.BLOCK,
                        message=f"Identifier {target_id!r} was explicitly rejected/negated in the utterance.",
                    )
                )
            elif not active_ids:
                has_uncertain = True
                findings.append(
                    CheckFinding(
                        rule="identifier",
                        status=AuthorizationDecision.CLARIFY,
                        message=f"Proposed identifier {target_id!r} was not found in the active clause.",
                    )
                )
            elif len(set(active_ids)) > 1:
                has_uncertain = True
                findings.append(
                    CheckFinding(
                        rule="identifier",
                        status=AuthorizationDecision.CLARIFY,
                        message=(
                            f"Ambiguous multiple active identifiers in utterance: {active_ids}."
                        ),
                    )
                )
            elif target_id in active_ids:
                findings.append(
                    CheckFinding(
                        rule="identifier",
                        status=AuthorizationDecision.ALLOW,
                        message=f"Identifier preserved ({target_id}).",
                    )
                )
            else:
                has_mismatch = True
                findings.append(
                    CheckFinding(
                        rule="identifier",
                        status=AuthorizationDecision.BLOCK,
                        message=(
                            f"Identifier mismatch: active clause has {active_ids}, "
                            f"but proposed action targets {target_id!r}."
                        ),
                    )
                )
    elif active_ids:
        has_uncertain = True
        findings.append(
            CheckFinding(
                rule="identifier",
                status=AuthorizationDecision.CLARIFY,
                message=(
                    f"Utterance mentions identifier(s) {active_ids}, "
                    "but proposed action omits identifier."
                ),
            )
        )

    # 7. Quantity validation, normalization & contrastive correction check.
    target_qty, qty_err = _validate_positive_decimal(
        "quantity", proposed.quantity, normalize_quantity
    )
    if qty_err is not None:
        has_mismatch = True
        findings.append(qty_err)
    else:
        include_bare_qty = action_key == "update_quantity" or (
            bool(rejected_text) and not active_amounts and proposed.quantity is not None
        )
        active_qtys = extract_quantities(active_text, include_bare=include_bare_qty)
        rejected_qtys = extract_quantities(rejected_text, include_bare=True) if rejected_text else []
        if target_qty is not None:
            if target_qty in rejected_qtys and target_qty not in active_qtys:
                has_mismatch = True
                findings.append(
                    CheckFinding(
                        rule="quantity",
                        status=AuthorizationDecision.BLOCK,
                        message=f"Quantity {target_qty} was explicitly rejected in the utterance.",
                    )
                )
            elif not active_qtys:
                has_uncertain = True
                findings.append(
                    CheckFinding(
                        rule="quantity",
                        status=AuthorizationDecision.CLARIFY,
                        message=f"Proposed quantity {target_qty} was not explicitly found in the active clause.",
                    )
                )
            elif len(set(active_qtys)) > 1:
                rendered = ", ".join(str(q) for q in active_qtys)
                has_uncertain = True
                findings.append(
                    CheckFinding(
                        rule="quantity",
                        status=AuthorizationDecision.CLARIFY,
                        message=(
                            f"Ambiguous multiple active quantities in utterance: [{rendered}]."
                        ),
                    )
                )
            elif target_qty in active_qtys:
                findings.append(
                    CheckFinding(
                        rule="quantity",
                        status=AuthorizationDecision.ALLOW,
                        message=f"Quantity matches ({target_qty}).",
                    )
                )
            else:
                rendered = ", ".join(str(q) for q in active_qtys)
                has_mismatch = True
                findings.append(
                    CheckFinding(
                        rule="quantity",
                        status=AuthorizationDecision.BLOCK,
                        message=(
                            f"Quantity mismatch: active clause has [{rendered}], "
                            f"but proposed action has {target_qty}."
                        ),
                    )
                )
        elif active_qtys:
            rendered = ", ".join(str(q) for q in active_qtys)
            has_uncertain = True
            findings.append(
                CheckFinding(
                    rule="quantity",
                    status=AuthorizationDecision.CLARIFY,
                    message=(
                        f"Utterance mentions quantity [{rendered}], but proposed action omits quantity."
                    ),
                )
            )

    # Determine semantic consistency verdict independently from execution policy.
    if has_mismatch:
        semantic_verdict = SemanticVerdict.MISMATCH
    elif has_uncertain:
        semantic_verdict = SemanticVerdict.UNCERTAIN
    else:
        semantic_verdict = SemanticVerdict.VERIFIED

    # Determine authorization policy and simulated execution outcome.
    if semantic_verdict == SemanticVerdict.MISMATCH:
        decision = AuthorizationDecision.BLOCK
        execution_outcome = SimulatedExecutionOutcome.NOT_EXECUTED
    elif semantic_verdict == SemanticVerdict.UNCERTAIN:
        decision = AuthorizationDecision.CLARIFY
        execution_outcome = SimulatedExecutionOutcome.NOT_EXECUTED
    elif proposed.polarity == Polarity.NEGATED:
        # Critical invariant: a semantically verified NEGATED intent NEVER authorizes execution.
        decision = AuthorizationDecision.NO_ACTION
        execution_outcome = SimulatedExecutionOutcome.SIMULATED_NO_ACTION
        findings.append(
            CheckFinding(
                rule="negated_policy",
                status=AuthorizationDecision.NO_ACTION,
                message=(
                    f"Intent is verified as negated for {proposed.action!r}; "
                    "no action is authorized."
                ),
            )
        )
    elif (require_confirmation or action_key in SENSITIVE_ACTIONS) and not _is_bound_authorized(
        proposed, explicit_authorization
    ):
        decision = AuthorizationDecision.CLARIFY
        execution_outcome = SimulatedExecutionOutcome.NOT_EXECUTED
        findings.append(
            CheckFinding(
                rule="authorization_binding",
                status=AuthorizationDecision.CLARIFY,
                message=(
                    f"Sensitive action {proposed.action!r} requires explicit user "
                    "confirmation bound to this exact action before simulated execution."
                ),
            )
        )
    else:
        decision = AuthorizationDecision.ALLOW
        execution_outcome = SimulatedExecutionOutcome.SIMULATED_EXECUTED

    return VerificationResult(
        decision=decision,
        semantic_verdict=semantic_verdict,
        execution_outcome=execution_outcome,
        findings=tuple(findings),
        simulated_only=True,
    )
