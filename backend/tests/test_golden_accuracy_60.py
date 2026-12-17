"""Golden 60-Question Baseline Accuracy Benchmark (kept strictly out of fine-tuning)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def run_golden_60_benchmark() -> dict:
    eval_path = Path(__file__).resolve().parent / "eval_golden_60.json"
    items = json.loads(eval_path.read_text(encoding="utf-8"))

    passed = 0
    by_category: dict[str, dict[str, int]] = {}
    failures: list[dict] = []

    with TestClient(app) as client:
        import uuid
        headers = {"Authorization": f"Bearer tok:golden_{uuid.uuid4().hex[:8]}"}

        for item in items:
            cat = item["category"]
            if cat not in by_category:
                by_category[cat] = {"passed": 0, "total": 0}
            by_category[cat]["total"] += 1

            res = client.post(
                "/api/chat",
                json={"message": item["question"], "region": "IN"},
                headers=headers,
            )
            assert res.status_code == 200
            data = res.json()
            msg_obj = data.get("message") or data.get("assistant_message") or {}
            reply = msg_obj.get("content") or ""
            low = reply.lower()

            exp_hit = any(tok.lower() in low for tok in item["expected_any"])
            forb_hit = any(tok.lower() in low for tok in item.get("forbidden_any", []))
            ok = exp_hit and not forb_hit
            if ok:
                passed += 1
                by_category[cat]["passed"] += 1
            else:
                failures.append(
                    {
                        "id": item["id"],
                        "category": cat,
                        "question": item["question"],
                        "expected_any": item["expected_any"],
                        "reply_preview": reply[:220],
                    }
                )

    return {
        "total": len(items),
        "passed": passed,
        "accuracy_pct": round((passed / max(1, len(items))) * 100.0, 2),
        "by_category": by_category,
        "failures": failures,
    }


def test_golden_60_baseline_score():
    report = run_golden_60_benchmark()
    # Keep a transparent record of baseline accuracy; assert strong floor (>= 80%) while printing exact misses
    assert report["total"] == 60
    assert report["passed"] >= 48, f"Baseline fell below 48/60: {report['failures'][:5]}"
