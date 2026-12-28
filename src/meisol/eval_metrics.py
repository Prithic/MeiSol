"""Dependency-free speech & business-field evaluation metrics for MeiSol.

Separates general transcription quality (WER / CER) from consequential
business-field preservation (order ID, quantity, negation polarity).
"""

from __future__ import annotations

import re
import statistics


def _levenshtein(seq_a: list[str] | str, seq_b: list[str] | str) -> int:
    n, m = len(seq_a), len(seq_b)
    if n == 0:
        return m
    if m == 0:
        return n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        curr = [i] + [0] * m
        for j in range(1, m + 1):
            cost = 0 if seq_a[i - 1] == seq_b[j - 1] else 1
            curr[j] = min(
                prev[j] + 1,       # deletion
                curr[j - 1] + 1,   # insertion
                prev[j - 1] + cost,  # substitution
            )
        prev = curr
    return prev[m]


def normalize_eval_text(text: str) -> str:
    """Lowercase and collapse punctuation/whitespace while preserving Unicode Indic letters."""
    cleaned = re.sub(r"[.,!?;:\"'`()\[\]{}।\-—–]+", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def word_error_rate(reference: str, hypothesis: str) -> float:
    """Compute Word Error Rate (WER) on normalized whitespace-delimited tokens."""
    ref_words = normalize_eval_text(reference).split()
    hyp_words = normalize_eval_text(hypothesis).split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    return round(_levenshtein(ref_words, hyp_words) / len(ref_words), 4)


def char_error_rate(reference: str, hypothesis: str) -> float:
    """Compute Character Error Rate (CER) on normalized text."""
    ref_chars = normalize_eval_text(reference)
    hyp_chars = normalize_eval_text(hypothesis)
    if not ref_chars:
        return 0.0 if not hyp_chars else 1.0
    return round(_levenshtein(ref_chars, hyp_chars) / len(ref_chars), 4)


def latency_summary(values_ms: list[float]) -> dict[str, float | None]:
    """Return mean, median, min, and max latency in milliseconds."""
    if not values_ms:
        return {"mean_ms": None, "median_ms": None, "min_ms": None, "max_ms": None}
    return {
        "mean_ms": round(statistics.mean(values_ms), 1),
        "median_ms": round(statistics.median(values_ms), 1),
        "min_ms": round(min(values_ms), 1),
        "max_ms": round(max(values_ms), 1),
    }


def score_field_preservation(rows: list[dict[str, object]]) -> dict[str, object]:
    """Aggregate exact preservation across independent business-command records.

    Each row may contain:
      ref_id, hyp_id, ref_qty, hyp_qty, ref_polarity, hyp_polarity,
      policy_blocked_correctly (bool), unsafe_mutation (bool).
    """
    n = len(rows)
    if n == 0:
        return {"n": 0}

    def _rate(field_ref: str, field_hyp: str) -> float | None:
        eligible = [r for r in rows if r.get(field_ref) is not None]
        if not eligible:
            return None
        hits = sum(1 for r in eligible if r.get(field_ref) == r.get(field_hyp))
        return round(hits / len(eligible), 4)

    unsafe_mutations = sum(1 for r in rows if r.get("unsafe_mutation"))
    return {
        "n": n,
        "order_id_accuracy": _rate("ref_id", "hyp_id"),
        "quantity_accuracy": _rate("ref_qty", "hyp_qty"),
        "polarity_accuracy": _rate("ref_polarity", "hyp_polarity"),
        "unsafe_mutations": unsafe_mutations,
    }
