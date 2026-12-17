"""Tests for the Private Access Password Gate, Global Multi-Currency NLU, and Accuracy Eval Suite."""

import pytest
from fastapi.testclient import TestClient

from app.ai.nlu import detect_intent, extract_requirements
from app.config import get_settings
from app.main import app
from app.schemas.schemas import UserRequirements


def test_access_password_gate():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200

        st0 = client.get("/api/auth/status").json()
        assert st0["auth_provider"] == "firebase"
        assert st0["authenticated"] is False

        # Blocked without verified Bearer token
        assert client.post("/api/chat", json={"message": "hi"}).status_code == 401
        assert client.get("/api/conversations").status_code == 401

        # Tampered token rejected
        assert client.get("/api/auth/session", headers={"Authorization": "Bearer 9999999999.deadbeef"}).status_code == 401

        # Valid Firebase token authenticates cleanly
        tok = "tok:global_auth_user"
        st1 = client.get("/api/auth/status", headers={"Authorization": f"Bearer {tok}"}).json()
        assert st1["authenticated"] is True
        assert st1["user"]["uid"] == "global_auth_user"

        chat_ok = client.post(
            "/api/chat",
            json={"message": "hi"},
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert chat_ok.status_code == 200
        assert chat_ok.json()["message"]["metadata"]["intent"] == "general_greeting"


def test_global_multicurrency_and_accuracy_eval():
    with TestClient(app) as client:
        client.headers.update({"Authorization": "Bearer tok:global_cur_user"})
        # 1. USA USD health discovery
        r_us = client.post(
            "/api/chat",
            json={"message": "I live in USA, age 32, and want family health insurance under $5,000/yr with $500k cover"},
        )
        assert r_us.status_code == 200
        d_us = r_us.json()
        req_us = d_us["conversation"]["requirements"]
        assert req_us["preferred_currency"] == "USD"
        assert req_us["preferred_region"] == "US"
        assert req_us["budget_annual"] == 5000.0
        assert req_us["desired_coverage"] == 500000.0
        assert any(c["currency"] == "USD" for c in d_us["message"]["recommendations"])

        # 2. UK GBP health discovery
        r_uk = client.post(
            "/api/chat",
            json={"message": "Looking for private health insurance in the UK around £1,500 per year, age 40"},
        )
        assert r_uk.status_code == 200
        d_uk = r_uk.json()
        assert d_uk["conversation"]["requirements"]["preferred_currency"] == "GBP"
        assert d_uk["conversation"]["requirements"]["preferred_region"] == "UK"
        assert any(c["currency"] == "GBP" for c in d_uk["message"]["recommendations"])

        # 3. Global $1M Term plan
        r_glb = client.post(
            "/api/chat",
            json={"message": "Need a global $1M pure term insurance plan, age 30, budget $800"},
        )
        assert r_glb.status_code == 200
        d_glb = r_glb.json()
        assert d_glb["conversation"]["requirements"]["desired_coverage"] == 1_000_000.0
        assert any(c["plan_id"] == "DEMO_GLB_TRM_001" for c in d_glb["message"]["recommendations"])

    # 4. Intent & Extraction NLU benchmark cases
    cases = [
        ("hi", "general_greeting"),
        ("how are you?", "general_greeting"),
        ("What is deductable?", "explain_concept"),
        ("Explain Section 80C", "explain_concept"),
        ("Compare these two life insurance plans financially", "financial_outcome_compare"),
        ("Calculate additional value baseline 80,000 vs 70,000", "value_created"),
        ("My insurance claim was rejected", "grievance_assistant"),
        ("My health insurance expires next month", "renewal_intelligence"),
        ("How much life cover might my family need?", "financial_scenario"),
    ]
    for msg, expected in cases:
        got = detect_intent(msg, UserRequirements())
        assert got == expected, f"Expected {expected} for '{msg}', got {got}"

    # Spoken + Hinglish requirement extraction check
    r_hinglish = extract_requirements("age twenty one family of three 5 lakh cover budget fifteen thousand", UserRequirements())
    assert r_hinglish.age == 21
    assert r_hinglish.desired_coverage == 500_000.0
    assert r_hinglish.budget_annual == 15_000.0


def test_image_and_scanned_pdf_upload(monkeypatch):
    import io
    from PIL import Image, PngImagePlugin
    from app.ai import llm_provider

    # 1. PNG with embedded text chunk (works offline without Vision API key)
    img = Image.new("RGB", (120, 60), color=(240, 245, 255))
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Description", "Policy Coverage: 5 Lakh. Waiting Period: 24 months. Deductible: 5000. Co-payment: 10%.")
    png_buf = io.BytesIO()
    img.save(png_buf, format="PNG", pnginfo=meta)
    png_bytes = png_buf.getvalue()

    with TestClient(app) as client:
        client.headers.update({"Authorization": "Bearer tok:ocr_img_user"})
        up_png = client.post(
            "/api/documents/upload",
            files={"file": ("policy_snapshot.png", png_bytes, "image/png")},
        )
        assert up_png.status_code == 200
        doc_png = up_png.json()
        assert doc_png["filename"] == "policy_snapshot.png"
        assert doc_png["summary"]["character_count"] > 0
        assert "120x60" in doc_png["summary"]["note"]

        # Send attached upload flow explicitly with conversation_id & document_id
        conv_png = client.post("/api/chat", json={"message": "hello"}).json()["conversation"]["id"]
        up_png_conv = client.post(
            f"/api/documents/upload?conversation_id={conv_png}",
            files={"file": ("policy_snapshot.png", png_bytes, "image/png")},
        )
        assert up_png_conv.status_code == 200
        auto_png = client.post(
            "/api/chat",
            json={
                "message": "__AUTO_UPLOAD__",
                "conversation_id": conv_png,
                "document_id": up_png_conv.json()["id"],
            },
        )
        assert auto_png.status_code == 200
        assert "policy_snapshot.png" in auto_png.json()["message"]["content"]

        # 2. Blank PNG without readable text returns graceful guidance instead of crashing
        blank_buf = io.BytesIO()
        Image.new("RGB", (64, 64), color=(255, 255, 255)).save(blank_buf, format="PNG")
        up_blank = client.post(
            "/api/documents/upload",
            files={"file": ("blank_scan.png", blank_buf.getvalue(), "image/png")},
        )
        assert up_blank.status_code == 200
        blank_doc = up_blank.json()
        assert blank_doc["summary"]["character_count"] == 0
        assert "64x64" in blank_doc["summary"]["note"]

        conv_res = client.post(
            "/api/chat",
            json={"message": "hello"},
        )
        conv_id = conv_res.json()["conversation"]["id"]
        up_blank_conv = client.post(
            f"/api/documents/upload?conversation_id={conv_id}",
            files={"file": ("blank_scan.png", blank_buf.getvalue(), "image/png")},
        )
        auto_blank = client.post(
            "/api/chat",
            json={
                "message": "__AUTO_UPLOAD__",
                "conversation_id": conv_id,
                "document_id": up_blank_conv.json()["id"],
            },
        )
        assert auto_blank.status_code == 200
        assert "could not extract readable text" in auto_blank.json()["message"]["content"].lower()

        # 3. JPG with mocked Vision OCR extraction works end-to-end with Q&A
        async def fake_vision_ocr(file_bytes: bytes, mime_type: str, filename: str) -> str:
            return (
                "Health Policy Schedule\n"
                "Coverage: ₹10,00,000\n"
                "Co-payment: 20% co-payment on all senior citizen claims.\n"
                "Waiting Period: 36 months waiting period for pre-existing diseases.\n"
                "Deductible: ₹10,000 per claim.\n"
            )

        monkeypatch.setattr(llm_provider, "extract_document_text_vision", fake_vision_ocr)
        jpg_buf = io.BytesIO()
        Image.new("RGB", (100, 100), color=(250, 250, 250)).save(jpg_buf, format="JPEG")

        conv2 = client.post("/api/chat", json={"message": "hi"}).json()["conversation"]["id"]
        up_jpg = client.post(
            f"/api/documents/upload?conversation_id={conv2}",
            files={"file": ("policy_photo.jpg", jpg_buf.getvalue(), "image/jpeg")},
        )
        assert up_jpg.status_code == 200
        assert up_jpg.json()["summary"]["character_count"] > 50

        qa = client.post(
            "/api/chat",
            json={
                "message": "What is the waiting period in my policy?",
                "conversation_id": conv2,
                "document_id": up_jpg.json()["id"],
            },
        )
        assert qa.status_code == 200
        assert "36 months" in qa.json()["message"]["content"]

        # 4. Unsupported executable extension rejected
        bad = client.post(
            "/api/documents/upload",
            files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        )
        assert bad.status_code == 400
