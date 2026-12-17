"""COVACH 2.0 Automated AI Evaluation, Financial Accuracy, Hybrid RAG, Security & Observability Suite."""

from __future__ import annotations

import time
import uuid
from datetime import date
from fastapi.testclient import TestClient

from app.ai.llm_provider import LLMService
from app.ai.nlu import detect_intent, extract_requirements
from app.api.routes_auth import rate_limiter
from app.database.db import SessionLocal
from app.financial_kb.business_engines import solve_irr_detailed, solve_xirr_detailed
from app.financial_kb.calculators import (
    calc_cagr,
    calc_emi,
    calc_paid_up_value,
    calc_present_value,
    calc_real_return,
    calc_roi,
    calc_sip,
)
from app.main import app
from app.recommendations.engine import recommend_plans
from app.schemas.schemas import UserRequirements


def test_eval_nlu_multiturn_hinglish_and_multiintent():
    """Benchmark intent accuracy, typo/Hinglish resilience, multi-intent preservation, and context retention."""
    eval_cases = [
        ("I have 5 lakh cover budget and need health insurance for parents", "recommendation_flow"),
        ("What does co-payment mean?", "explain_concept"),
        ("What is deductable?", "explain_concept"),
        ("Explain Section 80D in Hindi", "explain_concept"),
        ("Difference between ROI and CAGR", "financial_comparison"),
        ("Which of my policies has the longest waiting period?", "my_profile_insurance"),
        ("Compare these two life insurance plans financially", "financial_outcome_compare"),
        ("My claim was rejected, what should I do?", "grievance_assistant"),
        ("Scan this policy for red flags", "red_flag_scanner"),
    ]
    correct = 0
    for text, expected in eval_cases:
        got = detect_intent(text, UserRequirements())
        if got == expected:
            correct += 1
    intent_accuracy = correct / len(eval_cases)
    assert intent_accuracy >= 0.88, f"Intent accuracy below threshold: {intent_accuracy}"

    # Multi-intent turn preserves discovered budget & category even while answering concept
    with TestClient(app) as client:
        client.headers.update({"Authorization": "Bearer tok:nlu_eval_user"})
        t0 = time.perf_counter()
        r1 = client.post(
            "/api/chat",
            json={"message": "I have 20000 annual budget for parents health insurance and wait what does co-payment mean?"},
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0
        assert r1.status_code == 200
        assert latency_ms < 5000.0
        d1 = r1.json()
        assert d1["conversation"]["requirements"]["budget_annual"] == 20000.0
        assert d1["conversation"]["requirements"]["category"] == "health"
        assert "co-payment" in d1["message"]["content"].lower() or "co-pay" in d1["message"]["content"].lower()

        # Topic switch to IRR and back to showing matching plans without repeating info
        conv_id = d1["conversation"]["id"]
        r2 = client.post("/api/chat", json={"conversation_id": conv_id, "message": "What is IRR?"})
        assert r2.status_code == 200
        assert "irr" in r2.json()["message"]["content"].lower()

        r3 = client.post("/api/chat", json={"conversation_id": conv_id, "message": "Okay now show matching plans for my parents (55 and 50)"})
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["conversation"]["requirements"]["budget_annual"] == 20000.0
        assert len(d3["message"].get("recommendations") or []) >= 1

    # Hinglish / informal slot extraction check
    req_h = extract_requirements("papa 58 saal aur mummy 53, budget twenty five thousand", UserRequirements())
    assert req_h.budget_annual == 25000.0
    assert 58 in req_h.member_ages and 53 in req_h.member_ages


def test_eval_financial_calculators_and_irr_xirr():
    """Deterministic arithmetic verification across calculators, IRR multiple roots, and invalid guards."""
    roi = calc_roi(10000, 12500)
    assert roi["result"] == 25.0
    assert "error" not in roi
    assert "error" in calc_roi(0, 500)

    cagr = calc_cagr(100000, 200000, 5)
    assert abs(cagr["result"] - 14.87) < 0.05
    assert "error" in calc_cagr(-10, 200, 5)

    emi = calc_emi(1_000_000, 8.5, 20)
    assert 8600 <= emi["result"] <= 8750
    assert "error" in calc_emi(0, 8.5, 20)

    sip = calc_sip(5000, 12.0, 10)
    assert 1_100_000 <= sip["result"] <= 1_200_000

    real = calc_real_return(12.0, 6.0)
    assert abs(real["result"] - 5.66) < 0.02

    pv = calc_present_value(1_000_000, 6.0, 10)
    assert 550_000 <= pv["result"] <= 565_000

    paid_up = calc_paid_up_value(1_000_000, 5, 20)
    assert paid_up["result"] == 250_000.0

    # IRR standard + multiple-root detection + no-sign-change validation
    irr_ok = solve_irr_detailed([-100, 110])
    assert irr_ok["status"] == "ok" and irr_ok["irr_pct"] == 10.0 and not irr_ok["multiple_roots_possible"]

    irr_multi = solve_irr_detailed([-100, 230, -132])
    assert irr_multi["multiple_roots_possible"] is True

    irr_invalid = solve_irr_detailed([100, 200, 300])
    assert irr_invalid["irr_pct"] is None and irr_invalid["status"] == "no_sign_change"

    # XIRR irregular dates + same-day aggregation
    xirr_res = solve_xirr_detailed([
        (date(2025, 1, 1), -5000),
        (date(2025, 1, 1), -5000),
        (date(2026, 1, 1), 11200),
    ])
    assert xirr_res["status"] == "ok"
    assert abs(xirr_res["xirr_pct"] - 12.0) < 0.15


def test_eval_hybrid_rag_citations_duplicates_and_owner_isolation():
    """Verify query expansion ('PED' -> pre-existing disease), section citations, SHA256 duplicates & 403 isolation."""
    policy_text = (
        "Section 1.2 Coverage Summary\n"
        "Sum Insured is Rs. 10,00,000 for hospitalization.\n\n"
        "Section 4.2 Pre-Existing Disease Waiting Period\n"
        "A waiting period of 36 months applies to all declared pre-existing diseases.\n\n"
        "Section 6.1 Permanent Exclusions\n"
        "Cosmetic surgery and self-inflicted injuries are permanently excluded.\n"
    ).encode("utf-8")

    uid_a = {"Authorization": f"Bearer tok:rag_a_{uuid.uuid4().hex[:6]}"}
    uid_b = {"Authorization": f"Bearer tok:rag_b_{uuid.uuid4().hex[:6]}"}

    with TestClient(app) as client:
        up1 = client.post(
            "/api/documents/upload",
            headers=uid_a,
            files={"file": ("sec_policy.txt", policy_text, "text/plain")},
        )
        assert up1.status_code == 200
        doc_id = up1.json()["id"]

        # Duplicate SHA-256 detection
        up_dup = client.post(
            "/api/documents/upload",
            headers=uid_a,
            files={"file": ("sec_policy_copy.txt", policy_text, "text/plain")},
        )
        assert up_dup.status_code == 200
        assert up_dup.json()["summary"].get("duplicate_of") == "sec_policy.txt"

        # Acronym expansion ('PED') retrieves Section 4.2 + Page 1 citation
        qa = client.post(
            "/api/chat",
            headers=uid_a,
            json={"message": "What is the PED waiting clause in this pdf?", "document_id": doc_id},
        )
        assert qa.status_code == 200
        ans = qa.json()["message"]["content"]
        assert "36 months" in ans
        assert "Page 1" in ans
        assert "Section 4.2" in ans

        # Owner isolation on /api/documents
        assert all(d["id"] != doc_id for d in client.get("/api/documents", headers=uid_b).json())
        assert client.delete(f"/api/documents/{doc_id}", headers=uid_b).status_code == 403
        assert client.delete(f"/api/documents/{doc_id}", headers=uid_a).status_code == 200


def test_eval_portfolio_longest_waiting_account_deletion_and_recs():
    """Verify longest waiting period ranking, recommendation score_breakdown, and full account deletion."""
    uid = f"eval_port_{uuid.uuid4().hex[:6]}"
    h = {"Authorization": f"Bearer tok:{uid}"}

    with SessionLocal() as db:
        recs = recommend_plans(db, UserRequirements(category="health", budget_annual=22000, family_members=3, member_ages=[55, 50]))
        assert len(recs) >= 1
        assert "base" in recs[0].score_breakdown
        assert "total" in recs[0].score_breakdown
        assert len(recs[0].what_matches) >= 1

    with TestClient(app) as client:
        client.post(
            "/api/profile/policies",
            headers=h,
            json={"policy_name": "Short Wait Care", "insurer": "Star", "category": "health", "waiting_periods": "12 months PED"},
        )
        client.post(
            "/api/profile/policies",
            headers=h,
            json={"policy_name": "Long Wait Gold", "insurer": "HDFC", "category": "health", "waiting_periods": "48 months PED"},
        )
        q_wait = client.post(
            "/api/chat",
            headers=h,
            json={"message": "Which of my policies has the longest waiting period?"},
        )
        assert q_wait.status_code == 200
        assert "Long Wait Gold" in q_wait.json()["message"]["content"]
        assert "48 months" in q_wait.json()["message"]["content"]

        # Full account deletion wipes all owner data
        del_acc = client.delete("/api/profile/account", headers=h)
        assert del_acc.status_code == 200
        assert client.get("/api/profile/policies", headers=h).json() == []


def test_eval_rate_limit_observability_and_llm_fallback():
    """Verify per-user & IP rate limiter, admin observability endpoint, and graceful LLMService fallback."""
    rate_limiter.reset()
    try:
        with TestClient(app) as client:
            health = client.get("/api/health")
            assert health.status_code == 200
            assert "uptime_seconds" in health.json()

            assert client.get("/api/observability/metrics").status_code == 401
            assert client.get("/api/observability/metrics", headers={"Authorization": "Bearer tok:u1"}).status_code == 403
            obs = client.get("/api/observability/metrics", headers={"Authorization": "Bearer tok-admin:boss"})
            assert obs.status_code == 200
            assert "counters" in obs.json() and "latency_ms" in obs.json()

            # Exhaust per-user rate limit cleanly then reset
            h = {"Authorization": "Bearer tok:ratelimit_user"}
            for _ in range(120):
                assert rate_limiter.allow("user:ratelimit_user", max_requests=120, window_seconds=60) is True
            blocked = client.get("/api/auth/session", headers=h)
            assert blocked.status_code == 429
    finally:
        rate_limiter.reset()

    import asyncio

    svc = LLMService()
    assert asyncio.run(svc.generate("sys", "user", task="explainer")) is None
