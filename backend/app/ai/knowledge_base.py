"""Plain-language insurance explainer knowledge base and Covach transparency model."""

from __future__ import annotations

COVACH_BUSINESS_MODEL_SECTION = """### Transparent Pricing & the Proposed Covach Model

> *"At Covach, we believe you should understand what you're paying for and what you're getting."*

Covach is designed as an **educational and discovery prototype** — not an insurance company or licensed broker. Here is how our proposed model works:

- **Zero commission bias:** Traditional insurance comparison can be influenced by hidden sales commissions. Covach ranks plans transparently against your stated needs (coverage, exclusions, deductibles, and budget).
- **Clear display of costs:** Every plan card separates annual premium, out-of-pocket deductibles, waiting periods, and exclusions upfront.
- **Proposed value-aligned fee (Prototype Concept):** Where legally permitted and contractually defined, Covach proposes a **10% fee on additional value created** — calculated *only* when there is a valid, comparable baseline and verified product data.
- **Honesty first:** Covach does **not** guarantee investment returns, invent savings, or operate today as a legally approved brokerage. Final purchase decisions always require reviewing official insurer policy documents."""


INSURANCE_CONCEPTS: list[dict] = [
    {
        "keys": ["what is health insurance", "health insurance mean", "medical insurance"],
        "title": "Health Insurance (in simple words)",
        "answer": (
            "**Health insurance** is a safety net for medical bills. You pay a smaller fixed amount every year (called a **premium**), "
            "and if you or your family need hospital care, surgeries, or emergency treatment, the insurer pays the eligible medical bills up to your **coverage limit** (also called *sum insured*).\n\n"
            "**Why people buy it:** A single major hospitalization can wipe out years of savings. Health insurance turns an unpredictable large bill into a predictable yearly cost."
        ),
    },
    {
        "keys": ["what is a premium", "what is premium", "premium mean"],
        "title": "What is a Premium?",
        "answer": (
            "A **premium** is simply the price you pay to keep your insurance active — usually once a year or once a month.\n\n"
            "Think of it like a subscription fee for financial protection. Paying a ₹15,000 annual premium doesn't mean you get ₹15,000 back; it means the insurer agrees to step in for much larger covered expenses (like a ₹10 lakh hospital bill) during that year."
        ),
    },
    {
        "keys": ["what is a deductible", "what is deductible", "deductible mean"],
        "title": "What is a Deductible?",
        "answer": (
            "A **deductible** is the amount *you* pay out of your own pocket on a claim before the insurance company starts paying.\n\n"
            "**Simple example:** Suppose your policy has a ₹5,000 deductible and your approved hospital bill is ₹50,000:\n"
            "- You pay the first **₹5,000**.\n"
            "- The insurer pays the remaining **₹45,000**.\n\n"
            "Plans with a **₹0 deductible** pay from the first rupee, while plans with a higher deductible usually have a slightly lower yearly premium."
        ),
    },
    {
        "keys": ["what is term insurance", "term insurance mean", "term life"],
        "title": "What is Term Insurance?",
        "answer": (
            "**Term insurance** is the simplest and purest form of life insurance. You choose a coverage amount (for example, ₹1 Crore) and a time period (for example, 30 years).\n\n"
            "- If you pass away during those 30 years, the insurer pays the full ₹1 Crore to your family/nominee.\n"
            "- If you outlive the 30 years, the policy simply ends with no payout — which is why term plans give **very high protection at a very low yearly cost**."
        ),
    },
    {
        "keys": ["difference between life and health", "life vs health", "health vs life", "life insurance and health insurance"],
        "title": "Life Insurance vs. Health Insurance",
        "answer": (
            "People often mix these up, so here is the simplest way to separate them:\n\n"
            "| Feature | Health Insurance | Life / Term Insurance |\n"
            "|---|---|---|\n"
            "| **When it pays** | When you are **alive** and need medical treatment/hospitalization | If the insured person **passes away** during the policy period |\n"
            "| **Who it protects** | Protects *your savings* from hospital bills | Protects *your dependents' income & lifestyle* |\n"
            "| **Typical duration** | Renewed every 1–3 years | Long-term (15–40 years or whole life) |\n\n"
            "**In short:** Health insurance protects your wallet while you recover; life insurance protects your family's future if you're no longer there."
        ),
    },
    {
        "keys": ["what is life insurance", "life insurance mean"],
        "title": "What is Life Insurance?",
        "answer": (
            "**Life insurance** is a financial promise to your family: if something happens to you during the policy period, the insurer pays a lump sum (or regular income) to your loved ones so they can cover living expenses, loans, or education.\n\n"
            "There are two main kinds:\n"
            "1. **Term Life Insurance:** Pure protection, highest cover for the lowest premium.\n"
            "2. **Whole Life / Return-of-Premium Plans:** Cost more per rupee of cover because they last longer or return base premiums if you survive."
        ),
    },
    {
        "keys": ["miss a premium", "missed premium", "lapse", "grace period", "fail to pay"],
        "title": "What happens if I miss a premium payment?",
        "answer": (
            "If you miss a payment due date, your policy does **not** usually cancel the very next day:\n\n"
            "1. **Grace Period:** Insurers typically give a **15 to 30 day grace period** after the due date where you can still pay and keep your policy active.\n"
            "2. **Policy Lapse:** If you still don't pay after the grace period, the policy **lapses** — meaning claims during that lapsed time are not covered.\n"
            "3. **Revival & Lost Continuity:** You may be able to revive a lapsed policy within a window, but you can lose accumulated waiting-period credits or no-claim bonuses in health insurance."
        ),
    },
    {
        "keys": ["waiting period", "waiting periods"],
        "title": "What is a Waiting Period?",
        "answer": (
            "A **waiting period** is the time you must wait *after buying a policy* before certain claims become eligible.\n\n"
            "In health insurance, there are usually three common waiting periods:\n"
            "- **Initial waiting period (~30 days):** Covers accidents immediately, but waits 30 days for regular illnesses.\n"
            "- **Specific illnesses (1–2 years):** Common planned surgeries like cataract, hernia, or joint replacement.\n"
            "- **Pre-existing diseases (2–4 years):** Conditions you already had before buying the policy (like diabetes or hypertension)."
        ),
    },
    {
        "keys": ["co-pay", "copay", "co-payment", "copayment", "sum insured", "idv", "zero depreciation"],
        "title": "Common Insurance Terms Made Simple",
        "answer": (
            "- **Sum Insured / Coverage:** The maximum total amount the insurer will pay in a policy year.\n"
            "- **Co-payment (Co-pay):** A fixed percentage of *every* claim you agree to share (e.g., 10% co-pay means on a ₹1,00,000 bill, you pay ₹10,000 and the insurer pays ₹90,000).\n"
            "- **Exclusions:** Specific situations or treatments a policy clearly says it will *not* pay for.\n"
            "- **Zero Depreciation (Vehicle):** Pays full replacement value of car/bike parts without subtracting age-based wear-and-tear deductions."
        ),
    },
]


def lookup_concept_explanation(query: str) -> dict | None:
    q = query.lower().strip()
    for item in INSURANCE_CONCEPTS:
        if any(k in q for k in item["keys"]):
            return item
    return None
