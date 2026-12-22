"""Structured insurance retrieval, ranking, and comparison engine.

All plan figures (premiums, coverage, deductibles, exclusions, waiting periods)
come directly from database rows in `insurance_plans`. Nothing is fabricated.
"""

from __future__ import annotations

from typing import Iterable
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import InsurancePlan, RecommendationFeedback
from app.schemas.schemas import (
    ComparisonDifferenceRow,
    ComparisonResultSchema,
    InsurancePlanSchema,
    RecommendedPlanCard,
    UserRequirements,
)


def format_inr(amount: float | None) -> str:
    if amount is None:
        return "Not listed in dataset"
    if amount >= 10_000_000:
        cr = amount / 10_000_000
        return f"₹{cr:.2f} Cr".replace(".00", "")
    if amount >= 100_000:
        lakh = amount / 100_000
        return f"₹{lakh:.2f} Lakh".replace(".00", "")
    return f"₹{int(round(amount)):,}"


def format_money(amount: float | None, currency: str = "INR") -> str:
    if amount is None:
        return "Not listed in dataset"
    cur = (currency or "INR").upper()
    if cur == "USD":
        return f"${amount / 1_000_000:.2f}M".replace(".00M", "M") if amount >= 1_000_000 else f"${amount:,.0f}"
    if cur == "GBP":
        return f"£{amount:,.0f}"
    if cur == "EUR":
        return f"€{amount:,.0f}"
    if cur == "SGD":
        return f"S${amount:,.0f}"
    if cur == "AED":
        return f"AED {amount:,.0f}"
    return format_inr(amount)


def plan_to_schema(plan: InsurancePlan) -> InsurancePlanSchema:
    return InsurancePlanSchema(
        plan_id=plan.plan_id,
        provider=plan.provider,
        plan_name=plan.plan_name,
        category=plan.category,
        premium=plan.premium,
        coverage=plan.coverage,
        currency=plan.currency,
        policy_duration=plan.policy_duration,
        benefits=list(plan.benefits_json or []),
        exclusions=list(plan.exclusions_json or []),
        deductible=plan.deductible,
        waiting_period=plan.waiting_period,
        source=plan.source,
        is_demo=plan.is_demo,
        data_classification=plan.data_classification,  # type: ignore[arg-type]
        age_min=plan.age_min,
        age_max=plan.age_max,
        family_supported=plan.family_supported,
        region=plan.region,
        metadata=dict(plan.metadata_json or {}),
    )


def _get_feedback_map(db: Session) -> dict[str, int]:
    rows = db.execute(
        select(
            RecommendationFeedback.plan_id,
            func.sum(RecommendationFeedback.rating),
        )
        .where(RecommendationFeedback.plan_id.is_not(None))
        .group_by(RecommendationFeedback.plan_id)
    ).all()
    return {str(pid): int(score or 0) for pid, score in rows if pid}


def _target_coverage(req: UserRequirements) -> float:
    if req.desired_coverage:
        return float(req.desired_coverage)
    cat = req.category or "health"
    if cat in {"term", "life"}:
        if req.annual_income:
            return max(5_000_000.0, float(req.annual_income) * 12.0)
        return 10_000_000.0
    if cat == "health":
        people = req.family_members or (1 + len(req.member_ages))
        return 1_000_000.0 if people >= 2 else 700_000.0
    if cat == "vehicle":
        return 800_000.0
    if cat == "travel":
        return 8_500_000.0
    return 1_000_000.0


def _score_plan(
    plan: InsurancePlan, req: UserRequirements, feedback_score: int
) -> tuple[float, list[str], list[str], dict[str, float]]:
    """Compute a transparent 0-100 suitability score with itemized arithmetic breakdown."""
    breakdown: dict[str, float] = {"base": 50.0}
    score = 50.0
    reasons: list[str] = []
    tradeoffs: list[str] = []

    target_cov = _target_coverage(req)
    needs_family = bool(
        (req.family_members and req.family_members > 1)
        or len(req.member_ages) > 0
        or any(r in {"parents", "father", "mother", "spouse", "family", "children"} for r in req.covered_relationships)
    )

    # 1. Family / member age compatibility
    fam_delta = 0.0
    if req.category == "health":
        if needs_family:
            if plan.family_supported:
                fam_delta += 18.0
                reasons.append("supports covering multiple family members/parents in one plan")
            else:
                fam_delta -= 28.0
                tradeoffs.append("covers only a single individual (cannot include parents or spouse)")

        all_ages = ([req.age] if req.age else []) + list(req.member_ages or [])
        if all_ages:
            max_age = max(all_ages)
            min_age = min(all_ages)
            if plan.age_max is not None and max_age > plan.age_max:
                fam_delta -= 25.0
                tradeoffs.append(f"listed max entry age ({plan.age_max}) is below oldest member age ({max_age})")
            elif plan.age_min is not None and min_age < plan.age_min and not plan.family_supported:
                fam_delta -= 15.0
                tradeoffs.append(f"designed for ages {plan.age_min}–{plan.age_max}")
            else:
                fam_delta += 8.0
    if fam_delta:
        breakdown["family_and_age_fit"] = fam_delta
        score += fam_delta

    # 2. Vehicle & travel specialization
    spec_delta = 0.0
    meta = plan.metadata_json or {}
    if req.category == "vehicle" and req.vehicle_type:
        vtype = req.vehicle_type.lower().strip()
        supported = [str(v).lower() for v in meta.get("vehicle_types", [])]
        if supported and any(vtype in s or s in vtype for s in supported):
            spec_delta += 18.0
            reasons.append(f"explicitly covers {req.vehicle_type}")
        elif supported:
            spec_delta -= 25.0
            tradeoffs.append(f"configured for {', '.join(supported)} rather than {req.vehicle_type}")
        max_v_age = meta.get("max_vehicle_age")
        if req.vehicle_age is not None and max_v_age is not None and req.vehicle_age > max_v_age:
            spec_delta -= 15.0
            tradeoffs.append(f"typically limited to vehicles up to {max_v_age} years old")

    if req.category == "travel" and req.travel_destination:
        dest = req.travel_destination.lower()
        region = (plan.region or "").lower()
        is_us_trip = any(k in dest for k in ("us", "usa", "canada", "america"))
        is_schengen = any(k in dest for k in ("europe", "schengen", "france", "germany", "italy", "spain", "paris", "swiss"))
        if is_us_trip and "incl. us" not in region:
            if "excl. us" in region or "excl us" in region or "asia" in region:
                spec_delta -= 20.0
                tradeoffs.append("does not cover North America (US/Canada) trips")
        elif is_us_trip and "incl. us" in region:
            spec_delta += 10.0
            reasons.append("includes US/Canada emergency medical cover")
        if is_schengen and meta.get("schengen_compliant"):
            spec_delta += 8.0
            reasons.append("meets Schengen visa medical coverage criteria")
    if spec_delta:
        breakdown["category_specialization"] = spec_delta
        score += spec_delta

    # 3. Budget fit (only compare directly when currency matches)
    budget_delta = 0.0
    req_cur = (req.preferred_currency or "INR").upper()
    same_currency = (plan.currency or "INR").upper() == req_cur
    if same_currency and req.budget_annual and plan.premium is not None:
        ratio = plan.premium / max(req.budget_annual, 1.0)
        if ratio <= 1.0:
            budget_delta = 16.0 if ratio >= 0.65 else 11.0
            reasons.append(
                f"annual premium ({format_money(plan.premium, plan.currency)}) fits within your {format_money(req.budget_annual, plan.currency)} budget"
            )
        elif ratio <= 1.2:
            budget_delta = 4.0
            tradeoffs.append(
                f"slightly above your {format_money(req.budget_annual, plan.currency)} target budget (+{int((ratio - 1)*100)}%)"
            )
        elif ratio <= 1.45:
            budget_delta = -6.0
            tradeoffs.append(
                f"exceeds your {format_money(req.budget_annual, plan.currency)} budget by {format_money(plan.premium - req.budget_annual, plan.currency)}/yr"
            )
        else:
            budget_delta = -18.0
            tradeoffs.append("substantially above stated annual budget")
        breakdown["budget_fit"] = budget_delta
        score += budget_delta

    # 4. Coverage adequacy (only compare directly when currency matches)
    cov_delta = 0.0
    if same_currency and plan.coverage is not None:
        cov_ratio = plan.coverage / max(target_cov, 1.0)
        if cov_ratio >= 1.0:
            cov_delta = round(min(16.0, 10.0 + (cov_ratio - 1.0) * 4.0), 1)
            reasons.append(f"provides {format_money(plan.coverage, plan.currency)} coverage")
        elif cov_ratio >= 0.5:
            cov_delta = 4.0
            tradeoffs.append(f"lower {format_money(plan.coverage, plan.currency)} sum insured compared to {format_money(target_cov, plan.currency)} target")
        else:
            cov_delta = -8.0
            tradeoffs.append("modest coverage limit relative to family/income needs")
        breakdown["coverage_adequacy"] = cov_delta
        score += cov_delta

    # 5. Deductibles, co-pay & waiting periods
    terms_delta = 0.0
    if plan.deductible is not None:
        if plan.deductible == 0:
            terms_delta += 6.0
            reasons.append("zero deductible on claims")
        elif plan.deductible >= 5000:
            terms_delta -= 4.0
            tradeoffs.append(f"requires a {format_money(plan.deductible, plan.currency)} deductible before coverage starts")

    copay = meta.get("copay_percent")
    if isinstance(copay, (int, float)) and copay > 0:
        terms_delta -= round(min(8.0, copay * 0.4), 1)
        tradeoffs.append(f"includes {int(copay)}% co-payment clause on applicable claims")

    wait_low = (plan.waiting_period or "").lower()
    if "48 month" in wait_low or "4 year" in wait_low:
        terms_delta -= 4.0
        tradeoffs.append(f"longer waiting period ({plan.waiting_period})")
    elif "24 month" in wait_low or "2 year" in wait_low:
        terms_delta += 2.0
        reasons.append(f"shorter waiting period ({plan.waiting_period})")

    if terms_delta:
        breakdown["terms_deductible_waiting"] = round(terms_delta, 1)
        score += terms_delta

    # 6. Historical user feedback adjustment (bounded)
    if feedback_score != 0:
        fb_delta = round(max(-5.0, min(5.0, feedback_score * 1.5)), 1)
        breakdown["user_feedback_adj"] = fb_delta
        score += fb_delta

    final_score = round(max(5.0, min(99.0, score)), 1)
    breakdown["total"] = final_score
    return final_score, reasons, tradeoffs, breakdown


def recommend_plans(
    db: Session,
    requirements: UserRequirements,
    include_kaggle_reference: bool = False,
) -> list[RecommendedPlanCard]:
    """Retrieve matching plans from SQLite, score them, and return Best Match, Budget Friendly, and Higher Coverage."""
    category = requirements.category or "health"
    stmt = select(InsurancePlan).where(InsurancePlan.category == category)
    if not include_kaggle_reference:
        stmt = stmt.where(InsurancePlan.data_classification == "synthetic_demo")

    candidates = list(db.scalars(stmt).all())
    if not candidates:
        return []

    # Respect regional/currency preference cleanly without breaking cross-category fallback
    pref_cur = (requirements.preferred_currency or "INR").upper()
    pref_reg = (requirements.preferred_region or "GLOBAL").upper()
    if pref_cur != "INR" or pref_reg not in {"GLOBAL", "IN"}:
        exact_cur = [p for p in candidates if p.currency.upper() == pref_cur]
        if exact_cur:
            candidates = exact_cur
        else:
            global_only = [p for p in candidates if p.source == "synthetic_global_demo"]
            if global_only:
                candidates = global_only
    else:
        indian_first = [p for p in candidates if p.currency.upper() == "INR"]
        if indian_first:
            candidates = indian_first

    feedback_map = _get_feedback_map(db)
    scored: list[tuple[InsurancePlan, float, list[str], list[str], int, dict[str, float]]] = []
    for plan in candidates:
        fb = feedback_map.get(plan.plan_id, 0)
        sc, reasons, tradeoffs, breakdown = _score_plan(plan, requirements, fb)
        scored.append((plan, sc, reasons, tradeoffs, fb, breakdown))

    scored.sort(key=lambda x: (x[1], x[0].coverage or 0.0, -(x[0].premium or 0.0)), reverse=True)

    results: list[RecommendedPlanCard] = []
    used_ids: set[str] = set()

    def build_card(
        item: tuple[InsurancePlan, float, list[str], list[str], int, dict[str, float]],
        tier: str,
        lead_reason: str,
    ) -> RecommendedPlanCard:
        plan, sc, reasons, tradeoffs, fb, breakdown = item
        schema = plan_to_schema(plan)
        explanation_parts = [lead_reason]
        if reasons:
            explanation_parts.append("Key fit: " + "; ".join(reasons[:3]) + ".")
        missing_info = []
        if plan.premium is None:
            missing_info.append("Premium not listed in dataset")
        if not plan.exclusions_json:
            missing_info.append("Full policy exclusions require insurer wording review")
        if "network" not in " ".join(plan.benefits_json or []).lower():
            missing_info.append("Hospital/garage network list not verified in demo record")
        return RecommendedPlanCard(
            **schema.model_dump(),
            tier=tier,  # type: ignore[arg-type]
            match_score=sc,
            match_explanation=" ".join(explanation_parts),
            tradeoffs="; ".join(tradeoffs[:2]) if tradeoffs else "Balanced terms within this tier.",
            feedback_score=fb,
            score_breakdown=breakdown,
            what_matches=reasons,
            what_does_not_match=tradeoffs,
            missing_info=missing_info,
        )

    # 1. Best Match: Highest overall suitability score (NOT automatically cheapest)
    best = scored[0]
    used_ids.add(best[0].plan_id)
    results.append(
        build_card(
            best,
            "Best Match",
            "Top overall balance of coverage adequacy, eligibility fit, and terms.",
        )
    )

    # 2. Budget Friendly: Lowest premium plan that fits or comes closest to budget (preferring family-compatible if needed)
    needs_family = bool(
        (requirements.family_members and requirements.family_members > 1)
        or len(requirements.member_ages) > 0
        or any(
            r in {"parents", "father", "mother", "spouse", "family", "children"}
            for r in requirements.covered_relationships
        )
    )
    budget_pool = [s for s in scored if s[0].plan_id not in used_ids and s[0].premium is not None]
    if category == "health" and needs_family:
        fam_budget = [s for s in budget_pool if s[0].family_supported]
        if fam_budget:
            budget_pool = fam_budget
    if budget_pool:
        if requirements.budget_annual:
            within = [s for s in budget_pool if (s[0].premium or 0) <= requirements.budget_annual]
            budget_pick = (
                sorted(within, key=lambda x: (-x[1], x[0].premium or 0))[0]
                if within
                else sorted(budget_pool, key=lambda x: (x[0].premium or 0, -x[1]))[0]
            )
        else:
            budget_pick = sorted(budget_pool, key=lambda x: (x[0].premium or 0, -x[1]))[0]
        used_ids.add(budget_pick[0].plan_id)
        results.append(
            build_card(
                budget_pick,
                "Budget Friendly",
                "Keeps annual out-of-pocket premium low while maintaining core protection.",
            )
        )

    # 3. Higher Coverage: Broadest sum insured / lowest restrictions (preferring distinct plan)
    cov_pool = [s for s in scored if s[0].plan_id not in used_ids]
    if cov_pool:
        cov_pick = sorted(cov_pool, key=lambda x: (x[0].coverage or 0.0, x[1]), reverse=True)[0]
        used_ids.add(cov_pick[0].plan_id)
        results.append(
            build_card(
                cov_pick,
                "Higher Coverage",
                "Offers broader financial protection and fewer claim sub-limits.",
            )
        )

    return results


def compare_plans(db: Session, plan_ids: Iterable[str]) -> ComparisonResultSchema:
    """Build a side-by-side structured comparison and plain-English summary."""
    ids = list(dict.fromkeys(plan_ids))
    plans = list(db.scalars(select(InsurancePlan).where(InsurancePlan.plan_id.in_(ids))).all())
    plan_map = {p.plan_id: p for p in plans}
    ordered = [plan_map[pid] for pid in ids if pid in plan_map]
    schemas = [plan_to_schema(p) for p in ordered]

    if not schemas:
        return ComparisonResultSchema(
            plans=[],
            differences=[],
            ai_explanation="No matching plans were found for comparison.",
            data_disclosure="Select at least 2 plans from the catalogue or chat recommendations to compare.",
        )

    def row(attr: str, fn, highlight: str = "") -> ComparisonDifferenceRow:
        return ComparisonDifferenceRow(
            attribute=attr,
            values={p.plan_id: fn(p) for p in schemas},
            highlight=highlight,
        )

    premiums = [p.premium for p in schemas if p.premium is not None]
    coverages = [p.coverage for p in schemas if p.coverage is not None]

    currencies = {p.currency.upper() for p in schemas}
    single_cur = len(currencies) == 1
    common_cur = schemas[0].currency if single_cur else "INR"

    differences = [
        row("Provider", lambda p: p.provider),
        row("Data Classification", lambda p: "DEMO DATA (Synthetic Indian)" if p.is_demo else f"Reference ({p.source})"),
        row(
            "Annual Premium",
            lambda p: f"{format_money(p.premium, p.currency)}/yr" if p.premium is not None else "Not listed in dataset",
            highlight=(
                f"Range: {format_money(min(premiums), common_cur)} – {format_money(max(premiums), common_cur)}"
                if (single_cur and len(premiums) >= 2)
                else ("Different currencies — compare after FX conversion" if not single_cur else "")
            ),
        ),
        row(
            "Coverage / Limit",
            lambda p: format_money(p.coverage, p.currency),
            highlight=(
                f"Highest cover: {format_money(max(coverages), common_cur)}"
                if (single_cur and len(coverages) >= 2)
                else ("Different currencies — compare after FX conversion" if not single_cur else "")
            ),
        ),
        row("Policy Duration", lambda p: p.policy_duration),
        row(
            "Deductible",
            lambda p: f"{format_money(0, p.currency)} (Zero deductible)" if p.deductible == 0 else format_money(p.deductible, p.currency),
            highlight="Amount you pay out-of-pocket first before insurer pays",
        ),
        row("Waiting Period", lambda p: p.waiting_period),
        row("Key Benefits", lambda p: " • ".join(p.benefits[:3]) if p.benefits else "None listed"),
        row("Important Exclusions", lambda p: " • ".join(p.exclusions[:3]) if p.exclusions else "See policy wording"),
    ]

    # Plain-English explanation
    explanation_lines: list[str] = []
    if len(schemas) >= 2:
        by_cov = sorted([p for p in schemas if p.coverage is not None], key=lambda x: x.coverage or 0, reverse=True)
        by_prem = sorted([p for p in schemas if p.premium is not None], key=lambda x: x.premium or 0)
        if by_prem:
            cheapest = by_prem[0]
            explanation_lines.append(
                f"**Lowest annual cost:** **{cheapest.plan_name}** ({format_money(cheapest.premium, cheapest.currency)}/yr) "
                f"offers {format_money(cheapest.coverage, cheapest.currency)} cover, though check its deductible "
                f"({format_money(cheapest.deductible, cheapest.currency)}) and exclusions."
            )
        if by_cov:
            highest = by_cov[0]
            explanation_lines.append(
                f"**Strongest protection:** **{highest.plan_name}** provides up to "
                f"{format_money(highest.coverage, highest.currency)} coverage"
                + (f" at {format_money(highest.premium, highest.currency)}/yr." if highest.premium is not None else ".")
            )
        zero_ded = [p.plan_name for p in schemas if p.deductible == 0]
        if zero_ded:
            explanation_lines.append(
                f"**No upfront deductible:** {', '.join(zero_ded)} start covering eligible claims from the first rupee without an annual deductible."
            )
    else:
        explanation_lines.append(
            f"Showing details for **{schemas[0].plan_name}**. Add another plan to compare premiums, coverage, and exclusions side-by-side."
        )

    has_demo = any(p.is_demo for p in schemas)
    has_kaggle = any(p.data_classification == "kaggle_reference" for p in schemas)
    disclosure_parts = []
    if has_demo:
        disclosure_parts.append(
            "Plans marked DEMO DATA are fictional Indian prototype plans created for educational comparison."
        )
    if has_kaggle:
        disclosure_parts.append(
            "Plans marked Kaggle Reference are historical US ACA PlanAttributes records (USD) and are not Indian quotes."
        )
    disclosure_parts.append(
        "Actual insurance premiums and terms always depend on insurer underwriting and official policy documents."
    )

    return ComparisonResultSchema(
        plans=schemas,
        differences=differences,
        ai_explanation="\n\n".join(explanation_lines),
        data_disclosure=" ".join(disclosure_parts),
    )
