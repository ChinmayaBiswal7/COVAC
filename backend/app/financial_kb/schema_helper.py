"""Helper builder for structured FinancialTerm records."""

from __future__ import annotations

import re


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def make_term(
    term: str,
    domain: str,
    simple_definition: str,
    *,
    full_form: str = "",
    aliases: list[str] | None = None,
    difficulty: str = "Beginner",
    detailed_explanation: str = "",
    why_it_matters: str = "",
    real_life_example: str = "",
    numerical_example: str = "",
    formula: str = "",
    step_by_step_calculation: str = "",
    related_terms: list[str] | None = None,
    common_misconceptions: list[str] | None = None,
    pros_cons: dict | None = None,
    risks_limitations: str = "",
    indian_context: str = "",
    regulatory_authority: str = "",
    source_name: str = "",
    source_url: str = "",
    publisher: str = "",
    jurisdiction: str = "India",
    applicable_period: str = "Current Educational Reference",
) -> dict:
    return {
        "slug": slugify(term),
        "term": term,
        "full_form": full_form,
        "aliases_json": aliases or [],
        "domain": domain,
        "difficulty": difficulty,
        "simple_definition": simple_definition,
        "detailed_explanation": detailed_explanation or simple_definition,
        "why_it_matters": why_it_matters,
        "real_life_example": real_life_example,
        "numerical_example": numerical_example,
        "formula": formula,
        "step_by_step_calculation": step_by_step_calculation,
        "related_terms_json": related_terms or [],
        "common_misconceptions_json": common_misconceptions or [],
        "advantages_disadvantages_json": pros_cons or {},
        "risks_limitations": risks_limitations,
        "indian_context": indian_context,
        "regulatory_authority": regulatory_authority,
        "source_name": source_name,
        "source_url": source_url,
        "publisher": publisher or regulatory_authority or "COVACH Curated Reference",
        "jurisdiction": jurisdiction,
        "applicable_period": applicable_period,
        "verification_status": "Authoritative Educational Reference",
        "last_verified": "2026-12",
    }
