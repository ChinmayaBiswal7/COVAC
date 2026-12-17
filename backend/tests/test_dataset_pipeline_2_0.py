"""Tests for the 7 Curated Kaggle & Hugging Face Datasets, License Governance, Gemini JSONL Export, and BhashaBench Eval."""

from __future__ import annotations

import json
from pathlib import Path
from fastapi.testclient import TestClient

from app.ai.nlu import detect_intent
from app.data.dataset_pipeline import (
    clean_and_export_gemini_jsonl,
    compute_indian_analytics_benchmarks,
    evaluate_bhashabench_records,
    rewrite_bitext_response,
)
from app.main import app
from app.schemas.schemas import UserRequirements


def test_dataset_governance_registry_and_licenses():
    with TestClient(app) as client:
        res = client.get("/api/datasets/covach-registry")
        assert res.status_code == 200
        data = res.json()
        keys = {d["dataset_key"]: d for d in data["registry"]}
        assert len(keys) == 7
        assert keys["bhashabench_finance"]["purpose"] == "evaluation_only"
        assert keys["bitext_insurance"]["commercial_flag"] == "share_alike_caution"
        assert keys["claimsaathi_synthetic"]["is_synthetic"] is True
        assert keys["premium_pred_inr_1000"]["commercial_flag"] == "too_small_for_quotes"


def test_gemini_jsonl_cleaning_bitext_rewrite_and_leak_block(tmp_path: Path):
    # 1. Bitext template cleanup
    raw_bitext = "Please visit {{WEBSITE_URL}} to check {{INSURANCE_TYPE}} under {{INSURANCE_POLICY_SECTION}}."
    cleaned = rewrite_bitext_response(raw_bitext)
    assert "{{" not in cleaned
    assert "official customer portal" in cleaned

    # 2. Create simulated India QA CSV + Bitext CSV + forbidden BhashaBench CSV
    india_csv = tmp_path / "adaption_india_qa.csv"
    india_csv.write_text(
        "question,answer\n"
        '"What is RBI repo rate?","The RBI repo rate is the interest rate at which the Reserve Bank of India lends short-term funds to commercial banks."\n'
        '"What is RBI repo rate?","Duplicate row should be deduplicated cleanly by normalized question."\n'
        '"Too short?","tiny"\n',
        encoding="utf-8",
    )
    bitext_csv = tmp_path / "bitext_insurance_sample.csv"
    bitext_csv.write_text(
        "instruction,intent,response\n"
        '"How can I file a claim?","file_claim","Visit {{WEBSITE_URL}} and follow {{INSURANCE_POLICY_SECTION}} to submit your claim."\n',
        encoding="utf-8",
    )
    bhasha_csv = tmp_path / "bhashabench_finance_test.csv"
    bhasha_csv.write_text(
        "question,answer\n"
        '"Should NEVER leak into training","This test answer must be blocked from training export."\n',
        encoding="utf-8",
    )

    out_jsonl = tmp_path / "covach_gemini_sft.jsonl"
    export_res = clean_and_export_gemini_jsonl(
        csv_or_parquet_paths=[india_csv, bitext_csv, bhasha_csv],
        max_rows=300,
        include_curated_hinglish=True,
        output_jsonl_path=out_jsonl,
    )
    assert "bhashabench_finance_test.csv" in export_res["skipped_forbidden_eval_or_analytics_files"]
    assert export_res["rows_exported"] >= 8  # 1 India QA + 1 Bitext + 6 Curated Hinglish pairs
    assert out_jsonl.exists()

    lines = [json.loads(ln) for ln in out_jsonl.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == export_res["rows_exported"]
    # Validate Gemini SFT schema + zero template placeholders + zero BhashaBench leak
    for item in lines:
        assert "contents" in item and len(item["contents"]) == 2
        assert item["contents"][0]["role"] == "user"
        assert item["contents"][1]["role"] == "model"
        txt = item["contents"][0]["parts"][0]["text"] + " " + item["contents"][1]["parts"][0]["text"]
        assert "{{" not in txt
        assert "should never leak" not in txt.lower()


def test_export_gemini_jsonl_endpoint():
    csv_bytes = (
        b"question,answer\n"
        b'"What is KYC in Indian banking?","KYC (Know Your Customer) is an RBI-mandated identity and address verification check before opening accounts or buying policies."\n'
    )
    with TestClient(app) as client:
        res = client.post(
            "/api/datasets/export-gemini-jsonl",
            headers={"Authorization": "Bearer tok-admin:ds_admin"},
            files={"file": ("india_sample.csv", csv_bytes, "text/csv")},
            data={"max_rows": "300", "include_curated_hinglish": "true"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["rows_exported"] >= 7
        assert len(body["sample_gemini_jsonl"]) == 3


def test_bhashabench_eval_and_indian_analytics_benchmarks(tmp_path: Path):
    # BhashaBench eval-only scoring check (EN + HI)
    eval_res = evaluate_bhashabench_records([
        {"language": "en", "question": "What does CAGR measure in investments?", "options": ["A", "B"], "answer": "compounded annual growth rate"},
        {"language": "hi", "question": "Section 80D health insurance tax deduction?", "options": ["A", "B"], "answer": "health insurance premium"},
    ])
    assert eval_res["evaluated"] == 2
    assert eval_res["concept_grounding_rate"] >= 0.5
    assert set(eval_res["by_language"].keys()) == {"en", "hi"}

    # Analytics benchmarks strictly preserve DEMO / historical / non-quote tags
    (tmp_path / "claimsaathi_synthetic.csv").write_text("claim_amount,status\n45000,Settled\n60000,Settled\n", encoding="utf-8")
    (tmp_path / "tejashvi_premium_prediction.csv").write_text("Age,PremiumPrice\n30,15000\n45,25000\n", encoding="utf-8")
    stats = compute_indian_analytics_benchmarks(raw_dir=tmp_path)
    assert stats["datasets"]["claimsaathi_synthetic"]["is_synthetic"] is True
    assert "DEMO DATA" in stats["datasets"]["claimsaathi_synthetic"]["badge"]
    assert stats["datasets"]["premium_pred_inr_1000"]["premiumprice_mean"] == 20000.0
    assert "NEVER quote real policy prices" in stats["datasets"]["premium_pred_inr_1000"]["badge"]

    # Bitext & Hinglish intent checks
    assert detect_intent("How do I appeal a denied insurance claim?", UserRequirements()) == "grievance_assistant"
    assert detect_intent("Mera claim reject ho gaya", UserRequirements()) == "grievance_assistant"
    assert detect_intent("I want to track a claim", UserRequirements()) == "claim_assistant"
