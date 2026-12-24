"""Unit tests for tool guardrails, section matching, and arXiv parsing."""

from app.agent.graph import _route_after_decide, _route_after_grade
from app.tools.read_section import _match_section_score


def test_section_matching_exact_and_partial():
    assert _match_section_score("Evaluation", "Evaluation") == 1.0
    assert _match_section_score("evaluation", "4. Evaluation & Benchmarks") >= 0.85
    assert _match_section_score("experiments", "4.3 EXPERIMENTAL SETTINGS") >= 0.5
    assert _match_section_score("memory architecture", "3.2 Hierarchical Memory Architecture") > 0.6
    assert _match_section_score("acknowledgements", "2. Related Work") == 0.0


def test_route_after_decide_enforces_five_call_cap():
    state = {
        "should_finish": False,
        "pending_action": {"name": "search_index", "args": {"query": "test"}},
        "tool_calls_used": 5,
        "max_tool_calls": 5,
    }
    assert _route_after_decide(state) == "synthesize"

    state["tool_calls_used"] = 4
    assert _route_after_decide(state) == "execute_tool"


def test_route_after_grade_enforces_single_rewrite_and_five_call_cap():
    # Weak retrieval, 0 rewrites used -> rewrite_query
    base = {
        "tool_calls_used": 1,
        "max_tool_calls": 5,
        "grading_sufficient": False,
        "needs_rewrite": True,
        "rewrite_count": 0,
        "max_query_rewrites": 1,
    }
    assert _route_after_grade(base) == "rewrite_query"

    # Weak retrieval, already rewrote once -> must NOT rewrite again
    rewritten = {**base, "rewrite_count": 1}
    assert _route_after_grade(rewritten) == "decide_tool"

    # Sufficient evidence -> synthesize immediately
    good = {**base, "grading_sufficient": True}
    assert _route_after_grade(good) == "synthesize"

    # Budget exhausted -> synthesize regardless of grade
    capped = {**base, "tool_calls_used": 5}
    assert _route_after_grade(capped) == "synthesize"
