"""End-to-end tests for COVACH data ingestion, NLU, recommendation engine, RAG, and FastAPI endpoints."""

from __future__ import annotations

import io
import pytest
from fastapi.testclient import TestClient

from app.ai.nlu import extract_requirements, get_missing_questions
from app.database.db import SessionLocal, init_db
from app.main import app
from app.schemas.schemas import UserRequirements


@pytest.fixture(scope="module")
def client():
    init_db()
    with TestClient(app) as c:
        c.headers.update({"Authorization": "Bearer tok:covach_e2e_user"})
        yield c
    # Clean up test-created conversations so local dev UI starts fresh
    with SessionLocal() as db:
        from sqlalchemy import delete
        from app.models.entities import Conversation, RecommendationFeedback
        db.execute(delete(Conversation))
        db.execute(delete(RecommendationFeedback))
        db.commit()


def test_health_and_datasets(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["product"] == "COVACH"

    ds = client.get("/api/datasets/status")
    assert ds.status_code == 200
    keys = {d["dataset_key"]: d for d in ds.json()}
    assert "synthetic_indian_demo" in keys
    assert keys["synthetic_indian_demo"]["records_loaded"] >= 15
    assert "kaggle_medical_cost" in keys
    if keys["kaggle_medical_cost"]["status"] == "ingested":
        assert keys["kaggle_medical_cost"]["records_loaded"] >= 1000
    assert "kaggle_hhs_marketplace" in keys
    if keys["kaggle_hhs_marketplace"]["status"] == "ingested":
        assert keys["kaggle_hhs_marketplace"]["records_loaded"] >= 1000


def test_data_classification_separation(client: TestClient):
    demo_plans = client.get("/api/plans?classification=synthetic_demo").json()
    assert len(demo_plans) >= 15
    assert all(p["is_demo"] is True and p["currency"] in {"INR", "USD", "GBP", "EUR", "SGD", "AED"} for p in demo_plans)
    indian_demo = [p for p in demo_plans if p["source"] == "synthetic_indian_demo"]
    assert len(indian_demo) >= 15
    assert all(p["currency"] == "INR" for p in indian_demo)

    kag_plans = client.get("/api/plans?classification=kaggle_reference").json()
    # HHS PlanAttributes does not contain monthly premiums; verify we never manufactured them
    assert all(p["is_demo"] is False and p["currency"] == "USD" and p["premium"] is None for p in kag_plans)


def test_prompt_example_requirement_extraction():
    req = extract_requirements(
        "I am 24 years old, earn around ₹6 lakh annually and want health insurance for myself and my parents. My budget is around ₹20,000 per year.",
        UserRequirements(),
    )
    assert req.category == "health"
    assert req.age == 24
    assert req.annual_income == 600000.0
    assert req.budget_annual == 20000.0
    assert "parents" in req.covered_relationships
    assert "self" in req.covered_relationships


def test_multiturn_conversation_flow(client: TestClient):
    # Turn 1: vague parent request
    r1 = client.post("/api/chat", json={"message": "I need health insurance for my parents."})
    assert r1.status_code == 200
    data1 = r1.json()
    conv_id = data1["conversation"]["id"]
    assert "parents" in data1["conversation"]["requirements"]["covered_relationships"]

    # Turn 2: supply ages & budget -> should return 3 distinct recommendation tiers
    r2 = client.post(
        "/api/chat",
        json={
            "conversation_id": conv_id,
            "message": "My father is 55 and my mother is 50. My budget is ₹20,000 per year.",
        },
    )
    assert r2.status_code == 200
    data2 = r2.json()
    reqs = data2["conversation"]["requirements"]
    assert 55 in reqs["member_ages"] and 50 in reqs["member_ages"]
    assert reqs["budget_annual"] == 20000.0
    recs = data2["message"]["recommendations"]
    assert len(recs) == 3
    tiers = [p["tier"] for p in recs]
    assert tiers == ["Best Match", "Budget Friendly", "Higher Coverage"]
    # Cheapest plan (13,500) shouldn't automatically be Best Match (18,900 Parivar Care Plus is better fit for 20k budget + 10L cover)
    assert recs[0]["plan_id"] == "DEMO_HLTH_001"


def test_explainer_and_business_model(client: TestClient):
    r_exp = client.post("/api/chat", json={"message": "What is a deductible?"})
    assert r_exp.status_code == 200
    assert "out of your own pocket" in r_exp.json()["message"]["content"].lower()

    r_biz = client.post("/api/chat", json={"message": "Explain Covach's business model and 10% fee."})
    assert r_biz.status_code == 200
    txt = r_biz.json()["message"]["content"]
    assert "10%" in txt
    assert "understand what you're paying for" in txt.lower()


def test_compare_and_save_workflow(client: TestClient):
    comp = client.post(
        "/api/compare",
        json={"plan_ids": ["DEMO_HLTH_001", "DEMO_HLTH_002", "DEMO_HLTH_003"]},
    )
    assert comp.status_code == 200
    body = comp.json()
    assert len(body["plans"]) == 3
    assert len(body["differences"]) >= 6
    assert "DEMO DATA" in body["data_disclosure"]

    save_cmp = client.post(
        "/api/saved/comparisons",
        json={
            "title": "Family Health Comparison",
            "plan_ids": ["DEMO_HLTH_001", "DEMO_HLTH_002"],
            "notes": "Comparing Parivar Care vs Budget Suraksha",
        },
    )
    assert save_cmp.status_code == 200
    cmp_id = save_cmp.json()["id"]

    listed = client.get("/api/saved/comparisons").json()
    assert any(c["id"] == cmp_id for c in listed)

    # Cleanup
    client.delete(f"/api/saved/comparisons/{cmp_id}")


def test_streaming_sse_chat(client: TestClient):
    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"message": "I need ₹1 Crore term insurance, I am 28 and earn ₹12 lakh."},
    ) as resp:
        assert resp.status_code == 200
        raw = "".join(resp.iter_text())
        assert "event: meta" in raw
        assert "event: token" in raw
        assert "event: done" in raw
        assert "DEMO_TERM_" in raw


def test_pdf_upload_and_rag(client: TestClient):
    # Minimal valid PDF containing policy text using pypdf writer
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, NameObject

    # Build a tiny valid PDF with readable wrapped text lines fitting inside MediaBox
    pdf_bytes = (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        b"4 0 obj << /Length 166 >> stream\n"
        b"BT /F1 12 Tf 14 TL 72 720 Td (Sum Insured is 1000000 INR.) Tj T* (Waiting period for pre-existing diseases is 36 months.) Tj T* (Cosmetic surgery is excluded.) Tj ET\n"
        b"endstream endobj\n"
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000241 00000 n \n0000000459 00000 n \n"
        b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n527\n%%EOF\n"
    )
    up = client.post(
        "/api/documents/upload",
        files={"file": ("sample_policy.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert up.status_code == 200
    doc = up.json()
    assert doc["page_count"] == 1
    doc_id = doc["id"]

    qa = client.post(
        "/api/chat",
        json={"message": "What waiting periods are mentioned in this uploaded policy?", "document_id": doc_id},
    )
    assert qa.status_code == 200
    ans = qa.json()["message"]["content"]
    assert "Extracted from your uploaded document" in ans
    assert "36 months" in ans or "Waiting period" in ans

    client.delete(f"/api/documents/{doc_id}")


def test_age_is_21_and_spoken_voice_nlp(client: TestClient):
    # Reproduces user's exact flow: "Find health insurance for my family." -> "age is 21"
    r1 = client.post("/api/chat", json={"message": "Find health insurance for my family."})
    assert r1.status_code == 200
    conv_id = r1.json()["conversation"]["id"]

    r2 = client.post(
        "/api/chat",
        json={"conversation_id": conv_id, "message": "age is 21"},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["conversation"]["requirements"]["age"] == 21
    assert len(d2["message"]["recommendations"]) == 3

    # Spoken number words from voice input
    r3 = client.post(
        "/api/chat",
        json={"conversation_id": conv_id, "message": "my budget is around twenty thousand"},
    )
    assert r3.status_code == 200
    assert r3.json()["conversation"]["requirements"]["budget_annual"] == 20000.0

    # Kaggle ML medical estimator via NLP (checks RandomForest stats when dataset is ingested, honest disclosure otherwise)
    r_kag = client.post("/api/chat", json={"message": "How much does smoking affect medical cost in kaggle dataset?"})
    assert r_kag.status_code == 200
    kag_content = r_kag.json()["message"]["content"]
    ds_map = {d["dataset_key"]: d for d in client.get("/api/datasets/status").json()}
    if ds_map.get("kaggle_medical_cost", {}).get("status") == "ingested":
        assert "RandomForest" in kag_content
    else:
        assert "kaggle" in kag_content.lower()


def test_sample_video_and_audio(client: TestClient):
    r = client.get("/api/video/sample?lang=en")
    assert r.status_code == 200
    data = r.json()
    assert data["total_duration_sec"] == 40
    assert len(data["scenes"]) == 4

    r_hi = client.get("/api/video/sample?lang=hi")
    assert r_hi.status_code == 200
    assert r_hi.json()["language"] == "hi"

    r_aud = client.get("/api/video/sample/audio/scene_1?lang=en")
    assert r_aud.status_code == 200
    assert r_aud.headers["content-type"].startswith("audio/wav")
    assert len(r_aud.content) > 1000


def _build_test_pdf(text_line: str) -> bytes:
    """Create a tiny valid single-page PDF with wrapped lines fitting inside the page MediaBox."""
    import textwrap

    def _pdf_escape(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    wrapped = textwrap.wrap(text_line, width=72) or [""]
    ops = ["BT /F1 11 Tf 14 TL 40 740 Td"]
    for idx, line in enumerate(wrapped):
        prefix = "" if idx == 0 else "T* "
        ops.append(f"{prefix}({_pdf_escape(line)}) Tj")
    ops.append("ET")
    stream_data = " ".join(ops).encode("latin-1", errors="replace")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_data)} >> stream\n".encode() + stream_data + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for o in objs:
        offsets.append(len(out))
        out.extend(o)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode())
    return bytes(out)


def test_five_new_policy_tools(client: TestClient):
    pdf_a = _build_test_pdf(
        "Health Insurance Family Floater Policy. Annual Premium is Rs. 18000. Sum Insured is Rs. 1000000. "
        "Deductible is Rs. 0. Waiting period for pre-existing diseases is 24 months. No room rent limit. "
        "Cosmetic surgery is excluded. Cashless claim intimation within 24 hours."
    )
    pdf_b = _build_test_pdf(
        "Health Insurance Individual Policy. Annual Premium is Rs. 12000. Sum Insured is Rs. 500000. "
        "Deductible is Rs. 5000. Co-payment 15 percent applies. Waiting period for pre-existing diseases is 36 months. "
        "Room rent capped at 1 percent of sum insured. Reasonable and customary charges apply. Dental excluded."
    )

    up_a = client.post("/api/documents/upload", files={"file": ("policy_a.pdf", io.BytesIO(pdf_a), "application/pdf")})
    up_b = client.post("/api/documents/upload", files={"file": ("policy_b.pdf", io.BytesIO(pdf_b), "application/pdf")})
    assert up_a.status_code == 200 and up_b.status_code == 200
    id_a = up_a.json()["id"]
    id_b = up_b.json()["id"]

    # 1. Insurance Health Check
    hc = client.post(
        "/api/tools/health-check",
        json={
            "profile": {
                "user_age": 28,
                "parent_ages": [55, 50],
                "dependents_count": 2,
                "annual_income": 800000,
                "city": "Pune",
                "has_vehicle": False,
            },
            "document_ids": [id_a, id_b],
        },
    )
    assert hc.status_code == 200
    hc_data = hc.json()
    assert hc_data["sufficient_data"] is True
    assert len(hc_data["protection_overview"]) == 2
    assert len(hc_data["overlapping_benefits"]) >= 1
    assert any("Term / Life" in g["title"] for g in hc_data["potential_gaps"])

    # 2. Policy Difference Detector
    diff = client.post("/api/tools/policy-diff", json={"document_a_id": id_a, "document_b_id": id_b})
    assert diff.status_code == 200
    diff_data = diff.json()
    assert len(diff_data["rows"]) == 10
    assert any("Page 1" in r["policy_a_ref"] for r in diff_data["rows"])
    prem_row = next(r for r in diff_data["rows"] if r["dimension"] == "Premium Amounts")
    assert "18000" in prem_row["policy_a_value"]
    assert any("Deductibles:" in x for x in diff_data["favorable_vs_restrictive"])

    # 3. What-If Simulator (monthly budget -> annual equivalent)
    sim = client.post(
        "/api/tools/simulate",
        json={
            "category": "health",
            "budget_amount": 1600,
            "budget_period": "monthly",
            "desired_coverage": 1000000,
            "policy_duration": "1 year",
            "coverage_scope": "family",
            "age": 28,
        },
    )
    assert sim.status_code == 200
    sim_data = sim.json()
    assert sim_data["annual_budget_inr"] == 19200.0
    assert len(sim_data["recommendations"]) == 3

    # 4. AI Claim Assistant
    ca = client.post(
        "/api/tools/claim-assist",
        json={"question": "How do I claim my insurance and what documents do I need?", "document_ids": [id_a]},
    )
    assert ca.status_code == 200
    ca_data = ca.json()
    assert len(ca_data["required_documents_checklist"]) >= 3
    assert len(ca_data["claim_steps"]) >= 3
    assert "never guarantees claim approval" in ca_data["uncertainty_or_limits"].lower()

    # 5. Policy Red Flag Scanner
    rf = client.post("/api/tools/red-flags", json={"document_id": id_b})
    assert rf.status_code == 200
    rf_data = rf.json()
    assert len(rf_data["flags"]) >= 4
    assert all(f["original_wording"] and f["simple_explanation"] and f["why_it_matters"] and f["questions_for_insurer"] for f in rf_data["flags"])

    client.delete(f"/api/documents/{id_a}")
    client.delete(f"/api/documents/{id_b}")


def test_unified_chat_tools_and_memory(client: TestClient):
    # A. Health Check inside chat with natural existing coverage extraction
    t1 = client.post("/api/chat", json={"message": "__TOOL_START__", "tool": "health_check"})
    assert t1.status_code == 200
    cid = t1.json()["conversation"]["id"]
    assert t1.json()["conversation"]["requirements"]["active_tool"] == "health_check"

    t2 = client.post(
        "/api/chat",
        json={
            "conversation_id": cid,
            "message": "I'm 22, and I have health insurance worth 5 lakhs from my parents.",
        },
    )
    assert t2.status_code == 200
    d2 = t2.json()
    reqs = d2["conversation"]["requirements"]
    assert reqs["age"] == 22
    assert reqs["existing_coverage_amount"] == 500000.0
    assert reqs["existing_coverage_source"] == "parents' policy"
    blocks2 = d2["message"]["metadata"].get("rich_blocks", [])
    assert any(b["type"] == "health_report" for b in blocks2)

    # Interrupt workflow with an ordinary concept question
    t_int = client.post(
        "/api/chat",
        json={"conversation_id": cid, "message": "What is a waiting period?"},
    )
    assert t_int.status_code == 200
    assert "waiting period" in t_int.json()["message"]["content"].lower()
    assert t_int.json()["conversation"]["requirements"]["age"] == 22

    # B. Upload 2 PDFs -> auto Compare Policies inside chat + follow-up retaining documents
    pdf_a = _build_test_pdf(
        "Health Insurance Family Floater. Annual Premium Rs. 18000. Sum Insured Rs. 1000000. "
        "Deductible Rs. 0. Waiting period for pre-existing diseases is 24 months."
    )
    pdf_b = _build_test_pdf(
        "Health Insurance Individual. Annual Premium Rs. 12000. Sum Insured Rs. 500000. "
        "Deductible Rs. 5000. Co-payment 15 percent. Waiting period is 36 months. Dental excluded."
    )
    up_a = client.post("/api/documents/upload", files={"file": ("a.pdf", io.BytesIO(pdf_a), "application/pdf")}).json()
    up_b = client.post("/api/documents/upload", files={"file": ("b.pdf", io.BytesIO(pdf_b), "application/pdf")}).json()

    cmp_turn = client.post(
        "/api/chat",
        json={"message": "__AUTO_UPLOAD__", "document_ids": [up_a["id"], up_b["id"]]},
    )
    assert cmp_turn.status_code == 200
    cmp_cid = cmp_turn.json()["conversation"]["id"]
    assert cmp_turn.json()["conversation"]["requirements"]["category"] is None
    cmp_blocks = cmp_turn.json()["message"]["metadata"].get("rich_blocks", [])
    assert any(b["type"] == "policy_diff" for b in cmp_blocks)

    # Follow-up retaining document context and citing actual uploaded PDF numbers
    fu = client.post(
        "/api/chat",
        json={"conversation_id": cmp_cid, "message": "Explain the waiting period."},
    )
    assert fu.status_code == 200
    fu_text = fu.json()["message"]["content"]
    assert "24 months" in fu_text and "36 months" in fu_text

    # C. Single PDF auto-analyzer + unsupported question ("Does this policy cover maternity?")
    ana = client.post(
        "/api/chat",
        json={"message": "__AUTO_UPLOAD__", "document_ids": [up_a["id"]]},
    )
    assert ana.status_code == 200
    ana_cid = ana.json()["conversation"]["id"]
    assert any(b["type"] == "policy_overview" for b in ana.json()["message"]["metadata"].get("rich_blocks", []))

    mat = client.post(
        "/api/chat",
        json={"conversation_id": ana_cid, "message": "Does this policy cover maternity?"},
    )
    assert mat.status_code == 200
    assert "not" in mat.json()["message"]["content"].lower()

    # D. Red Flag Scanner inside chat
    rf_turn = client.post(
        "/api/chat",
        json={"message": "__TOOL_START__", "tool": "red_flag_scanner", "document_ids": [up_b["id"]]},
    )
    assert rf_turn.status_code == 200
    assert any(b["type"] == "red_flags" for b in rf_turn.json()["message"]["metadata"].get("rich_blocks", []))

    # E. What-If Simulator inside chat + updating budget ("Actually, increase the budget to 20,000.")
    sim1 = client.post(
        "/api/chat",
        json={"message": "What if my budget is 15000 annually for family health insurance?"},
    )
    assert sim1.status_code == 200
    sim_cid = sim1.json()["conversation"]["id"]
    assert sim1.json()["conversation"]["requirements"]["budget_annual"] == 15000.0
    assert any(b["type"] == "what_if_simulator" for b in sim1.json()["message"]["metadata"].get("rich_blocks", []))

    sim2 = client.post(
        "/api/chat",
        json={"conversation_id": sim_cid, "message": "Actually, increase the budget to 20,000."},
    )
    assert sim2.status_code == 200
    assert sim2.json()["conversation"]["requirements"]["budget_annual"] == 20000.0

    client.delete(f"/api/documents/{up_a['id']}")
    client.delete(f"/api/documents/{up_b['id']}")


def test_comprehensive_financial_kb_and_calculators(client: TestClient):
    # 1. Search endpoint across 8 domains
    s = client.get("/api/financial-kb/search?q=SIP")
    assert s.status_code == 200
    assert s.json()[0]["term"] == "SIP"

    # 2. Simple definition + bare term + abbreviation + misspelling
    r_roi = client.post("/api/chat", json={"message": "What is ROI?"})
    assert r_roi.status_code == 200
    assert "return on investment" in r_roi.json()["message"]["content"].lower()
    assert any(b["type"] == "financial_term" for b in r_roi.json()["message"]["metadata"].get("rich_blocks", []))

    r_typo = client.post("/api/chat", json={"message": "deductable"})
    assert r_typo.status_code == 200
    assert "deductible" in r_typo.json()["message"]["content"].lower()

    r_80c = client.post("/api/chat", json={"message": "80C"})
    assert r_80c.status_code == 200
    assert "old tax regime" in r_80c.json()["message"]["content"].lower()

    # 3. Multi-level follow-ups (Co-payment -> "Is it the same as deductible?" -> "Show the formula" -> "Explain in Hindi")
    r_cp = client.post("/api/chat", json={"message": "What is co-payment?"})
    assert r_cp.status_code == 200
    cid = r_cp.json()["conversation"]["id"]
    assert r_cp.json()["conversation"]["requirements"]["last_explained_term"] == "co-payment"

    r_same = client.post("/api/chat", json={"conversation_id": cid, "message": "Is it the same as deductible?"})
    assert r_same.status_code == 200
    assert "deductible" in r_same.json()["message"]["content"].lower()

    r_hi = client.post("/api/chat", json={"conversation_id": cid, "message": "Explain in Hindi"})
    assert r_hi.status_code == 200
    assert "सरल" in r_hi.json()["message"]["content"]

    # 4. Comparison question ("What is the difference between ROI and CAGR?")
    r_cmp = client.post("/api/chat", json={"message": "What is the difference between ROI and CAGR?"})
    assert r_cmp.status_code == 200
    assert "roi" in r_cmp.json()["message"]["content"].lower() and "cagr" in r_cmp.json()["message"]["content"].lower()

    # 5. Exact numerical calculators & return nuance
    r_calc_roi = client.post("/api/chat", json={"message": "Calculate ROI if I invest 10000 and get 12000"})
    assert r_calc_roi.status_code == 200
    assert "20.00%" in r_calc_roi.json()["message"]["content"]

    r_calc_emi = client.post("/api/chat", json={"message": "Calculate EMI for 10 lakh loan at 9% for 5 years"})
    assert r_calc_emi.status_code == 200
    assert "20,758" in r_calc_emi.json()["message"]["content"]

    r_good = client.post("/api/chat", json={"message": "Is 12% return good?"})
    assert r_good.status_code == 200
    assert "inflation" in r_good.json()["message"]["content"].lower()

    # 6. Policy context + term ("What is deductible in my policy?")
    pdf = _build_test_pdf("Health Policy. Deductible is Rs. 5000 per year. Sum Insured is Rs. 500000.")
    up = client.post("/api/documents/upload", files={"file": ("my_pol.pdf", io.BytesIO(pdf), "application/pdf")}).json()
    r_pol = client.post("/api/chat", json={"message": "What is deductible in my policy?", "document_ids": [up["id"]]})
    assert r_pol.status_code == 200
    assert "5000" in r_pol.json()["message"]["content"]
    client.delete(f"/api/documents/{up['id']}")

    # 7. Speculative / unrecognized queries
    r_fut = client.post("/api/chat", json={"message": "What is the 2099 tax slab?"})
    assert r_fut.status_code == 200
    assert "cannot verify future" in r_fut.json()["message"]["content"].lower()

    r_unk = client.post("/api/chat", json={"message": "xyzqwerty999"})
    assert r_unk.status_code == 200
    assert "don't have reliable" in r_unk.json()["message"]["content"].lower()


def test_kaggle_trained_general_conversation(client):
    from app.ai.dialogue_model import dialogue_model

    stats = dialogue_model.ensure_trained()
    assert stats["intent_samples"] >= 100
    assert stats["dialog_pairs"] >= 3000

    # Greeting like "hi" must NOT trigger IDV financial term
    r_hi = client.post("/api/chat", json={"message": "hi"})
    assert r_hi.status_code == 200
    msg_hi = r_hi.json()["message"]
    assert msg_hi["metadata"]["intent"] == "general_greeting"
    assert "covach ai" in msg_hi["content"].lower()
    assert "insured declared value" not in msg_hi["content"].lower()

    # Courtesy, name query, thanks, goodbye, joke
    for phrase, expected_sub in [
        ("how are you?", "doing great"),
        ("who are you?", "covach ai"),
        ("thanks", "welcome"),
        ("bye", "take care"),
        ("tell me a joke", "exclusions"),
    ]:
        resp = client.post("/api/chat", json={"message": phrase})
        assert resp.status_code == 200
        data = resp.json()["message"]
        assert data["metadata"]["intent"] == "general_greeting", f"Unexpected intent for {phrase}: {data['metadata'].get('intent')}"
        assert expected_sub in data["content"].lower(), f"Missing {expected_sub} in reply for {phrase}"

    # IDV still works cleanly when genuinely asked, without duplicate full_form in title
    r_idv = client.post("/api/chat", json={"message": "What is IDV?"})
    assert r_idv.status_code == 200
    idv_content = r_idv.json()["message"]["content"]
    assert "Insured Declared Value (IDV)" in idv_content
    assert "Insured Declared Value (IDV) (Insured Declared Value)" not in idv_content


def test_all_business_capabilities_through_chat(client):
    from datetime import date
    from app.financial_kb.business_engines import solve_irr, solve_xirr

    # 1. Exact IRR / XIRR Python math
    irr = solve_irr([-10000.0] * 10 + [150000.0])
    assert irr is not None and 6.0 < irr < 9.0
    xirr = solve_xirr([(date(2024, 1, 1), -10000.0), (date(2025, 1, 1), 11200.0)])
    assert xirr is not None and 11.5 < xirr < 12.5

    # 2. Financial Outcome Comparison through chat
    r_fin = client.post("/api/chat", json={"message": "Compare these two life insurance plans financially"})
    assert r_fin.status_code == 200
    m_fin = r_fin.json()["message"]
    assert m_fin["metadata"]["intent"] == "financial_outcome_compare"
    assert m_fin["metadata"]["rich_blocks"][0]["type"] == "financial_comparison"
    assert "irr" in m_fin["content"].lower()

    # 3. Value Created Calculator + 10% proposed fee + parity check
    r_val = client.post(
        "/api/chat",
        json={"message": "How much additional value if baseline costs 80,000 and comparable alternative costs 70,000?"},
    )
    assert r_val.status_code == 200
    val_block = r_val.json()["message"]["metadata"]["rich_blocks"][0]["data"]
    assert val_block["comparable_verified"] is True
    assert val_block["verified_additional_value_inr"] == 10000.0
    assert val_block["proposed_fee_inr"] == 1000.0
    assert val_block["remaining_customer_benefit_inr"] == 9000.0

    r_noncomp = client.post(
        "/api/chat",
        json={"message": "Calculate additional value if baseline 80,000 vs 70,000 with lower coverage not comparable"},
    )
    assert r_noncomp.status_code == 200
    assert r_noncomp.json()["message"]["metadata"]["rich_blocks"][0]["data"]["verified_additional_value_inr"] == 0.0

    # 4. Verified Product Discovery (boundary check: live API pending, official links shown)
    r_ver = client.post("/api/chat", json={"message": "Find me an actual health insurance plan for my parents"})
    assert r_ver.status_code == 200
    ver_data = r_ver.json()["message"]["metadata"]["rich_blocks"][0]["data"]
    assert ver_data["live_api_connected"] is False
    assert len(ver_data["products"]) >= 1

    # 5. Purchase Onboarding + sensitive credential guard
    r_otp = client.post("/api/chat", json={"message": "My OTP is 456789 to buy this policy"})
    assert r_otp.status_code == 200
    assert "do not share otps" in r_otp.json()["message"]["content"].lower()

    r_buy = client.post("/api/chat", json={"message": "Help me understand the proposal form to apply for health insurance"})
    assert r_buy.status_code == 200
    assert r_buy.json()["message"]["metadata"]["rich_blocks"][0]["type"] == "purchase_guide"

    # 6. Post-Purchase Tracking + Renewal Intelligence + explicit reminder
    r_buy_track = client.post(
        "/api/chat",
        json={"message": "I bought a health policy renewing in March — remind me before renewal"},
    )
    assert r_buy_track.status_code == 200
    vault = r_buy_track.json()["message"]["metadata"]["rich_blocks"][0]["data"]
    assert len(vault["tracked_policies"]) >= 1
    assert any(p["reminder_requested"] is True for p in vault["tracked_policies"])

    r_ren = client.post("/api/chat", json={"message": "My health insurance expires next month"})
    assert r_ren.status_code == 200
    assert r_ren.json()["message"]["metadata"]["rich_blocks"][0]["type"] == "renewal_intelligence"

    # 7. Family Intelligence, Financial Risk Analysis & Scenario Analysis
    r_fam = client.post(
        "/api/chat",
        json={"message": "Review my whole family coverage — I rely on employer corporate cover for parents and spouse"},
    )
    assert r_fam.status_code == 200
    fam_data = r_fam.json()["message"]["metadata"]["rich_blocks"][0]["data"]
    assert fam_data["employer_dependency_warning"] is True

    r_risk = client.post(
        "/api/chat",
        json={"message": "Run a financial risk analysis if I earn 8 lakh and spend 1.5 lakh on premiums"},
    )
    assert r_risk.status_code == 200
    assert r_risk.json()["message"]["metadata"]["rich_blocks"][0]["type"] == "risk_analysis"

    r_scen = client.post("/api/chat", json={"message": "How much life cover might my family need if I earn ₹12 lakh?"})
    assert r_scen.status_code == 200
    assert r_scen.json()["message"]["metadata"]["rich_blocks"][0]["type"] == "financial_scenario"

    # 8. Grievance Assistance & Ombudsman escalation
    pdf_rej = _build_test_pdf("Claim repudiation letter. Your claim was denied due to 24 month waiting period on Page 1.")
    up_rej = client.post("/api/documents/upload", files={"file": ("rejection.pdf", io.BytesIO(pdf_rej), "application/pdf")}).json()
    r_grv = client.post(
        "/api/chat",
        json={"message": "My insurance claim was rejected. What should I do?", "document_ids": [up_rej["id"]]},
    )
    assert r_grv.status_code == 200
    grv_data = r_grv.json()["message"]["metadata"]["rich_blocks"][0]["data"]
    assert "bima bharosa" in grv_data["official_channels"][1]["channel"].lower()
    assert "ombudsman" in grv_data["official_channels"][2]["stage"].lower()
    assert "Subject: Formal Grievance" in grv_data["complaint_draft"]
    client.delete(f"/api/documents/{up_rej['id']}")
