"""COVACH Financial Intelligence Engines (Stage 1 & Scenario Planning):
1. Financial Outcome Comparison Engine (Total Paid, Guaranteed vs Projected, IRR/XIRR/CAGR, Inflation-Adjusted, Surrender/Paid-up, Tax, Risks)
2. Value Created Calculator + Illustrative Proposed 10% Fee Breakdown
3. Conversational Financial Planning & Scenario Analysis
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.document_processing.policy_intel import _extract_numeric_inr, _parse_document_profile, _split_pages
from app.financial_kb.calculators import _fmt_inr, _parse_amount
from app.models.entities import InsurancePlan, PolicyDocument
from app.schemas.schemas import UserRequirements

FINANCIAL_PROTOTYPE_DISCLAIMER = (
    "Educational & illustrative analysis only — not investment, tax, or legal advice. "
    "Final policy illustrations, tax applicability, and surrender values must be confirmed from official insurer Benefit Illustrations."
)

VALUE_FEE_DISCLAIMER = (
    "Proposed COVACH Business Model (Prototype Disclosure): The 10% value-based fee is an illustrative concept only — "
    "NOT operational, NOT currently charged, and NOT yet legally/regulatorily approved. Real-world fee collection, eligibility, "
    "baseline verification, and customer consent require formal IRDAI & legal review."
)


def _count_sign_changes(vals: list[float]) -> int:
    signs = [1 if v > 0 else -1 for v in vals if abs(v) > 1e-9]
    if len(signs) < 2:
        return 0
    return sum(1 for a, b in zip(signs, signs[1:]) if a != b)


def solve_irr_detailed(cashflows: list[float], max_iter: int = 200) -> dict[str, Any]:
    """Compute Internal Rate of Return with wide root scan and multiple-root detection."""
    if not cashflows or len(cashflows) < 2:
        return {"irr_pct": None, "multiple_roots_possible": False, "status": "invalid_input", "note": "Need at least 2 cashflows."}
    has_pos = any(c > 0 for c in cashflows)
    has_neg = any(c < 0 for c in cashflows)
    if not (has_pos and has_neg):
        return {"irr_pct": None, "multiple_roots_possible": False, "status": "no_sign_change", "note": "Cashflows must include both outflows (-) and inflows (+)."}

    sign_changes = _count_sign_changes(cashflows)
    multiple_roots = sign_changes > 1

    def npv(rate: float) -> float:
        total = 0.0
        for t, cf in enumerate(cashflows):
            denom = (1.0 + rate) ** t
            if denom == 0:
                return float("inf")
            total += cf / denom
        return total

    # Scan across broad rate grid [-0.95, 10.0] to bracket sign-change cleanly
    grid = [-0.999, -0.99, -0.95, -0.75, -0.5, -0.25, -0.05, 0.0, 0.05, 0.12, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0]
    bracket = None
    for a, b in zip(grid, grid[1:]):
        fa, fb = npv(a), npv(b)
        if fa == 0:
            return {"irr_pct": round(a * 100.0, 2), "multiple_roots_possible": multiple_roots, "status": "ok", "note": "Exact grid root."}
        if fa * fb <= 0:
            bracket = (a, b, fa, fb)
            break
    if not bracket:
        return {"irr_pct": None, "multiple_roots_possible": multiple_roots, "status": "no_root_in_range", "note": "No valid real IRR found between -95% and +1000%."}

    low, high, f_low, _ = bracket
    for _ in range(max_iter):
        mid = (low + high) / 2.0
        f_mid = npv(mid)
        if abs(f_mid) < 1e-6 or abs(high - low) < 1e-9:
            return {
                "irr_pct": round(mid * 100.0, 2),
                "multiple_roots_possible": multiple_roots,
                "status": "ok",
                "note": "Warning: Cashflow signs flip more than once; multiple mathematical IRR roots may exist (consider MIRR)." if multiple_roots else "Unique real root.",
            }
        if f_low * f_mid <= 0:
            high = mid
        else:
            low, f_low = mid, f_mid
    return {
        "irr_pct": round(((low + high) / 2.0) * 100.0, 2),
        "multiple_roots_possible": multiple_roots,
        "status": "ok",
        "note": "Warning: Multiple IRR roots possible due to multiple sign reversals." if multiple_roots else "Unique real root.",
    }


def solve_irr(cashflows: list[float], max_iter: int = 200) -> float | None:
    """Compute exact Internal Rate of Return (annual %)."""
    return solve_irr_detailed(cashflows, max_iter=max_iter)["irr_pct"]


def solve_xirr_detailed(dated_cashflows: list[tuple[date, float]]) -> dict[str, Any]:
    """Compute XIRR (%) for irregular dates with same-date aggregation & multiple-root detection."""
    if len(dated_cashflows) < 2:
        return {"xirr_pct": None, "multiple_roots_possible": False, "status": "invalid_input", "note": "Need at least 2 dated cashflows."}

    # Aggregate duplicate dates safely
    agg: dict[date, float] = {}
    for d, cf in dated_cashflows:
        agg[d] = agg.get(d, 0.0) + float(cf)
    merged = sorted(agg.items(), key=lambda x: x[0])
    if len(merged) < 2 or merged[0][0] == merged[-1][0]:
        return {"xirr_pct": None, "multiple_roots_possible": False, "status": "invalid_dates", "note": "Need at least 2 distinct dates."}

    vals = [c for _, c in merged]
    if not (any(c > 0 for c in vals) and any(c < 0 for c in vals)):
        return {"xirr_pct": None, "multiple_roots_possible": False, "status": "no_sign_change", "note": "Cashflows must include both outflows and inflows."}

    multiple_roots = _count_sign_changes(vals) > 1
    d0 = merged[0][0]

    def xnpv(rate: float) -> float:
        return sum(cf / ((1.0 + rate) ** ((d - d0).days / 365.0)) for d, cf in merged)

    grid = [-0.999, -0.99, -0.95, -0.75, -0.5, -0.25, -0.05, 0.0, 0.05, 0.12, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0]
    bracket = None
    for a, b in zip(grid, grid[1:]):
        fa, fb = xnpv(a), xnpv(b)
        if fa == 0:
            return {"xirr_pct": round(a * 100.0, 2), "multiple_roots_possible": multiple_roots, "status": "ok", "note": "Exact XIRR root."}
        if fa * fb <= 0:
            bracket = (a, b, fa, fb)
            break
    if not bracket:
        return {"xirr_pct": None, "multiple_roots_possible": multiple_roots, "status": "no_root_in_range", "note": "No valid real XIRR root found."}

    low, high, f_low, _ = bracket
    for _ in range(200):
        mid = (low + high) / 2.0
        f_mid = xnpv(mid)
        if abs(f_mid) < 1e-5 or abs(high - low) < 1e-9:
            return {
                "xirr_pct": round(mid * 100.0, 2),
                "multiple_roots_possible": multiple_roots,
                "status": "ok",
                "note": "Multiple XIRR roots possible due to >1 sign reversal." if multiple_roots else "Unique XIRR root.",
            }
        if f_low * f_mid <= 0:
            high = mid
        else:
            low, f_low = mid, f_mid
    return {
        "xirr_pct": round(((low + high) / 2.0) * 100.0, 2),
        "multiple_roots_possible": multiple_roots,
        "status": "ok",
        "note": "Multiple XIRR roots possible due to >1 sign reversal." if multiple_roots else "Unique XIRR root.",
    }


def solve_xirr(dated_cashflows: list[tuple[date, float]]) -> float | None:
    """Compute exact XIRR (%) for irregular dated cashflows."""
    return solve_xirr_detailed(dated_cashflows)["xirr_pct"]


def _extract_all_inr_amounts(text: str) -> list[float]:
    spans: list[tuple[int, int, float]] = []

    def _add_if_new(start: int, end: int, val: float) -> None:
        if any(not (end <= s or start >= e) for s, e, _ in spans):
            return
        spans.append((start, end, val))

    for m in re.finditer(
        r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d+)?)\s*(?:(cr|crore|crores|lakh|lakhs|lac|l|k|thousand)\b)?",
        text,
        re.IGNORECASE,
    ):
        raw = m.group(1).replace(",", "")
        if raw.replace(".", "").isdigit():
            _add_if_new(m.start(), m.end(), _parse_amount(raw, m.group(2)))
    for m in re.finditer(r"\b([\d,]+(?:\.\d+)?)\s*(cr|crore|crores|lakh|lakhs|lac|k|thousand)\b", text, re.IGNORECASE):
        raw = m.group(1).replace(",", "")
        if raw.replace(".", "").isdigit():
            _add_if_new(m.start(), m.end(), _parse_amount(raw, m.group(2)))
    for m in re.finditer(r"\b(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d{4,}(?:\.\d+)?)\b", text):
        raw = m.group(1).replace(",", "")
        if raw.replace(".", "").isdigit():
            _add_if_new(m.start(), m.end(), float(raw))
    spans.sort(key=lambda x: x[0])
    return [val for _, _, val in spans]


def _extract_tenure_years(text: str, default: int = 20) -> int:
    m = re.search(r"(\d{1,2})\s*(?:year|years|yr|yrs|term)", text, re.IGNORECASE)
    if m:
        val = int(m.group(1))
        if 1 <= val <= 60:
            return val
    return default


def _extract_inflation_pct(text: str, default: float = 6.0) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*inflation", text, re.IGNORECASE)
    if not m:
        m = re.search(r"inflation\s*(?:of|at|=|:)?\s*(\d+(?:\.\d+)?)\s*%", text, re.IGNORECASE)
    if m:
        return min(max(float(m.group(1)), 1.0), 20.0)
    return default


def _extract_doc_financial_numbers(doc: PolicyDocument) -> dict[str, Any]:
    prof = _parse_document_profile(doc)
    raw = doc.extracted_text or ""
    low = raw.lower()
    prem = _extract_numeric_inr(prof.premium_text)
    cov = _extract_numeric_inr(prof.sum_insured_text)
    years_m = re.search(r"(?:policy term|tenure|duration)\D{0,18}(\d{1,2})\s*(?:years?|yrs?)", low)
    term_years = int(years_m.group(1)) if years_m else None

    maturity_m = re.search(r"maturity\s*(?:benefit|value|amount)?\D{0,25}(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|cr|crore)?", low)
    maturity_val = None
    if maturity_m:
        maturity_val = _parse_amount(maturity_m.group(1), maturity_m.group(2))

    charges_m = re.search(r"(?:charges?|allocation|admin|fmc|fee)[^.\n]{0,90}", low)
    surrender_m = re.search(r"(?:surrender|paid[- ]up)[^.\n]{0,120}", low)
    guaranteed_flag = "guaranteed" in low
    return {
        "name": doc.filename,
        "category": prof.detected_category,
        "annual_premium": prem,
        "coverage": cov,
        "term_years": term_years,
        "maturity_value": maturity_val,
        "charges_clause": charges_m.group(0).strip() if charges_m else "Not stated in uploaded text",
        "surrender_clause": surrender_m.group(0).strip() if surrender_m else "Not stated in uploaded text",
        "mentions_guaranteed": guaranteed_flag,
        "exclusions": prof.exclusions_snippets,
        "waiting": prof.waiting_period_text,
    }


def run_financial_outcome_comparison(
    db: Session,
    user_message: str,
    docs: list[PolicyDocument],
    req: UserRequirements,
) -> dict[str, Any]:
    """Compare financial outcomes across 2 uploaded policies, database plans, or Term vs Investment-linked benchmark."""
    inflation_pct = _extract_inflation_pct(user_message, 6.0)
    years_in_msg = _extract_tenure_years(user_message, 20)
    amounts = _extract_all_inr_amounts(user_message)
    missing_info: list[str] = []

    option_a: dict[str, Any]
    option_b: dict[str, Any]
    mode = "term_vs_bundled"

    if len(docs) >= 2:
        mode = "uploaded_pdfs"
        d_a = _extract_doc_financial_numbers(docs[0])
        d_b = _extract_doc_financial_numbers(docs[1])
        t_a = d_a["term_years"] or years_in_msg
        t_b = d_b["term_years"] or years_in_msg
        prem_a = d_a["annual_premium"]
        prem_b = d_b["annual_premium"]
        total_a = (prem_a * t_a) if prem_a else None
        total_b = (prem_b * t_b) if prem_b else None

        irr_a = solve_irr(([-prem_a] * t_a) + [d_a["maturity_value"]]) if (prem_a and d_a["maturity_value"]) else None
        irr_b = solve_irr(([-prem_b] * t_b) + [d_b["maturity_value"]]) if (prem_b and d_b["maturity_value"]) else None

        real_mat_a = (d_a["maturity_value"] / ((1 + inflation_pct / 100.0) ** t_a)) if d_a["maturity_value"] else None
        real_mat_b = (d_b["maturity_value"] / ((1 + inflation_pct / 100.0) ** t_b)) if d_b["maturity_value"] else None

        if not prem_a or not prem_b:
            missing_info.append("Annual premium figure was missing in at least one PDF.")
        if not d_a["maturity_value"] or not d_b["maturity_value"]:
            missing_info.append("Guaranteed vs. projected maturity table was not found in one or both PDFs — request the official Benefit Illustration (4% & 8%).")

        option_a = {
            "label": d_a["name"],
            "product_type": d_a["category"],
            "annual_premium": _fmt_inr(prem_a) if prem_a else "Not disclosed",
            "total_premiums_paid": _fmt_inr(total_a) if total_a else "Insufficient data",
            "charges_and_fees": d_a["charges_clause"],
            "sum_assured": _fmt_inr(d_a["coverage"]) if d_a["coverage"] else "Not disclosed",
            "death_benefit": _fmt_inr(d_a["coverage"]) if d_a["coverage"] else "Check policy schedule",
            "maturity_benefit": _fmt_inr(d_a["maturity_value"]) if d_a["maturity_value"] else "None / Not disclosed",
            "guaranteed_vs_projected": "Mentions guaranteed component" if d_a["mentions_guaranteed"] else "Verify Benefit Illustration for guaranteed vs. bonus",
            "irr_pct": f"{irr_a:.2f}% p.a." if irr_a is not None else "N/A (protection-only or missing maturity)",
            "inflation_adjusted_maturity": _fmt_inr(real_mat_a) if real_mat_a else "N/A",
            "surrender_and_paid_up": d_a["surrender_clause"],
        }
        option_b = {
            "label": d_b["name"],
            "product_type": d_b["category"],
            "annual_premium": _fmt_inr(prem_b) if prem_b else "Not disclosed",
            "total_premiums_paid": _fmt_inr(total_b) if total_b else "Insufficient data",
            "charges_and_fees": d_b["charges_clause"],
            "sum_assured": _fmt_inr(d_b["coverage"]) if d_b["coverage"] else "Not disclosed",
            "death_benefit": _fmt_inr(d_b["coverage"]) if d_b["coverage"] else "Check policy schedule",
            "maturity_benefit": _fmt_inr(d_b["maturity_value"]) if d_b["maturity_value"] else "None / Not disclosed",
            "guaranteed_vs_projected": "Mentions guaranteed component" if d_b["mentions_guaranteed"] else "Verify Benefit Illustration for guaranteed vs. bonus",
            "irr_pct": f"{irr_b:.2f}% p.a." if irr_b is not None else "N/A (protection-only or missing maturity)",
            "inflation_adjusted_maturity": _fmt_inr(real_mat_b) if real_mat_b else "N/A",
            "surrender_and_paid_up": d_b["surrender_clause"],
        }
    else:
        # Compare Term Insurance (+ investing difference) vs Illustrative Bundled Endowment/Savings Life Insurance
        # OR pull 2 plans from DEMO catalogue if life/term category selected
        annual_outlay = next((a for a in amounts if 5_000 <= a <= 500_000), req.budget_annual or 50_000.0)
        term_cover = next((a for a in amounts if a >= 2_500_000), req.desired_coverage or 10_000_000.0)
        years = years_in_msg
        pure_term_prem = min(max(12_000.0, term_cover * 0.0012), annual_outlay * 0.35)
        investable_diff = max(0.0, annual_outlay - pure_term_prem)

        # Illustrative Side-Fund @ 10% vs Bundled Savings Policy @ 5.5% illustrative IRR
        r_mf = 0.10
        r_endow = 0.055
        mf_maturity = investable_diff * (((1 + r_mf) ** years - 1) / r_mf) * (1 + r_mf) if investable_diff > 0 else 0.0
        endow_guaranteed = annual_outlay * years * 1.15
        endow_projected = annual_outlay * (((1 + r_endow) ** years - 1) / r_endow) * (1 + r_endow)
        endow_cover = annual_outlay * 10.0

        irr_term_combo = solve_irr(([-annual_outlay] * years) + [mf_maturity])
        irr_endow = solve_irr(([-annual_outlay] * years) + [endow_projected])
        real_mf = mf_maturity / ((1 + inflation_pct / 100.0) ** years)
        real_endow = endow_projected / ((1 + inflation_pct / 100.0) ** years)

        missing_info.extend([
            "Exact insurer age/gender underwriting quote & Mortality/Allocation charges depend on the actual product UIN and Benefit Illustration.",
            "Side-fund return (10% p.a.) and bundled bonus rate (5.5% p.a.) are ILLUSTRATIVE educational assumptions, not guaranteed returns.",
        ])

        option_a = {
            "label": "Pure Term Life + Separate Investment (Illustrative Benchmark)",
            "product_type": "Separated Protection + Wealth",
            "annual_premium": f"{_fmt_inr(pure_term_prem)} term + {_fmt_inr(investable_diff)} SIP = {_fmt_inr(annual_outlay)}/yr",
            "total_premiums_paid": f"{_fmt_inr(annual_outlay * years)} over {years} yrs ({_fmt_inr(pure_term_prem * years)} cost of cover)",
            "charges_and_fees": "Term mortality only; MF expense ratio ~0.1%-1.0% (transparent)",
            "sum_assured": _fmt_inr(term_cover),
            "death_benefit": f"{_fmt_inr(term_cover)} + accumulated SIP corpus to date",
            "maturity_benefit": f"Term: ₹0 | Illustrative Side-Fund (@10% p.a., non-guaranteed): {_fmt_inr(mf_maturity)}",
            "guaranteed_vs_projected": "Death cover is fixed by policy contract; side-fund corpus is 100% market-linked (non-guaranteed).",
            "irr_pct": f"{irr_term_combo:.2f}% p.a. combined net IRR (illustrative)" if irr_term_combo is not None else "N/A",
            "inflation_adjusted_maturity": f"{_fmt_inr(real_mf)} (in today's rupees @ {inflation_pct}% inflation)",
            "surrender_and_paid_up": "High liquidity on separate fund (subject to exit loads/tax); stopping term stops death cover.",
        }
        option_b = {
            "label": "Bundled Endowment / Savings Life Policy (Illustrative Benchmark)",
            "product_type": "Bundled Insurance + Savings",
            "annual_premium": f"{_fmt_inr(annual_outlay)}/yr",
            "total_premiums_paid": f"{_fmt_inr(annual_outlay * years)} over {years} yrs",
            "charges_and_fees": "Bundled mortality, policy admin, commission & surrender deductions (check BI)",
            "sum_assured": _fmt_inr(endow_cover),
            "death_benefit": f"{_fmt_inr(endow_cover)} + accrued vested bonuses",
            "maturity_benefit": f"Guaranteed base ~{_fmt_inr(endow_guaranteed)} | Illustrative w/ bonus (@5.5% net IRR): {_fmt_inr(endow_projected)}",
            "guaranteed_vs_projected": "Base Sum Assured is guaranteed; reversionary/terminal bonuses are non-guaranteed.",
            "irr_pct": f"{irr_endow:.2f}% p.a. net IRR (illustrative)" if irr_endow is not None else "N/A",
            "inflation_adjusted_maturity": f"{_fmt_inr(real_endow)} (in today's rupees @ {inflation_pct}% inflation)",
            "surrender_and_paid_up": "Lower early liquidity — surrender penalties typically apply in early policy years; becomes paid-up after minimum premiums.",
        }

    rows = [
        {"dimension": "Product Type", "a": option_a["product_type"], "b": option_b["product_type"]},
        {"dimension": "Annual Outlay / Premium", "a": option_a["annual_premium"], "b": option_b["annual_premium"]},
        {"dimension": "Total Paid Over Term", "a": option_a["total_premiums_paid"], "b": option_b["total_premiums_paid"]},
        {"dimension": "Charges & Fees", "a": option_a["charges_and_fees"], "b": option_b["charges_and_fees"]},
        {"dimension": "Sum Assured (Protection)", "a": option_a["sum_assured"], "b": option_b["sum_assured"]},
        {"dimension": "Death Benefit", "a": option_a["death_benefit"], "b": option_b["death_benefit"]},
        {"dimension": "Maturity / Survival Benefit", "a": option_a["maturity_benefit"], "b": option_b["maturity_benefit"]},
        {"dimension": "Guaranteed vs. Projected", "a": option_a["guaranteed_vs_projected"], "b": option_b["guaranteed_vs_projected"]},
        {"dimension": "Effective IRR (Annualized)", "a": option_a["irr_pct"], "b": option_b["irr_pct"]},
        {"dimension": f"Inflation-Adjusted Value (@{inflation_pct}%)", "a": option_a["inflation_adjusted_maturity"], "b": option_b["inflation_adjusted_maturity"]},
        {"dimension": "Surrender / Paid-up Liquidity", "a": option_a["surrender_and_paid_up"], "b": option_b["surrender_and_paid_up"]},
    ]

    tax_note = (
        "Tax Treatment (India, subject to current Income Tax laws & regime): "
        "Life premiums may qualify under Section 80C (Old Regime only, capped at ₹1.5L and 10% of Sum Assured). "
        "Maturity under Section 10(10D) is exempt only if annual aggregate premium stays within ₹5 lakh (non-ULIPs) / ₹2.5 lakh (ULIPs); "
        "mutual fund gains incur LTCG/STCG tax."
    )
    risks = [
        "Never compare unlike products by headline 'maturity sum' — separate protection (Sum Assured) from net investment IRR.",
        "If inflation averages 6%+, a 5%–5.5% policy IRR yields negative or near-zero real purchasing power growth.",
        "Early surrender of bundled life policies typically forfeits part of paid premiums; review surrender schedule first.",
    ]

    payload = {
        "mode": mode,
        "option_a_label": option_a["label"],
        "option_b_label": option_b["label"],
        "rows": rows,
        "assumptions": {
            "horizon_years": years_in_msg,
            "inflation_pct": inflation_pct,
            "is_illustrative": mode != "uploaded_pdfs",
        },
        "tax_treatment": tax_note,
        "financial_risks": risks,
        "missing_information": missing_info,
        "disclaimer": FINANCIAL_PROTOTYPE_DISCLAIMER,
    }

    content = (
        f"### Financial Outcome Comparison\n\n"
        f"Here is a transparent financial breakdown comparing **{option_a['label']}** vs. **{option_b['label']}** "
        f"(assuming **{inflation_pct}% p.a. inflation** over **{years_in_msg} years** where unspecified).\n\n"
        f"- **How much you pay & fees:** {option_a['total_premiums_paid']} vs. {option_b['total_premiums_paid']}\n"
        f"- **Protection vs. Investment separation:** Option A offers **{option_a['sum_assured']}** protection with **{option_a['irr_pct']}** vs. Option B's **{option_b['sum_assured']}** with **{option_b['irr_pct']}**.\n"
        f"- **Tax rule:** {tax_note}\n\n"
        f"*Ask me to change any assumption (e.g. \"Assume 7% inflation over 15 years\" or upload both policy Benefit Illustrations).*"
    )

    return {
        "content": content,
        "rich_blocks": [{"type": "financial_comparison", "data": payload}],
        "follow_ups": [
            "Assume 7% inflation over 15 years",
            "Calculate COVACH value created from this comparison",
            "What happens if I stop paying premiums after 3 years?",
        ],
    }


def calculate_value_created(
    user_message: str,
    docs: list[PolicyDocument],
    req: UserRequirements,
) -> dict[str, Any]:
    """Calculate transparent additional financial value + proposed 10% COVACH prototype fee."""
    amounts = _extract_all_inr_amounts(user_message)
    years = _extract_tenure_years(user_message, 1)
    inflation_pct = _extract_inflation_pct(user_message, 6.0)
    low = user_message.lower()

    baseline_val = None
    alternative_val = None
    comparable_verified = True
    basis_note = ""

    if len(amounts) >= 2:
        # User supplied two figures (e.g. "baseline costs 80,000 while alternative costs 70,000")
        baseline_val = amounts[0]
        alternative_val = amounts[1]
        if any(w in low for w in ["lower coverage", "less cover", "higher deductible", "excluded", "not comparable"]):
            comparable_verified = False
            basis_note = "Coverage or terms differ — a lower premium with reduced protection CANNOT be treated as net additional value."
        else:
            basis_note = (
                f"Assuming comparable policy coverage, waiting periods, and exclusions between baseline ({_fmt_inr(baseline_val)}) "
                f"and alternative ({_fmt_inr(alternative_val)})."
            )
    elif len(docs) >= 2:
        d_a = _extract_doc_financial_numbers(docs[0])
        d_b = _extract_doc_financial_numbers(docs[1])
        if d_a["annual_premium"] and d_b["annual_premium"]:
            baseline_val = max(d_a["annual_premium"], d_b["annual_premium"])
            alternative_val = min(d_a["annual_premium"], d_b["annual_premium"])
            cov_a, cov_b = d_a["coverage"], d_b["coverage"]
            if cov_a and cov_b and abs(cov_a - cov_b) / max(cov_a, cov_b) > 0.15:
                comparable_verified = False
                basis_note = (
                    f"Coverage mismatch detected ({_fmt_inr(cov_a)} vs {_fmt_inr(cov_b)}). "
                    "Lower cost is NOT verified as pure savings until coverage parity is confirmed."
                )
            else:
                basis_note = f"Based on uploaded documents `{docs[0].filename}` and `{docs[1].filename}` annual premium comparison."

    if baseline_val is None or alternative_val is None:
        # Illustrative baseline example matching COVACH pitch deck (₹80,000 vs ₹70,000)
        baseline_val = 80_000.0
        alternative_val = 70_000.0
        basis_note = (
            "Illustrative example (no verified live insurer pair provided yet): Baseline option ₹80,000 vs. comparable "
            "alternative ₹70,000 with equivalent sum insured and terms."
        )

    if any(w in low for w in ["lower coverage", "less cover", "higher deductible", "excluded", "not comparable"]):
        comparable_verified = False
        basis_note = "Coverage or terms differ — a lower premium with reduced protection CANNOT be treated as net additional value."

    # If alternative has LOWER maturity than baseline, net additional value is 0 (never charge a fee on a loss!)
    if "maturity" in low or "return" in low or "corpus" in low:
        gross_diff = max(0.0, alternative_val - baseline_val)
        metric_type = "Net Maturity / Outcome Advantage"
    else:
        gross_diff = max(0.0, baseline_val - alternative_val)
        metric_type = "Cost Difference (Comparable Coverage Required)"

    verified_additional_value = gross_diff if comparable_verified else 0.0
    proposed_fee = round(verified_additional_value * 0.10, 2)
    customer_remaining = round(verified_additional_value - proposed_fee, 2)
    real_value_end = verified_additional_value / ((1 + inflation_pct / 100.0) ** years)

    payload = {
        "metric_type": metric_type,
        "baseline_inr": baseline_val,
        "alternative_inr": alternative_val,
        "gross_difference_inr": gross_diff,
        "comparable_verified": comparable_verified,
        "verified_additional_value_inr": verified_additional_value,
        "proposed_fee_pct": 10.0,
        "proposed_fee_inr": proposed_fee,
        "remaining_customer_benefit_inr": customer_remaining,
        "inflation_adjusted_benefit_inr": round(real_value_end, 2),
        "assumptions": {
            "period_years": years,
            "inflation_pct": inflation_pct,
            "basis": basis_note,
        },
        "disclosure": VALUE_FEE_DISCLAIMER,
    }

    if comparable_verified:
        verdict = (
            f"- **Baseline:** {_fmt_inr(baseline_val)} → **Alternative:** {_fmt_inr(alternative_val)}\n"
            f"- **Measured Difference:** **{_fmt_inr(gross_diff)}**\n"
            f"- **Proposed 10% COVACH Fee (Illustrative):** **{_fmt_inr(proposed_fee)}**\n"
            f"- **Remaining Customer Benefit (90%):** **{_fmt_inr(customer_remaining)}**"
        )
    else:
        verdict = (
            f"- **Nominal Difference:** {_fmt_inr(gross_diff)} (Baseline {_fmt_inr(baseline_val)} vs Alternative {_fmt_inr(alternative_val)})\n"
            f"- **Verified Additional Value:** **₹0** — {basis_note}\n"
            f"- **Proposed Fee:** **₹0** (COVACH never treats cheaper, lower-coverage plans as value created.)"
        )

    content = (
        f"### Value Created & Proposed Fee Breakdown\n\n"
        f"{basis_note}\n\n"
        f"{verdict}\n\n"
        f"> *{VALUE_FEE_DISCLAIMER}*"
    )

    return {
        "content": content,
        "rich_blocks": [{"type": "value_created", "data": payload}],
        "follow_ups": [
            "Compare baseline ₹1,20,000 vs comparable alternative ₹95,000",
            "How does COVACH make money?",
            "Find health insurance within my budget",
        ],
    }


def run_financial_scenario(user_message: str, req: UserRequirements) -> dict[str, Any]:
    """Handle broader financial scenario analysis (HLV life cover, inflation retirement impact, paid-up/lapse, deductible sensitivity)."""
    low = user_message.lower()
    amounts = _extract_all_inr_amounts(user_message)
    years = _extract_tenure_years(user_message, 20)
    inflation_pct = _extract_inflation_pct(user_message, 6.0)

    # 1. Life cover sizing ("How much life cover might my family need?")
    if any(k in low for k in ["how much life", "life cover", "income replacement", "term cover need", "hlv"]):
        income = amounts[0] if amounts else (req.annual_income or 1_000_000.0)
        mult_m = re.search(r"(\d{1,2})\s*x\b", low)
        multiple = int(mult_m.group(1)) if mult_m else 12
        liabilities = amounts[1] if len(amounts) >= 2 else 0.0
        existing = req.existing_coverage_amount or 0.0
        recommended_cover = max(0.0, (income * multiple) + liabilities - existing)
        scenario = {
            "scenario_type": "Income Replacement Life Cover Estimate",
            "assumptions": {
                "Annual Income": _fmt_inr(income),
                "Income Multiplier": f"{multiple}x annual income",
                "Loans / Liabilities": _fmt_inr(liabilities),
                "Existing Cover Deducted": _fmt_inr(existing),
            },
            "outputs": [
                {"label": "Gross Protection Need", "value": _fmt_inr((income * multiple) + liabilities)},
                {"label": "Estimated Additional Term Cover Needed", "value": _fmt_inr(recommended_cover)},
            ],
            "note": "Educational rule-of-thumb only — refine by telling me your home loan balance, children's education goals, or spouse income.",
        }
        content = (
            f"### Estimated Family Life Cover ({multiple}× Income Baseline)\n\n"
            f"Using an annual income of **{_fmt_inr(income)}** and a **{multiple}×** income-replacement benchmark"
            f"{f' plus **{_fmt_inr(liabilities)}** liabilities' if liabilities else ''}"
            f"{f' minus **{_fmt_inr(existing)}** existing cover' if existing else ''}:\n\n"
            f"- **Estimated Term Life Cover:** **{_fmt_inr(recommended_cover)}**\n\n"
            "Say *\"Add a ₹40 lakh home loan\"* or *\"Use 15x income\"* to recalculate live."
        )
        return {
            "content": content,
            "rich_blocks": [{"type": "financial_scenario", "data": scenario}],
            "follow_ups": ["Use 15x income instead", "Add a ₹40 lakh home loan", "Compare term plan vs endowment plan"],
        }

    # 2. Stop paying premiums / Paid-up / Lapse
    if any(k in low for k in ["stop paying", "miss premium", "paid-up", "paid up", "lapse"]):
        scenario = {
            "scenario_type": "Stopping Premiums — Lapse vs. Reduced Paid-Up Impact",
            "assumptions": {
                "Policy Category": req.category or "Life / Savings / Health",
                "Typical Grace Period": "15 days (monthly) or 30 days (annual/half-yearly)",
            },
            "outputs": [
                {"label": "Health / Pure Term Plans", "value": "No paid-up value; cover terminates after grace period (waiting periods may reset if unrevived)."},
                {"label": "Savings / Endowment (Paid < 1–2 yrs)", "value": "Risk of full policy lapse with minimal or zero surrender payout."},
                {"label": "Savings / Endowment (Paid ≥ 1–2+ full yrs)", "value": "Usually becomes Reduced Paid-Up: Sum Assured shrinks proportionally (Paid Years / Total Term)."},
            ],
            "note": "Exact surrender/paid-up eligibility follows recent IRDAI Master Circular rules and your specific policy UIN wording.",
        }
        return {
            "content": (
                "### What Happens If You Stop Paying Premiums?\n\n"
                "1. **Grace Period (15–30 days):** Coverage stays active while you clear the overdue premium.\n"
                "2. **Pure Term or Health Policy:** Stops paying out once grace expires — there is no savings accumulation. Health waiting-period continuity can be lost if not revived in time.\n"
                "3. **Savings / Endowment / ULIP:** After acquiring minimum surrender/paid-up eligibility (typically 1–2+ full years depending on product vintage), it converts to **Reduced Paid-Up** with lower Sum Assured instead of lapsing completely."
            ),
            "rich_blocks": [{"type": "financial_scenario", "data": scenario}],
            "follow_ups": ["How do I revive a lapsed policy?", "What is surrender value?"],
        }

    # 3. Deductible out-of-pocket sensitivity
    if "deductible" in low:
        ded = amounts[0] if amounts else 25_000.0
        bills = [30_000.0, 150_000.0, 500_000.0]
        scenario = {
            "scenario_type": "Deductible Out-of-Pocket Impact",
            "assumptions": {"Annual Aggregate Deductible": _fmt_inr(ded)},
            "outputs": [
                {
                    "label": f"Hospital Bill {_fmt_inr(b)}",
                    "value": f"You pay {_fmt_inr(min(b, ded))} deductible; eligible insurer share ≈ {_fmt_inr(max(0.0, b - ded))} (subject to limits)",
                }
                for b in bills
            ],
            "note": "Super top-ups only pay AFTER eligible medical expenses cross the chosen deductible in a policy year.",
        }
        return {
            "content": (
                f"### Deductible Impact Example ({_fmt_inr(ded)} Deductible)\n\n"
                f"A **{_fmt_inr(ded)}** deductible reduces your premium because you absorb smaller claims first:\n"
                + "\n".join(
                    f"- **{_fmt_inr(b)} bill:** You pay **{_fmt_inr(min(b, ded))}**, eligible remaining balance **{_fmt_inr(max(0.0, b - ded))}**."
                    for b in bills
                )
            ),
            "rich_blocks": [{"type": "financial_scenario", "data": scenario}],
            "follow_ups": ["What is co-payment vs deductible?", "Compare health plans under ₹15,000"],
        }

    # 4. Default: Inflation impact on retirement / corpus
    corpus_today = next((a for a in amounts if a >= 50_000), 10_000_000.0)
    future_needed = corpus_today * ((1 + inflation_pct / 100.0) ** years)
    purchasing_power_later = corpus_today / ((1 + inflation_pct / 100.0) ** years)
    scenario = {
        "scenario_type": "Inflation Impact on Savings & Retirement",
        "assumptions": {
            "Corpus / Target in Today's Value": _fmt_inr(corpus_today),
            "Inflation Rate": f"{inflation_pct}% p.a.",
            "Time Horizon": f"{years} years",
        },
        "outputs": [
            {"label": f"Future Rupees Needed to Match {_fmt_inr(corpus_today)}", "value": _fmt_inr(future_needed)},
            {"label": f"Today's Purchasing Power of {_fmt_inr(corpus_today)} after {years} yrs", "value": _fmt_inr(purchasing_power_later)},
        ],
        "note": "Educational calculation only — healthcare inflation often runs higher (10%–14%) than headline CPI inflation.",
    }
    return {
        "content": (
            f"### How {inflation_pct}% Inflation Affects {_fmt_inr(corpus_today)} Over {years} Years\n\n"
            f"- **Purchasing power erosion:** {_fmt_inr(corpus_today)} held in nominal rupees in {years} years buys only what **{_fmt_inr(purchasing_power_later)}** buys today.\n"
            f"- **Inflation-adjusted target:** To maintain today's standard of living, you would need **{_fmt_inr(future_needed)}**.\n\n"
            "*Ask \"What if inflation is 8% over 25 years?\" to adjust any parameter.*"
        ),
        "rich_blocks": [{"type": "financial_scenario", "data": scenario}],
        "follow_ups": ["What if inflation is 8% over 25 years?", "Calculate ₹15,000 monthly SIP at 11% for 20 years"],
    }
