"""COVACH Insurance Lifecycle Intelligence (Stage 3):
1. Purchase & Onboarding Assistance (Proposal Form Guidance, Verified Portals, Privacy Guard)
2. Post-Purchase Policy Assistant (Persistent TrackedPolicy Vault & Explicit Renewal Reminders)
3. Renewal Intelligence (Expiry Parsing, Continuity/NCB, Grace Period, Portability)
4. Customer Support & Grievance Redressal (Rejection Analysis, Complaint Draft, IRDAI Bima Bharosa & Ombudsman)
"""

from __future__ import annotations

import re
from typing import Any
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.document_processing.policy_intel import (
    SAFETY_DISCLAIMER,
    _extract_renewal_date_snippet,
    _find_best_snippet,
    _parse_document_profile,
    _split_pages,
    _split_sentences,
)
from app.models.entities import PolicyDocument, TrackedPolicy
from app.recommendations.engine import format_money
from app.recommendations.verified_products import verified_adapter
from app.schemas.schemas import UserRequirements


OFFICIAL_GRIEVANCE_CHANNELS = [
    {
        "stage": "Level 1 — Insurer Grievance Redressal Officer (GRO)",
        "channel": "Insurer Official Grievance Email / Portal",
        "details": "Submit your written complaint + claim/policy number + rejection letter to the insurer's GRO first and obtain a complaint token.",
        "timeline": "Insurer must acknowledge promptly and respond within 14–15 days under IRDAI Protection of Policyholders' Interests rules.",
        "url": "https://policyholder.gov.in/",
    },
    {
        "stage": "Level 2 — IRDAI Bima Bharosa Portal",
        "channel": "IRDAI Integrated Grievance Management System (Bima Bharosa)",
        "details": "Toll-Free: 155255 or 1800 4254 732 | Register online if Level 1 is unresolved or unsatisfactory.",
        "timeline": "Escalated directly to the insurer's compliance team monitored by IRDAI.",
        "url": "https://bimabharosa.irdai.gov.in/",
    },
    {
        "stage": "Level 3 — Office of the Insurance Ombudsman",
        "channel": "Council for Insurance Ombudsmen (CIO)",
        "details": "Free, quasi-judicial forum for personal-lines claims up to ₹50 lakh where insurer failed to reply within 30 days or rejected the grievance.",
        "timeline": "File within 1 year of final rejection by insurer GRO.",
        "url": "https://www.cioins.co.in/",
    },
]


def _detect_sensitive_credentials(user_message: str) -> bool:
    low = user_message.lower()
    if any(w in low for w in ["otp", "cvv", "pin code", "atm pin", "password", "card number", "credit card", "debit card"]):
        return True
    # 12-digit Aadhaar or 16-digit card pattern
    if re.search(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}(?:[\s-]?\d{4})?\b", user_message):
        return True
    return False


def build_purchase_onboarding_guide(
    user_message: str,
    docs: list[PolicyDocument],
    req: UserRequirements,
) -> dict[str, Any]:
    """Guide legitimate purchase & proposal form preparation without touching payment credentials."""
    if _detect_sensitive_credentials(user_message):
        return {
            "content": (
                "### Privacy & Security Alert\n\n"
                "Please **do not share OTPs, passwords, Aadhaar/card numbers, or bank credentials** in chat. "
                "COVACH is an educational discovery and policy-guidance assistant — transactions must only happen directly "
                "on an authorized insurer's secure portal after verifying the official prospectus."
            ),
            "rich_blocks": [],
            "follow_ups": ["Show official insurer portal links", "Explain proposal form medical questions"],
        }

    eff_req = req
    if not req.category:
        low = user_message.lower()
        cat = "term" if "term" in low else "life" if "life" in low else "vehicle" if any(w in low for w in ["car", "bike", "vehicle"]) else "health"
        eff_req = req.model_copy(update={"category": cat})

    portal_recs = verified_adapter.search_products(eff_req)
    doc_summary = _parse_document_profile(docs[-1]) if docs else None

    requirements_confirmed = []
    if eff_req.category:
        requirements_confirmed.append(f"Category: {eff_req.category.title()}")
    if eff_req.age:
        requirements_confirmed.append(f"Age: {eff_req.age}")
    if eff_req.desired_coverage:
        requirements_confirmed.append(f"Target Coverage: {format_money(eff_req.desired_coverage)}")
    if eff_req.budget_annual:
        requirements_confirmed.append(f"Annual Budget: {format_money(eff_req.budget_annual)}")

    proposal_checklist = [
        {"item": "Honest Medical & Lifestyle History", "why": "Disclose diabetes, hypertension, surgeries, tobacco/alcohol habits accurately — non-disclosure can void future claims."},
        {"item": "KYC & Age Proof (C-KYC / PAN / Passport)", "why": "Mandatory under IRDAI AML/KYC rules before policy issuance."},
        {"item": "Income Proof (Term / High Sum Assured)", "why": "Insurers verify Human Life Value eligibility using ITR, Form-16, or salary slips."},
        {"item": "Nominee & Bank Account Details", "why": "Ensure nominee relationship and NEFT mandate match to avoid payout delays."},
    ]

    exclusions_reminder = (
        doc_summary.exclusions_snippets[:3]
        if doc_summary and doc_summary.exclusions_snippets
        else [
            "Review 30-day initial illness waiting period & 2–4 year pre-existing disease (PED) clause before buying.",
            "Check disease-wise sub-limits, room rent caps, and permanent exclusions in the Customer Information Sheet (CIS).",
        ]
    )

    payload = {
        "selected_summary": doc_summary.filename if doc_summary else f"{(eff_req.category or 'insurance').title()} Protection",
        "requirements_confirmed": requirements_confirmed or ["Category selected — confirm age, city & coverage before applying."],
        "exclusions_and_limits": exclusions_reminder,
        "proposal_checklist": proposal_checklist,
        "post_application_steps": [
            "1. Apply ONLY via an official insurer portal or IRDAI-authorized intermediary (verified links below).",
            "2. Complete any tele-underwriting call or insurer-arranged medical examination truthfully.",
            "3. Wait for formal Policy Issuance & policy bond/e-policy — payment alone does not confirm underwriting acceptance.",
            "4. Inspect your Policy Schedule within the statutory Free-Look Period (15–30 days from receipt per current IRDAI norms) to verify terms or cancel for refund.",
        ],
        "verified_portals": [
            {"insurer": p.insurer_name, "url": p.official_portal_url, "wording_url": p.wording_url}
            for p in portal_recs[:3]
        ],
        "transaction_boundary": (
            "Authorized Checkout Not Connected: COVACH does not process payments or issue policies. Complete final purchase "
            "only on the insurer's official site after reading the Policy Wording and Customer Information Sheet."
        ),
    }

    content = (
        f"### Insurance Purchase & Onboarding Guide ({payload['selected_summary']})\n\n"
        "Here is how to move safely from evaluation to legitimate policy issuance:\n"
        "- **Confirmed Profile:** " + (", ".join(requirements_confirmed) if requirements_confirmed else "Not fully specified yet") + "\n"
        "- **Proposal Disclosure Rule:** Answer health, medication, smoking, and prior-policy questions 100% truthfully — underwriters reject or void claims later for undisclosed facts.\n"
        "- **Important Boundary:** COVACH cannot collect OTPs/payments or claim a policy is issued. Use the verified insurer portals below once ready."
    )

    return {
        "content": content,
        "rich_blocks": [{"type": "purchase_guide", "data": payload}],
        "follow_ups": [
            "Upload my newly issued policy PDF to track renewals",
            "Explain pre-existing disease disclosure rules",
            "Scan a brochure PDF for red flags",
        ],
    }


def _extract_month_or_date_phrase(text: str) -> str:
    m = re.search(
        r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s*(?:\d{1,2}(?:st|nd|rd|th)?(?:,?\s*\d{4})?)?|next month|this month|next week)\b",
        text,
        re.IGNORECASE,
    )
    return m.group(0).strip() if m else ""


def handle_post_purchase_support(
    db: Session,
    user_message: str,
    docs: list[PolicyDocument],
    req: UserRequirements,
    owner_id: str = "default",
) -> dict[str, Any]:
    """Save/organize purchased policies, answer schedule/milestone questions, and set reminders ONLY on explicit user request."""
    low = user_message.lower()
    explicit_reminder_requested = any(w in low for w in ["remind", "reminder", "alert me", "notify me"])
    wants_save_or_update = bool(docs) or any(
        w in low for w in ["purchased", "bought", "save my policy", "track my policy", "add my policy", "update my policy", "renewal date"]
    )
    extracted_date = _extract_month_or_date_phrase(user_message)

    if wants_save_or_update:
        if docs:
            latest = docs[-1]
            prof = _parse_document_profile(latest)
            ren_snip = _extract_renewal_date_snippet(latest)
            existing = db.scalar(
                select(TrackedPolicy).where(
                    TrackedPolicy.document_id == latest.id,
                    TrackedPolicy.owner_id == owner_id,
                )
            )
            if not existing:
                rec = TrackedPolicy(
                    owner_id=owner_id,
                    insurer=latest.filename.split(".")[0][:80],
                    policy_name=latest.filename,
                    category=prof.detected_category.lower(),
                    document_id=latest.id,
                    renewal_date_text=extracted_date or ren_snip[:110],
                    premium_schedule=prof.premium_text[:110],
                    coverage_summary=prof.sum_insured_text[:110],
                    reminder_requested=explicit_reminder_requested,
                    notes=user_message[:250],
                )
                db.add(rec)
                db.commit()
            else:
                if extracted_date:
                    existing.renewal_date_text = extracted_date
                if explicit_reminder_requested:
                    existing.reminder_requested = True
                db.commit()
        elif extracted_date or "bought" in low or "purchased" in low or "track" in low or explicit_reminder_requested:
            latest_tp = db.scalar(
                select(TrackedPolicy)
                .where(TrackedPolicy.owner_id == owner_id)
                .order_by(TrackedPolicy.created_at.desc())
            )
            if latest_tp and ("update" in low or explicit_reminder_requested or extracted_date):
                if extracted_date:
                    latest_tp.renewal_date_text = extracted_date
                if explicit_reminder_requested:
                    latest_tp.reminder_requested = True
                db.commit()
            else:
                rec = TrackedPolicy(
                    owner_id=owner_id,
                    insurer="User-Added Policy",
                    policy_name=f"{(req.category or 'Insurance').title()} Policy",
                    category=req.category or "health",
                    renewal_date_text=extracted_date or "Renewal date not set yet",
                    premium_schedule=format_money(req.budget_annual) if req.budget_annual else "Annual (confirm in schedule)",
                    coverage_summary=format_money(req.existing_coverage_amount) if req.existing_coverage_amount else "Not specified",
                    reminder_requested=explicit_reminder_requested,
                    notes=user_message[:250],
                )
                db.add(rec)
                db.commit()

    tracked = list(
        db.scalars(
            select(TrackedPolicy)
            .where(TrackedPolicy.owner_id == owner_id)
            .order_by(TrackedPolicy.created_at.desc())
            .limit(10)
        ).all()
    )
    reminder_note = (
        "Renewal reminder preference recorded on your policy record (note: automated email/push notification delivery is not wired in this local prototype — confirm via your insurer calendar)."
        if explicit_reminder_requested
        else "No automatic reminder created unless you explicitly ask me to track a renewal reminder."
    )

    payload = {
        "tracked_policies": [
            {
                "id": t.id,
                "policy_name": t.policy_name,
                "category": t.category,
                "renewal_date": t.renewal_date_text,
                "premium_schedule": t.premium_schedule,
                "coverage": t.coverage_summary,
                "reminder_requested": t.reminder_requested,
            }
            for t in tracked
        ],
        "reminder_note": reminder_note,
        "milestones": [
            "Day 1–30: Free-Look verification window on new policy documents.",
            "Day 30: Initial illness waiting period completes (health insurance).",
            "Year 1 Renewal: Cumulative / No-Claim Bonus accrues if no claim occurred.",
            "Month 11 (~45 days pre-expiry): Optimal time to review renewal notice or portability.",
        ],
    }

    if tracked:
        content = (
            f"### Post-Purchase Policy Vault ({len(tracked)} saved policy record(s))\n\n"
            + "\n".join(
                f"- **{t['policy_name']}** ({t['category']}) — Renewal: `{t['renewal_date']}` | Coverage: `{t['coverage']}`"
                + (" | *Reminder flagged*" if t["reminder_requested"] else "")
                for t in payload["tracked_policies"][:5]
            )
            + f"\n\n*{reminder_note}*"
        )
    else:
        content = (
            "### Post-Purchase Policy Assistant\n\n"
            "You haven't saved any active policies yet. Upload your purchased policy PDF or tell me something like "
            "*\"I bought a ₹10 lakh health policy renewing in March\"* to track renewal milestones, coverage, and claim procedures."
        )

    return {
        "content": content,
        "rich_blocks": [{"type": "post_purchase_vault", "data": payload}],
        "follow_ups": [
            "My health insurance expires next month",
            "Remind me about my March renewal",
            "What documents do I need to file a claim?",
        ],
    }


def run_renewal_intelligence(
    db: Session,
    user_message: str,
    docs: list[PolicyDocument],
    req: UserRequirements,
    owner_id: str = "default",
) -> dict[str, Any]:
    """Explain renewal timing, continuity/NCB preservation, grace period, and portability rules."""
    date_mentioned = _extract_month_or_date_phrase(user_message)
    doc_renewal = _extract_renewal_date_snippet(docs[-1]) if docs else ""
    cat = req.category or (
        "vehicle" if any(w in user_message.lower() for w in ["car", "bike", "vehicle", "motor"]) else "health"
    )

    if docs:
        latest = docs[-1]
        existing = db.scalar(
            select(TrackedPolicy).where(
                TrackedPolicy.document_id == latest.id,
                TrackedPolicy.owner_id == owner_id,
            )
        )
        if existing and (date_mentioned or doc_renewal):
            existing.renewal_date_text = date_mentioned or doc_renewal[:110]
            db.commit()

    continuity_points = (
        [
            "Accumulated Waiting Period Credits (2–4 yr pre-existing disease & specific illness waits) reset if the policy lapses past grace!",
            "No-Claim Bonus (NCB) / Cumulative Bonus earned stays intact only on timely renewal or approved portability.",
            "Portability Rule: Apply at least 45 days before expiry if switching insurers so waiting-period credits transfer.",
        ]
        if cat == "health"
        else [
            "Vehicle NCB (20%–50% Own-Damage discount) typically lapses if policy stays expired for more than 90 days.",
            "Lapsed motor policies require physical/video break-in inspection and third-party driving without insurance is illegal under the Motor Vehicles Act.",
        ]
    )

    payload = {
        "detected_expiry": date_mentioned or doc_renewal or "Not explicitly found — check Page 1 of your Policy Schedule",
        "category": cat,
        "continuity_benefits": continuity_points,
        "renewal_checklist": [
            "1. Request/check your insurer's official Renewal Notice at least 30–45 days before expiry.",
            "2. Check if premium changed due to age-slab jump, medical inflation revision, or claim history — NEVER assume premiums stay unchanged without notice.",
            "3. Verify family additions, address zone updates, or Sum Insured top-ups before paying.",
            "4. Pay before the expiry timestamp (or within the statutory 15–30 day Grace Period — note claims during grace period are usually NOT covered until premium is paid).",
        ],
        "lapse_warning": "Never assume renewal conditions or premiums remained identical without inspecting the official insurer renewal notice.",
        "disclaimer": SAFETY_DISCLAIMER,
    }

    content = (
        f"### Renewal Intelligence ({cat.title()})\n\n"
        f"- **Detected Renewal Timing:** `{payload['detected_expiry']}`\n"
        f"- **Continuity Warning:** {continuity_points[0]}\n"
        "- **Grace Period Caveat:** While grace (typically 15–30 days) preserves continuity, **claims occurring during an unpaid grace window are generally not covered**.\n"
        "- **Data Boundary:** COVACH cannot check whether your insurer revised this year's renewal premium or terms unless you upload the renewal notice."
    )

    return {
        "content": content,
        "rich_blocks": [{"type": "renewal_intelligence", "data": payload}],
        "follow_ups": [
            "Upload renewal notice or policy PDF",
            "How does health insurance portability work?",
            "Compare renewal options in my budget",
        ],
    }


def run_grievance_assistance(
    user_message: str,
    docs: list[PolicyDocument],
    req: UserRequirements,
) -> dict[str, Any]:
    """Explain claim rejection / non-response letters, cite clauses, draft formal complaint, and show verified IRDAI/Ombudsman channels."""
    low = user_message.lower()
    reasons_found: list[str] = []
    supporting_clauses: list[str] = []

    for d in docs:
        pages = _split_pages(d)
        for kw, label in [
            (["repudiat", "reject", "declin", "denied", "disallowed"], "Stated Rejection / Deduction Reason"),
            (["non-disclosure", "material fact", "pre-existing"], "Disclosure / Pre-Existing Clause"),
            (["waiting period", "excluded", "not covered", "sub-limit"], "Policy Exclusion / Sub-limit Clause"),
        ]:
            txt, ref = _find_best_snippet(pages, kw)
            if "Not clearly stated" not in txt:
                reasons_found.append(f"`{d.filename}` ({ref}) — **{label}:** \"{txt}\"")
                supporting_clauses.append(f"{d.filename} [{ref}]: {txt}")

    situation = "No response / claim delay" if any(w in low for w in ["not responded", "no response", "delay", "pending"]) else "Claim rejection / deduction"
    insurer_name = "[Your Insurer Name]"
    policy_no = "[Your Policy / Claim Number]"

    complaint_draft = (
        f"Subject: Formal Grievance — {situation} under Policy {policy_no}\n\n"
        f"To,\nThe Grievance Redressal Officer (GRO),\n{insurer_name}\n\n"
        f"Dear Sir/Madam,\n\n"
        f"I hold Policy No. {policy_no}. Regarding my recent claim ({user_message[:140]}), "
        f"I respectfully request a formal written review of the claim decision / pending status.\n\n"
        f"Summary of Issue:\n- Matter: {situation}\n"
        + (f"- Policy Clauses / Letter Notes Referenced:\n  {supporting_clauses[0][:220]}\n" if supporting_clauses else "")
        + "\nKindly provide a clear, clause-by-clause written justification with supporting medical/policy rationale within the regulatory IRDAI timeline, "
        "or process the eligible claim payout.\n\n"
        "Enclosed: Policy Schedule, Discharge Summary, Bills, and Insurer Communication.\n\n"
        "Sincerely,\n[Your Name]\n[Registered Mobile / Email]"
    )

    payload = {
        "situation": situation,
        "extracted_findings": reasons_found or [
            "No rejection letter PDF uploaded yet — share the rejection email text or upload the denial letter PDF so I can quote the exact clause."
        ],
        "next_steps": [
            "1. Request the exact written repudiation letter citing the specific policy clause number (if not already provided).",
            "2. Gather counter-evidence (treating doctor's certificate clarifying diagnosis onset, itemized bills, discharge summary).",
            "3. Escalate formally to the insurer's Grievance Redressal Officer (GRO) using the editable draft below and save the complaint ticket.",
            "4. If unresolved within 15–30 days or rejected unfairly, escalate free of cost to IRDAI Bima Bharosa and then the Insurance Ombudsman.",
        ],
        "complaint_draft": complaint_draft,
        "official_channels": OFFICIAL_GRIEVANCE_CHANNELS,
        "outcome_disclosure": "COVACH never guarantees that a claim dispute or complaint will overturn a rejection — eligibility depends strictly on actual facts, medical records, and official policy wording.",
    }

    content = (
        f"### Claim Rejection & Grievance Assistance ({situation})\n\n"
        + (
            "**Extracted from Uploaded Document(s):**\n" + "\n".join(f"- {r}" for r in reasons_found[:3]) + "\n\n"
            if reasons_found
            else "Share your insurer's denial email wording or upload the rejection letter + policy PDF so I can cross-check the exact clause cited.\n\n"
        )
        + "Below is your structured step-by-step action plan, verified official escalation channels (**Insurer GRO → IRDAI Bima Bharosa → Insurance Ombudsman**), and a ready-to-edit complaint draft.\n\n"
        + f"> *{payload['outcome_disclosure']}*"
    )

    return {
        "content": content,
        "rich_blocks": [{"type": "grievance_assistant", "data": payload}],
        "follow_ups": [
            "Upload claim rejection letter PDF",
            "What documents support a medical non-disclosure appeal?",
            "Check my policy for red flag clauses",
        ],
    }
