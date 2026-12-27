"""Unified MeiSol voice-to-action verification pipeline.

Stages:
    Human audio
      -> Saaras STT (`transcribe_file`)
      -> Sarvam 105B structured intent (`extract_intent`)
      -> MeiSol deterministic contract checks (`verify_action`)
      -> Authorization policy (explicit session-bound human confirmation only)
      -> Simulated order store (`SimulatedOrderStore.apply`)

Important: confirmation prompt generation (text or optional TTS read-back) is
strictly separated from actual human authorization. Neither LLM output nor TTS
playback ever counts as authorization.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, replace
from pathlib import Path

from meisol.config import SarvamConfig
from meisol.contracts import verify_action
from meisol.intent import IntentExtractionResult, extract_intent
from meisol.models import (
    AuthorizationDecision,
    CheckFinding,
    ProposedAction,
    SimulatedExecutionOutcome,
    VerificationResult,
)
from meisol.saaras import TranscriptionResult, transcribe_file
from meisol.simulator import (
    SessionBoundConfirmation,
    SimulatedOrderStore,
    SimulationResult,
)


def build_confirmation_prompt(proposed: ProposedAction, verification: VerificationResult) -> str | None:
    """Generate human-readable confirmation/read-back text (NOT authorization)."""
    if verification.decision == AuthorizationDecision.CLARIFY:
        parts = [f"action={proposed.action}"]
        if proposed.identifier:
            parts.append(f"order={proposed.identifier}")
        if proposed.amount_inr is not None:
            parts.append(f"amount_inr={proposed.amount_inr}")
        if proposed.quantity is not None:
            parts.append(f"quantity={proposed.quantity}")
        return f"Please explicitly confirm this simulated action before execution: {', '.join(parts)}."
    if verification.decision == AuthorizationDecision.BLOCK:
        reason = verification.reasons[0] if verification.reasons else "Verification mismatch."
        return f"Action blocked: {reason} No changes were made."
    if verification.decision == AuthorizationDecision.NO_ACTION:
        return f"Understood as negated ({proposed.action}). No simulated action will be taken."
    return None


@dataclass(frozen=True)
class PipelineResult:
    """Traceable per-stage result of a single pipeline execution."""

    source: str
    transcript: str
    stt_result: TranscriptionResult | None
    intent_result: IntentExtractionResult | None
    proposed_action: ProposedAction
    verification: VerificationResult
    simulation: SimulationResult
    confirmation_prompt: str | None
    total_latency_ms: float


def run_text_pipeline(
    transcript: str,
    *,
    proposed_action: ProposedAction,
    store: SimulatedOrderStore,
    session_id: str,
    confirmation: SessionBoundConfirmation | None = None,
    source: str = "injected_text",
    stt_result: TranscriptionResult | None = None,
    intent_result: IntentExtractionResult | None = None,
    policy_block: str | None = None,
    require_confirmation: bool = False,
) -> PipelineResult:
    """Run verification, authorization policy, and simulated execution on a transcript."""
    start = time.perf_counter()
    explicit_auth = (
        confirmation.to_explicit_authorization(
            current_session_id=session_id,
            current_state_version=store.state_version,
        )
        if confirmation is not None
        else None
    )
    verification = verify_action(
        transcript,
        proposed_action,
        explicit_authorization=explicit_auth,
        require_confirmation=require_confirmation,
    )
    if policy_block is not None:
        verification = replace(
            verification,
            decision=AuthorizationDecision.BLOCK,
            execution_outcome=SimulatedExecutionOutcome.NOT_EXECUTED,
            findings=verification.findings + (
                CheckFinding("business_policy", AuthorizationDecision.BLOCK, policy_block),
            ),
        )
    simulation = store.apply(
        proposed_action,
        verification,
        session_id=session_id,
        confirmation=confirmation,
    )
    prompt = build_confirmation_prompt(proposed_action, verification)
    total_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return PipelineResult(
        source=source,
        transcript=transcript,
        stt_result=stt_result,
        intent_result=intent_result,
        proposed_action=proposed_action,
        verification=verification,
        simulation=simulation,
        confirmation_prompt=prompt,
        total_latency_ms=total_ms,
    )


def run_voice_pipeline(
    audio_path: Path,
    *,
    config: SarvamConfig,
    store: SimulatedOrderStore,
    session_id: str,
    confirmation: SessionBoundConfirmation | None = None,
) -> PipelineResult:
    """Execute full live voice pipeline: audio -> Saaras -> Sarvam 105B -> MeiSol -> simulator."""
    start = time.perf_counter()
    stt = transcribe_file(audio_path, config)
    intent = extract_intent(stt.transcript, config)
    result = run_text_pipeline(
        stt.transcript,
        proposed_action=intent.proposed_action,
        store=store,
        session_id=session_id,
        confirmation=confirmation,
        source="live_api",
        stt_result=stt,
        intent_result=intent,
    )
    total_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return PipelineResult(
        source="live_api",
        transcript=result.transcript,
        stt_result=stt,
        intent_result=intent,
        proposed_action=intent.proposed_action,
        verification=result.verification,
        simulation=result.simulation,
        confirmation_prompt=result.confirmation_prompt,
        total_latency_ms=total_ms,
    )
