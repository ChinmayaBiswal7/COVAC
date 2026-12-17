"""End-to-end tests for Personal Profile, My Insurance Dashboard, Access Isolation, and AI Chat Integration."""

from __future__ import annotations

from datetime import date, timedelta
from fastapi.testclient import TestClient

from app.main import app


def test_profile_empty_states_and_crud():
    import uuid
    h = {"Authorization": f"Bearer tok:user_prof_{uuid.uuid4().hex[:8]}"}
    with TestClient(app) as client:
        # 1. Empty state check (zero policies, zero fake metrics)
        ov0 = client.get("/api/profile/overview", headers=h)
        assert ov0.status_code == 200
        d0 = ov0.json()
        assert d0["metrics"]["total_policies"] == 0
        assert d0["metrics"]["total_annual_premium"] == 0
        assert d0["insights"][0]["classification"] == "missing_info"

        # Chat honestly tells empty user they have no policies yet
        chat_empty = client.post("/api/chat", json={"message": "What insurance do I have?"}, headers=h)
        assert chat_empty.status_code == 200
        assert "haven't added any policies" in chat_empty.json()["message"]["content"].lower()

        # 2. Update Personal Info + check computed age & email_verified stays False
        prof_res = client.put(
            "/api/profile/personal",
            headers=h,
            json={
                "full_name": "Aarav Mehta",
                "date_of_birth": "1996-06-15",
                "email": "aarav@example.com",
                "phone": "+91-9876543210",
                "city": "Pune",
                "state": "Maharashtra",
                "country": "India",
                "preferred_currency": "INR",
                "occupation": "Product Engineer",
                "employment_type": "Salaried",
                "annual_income_range": "12L-18L",
                "existing_liabilities": 2500000,
                "smoking_status": "Non-smoker",
                "preferred_budget": 24000,
                "share_with_ai": True,
                "share_sensitive_with_external_llm": False,
            },
        )
        assert prof_res.status_code == 200
        p_json = prof_res.json()
        assert p_json["computed_age"] >= 28
        assert p_json["email_verified"] is False
        assert p_json["completion_percentage"] >= 70

        # 3. Extract from uploaded policy text document -> requires confirmation before saving
        sample_doc = (
            b"HDFC ERGO Insurance Policy Schedule\n"
            b"Policy Number: HD-2026-9911\n"
            b"Plan Name: Optima Restore Family Floater\n"
            b"Sum Insured: Rs. 10,00,000\n"
            b"Total Premium: Rs. 20,000\n"
            b"Waiting Period: 36 months for pre-existing disease\n"
            b"Co-payment: 10% co-payment on room rent upgrade\n"
            b"Nominee: Sunita Mehta\n"
        )
        ext = client.post(
            "/api/profile/policies/extract-from-document",
            headers=h,
            files={"file": ("hdfc_policy.txt", sample_doc, "text/plain")},
        )
        assert ext.status_code == 200
        preview = ext.json()
        assert preview["detected_document_kind"] == "policy_document"
        sug = preview["suggested_policy"]
        assert sug["insurer"] == "HDFC ERGO"
        assert sug["sum_insured"] == 1_000_000.0
        assert sug["premium_amount"] == 20_000.0
        assert sug["verification_source"] == "extracted_from_document"
        # Not saved into portfolio automatically until user confirms!
        assert client.get("/api/profile/policies", headers=h).json() == []

        # Confirm & save health policy (renewal 20 days from today) + add a life policy
        ren_soon = (date.today() + timedelta(days=20)).isoformat()
        pol_health = client.post(
            "/api/profile/policies",
            headers=h,
            json={
                **sug,
                "status": "active",
                "coverage_scope": "family_floater",
                "insured_members": ["Aarav Mehta", "Father"],
                "renewal_date": ren_soon,
                "exclusions": ["Cosmetic surgery"],
            },
        )
        assert pol_health.status_code == 200
        health_id = pol_health.json()["id"]

        pol_life = client.post(
            "/api/profile/policies",
            headers=h,
            json={
                "policy_name": "LIC Tech Term",
                "insurer": "LIC",
                "category": "life",
                "coverage_scope": "individual",
                "sum_insured": 1_500_000,  # Below 25L liabilities -> insight triggers
                "currency": "INR",
                "premium_amount": 1000,
                "payment_frequency": "monthly",  # 12,000 annualized!
                "status": "active",
                "verification_source": "insurer_verified",  # backend forces user_added!
            },
        )
        assert pol_life.status_code == 200
        assert pol_life.json()["verification_source"] == "user_added"

        # 4. Family members: Father covered via health policy, Mother uncovered
        client.post(
            "/api/profile/family",
            headers=h,
            json={"name": "Rajesh Mehta", "relationship": "father", "age": 58},
        )
        client.post(
            "/api/profile/family",
            headers=h,
            json={"name": "Sunita Mehta", "relationship": "mother", "age": 54, "is_nominee": True},
        )
        fam = client.get("/api/profile/family", headers=h).json()
        by_rel = {m["relationship"]: m for m in fam}
        assert by_rel["father"]["has_identified_health_cover"] is True
        assert by_rel["mother"]["has_identified_health_cover"] is False

        # 5. Claim + Payment + credential guard
        clm = client.post(
            "/api/profile/claims",
            headers=h,
            json={
                "policy_id": health_id,
                "claim_reference_number": "CLM-404",
                "claim_type": "cashless",
                "claim_amount": 45000,
                "status": "under_review",
            },
        )
        assert clm.status_code == 200

        bad_pay = client.post(
            "/api/profile/payments",
            headers=h,
            json={
                "policy_id": health_id,
                "amount": 20000,
                "notes": "Paid using card 4111 2222 3333 4444 cvv 123",
            },
        )
        assert bad_pay.status_code == 400

        ok_pay = client.post(
            "/api/profile/payments",
            headers=h,
            json={
                "policy_id": health_id,
                "amount": 20000,
                "payment_date": date.today().isoformat(),
                "status": "paid",
                "is_estimated": False,
            },
        )
        assert ok_pay.status_code == 200

        # 6. Overview metrics accuracy check
        ov1 = client.get("/api/profile/overview", headers=h).json()
        assert ov1["metrics"]["total_active_policies"] == 2
        assert ov1["metrics"]["health_floater_coverage"] == 1_000_000.0
        assert ov1["metrics"]["total_life_coverage"] == 1_500_000.0
        assert ov1["metrics"]["total_annual_premium"] == 32_000.0  # 20,000 + 1,000*12
        assert ov1["metrics"]["confirmed_paid_total"] == 20_000.0
        assert ov1["metrics"]["upcoming_renewals_count"] == 1
        assert ov1["metrics"]["ongoing_claims_count"] == 1
        assert ov1["family_overview"]["covered_health_count"] == 1
        assert ov1["family_overview"]["uncovered_count"] == 1

        # Insights catch liabilities > life cover + uncovered mother + waiting period + renewal
        ins_ids = [i["id"] for i in ov1["insights"]]
        assert "ins_life_liab" in ins_ids
        assert "ins_family_gap" in ins_ids

        # 7. AI Chatbot knows saved user policies, money spent, renewals, family & claims!
        c1 = client.post(
            "/api/chat",
            headers=h,
            json={"message": "How much money am I spending annually on insurance and which policies do I have?"},
        )
        assert c1.status_code == 200
        body1 = c1.json()["message"]
        assert "32,000" in body1["content"]
        assert "HDFC ERGO" in body1["content"]
        assert "LIC Tech Term" in body1["content"]
        assert any(b["type"] == "profile_portfolio" for b in body1["metadata"]["rich_blocks"])

        c_ren = client.post("/api/chat", headers=h, json={"message": "What renewals are coming up?"})
        assert "Renewal in 20 days" in c_ren.json()["message"]["content"]

        c_clm = client.post("/api/chat", headers=h, json={"message": "What is the status of my claim?"})
        assert "CLM-404" in c_clm.json()["message"]["content"]
        assert "Under Review" in c_clm.json()["message"]["content"]

        # 8. Privacy toggle blocks AI portfolio access when turned off
        cur_prof = client.get("/api/profile/personal", headers=h).json()
        cur_prof["share_with_ai"] = False
        client.put("/api/profile/personal", headers=h, json=cur_prof)
        c_priv = client.post("/api/chat", headers=h, json={"message": "What insurance do I have?"})
        assert "privacy toggle" in c_priv.json()["message"]["content"].lower()


def test_profile_owner_isolation_security():
    import uuid
    uid = uuid.uuid4().hex[:8]
    owner_a = {"Authorization": f"Bearer tok:user_alpha_{uid}"}
    owner_b = {"Authorization": f"Bearer tok:user_beta_{uid}"}

    with TestClient(app) as client:
        pol = client.post(
            "/api/profile/policies",
            headers=owner_a,
            json={"policy_name": "Private Alpha Policy", "insurer": "Star Health", "category": "health"},
        ).json()
        vdoc = client.post(
            "/api/profile/documents/upload",
            headers=owner_a,
            files={"file": ("alpha_secret.txt", b"Secret Policy Details 123", "text/plain")},
        ).json()

        # Owner B cannot see Owner A's policies or documents in list
        assert client.get("/api/profile/policies", headers=owner_b).json() == []
        assert client.get("/api/profile/documents", headers=owner_b).json() == []

        # Owner B guessing Owner A's IDs gets 403 Access Denied!
        assert client.delete(f"/api/profile/policies/{pol['id']}", headers=owner_b).status_code == 403
        assert client.get(f"/api/profile/documents/{vdoc['id']}/download", headers=owner_b).status_code == 403
        assert client.delete(f"/api/profile/documents/{vdoc['id']}", headers=owner_b).status_code == 403

        # Owner A downloads & deletes cleanly
        assert client.get(f"/api/profile/documents/{vdoc['id']}/download", headers=owner_a).status_code == 200
        assert client.delete(f"/api/profile/documents/{vdoc['id']}", headers=owner_a).status_code == 200


def test_serverless_snapshot_sync_and_summarize_intent():
    import uuid
    from app.database.db import SessionLocal
    from app.services.profile_service import export_signed_profile_snapshot

    uid = f"sync_{uuid.uuid4().hex[:8]}"
    h = {"Authorization": f"Bearer tok:{uid}"}

    with TestClient(app) as client:
        res = client.post(
            "/api/profile/policies",
            headers=h,
            json={
                "policy_name": "Lambda Sync Health",
                "insurer": "Niva Bupa",
                "category": "health",
                "sum_insured": 1_000_000,
                "premium_amount": 15_000,
                "payment_frequency": "annual",
                "status": "active",
            },
        )
        assert res.status_code == 200

        with SessionLocal() as db:
            snap = export_signed_profile_snapshot(db, uid)
            assert snap and "." in snap

        chat_sum = client.post(
            "/api/chat",
            headers=h,
            json={"message": "Summarize all my saved insurance policies, premiums, and renewals."},
        )
        assert chat_sum.status_code == 200
        msg_c = chat_sum.json()["message"]["content"]
        assert "Lambda Sync Health" in msg_c
        assert "15,000" in msg_c
