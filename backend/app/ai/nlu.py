"""Context-aware NLU: intent classification, number-word normalization, and multi-turn slot extraction."""

from __future__ import annotations

import re
from app.ai.nlp_engine import nlp_engine
from app.schemas.schemas import UserRequirements

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "health": ["health", "medical", "hospital", "mediclaim", "parents", "family floater", "illness", "doctor"],
    "term": ["term insurance", "term plan", "term life", "pure protection", "1 crore", "1 cr"],
    "life": ["life insurance", "life cover", "whole life", "dependents", "nominee", "endowment", "return of premium"],
    "vehicle": ["vehicle", "car", "bike", "motorcycle", "scooter", "two-wheeler", "motor", "auto", "ev"],
    "travel": ["travel", "trip", "flight", "abroad", "international", "schengen", "visa", "baggage", "vacation"],
}

_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}


def normalize_spoken_numbers(text: str) -> str:
    """Convert spoken number words (common in voice input) into digits for reliable extraction."""
    out = text.lower()
    for t_word, t_val in _TENS.items():
        for o_word, o_val in _ONES.items():
            if 1 <= o_val <= 9:
                out = re.sub(rf"\b{t_word}[\s-]+{o_word}\b", str(t_val + o_val), out)
        out = re.sub(rf"\b{t_word}\b", str(t_val), out)
    for o_word, o_val in _ONES.items():
        if o_val >= 1:
            out = re.sub(rf"\b{o_word}\b", str(o_val), out)
    out = re.sub(r"\b(\d+(?:\.\d+)?)\s*thousand\b", lambda m: str(int(float(m.group(1)) * 1000)), out)
    return out


def detect_intent(message: str, current_req: UserRequirements, has_document: bool = False) -> str:
    from app.ai.dialogue_model import dialogue_model

    q = normalize_spoken_numbers(message).strip()

    # Check strong general conversation intents first (greetings, courtesy, goodbye, jokes, name queries)
    dlg_early = dialogue_model.predict(message)
    if dlg_early:
        tag = dlg_early["tag"]
        is_explicit_define = any(
            p in q
            for p in [
                "what is ",
                "what does ",
                "meaning of ",
                "define ",
                "explain ",
                "difference between ",
                "kya hota",
                "kya hoti",
                "kya farak",
                "farak hota",
                "can i claim",
                "80d",
                "80c",
                "10(10d)",
                "tax regime",
                "reimbursement",
                "portability",
            ]
        ) and not any(w in q for w in ["your name", "who are you", "called"])
        if not is_explicit_define and tag in {
            "Greeting",
            "CourtesyGreeting",
            "NameQuery",
            "RealNameQuery",
            "GoodBye",
            "CourtesyGoodBye",
            "Jokes",
            "Clever",
            "SelfAware",
        }:
            return "general_greeting"
        if tag == "Thanks" and ("thank" in q or "thx" in q or "ty" in q):
            return "general_greeting"

    if any(
        p in q
        for p in [
            "business model",
            "how does covach make money",
            "covach fee",
            "10% fee",
            "10 percent",
            "commission",
            "transparent pricing",
            "how do you earn",
        ]
    ):
        return "business_model"

    if any(
        p in q
        for p in [
            "kaggle",
            "dataset",
            "us marketplace",
            "medical cost data",
            "mirichoi",
            "hhs",
            "smoking affect",
            "smoker cost",
            "us aca",
            "metal level",
        ]
    ):
        return "kaggle_data_insight"

    if any(
        p in q
        for p in [
            "red flag",
            "scan policy",
            "scan this policy",
            "concerning clauses",
            "hidden clauses",
        ]
    ):
        return "red_flag_scanner"

    if any(
        p in q
        for p in [
            "additional value",
            "value created",
            "value-based fee",
            "10% fee",
            "calculate value",
            "baseline",
            "how much additional value",
        ]
    ):
        return "value_created"

    if (
        any(p in q for p in ["financial outcome", "financial return", "financially", "compare the financial", "compare these two life", "term vs endowment", "term plan with an investment", "compare term with", "irr", "xirr"])
        and any(p in q for p in ["compare", "policy", "policies", "plan", "plans", "return", "life", "endowment", "ulip", "term", "financially"])
    ):
        return "financial_outcome_compare"

    if any(
        p in q
        for p in [
            "actual health insurance",
            "actual insurance",
            "real insurance plan",
            "verified product",
            "verified plan",
            "verified insurance",
            "official brochure",
            "official wording",
            "live quote",
        ]
    ):
        return "verified_discovery"

    if any(
        p in q
        for p in [
            "claim was rejected",
            "claim rejected",
            "claim denied",
            "appeal a denied",
            "appeal denied",
            "dispute an invoice",
            "dispute invoice",
            "rejection letter",
            "not responded",
            "has not responded",
            "no response",
            "grievance",
            "ombudsman",
            "bima bharosa",
            "raise a complaint",
            "complaint draft",
            "file a complaint",
            "reject ho gaya",
        ]
    ):
        return "grievance_assistant"

    if any(
        p in q
        for p in [
            "expires",
            "expiring",
            "renewal date",
            "renew my",
            "renewal process",
            "renewal option",
            "continuity benefit",
            "miss renewal",
            "portability",
        ]
    ):
        return "renewal_intelligence"

    if any(
        p in q
        for p in [
            "what insurance do i have",
            "which insurance do i have",
            "which policies do i have",
            "which of my policies",
            "my policies has",
            "longest waiting period",
            "highest deductible",
            "saved insurance policies",
            "with my existing policy",
            "my existing policy",
            "summarize all my",
            "summarize my policies",
            "summarize my insurance",
            "my saved insurance",
            "policies, premiums, and renewals",
            "insurance i have",
            "policies i have",
            "tell me about my insurance",
            "what is my insurance",
            "show my policies",
            "list my policies",
            "my saved policies",
            "my insurance portfolio",
            "my portfolio",
            "my profile",
            "my insurance details",
            "how much am i paying",
            "how much do i pay",
            "how much money am i spending",
            "my annual premium",
            "my monthly premium",
            "analyze my insurance expenses",
            "am i adequately insured",
            "gaps in my coverage",
            "find gaps in my coverage",
            "check my family coverage",
            "what renewals are coming up",
            "my upcoming renewals",
            "status of my claim",
            "my recorded claims",
            "compare my policies",
            "compare my saved policies",
            "is my father covered",
            "is my mother covered",
            "is my spouse covered",
            "is my wife covered",
            "is my husband covered",
            "who in my family is covered",
            "explain my policy",
            "tell me about my policy",
            "what coverage do i have",
            "total coverage do i have",
        ]
    ):
        return "my_profile_insurance"

    if any(
        p in q
        for p in [
            "i bought a",
            "i purchased",
            "purchased a policy",
            "save my policy",
            "track my policy",
            "add my policy",
            "policy vault",
            "tracked policies",
            "remind me",
            "set a reminder",
        ]
    ):
        return "post_purchase_support"

    if any(
        p in q
        for p in [
            "proposal form",
            "buy this policy",
            "purchase this",
            "apply for",
            "application link",
            "onboarding",
            "otp",
            "cvv",
            "card number",
        ]
    ):
        return "purchase_onboarding"

    if any(
        p in q
        for p in [
            "family coverage",
            "whole family",
            "entire family",
            "family-wide",
            "employer cover",
            "employer-provided",
            "corporate cover",
            "floater vs individual",
            "individual vs floater",
        ]
    ):
        return "family_intelligence"

    if any(
        p in q
        for p in [
            "financial risk",
            "risk analysis",
            "policy risk",
            "risk audit",
            "underinsured",
            "affordability risk",
            "surrender risk",
        ]
    ):
        return "risk_analysis"

    if any(
        p in q
        for p in [
            "how much life cover",
            "how does inflation affect",
            "stop paying premiums",
            "deductible affect my out-of-pocket",
            "out-of-pocket cost",
            "retirement corpus",
        ]
    ):
        return "financial_scenario"

    if any(
        p in q
        for p in [
            "what if",
            "what-if",
            "simulate",
            "increase my budget",
            "if my budget",
            "if i change my coverage",
        ]
    ):
        return "what_if_simulator"

    if any(
        p in q
        for p in [
            "health check",
            "check my existing",
            "review my existing",
            "coverage gap",
            "overlap",
        ]
    ):
        return "health_check"

    if any(
        p in q
        for p in [
            "how do i claim",
            "file a claim",
            "track my claim",
            "track a claim",
            "report an incident",
            "claim assistant",
            "documents do i need",
            "documents are usually needed",
            "get hospitalized",
            "hospitalization claim",
            "intimate an emergency",
            "emergency hospitalization",
            "pre-hospitalization",
            "post-hospitalization",
            "cashless pre-authorization",
            "pre-authorization reject",
        ]
    ):
        return "claim_assistant"

    if has_document and any(
        p in q
        for p in [
            "pdf",
            "document",
            "uploaded",
            "policy file",
            "clause",
            "this policy",
            "summarize",
            "exclusions in my",
            "waiting period in my",
        ]
    ):
        return "document_qa"

    if any(
        p in q
        for p in [
            "explain more simply",
            "simpler",
            "explain simply",
            "like i'm a beginner",
            "beginner level",
        ]
    ) and current_req.last_explained_term:
        return "financial_followup_simple"

    if any(p in q for p in ["give me an example", "numerical example", "worked example", "example please"]) and current_req.last_explained_term:
        return "financial_followup_example"

    if any(p in q for p in ["show the formula", "show formula", "what is the formula"]) and current_req.last_explained_term:
        return "financial_followup_formula"

    if any(p in q for p in ["explain in hindi", "in hindi", "hindi me"]) and current_req.last_explained_term:
        return "financial_followup_hindi"

    if (
        any(p in q for p in ["is it the same as", "same as", "compare with"])
        and current_req.last_explained_term
    ):
        return "financial_comparison"

    if any(p in q for p in ["difference between", " vs ", " vs.", "kya farak", "farak hota", "kaunsa lena"]) and not any(
        p in q for p in ["difference between plans", "compare plans", "compare insurance plans", "these plans"]
    ):
        return "financial_comparison"

    # Numerical calculator queries (ROI, CAGR, EMI, SIP, Compound Interest, Real Return, "Is 12% return good?")
    from app.financial_kb.calculators import try_run_financial_calculation
    if try_run_financial_calculation(message) is not None:
        return "financial_calculation"

    explain_triggers = [
        "what is ",
        "what are ",
        "what does ",
        "what happens if",
        "difference between",
        "explain ",
        "define ",
        "meaning of ",
        "why do i",
        "tell me about ",
        "kya hota",
        "kya hoti",
        "kya hai",
        "matlab kya",
        "kaise kaam karta",
        "milta hai kya",
        "fayda kya",
        "kitne din",
        "kitne time",
        "port kar",
        "portability",
        "can i claim",
        "does a nominee",
        "section 80",
        "10(10d)",
    ]
    if any(q.startswith(t) or f" {t}" in f" {q}" for t in explain_triggers):
        explicit_term_q = bool(re.search(r"(?:what\s+(?:is|does|are)\s+.+?(?:mean|\?|$)|meaning\s+of\s+|explain\s+[a-z0-9\- ]{2,30}$)", q))
        blocks_discovery = any(
            b in q
            for b in [
                "find ",
                "recommend",
                "suggest",
                "show me",
                "best plan",
                "plans for",
            ]
        )
        if explicit_term_q and not blocks_discovery:
            return "explain_concept"
        if not any(
            b in q
            for b in [
                "find ",
                "recommend",
                "suggest",
                "my age",
                "age is",
                "years old",
                "earn ",
                "budget",
                "show me",
                "for my",
            ]
        ):
            return "explain_concept"

    if any(p in q for p in ["compare ", "comparison", "side by side", "vs ", "difference between plans"]):
        if "life and health" not in q and "health vs life" not in q:
            return "compare_request"

    if any(kw in q for kws in CATEGORY_KEYWORDS.values() for kw in kws) or current_req.category is not None:
        nlp_intent, conf = nlp_engine.classify_intent(q)
        if nlp_intent == "explain_concept" and conf >= 0.35 and not re.search(r"\b\d{2,6}\b", q):
            return "explain_concept"
        return "recommendation_flow"

    if any(w in q for w in ["plan", "policy", "insurance", "budget", "recommend", "cover", "coverage", "premium"]):
        return "recommendation_flow"

    if has_document:
        return "document_qa"

    # Check Kaggle-trained general dialogue / casual conversation before bare-term fallback
    if dlg_early:
        in_active_flow = current_req.category is not None or current_req.active_tool is not None
        if not in_active_flow or dlg_early["tag"] not in {"Thanks", "CasualDialog"}:
            return "general_greeting"

    # Check short bare term queries (e.g. "ROI", "CAGR", "deductable", "80C", "SIP")
    if len(q.split()) <= 4 and not re.search(r"\b\d{4,}\b", q):
        return "explain_concept"

    nlp_intent, conf = nlp_engine.classify_intent(q)
    if conf >= 0.22:
        return nlp_intent

    return "general_greeting"


def _parse_indian_amount(num_str: str, unit: str | None) -> float:
    val = float(num_str.replace(",", "").strip())
    u = (unit or "").lower().strip()
    if u in {"cr", "crore", "crores"}:
        return val * 10_000_000.0
    if u in {"m", "mn", "million"}:
        return val * 1_000_000.0
    if u in {"l", "lac", "lakh", "lakhs"}:
        return val * 100_000.0
    if u in {"k", "thousand"}:
        return val * 1_000.0
    return val


def extract_requirements(
    message: str,
    existing: UserRequirements,
    last_asked_slots: list[str] | None = None,
) -> UserRequirements:
    """Incrementally merge structured requirements using patterns + voice normalization + global currency context."""
    req = existing.model_copy(deep=True)
    q = normalize_spoken_numbers(message)
    asked = set(last_asked_slots or [])

    # Detect preferred global currency & region when mentioned explicitly
    if any(t in message for t in ["$", "USD"]) or any(w in q for w in ["usd", "dollar", "dollars", "usa", "united states", "america"]):
        req.preferred_currency = "USD"
        req.preferred_region = "US"
    elif "£" in message or any(w in q for w in ["gbp", "pound", "pounds", "uk", "united kingdom", "london"]):
        req.preferred_currency = "GBP"
        req.preferred_region = "UK"
    elif "€" in message or any(w in q for w in ["eur", "euro", "euros", "europe", "germany", "france"]):
        req.preferred_currency = "EUR"
        req.preferred_region = "EU"
    elif "sgd" in q or "singapore" in q:
        req.preferred_currency = "SGD"
        req.preferred_region = "SG"
    elif "aed" in q or "dubai" in q or "uae" in q:
        req.preferred_currency = "AED"
        req.preferred_region = "UAE"
    elif any(t in message for t in ["₹"]) or any(w in q for w in ["inr", "rupees", "lakh", "crore", "india", "mumbai", "delhi", "bengaluru"]):
        req.preferred_currency = "INR"
        req.preferred_region = "IN"
    elif any(w in q for w in ["global", "international", "worldwide", "expat", "nomad"]):
        req.preferred_region = "GLOBAL"
        if req.preferred_currency == "INR" and "$" not in message:
            req.preferred_currency = "USD"

    if any(k in q for k in CATEGORY_KEYWORDS["term"]):
        req.category = "term"
    elif any(re.search(rf"\b{re.escape(k)}\b", q) for k in CATEGORY_KEYWORDS["vehicle"]):
        req.category = "vehicle"
    elif any(k in q for k in CATEGORY_KEYWORDS["travel"]):
        req.category = "travel"
    elif any(k in q for k in CATEGORY_KEYWORDS["health"]):
        req.category = "health"
    elif any(k in q for k in CATEGORY_KEYWORDS["life"]):
        req.category = "life"

    cur_prefix = r"(?:rs\.?|inr|usd|gbp|eur|sgd|aed|₹|\$|£|€)"
    unit_cap = r"(?:(cr|crore|crores|lakh|lakhs|lac|l|million|mn|m|k|thousand)\b)"
    unit_nc = r"(?:(?:cr|crore|crores|lakh|lakhs|lac|l|million|mn|m|k|thousand)\b)"

    inc_match = re.search(
        rf"(?:earn|income|salary|make|package)\s+(?:(?:is|of|around|about|approx\.?)\s+)*{cur_prefix}?\s*([\d,.]+)\s*{unit_cap}?",
        q,
    )
    if inc_match:
        val = _parse_indian_amount(inc_match.group(1), inc_match.group(2))
        if val >= 10_000:
            req.annual_income = val

    bud_match = re.search(
        rf"(?:budget|spend|pay|under|within|max|maximum|increase\s+(?:the\s+|my\s+)?budget\s+to|change\s+(?:the\s+|my\s+)?budget\s+to)\s+(?:(?:is|of|around|about|approx\.?|up to|upto|to|from\s+{cur_prefix}?\s*[\d,.]+\s*{unit_nc}?\s+to)\s+)*{cur_prefix}?\s*([\d,.]+)\s*{unit_cap}?",
        q,
    )
    if not bud_match:
        bud_match = re.search(
            rf"{cur_prefix}?\s*([\d,.]+)\s*{unit_cap}?\s*(?:annual|yearly|monthly|per\s+year|per\s+month)?\s*budget",
            q,
        )
    if bud_match:
        val = _parse_indian_amount(bud_match.group(1), bud_match.group(2))
        if 100 <= val <= 1_000_000:
            if "per month" in q or "/month" in q or "monthly" in q:
                val *= 12.0
            req.budget_annual = val

    cov_match = re.search(
        rf"(?:cover|coverage|sum insured|sum assured|protection)\s+(?:(?:is|of|around|about|at least)\s+)*{cur_prefix}?\s*([\d,.]+)\s*{unit_cap}?",
        q,
    )
    if not cov_match:
        cov_match = re.search(
            rf"{cur_prefix}?\s*([\d,.]+)\s*{unit_cap}\s*(?:pure\s+|level\s+)?(?:cover|coverage|term|life|health|plan|insurance)",
            q,
        )
    if cov_match:
        val = _parse_indian_amount(cov_match.group(1), cov_match.group(2))
        if val >= 10_000:
            req.desired_coverage = val

    self_age = re.search(
        r"(?:i am|i'm|my age(?:\s+is)?|age(?:\s+is|:)?|aged?)\s*(\d{2})\s*(?:years?\s*old|yrs?|yo)?",
        q,
    )
    if not self_age:
        self_age = re.search(r"\b(\d{2})\s*(?:years?\s*old|yrs?\s*old|yo)\b", q)
    if self_age:
        age_num = int(self_age.group(1))
        if 18 <= age_num <= 99:
            req.age = age_num

    rel_ages: list[int] = list(req.member_ages)
    for m in re.finditer(
        r"(?:father|dad|papa|pitaji|pita|mother|mom|mummy|mataji|maa|spouse|wife|patni|husband|pati|parent)\s*(?:is|aged|age|ki\s+umar)?\s*:?\s*(\d{2})",
        q,
    ):
        a = int(m.group(1))
        if 1 <= a <= 99 and a not in rel_ages:
            rel_ages.append(a)
    if ("parents" in q or "mata pita" in q) and not rel_ages:
        for num in re.findall(r"\b(\d{2})\b", q):
            a = int(num)
            if 35 <= a <= 95 and a != req.age and a not in rel_ages:
                rel_ages.append(a)

    if "age" in asked or "member_ages" in asked:
        bare_ages = [int(n) for n in re.findall(r"\b(\d{2})\b", q) if 18 <= int(n) <= 95]
        if bare_ages:
            if req.age is None:
                req.age = bare_ages[0]
                for extra in bare_ages[1:]:
                    if extra not in rel_ages:
                        rel_ages.append(extra)
            else:
                for extra in bare_ages:
                    if extra != req.age and extra not in rel_ages:
                        rel_ages.append(extra)

    if ("budget" in asked or "income" in asked) and req.budget_annual is None:
        bare_amt = re.search(r"^\s*(?:around|about|rs\.?|₹)?\s*([\d,.]+)\s*(k|lakh|lakhs|lac|l)?\s*$", q)
        if bare_amt:
            val = _parse_indian_amount(bare_amt.group(1), bare_amt.group(2))
            if 1_000 <= val <= 500_000:
                req.budget_annual = val

    if rel_ages:
        req.member_ages = rel_ages

    rels = set(req.covered_relationships)
    hinglish_rel_map = {
        "myself": "self",
        "papa": "father",
        "pitaji": "father",
        "pita": "father",
        "mummy": "mother",
        "mataji": "mother",
        "maa": "mother",
        "patni": "wife",
        "pati": "husband",
        "parivar": "family",
    }
    for r in [
        "myself", "self", "parents", "father", "papa", "pitaji", "pita",
        "mother", "mummy", "mataji", "maa", "spouse", "wife", "patni", "husband", "pati",
        "children", "kids", "family", "parivar",
    ]:
        if re.search(rf"\b{r}\b", q):
            rels.add(hinglish_rel_map.get(r, r))
    if rels:
        req.covered_relationships = sorted(rels)
        estimated_count = 0
        if "self" in rels or req.age is not None:
            estimated_count += 1
        if "parents" in rels and not ("father" in rels or "mother" in rels):
            estimated_count += max(2, len(req.member_ages))
        else:
            if "father" in rels:
                estimated_count += 1
            if "mother" in rels:
                estimated_count += 1
        if any(s in rels for s in ("spouse", "wife", "husband")):
            estimated_count += 1
        if any(c in rels for c in ("children", "kids")):
            estimated_count += 1
        if "family" in rels and estimated_count < 2:
            estimated_count = 3
        if estimated_count >= 1:
            req.family_members = max(req.family_members or 0, estimated_count)

    fam_match = re.search(r"(?:family of|for)\s*(\d+)\s*(?:people|members|persons)", q)
    if fam_match:
        req.family_members = int(fam_match.group(1))

    dep_match = re.search(r"(\d+)\s*dependents?", q)
    if dep_match:
        req.dependents = int(dep_match.group(1))
    elif "no dependents" in q:
        req.dependents = 0

    dur_match = re.search(r"(\d+)\s*(?:year|years|yr|yrs)\s*(?:term|duration|policy|period)?", q)
    if dur_match and req.category in {"life", "term"}:
        yrs = int(dur_match.group(1))
        if 5 <= yrs <= 50:
            req.policy_duration = f"{yrs} years"

    cities = [
        "mumbai", "delhi", "bengaluru", "bangalore", "hyderabad", "chennai", "pune",
        "kolkata", "ahmedabad", "jaipur", "india", "bhubaneswar", "noida", "gurgaon",
    ]
    for city in cities:
        if re.search(rf"\b{city}\b", q):
            req.location = city.title()
            break

    for vt in ["car", "suv", "sedan", "hatchback", "ev", "bike", "scooter", "two-wheeler", "motorcycle"]:
        if re.search(rf"\b{vt}\b", q):
            req.vehicle_type = vt
            break
    v_age = re.search(r"(\d{1,2})\s*(?:year|yr)s?\s*old\s*(?:car|bike|vehicle|scooter|suv)", q)
    if v_age:
        req.vehicle_age = int(v_age.group(1))

    for dest in ["europe", "schengen", "usa", "us", "canada", "uk", "dubai", "singapore", "thailand", "asia", "japan", "australia"]:
        if re.search(rf"\b{dest}\b", q):
            req.travel_destination = dest.upper() if dest in {"usa", "us", "uk"} else dest.title()
            break
    days_m = re.search(r"(\d{1,3})\s*days?", q)
    if days_m and req.category == "travel":
        req.travel_duration_days = int(days_m.group(1))

    if any(c in q for c in ["diabetes", "hypertension", "blood pressure", "asthma", "heart", "pre-existing", "thyroid"]):
        req.pre_existing_conditions = "Mentioned by user — check waiting period and disease riders"
    elif "no pre-existing" in q or "healthy" in q or "no medical condition" in q:
        req.pre_existing_conditions = "None reported"

    if "no existing" in q or "first time" in q or "don't have any" in q or (q.strip() == "no" and "existing_insurance" in asked):
        req.existing_insurance = "None"
    elif any(k in q for k in ["already have", "existing policy", "have health insurance", "have life insurance", "have term insurance", "worth "]) or (q.strip() == "yes" and "existing_insurance" in asked):
        req.existing_insurance = "Yes"
        worth_m = re.search(r"(?:worth|of|for)\s*(?:rs\.?|inr|₹)?\s*([\d,.]+)\s*(?:(cr|crore|crores|lakh|lakhs|lac|l|k)\b)?", q)
        if worth_m:
            amt = _parse_indian_amount(worth_m.group(1), worth_m.group(2))
            if amt >= 10_000:
                req.existing_coverage_amount = amt
        if "parents" in q or "parent" in q:
            req.existing_coverage_source = "parents' policy"
        elif "employer" in q or "office" in q or "company" in q:
            req.existing_coverage_source = "employer policy"
        if "health" in q:
            req.existing_coverage_type = "health"
        elif "term" in q:
            req.existing_coverage_type = "term"
        elif "life" in q:
            req.existing_coverage_type = "life"

    # Short reply context handling ("both", "self", "family", "individual")
    if "who" in asked:
        if q.strip() == "both":
            req.covered_relationships = sorted(set(req.covered_relationships) | {"self", "parents"})
            req.family_members = max(req.family_members or 0, 3)
        elif q.strip() in {"myself", "self", "me", "individual", "just me"}:
            req.covered_relationships = sorted(set(req.covered_relationships) | {"self"})
            req.family_members = req.family_members or 1
        elif q.strip() in {"family", "my family"}:
            req.covered_relationships = sorted(set(req.covered_relationships) | {"family"})
            req.family_members = max(req.family_members or 0, 3)

    if req.budget_annual is None and re.search(r"^\s*(?:around|about)?\s*([\d,.]+)\s*(k|lakh|lakhs|lac|l)\s*$", q):
        m_short = re.search(r"([\d,.]+)\s*(k|lakh|lakhs|lac|l)", q)
        if m_short:
            val = _parse_indian_amount(m_short.group(1), m_short.group(2))
            if 1_000 <= val <= 500_000:
                req.budget_annual = val

    return req


def describe_new_updates(before: UserRequirements, after: UserRequirements) -> list[str]:
    """Summarize only the slots newly understood in the current turn so AI replies feel alive."""
    updates: list[str] = []
    if after.category and after.category != before.category:
        updates.append(f"{after.category} insurance")
    if after.age and after.age != before.age:
        updates.append(f"your age ({after.age})")
    if after.member_ages and after.member_ages != before.member_ages:
        updates.append(f"member ages ({', '.join(map(str, after.member_ages))})")
    if after.family_members and after.family_members != before.family_members:
        updates.append(f"family size ({after.family_members})")
    if after.annual_income and after.annual_income != before.annual_income:
        updates.append("annual income")
    if after.budget_annual and after.budget_annual != before.budget_annual:
        updates.append(f"budget (₹{int(after.budget_annual):,}/yr)")
    if after.desired_coverage and after.desired_coverage != before.desired_coverage:
        updates.append("target coverage")
    if after.vehicle_type and after.vehicle_type != before.vehicle_type:
        updates.append(f"vehicle ({after.vehicle_type})")
    if after.travel_destination and after.travel_destination != before.travel_destination:
        updates.append(f"destination ({after.travel_destination})")
    return updates


def get_missing_questions(req: UserRequirements) -> list[tuple[str, str]]:
    """Return ordered list of (slot_key, friendly_question) ONLY for unanswered essentials."""
    questions: list[tuple[str, str]] = []

    if req.category is None:
        questions.append(
            (
                "category",
                "Which type of insurance are you exploring right now — **Health**, **Term Life**, **Whole Life**, **Vehicle**, or **Travel**?",
            )
        )
        return questions

    if req.category == "health":
        if not req.covered_relationships and not req.family_members:
            questions.append(("who", "Who would you like to cover (just yourself, spouse, children, or parents)?"))
        if req.age is None and not req.member_ages:
            questions.append(("age", "What are the ages of the people you want to cover?"))
        elif ("parents" in req.covered_relationships or "father" in req.covered_relationships or "mother" in req.covered_relationships) and not req.member_ages:
            questions.append(("member_ages", "How old are your parents?"))
        if req.budget_annual is None and req.desired_coverage is None:
            questions.append(("budget", "What annual budget (e.g., ₹15,000–₹25,000/yr) or coverage limit are you aiming for?"))

    elif req.category in {"term", "life"}:
        if req.age is None:
            questions.append(("age", "How old are you?"))
        if req.annual_income is None and req.desired_coverage is None:
            questions.append(("income", "What is your approximate annual income or desired coverage (e.g., ₹1 Crore)?"))
        if req.dependents is None and not req.covered_relationships:
            questions.append(("dependents", "Do you have financial dependents relying on your income?"))

    elif req.category == "vehicle":
        if req.vehicle_type is None:
            questions.append(("vehicle_type", "Is it a car, SUV, EV, or two-wheeler?"))
        if req.vehicle_age is None:
            questions.append(("vehicle_age", "How many years old is the vehicle?"))
        if req.budget_annual is None:
            questions.append(("budget", "Do you prefer zero-depreciation cover or an essential lower-cost plan?"))

    elif req.category == "travel":
        if req.travel_destination is None:
            questions.append(("travel_destination", "Where are you traveling (e.g., Europe/Schengen, Asia, or US/Canada)?"))
        if req.travel_duration_days is None:
            questions.append(("travel_duration_days", "How many days is your trip?"))

    return questions
