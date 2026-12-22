"""Exact Python financial formula calculators (never relies on LLM arithmetic)."""

from __future__ import annotations

import re
from typing import Any

from app.services.observability import metrics


def _parse_amount(num_str: str, unit: str | None = None) -> float:
    val = float(num_str.replace(",", "").strip())
    u = (unit or "").lower().strip()
    if u in {"cr", "crore", "crores"}:
        return val * 10_000_000.0
    if u in {"l", "lac", "lakh", "lakhs"}:
        return val * 100_000.0
    if u in {"k", "thousand"}:
        return val * 1_000.0
    return val


def _fmt_inr(val: float) -> str:
    return f"₹{val:,.2f}".replace(".00", "")


def calc_roi(initial: float, final_or_profit: float, is_profit: bool = False) -> dict[str, Any]:
    if initial <= 0:
        metrics.inc("calc_validation_errors")
        return {
            "calculator": "ROI",
            "error": "Initial investment must be greater than zero.",
            "explanation": "### ROI Calculation Error\n\nInitial investment must be strictly greater than zero to compute percentage ROI.",
        }
    profit = final_or_profit if is_profit else (final_or_profit - initial)
    roi = (profit / initial) * 100.0
    return {
        "calculator": "ROI",
        "formula": "ROI = (Net Profit / Initial Investment) × 100",
        "inputs": {"initial_investment": initial, "net_profit": profit},
        "assumptions": ["No adjustment for holding duration, taxes, or interim cashflows"],
        "intermediate_values": {"gain_multiple": round((initial + profit) / initial, 4)},
        "limitations": "ROI is an absolute percentage and cannot compare 1-year vs 10-year returns on equal footing.",
        "result": round(roi, 2),
        "explanation": (
            f"### ROI Calculation\n\n"
            f"- **Formula:** `ROI = (Net Profit / Initial Investment) × 100`\n"
            f"- **Inputs:** Initial = {_fmt_inr(initial)}, Net Profit = {_fmt_inr(profit)}\n"
            f"- **Result (ROI):** **({profit:,.0f} / {initial:,.0f}) × 100 = {roi:.2f}%**\n\n"
            "*Assumptions & Limitations: Absolute return only — does not account for time held, inflation, fees, or taxes.*"
        ),
    }


def calc_cagr(begin_val: float, end_val: float, years: float) -> dict[str, Any]:
    if begin_val <= 0 or end_val < 0 or years <= 0:
        metrics.inc("calc_validation_errors")
        return {
            "calculator": "CAGR",
            "error": "Beginning value and years must be > 0 (ending value >= 0).",
            "explanation": "### CAGR Calculation Error\n\nBeginning value and investment duration (years) must be positive numbers.",
        }
    cagr = (((end_val / begin_val) ** (1.0 / years)) - 1.0) * 100.0
    abs_gain_pct = ((end_val - begin_val) / begin_val) * 100.0
    return {
        "calculator": "CAGR",
        "formula": "CAGR = ((Ending Value / Beginning Value)^(1 / n) − 1) × 100",
        "inputs": {"beginning_value": begin_val, "ending_value": end_val, "years": years},
        "assumptions": ["Constant annualized compounding across the holding period", "No interim additions/withdrawals"],
        "intermediate_values": {"absolute_return_pct": round(abs_gain_pct, 2), "growth_multiple": round(end_val / begin_val, 4)},
        "limitations": "Smooths out real-world volatility and ignores interim SIP/top-up cashflows (use XIRR for multiple cashflows).",
        "result": round(cagr, 2),
        "explanation": (
            f"### CAGR Calculation\n\n"
            f"- **Formula:** `CAGR = ((Ending / Beginning)^(1 / n) − 1) × 100`\n"
            f"- **Inputs:** {_fmt_inr(begin_val)} → {_fmt_inr(end_val)} over **{years:g} years**\n"
            f"- **Intermediate:** Growth multiple = **{end_val / begin_val:.2f}x** (Absolute gain: **{abs_gain_pct:.2f}%**)\n"
            f"- **CAGR:** **{cagr:.2f}% per year**\n\n"
            "*Limitations: Smooths annual volatility and assumes lump-sum investment with no intermediate cashflows.*"
        ),
    }


def calc_emi(principal: float, annual_rate_pct: float, years: float) -> dict[str, Any]:
    if principal <= 0 or years <= 0 or annual_rate_pct < 0:
        metrics.inc("calc_validation_errors")
        return {
            "calculator": "EMI",
            "error": "Principal and years must be > 0, and interest rate >= 0.",
            "explanation": "### EMI Calculation Error\n\nLoan principal and tenure must be positive, and annual interest rate cannot be negative.",
        }
    months = max(1, int(round(years * 12)))
    r = (annual_rate_pct / 100.0) / 12.0
    if r == 0:
        emi = principal / max(1, months)
    else:
        emi = (principal * r * ((1 + r) ** months)) / (((1 + r) ** months) - 1)
    total_paid = emi * months
    total_interest = total_paid - principal
    return {
        "calculator": "EMI",
        "formula": "EMI = [P × r × (1+r)^n] / [(1+r)^n − 1]",
        "inputs": {"principal": principal, "annual_rate_pct": annual_rate_pct, "years": years},
        "assumptions": ["Reducing-balance monthly compounding", "Fixed interest rate throughout tenure"],
        "intermediate_values": {"months": months, "monthly_rate_pct": round(r * 100, 4), "total_interest": round(total_interest, 2)},
        "limitations": "Excludes processing fees, stamp duty, insurance add-ons, and floating-rate resets.",
        "result": round(emi, 2),
        "explanation": (
            f"### Loan EMI Calculation\n\n"
            f"- **Formula:** `EMI = [P × r × (1+r)^n] / [(1+r)^n − 1]`\n"
            f"- **Loan Principal (P):** {_fmt_inr(principal)} at **{annual_rate_pct}% p.a.** for **{years:g} years ({months} months)**\n"
            f"- **Monthly EMI:** **{_fmt_inr(emi)}/month**\n"
            f"- **Total Interest Payable:** {_fmt_inr(total_interest)} (Total Repayment: {_fmt_inr(total_paid)})\n\n"
            "*Limitations: Actual bank schedules vary with floating-rate resets, prepayments, and upfront processing fees (APR).*"
        ),
    }


def calc_compound_interest(principal: float, annual_rate_pct: float, years: float) -> dict[str, Any]:
    if principal <= 0 or years < 0 or annual_rate_pct <= -100:
        metrics.inc("calc_validation_errors")
        return {"calculator": "Compound Interest", "error": "Invalid compound interest inputs.", "explanation": "Principal must be > 0, years >= 0, and rate > -100%."}
    r = annual_rate_pct / 100.0
    amount = principal * ((1.0 + r) ** years)
    interest = amount - principal
    return {
        "calculator": "Compound Interest",
        "formula": "A = P × (1 + r)^t",
        "result": round(amount, 2),
        "explanation": (
            f"### Compound Interest Calculation\n\n"
            f"- **Formula:** `A = P × (1 + r)^t`\n"
            f"- **Principal (P):** {_fmt_inr(principal)}, **Rate:** {annual_rate_pct}% p.a., **Time:** {years:g} years\n"
            f"- **Final Maturity Value (A):** **{_fmt_inr(amount)}**\n"
            f"- **Total Interest Earned:** **{_fmt_inr(interest)}** (nominal, pre-tax)"
        ),
    }


def calc_sip(monthly_sip: float, annual_rate_pct: float, years: float) -> dict[str, Any]:
    if monthly_sip <= 0 or years <= 0 or annual_rate_pct <= -100:
        metrics.inc("calc_validation_errors")
        return {"calculator": "SIP Future Value", "error": "Invalid SIP inputs.", "explanation": "Monthly SIP and years must be > 0, and rate > -100%."}
    months = max(1, int(round(years * 12)))
    i = (annual_rate_pct / 100.0) / 12.0
    if i == 0:
        fv = monthly_sip * months
    else:
        fv = monthly_sip * (((1 + i) ** months - 1) / i) * (1 + i)
    invested = monthly_sip * months
    gain = fv - invested
    return {
        "calculator": "SIP Future Value",
        "formula": "FV = P × [((1+i)^n − 1) / i] × (1+i)",
        "result": round(fv, 2),
        "explanation": (
            f"### Illustrative SIP Projection\n\n"
            f"- **Monthly SIP:** {_fmt_inr(monthly_sip)} for **{years:g} years ({months} months)** at an illustrative **{annual_rate_pct}% p.a.**\n"
            f"- **Total Amount Invested:** {_fmt_inr(invested)}\n"
            f"- **Estimated Corpus:** **{_fmt_inr(fv)}** (Estimated Gain: {_fmt_inr(gain)})\n\n"
            "*Disclosure: Illustrative calculation assuming constant steady return — mutual fund returns are market-linked and never guaranteed.*"
        ),
    }


def calc_real_return(nominal_pct: float, inflation_pct: float) -> dict[str, Any]:
    if inflation_pct <= -100:
        metrics.inc("calc_validation_errors")
        return {"calculator": "Real (Inflation-Adjusted) Return", "error": "Inflation rate must be > -100%.", "explanation": "Inflation rate must be greater than -100%."}
    real = (((1.0 + nominal_pct / 100.0) / (1.0 + inflation_pct / 100.0)) - 1.0) * 100.0
    return {
        "calculator": "Real (Inflation-Adjusted) Return",
        "formula": "Real Return = ((1 + Nominal) / (1 + Inflation) − 1) × 100",
        "result": round(real, 2),
        "explanation": (
            f"### Real Return (After Inflation)\n\n"
            f"- **Nominal Return:** {nominal_pct}% | **Inflation:** {inflation_pct}%\n"
            f"- **Exact Real Return:** **{real:.2f}% per year**\n\n"
            "*Never confuse nominal return with real return — real return shows true growth in purchasing power.*"
        ),
    }


def calc_present_value(future_value: float, discount_rate_pct: float, years: float) -> dict[str, Any]:
    if future_value < 0 or years < 0 or discount_rate_pct <= -100:
        metrics.inc("calc_validation_errors")
        return {"calculator": "Present Value", "error": "Invalid PV inputs.", "explanation": "Future value and years must be non-negative."}
    r = discount_rate_pct / 100.0
    pv = future_value / ((1.0 + r) ** years)
    return {
        "calculator": "Present Value",
        "formula": "PV = FV / (1 + r)^t",
        "inputs": {"future_value": future_value, "discount_rate_pct": discount_rate_pct, "years": years},
        "assumptions": ["Constant annual discount/inflation rate"],
        "limitations": "Sensitivity to discount rate increases sharply over long horizons.",
        "result": round(pv, 2),
        "explanation": (
            f"### Present Value Calculation\n\n"
            f"- **Formula:** `PV = FV / (1 + r)^t`\n"
            f"- **Future Amount (FV):** {_fmt_inr(future_value)} in **{years:g} years** discounted at **{discount_rate_pct}% p.a.**\n"
            f"- **Present Value Today (PV):** **{_fmt_inr(pv)}**\n\n"
            "*Interpretation: Today's purchasing-power equivalent of the future amount.*"
        ),
    }


def calc_paid_up_value(sum_assured: float, premiums_paid_years: float, total_payable_years: float) -> dict[str, Any]:
    if sum_assured <= 0 or total_payable_years <= 0 or premiums_paid_years < 0:
        metrics.inc("calc_validation_errors")
        return {"calculator": "Paid-Up Value", "error": "Invalid paid-up inputs.", "explanation": "Sum assured and premium term must be positive."}
    ratio = min(1.0, premiums_paid_years / total_payable_years)
    paid_up = sum_assured * ratio
    return {
        "calculator": "Paid-Up Value",
        "formula": "Paid-Up Sum Assured = Basic Sum Assured × (Premiums Paid / Total Premiums Payable)",
        "inputs": {"sum_assured": sum_assured, "premiums_paid_years": premiums_paid_years, "total_payable_years": total_payable_years},
        "assumptions": ["Policy has completed minimum lock-in period (usually 2 full policy years in India)", "Excludes accrued bonuses unless specified in policy contract"],
        "limitations": "Verify accrued simple/reversionary bonuses and exact paid-up rules in your insurer's policy wording.",
        "result": round(paid_up, 2),
        "explanation": (
            f"### Illustrative Paid-Up Sum Assured\n\n"
            f"- **Formula:** `Paid-Up Value = Sum Assured × (Paid / Total Payable)`\n"
            f"- **Proportion Paid:** {premiums_paid_years:g} / {total_payable_years:g} = **{ratio * 100:.1f}%**\n"
            f"- **Reduced Paid-Up Sum Assured:** **{_fmt_inr(paid_up)}**\n\n"
            "*Limitations: Applies only after the policy acquires paid-up value (check policy surrender/paid-up terms).*"
        ),
    }


def try_run_financial_calculation(message: str) -> dict[str, Any] | None:
    """Detect numerical calculation requests in natural language and compute exact Python results."""
    q = message.lower()
    amounts = [
        _parse_amount(m.group(1), m.group(2))
        for m in re.finditer(r"(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)\s*(?:(cr|crore|crores|lakh|lakhs|lac|l|k|thousand)\b)?", q)
        if m.group(1).replace(",", "").replace(".", "").isdigit()
    ]
    pcts = [float(m.group(1)) for m in re.finditer(r"(\d+(?:\.\d+)?)\s*%", q)]
    yrs_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:year|years|yr|yrs)", q)
    years = float(yrs_m.group(1)) if yrs_m else None

    if "roi" in q and ("invest" in q or "profit" in q or "get" in q or "receive" in q) and len(amounts) >= 2:
        big_amts = [a for a in amounts if a >= 100]
        if len(big_amts) >= 2:
            is_prof = "profit" in q
            return calc_roi(big_amts[0], big_amts[1], is_profit=is_prof)

    if "cagr" in q and len(amounts) >= 2 and years:
        big_amts = [a for a in amounts if a >= 100]
        if len(big_amts) >= 2:
            return calc_cagr(big_amts[0], big_amts[1], years)

    if "emi" in q and amounts and pcts and years:
        principal = max(amounts)
        return calc_emi(principal, pcts[0], years)

    if "sip" in q and amounts and pcts and years:
        monthly = next((a for a in amounts if a >= 100), amounts[0])
        return calc_sip(monthly, pcts[0], years)

    if ("compound interest" in q or "compounding" in q) and amounts and pcts and years:
        principal = next((a for a in amounts if a >= 100), amounts[0])
        return calc_compound_interest(principal, pcts[0], years)

    if ("real return" in q or ("inflation" in q and "return" in q)) and len(pcts) >= 2:
        return calc_real_return(pcts[0], pcts[1])

    if ("present value" in q or "worth today" in q) and amounts and pcts and years:
        return calc_present_value(max(amounts), pcts[0], years)

    if ("future value" in q) and amounts and pcts and years:
        return calc_compound_interest(next((a for a in amounts if a >= 100), amounts[0]), pcts[0], years)

    # Handle qualitative return judgment like "Is 12% return good?"
    if re.search(r"is\s+\d+(?:\.\d+)?\s*%?\s*(?:return|interest|cagr|roi)\s+good", q):
        rate_m = re.search(r"(\d+(?:\.\d+)?)", q)
        rate_num = float(rate_m.group(1)) if rate_m else 12.0
        rate_str = f"{rate_m.group(1)}%" if rate_m else "a given"
        real_at_6 = (((1.0 + rate_num / 100.0) / 1.06) - 1.0) * 100.0
        return {
            "calculator": "Return Evaluation Guide",
            "explanation": (
                f"### Is {rate_str} Return Good?\n\n"
                "Whether a return is \"good\" depends on **5 critical factors** — never look at the headline percentage alone:\n\n"
                f"1. **Risk taken:** {rate_str} on a guaranteed bank deposit would be extraordinary (and rare/suspicious if promised), whereas {rate_str} average CAGR on long-term equity funds comes with market volatility.\n"
                "2. **Time horizon:** Short-term 1-year returns swing widely; multi-year returns should be checked via **CAGR** or **XIRR**.\n"
                f"3. **Inflation (Real Return):** If inflation is 6%, a {rate_str} nominal return gives ~**{real_at_6:.2f}% real return**.\n"
                "4. **Taxes & fees:** Subtract **expense ratio** and **capital gains / slab tax** to see what you actually keep.\n"
                "5. **Guaranteed vs. expected:** Market-linked returns are historical/illustrative expectations — never guaranteed."
            ),
        }

    return None
