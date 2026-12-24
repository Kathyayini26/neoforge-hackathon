"""Unit tests for V2 reliability fixes: citation sanitization, sufficiency, and compact catalog."""

from app.agent.nodes import (
    build_catalog_summary,
    resolve_agent_sufficiency,
    validate_and_sanitize_citations,
)
from app.agent.state import SynthesizedAnswer


def test_citation_sanitizer_strips_invalid_a_labels_like_cp02_cp05_cp06():
    raw = (
        "Adaptive-RAG [A1] and FLARE [A2] differ. "
        "ReAct ([A1] / [S1]) and Reflexion [S2] use traces [S1, A2]."
    )
    cleaned, removed = validate_and_sanitize_citations(raw, {"S1", "S2"})
    assert "[A1]" not in cleaned
    assert "[A2]" not in cleaned
    assert "[S1]" in cleaned
    assert "[S2]" in cleaned
    assert removed == ["A1", "A2"]


def test_citation_sanitizer_keeps_valid_arxiv_labels():
    raw = "Recent work CraniMem [A1] and Fintech RAG [A2, S1] extend retrieval."
    cleaned, removed = validate_and_sanitize_citations(raw, {"S1", "A1", "A2"})
    assert cleaned == raw
    assert removed == []


def test_sufficiency_supported_partial_insufficient_and_empty():
    # Supported
    sup = SynthesizedAnswer(answer="Full answer [S1].", evidence_status="supported")
    ins, lim = resolve_agent_sufficiency(True, sup)
    assert ins is False and lim is None

    # Partially supported (substantive answer with caveat -> NOT marked insufficient)
    par = SynthesizedAnswer(
        answer="Key SOP mechanisms [S1].",
        evidence_status="partial",
        limitation_reason="Secondary subsection not read.",
    )
    ins, lim = resolve_agent_sufficiency(True, par)
    assert ins is False
    assert lim is not None and "Secondary subsection" in lim

    # Unsupported / insufficient
    uns = SynthesizedAnswer(
        answer="Retrieved arXiv papers do not compare RAG vs long-context LLMs.",
        evidence_status="insufficient",
        limitation_reason="No matching benchmark papers returned.",
    )
    ins, lim = resolve_agent_sufficiency(True, uns)
    assert ins is True
    assert lim is not None and "No matching" in lim

    # Empty retrieval always forces insufficient=True even if LLM claims supported
    ins, lim = resolve_agent_sufficiency(False, sup)
    assert ins is True and lim is not None


def test_compact_catalog_omits_sections_unless_targeted():
    compact = build_catalog_summary(include_sections=False)
    assert "[sections:" not in compact
    assert "arxiv_2310_08560" in compact

    targeted = build_catalog_summary(
        target_paper_ids=["arxiv_2310_08560"], include_sections=True
    )
    # Only the targeted paper should include section previews
    assert targeted.count("[sections:") == 1
    assert "arxiv_2310_08560" in targeted
