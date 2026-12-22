"""COVACH Dataset Registry, License Governance, Gemini JSONL Cleaner/Exporter, BhashaBench Eval & Indian Claims Analytics."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import get_settings

# Explicit dataset governance registry matching the user's Kaggle & Hugging Face research
COVACH_DATASET_REGISTRY: list[dict[str, Any]] = [
    {
        "dataset_key": "india_finance_qa",
        "title": "Financial Inclusion Dataset for India",
        "source": "kaggle",
        "slug": "badboyvishy/adaption-fina-05b12672-85c0-4b57-9602-c5c425ad8474",
        "url": "https://www.kaggle.com/datasets/badboyvishy/adaption-fina-05b12672-85c0-4b57-9602-c5c425ad8474",
        "purpose": "chat_qa_training",
        "approx_rows": 6487,
        "license": "Verify on Kaggle dataset page before commercial fee launch",
        "commercial_flag": "review_required",
        "is_synthetic": False,
        "download_cmd": "kaggle datasets download -d badboyvishy/adaption-fina-05b12672-85c0-4b57-9602-c5c425ad8474 --unzip",
        "notes": "Indian finance QA pairs; audit & correct 300+ rows manually before fine-tuning.",
        "file_patterns": ["*adaption*", "*financial*inclusion*", "*fina*", "*india_finance*"],
    },
    {
        "dataset_key": "bitext_insurance",
        "title": "Bitext Insurance LLM Chatbot Training Dataset",
        "source": "huggingface",
        "slug": "bitext/Bitext-insurance-llm-chatbot-training-dataset",
        "url": "https://huggingface.co/datasets/bitext/Bitext-insurance-llm-chatbot-training-dataset",
        "purpose": "chat_intent_training",
        "approx_rows": 39000,
        "license": "CDLA-Sharing-1.0 (attribution + share-alike for redistributed dataset derivatives)",
        "commercial_flag": "share_alike_caution",
        "is_synthetic": True,
        "download_cmd": "huggingface-cli download bitext/Bitext-insurance-llm-chatbot-training-dataset",
        "notes": "Partly synthetic English insurance chatbot conversations (39 intents, 17 categories). Rewrite placeholders & adapt answers for India/IRDAI.",
        "file_patterns": ["*bitext*"],
    },
    {
        "dataset_key": "bhashabench_finance",
        "title": "BhashaBench-Finance (English & Hindi MCQs)",
        "source": "huggingface",
        "slug": "bharatgenai/BhashaBench-Finance",
        "url": "https://huggingface.co/datasets/bharatgenai/BhashaBench-Finance",
        "purpose": "evaluation_only",
        "approx_rows": 19433,
        "license": "CC-BY-4.0 (Gated HF access — requires accepting license + HF_TOKEN)",
        "commercial_flag": "eval_only_never_train",
        "is_synthetic": False,
        "download_cmd": "huggingface-cli download bharatgenai/BhashaBench-Finance",
        "notes": "Testing & knowledge benchmarking ONLY — strictly excluded from chat training exports.",
        "file_patterns": ["*bhasha*"],
    },
    {
        "dataset_key": "claims_2018_2024",
        "title": "Indian Health Insurance Claims Analysis (2018–2024)",
        "source": "kaggle",
        "slug": "shubham001official/indian-health-insurance-claims-analysis",
        "url": "https://www.kaggle.com/datasets/shubham001official/indian-health-insurance-claims-analysis",
        "purpose": "charts_calculators_only",
        "approx_rows": None,
        "license": "Verify on Kaggle dataset page",
        "commercial_flag": "analytics_only",
        "is_synthetic": False,
        "download_cmd": "kaggle datasets download -d shubham001official/indian-health-insurance-claims-analysis --unzip",
        "notes": "Use for charts & descriptive claim benchmarks only (not chat training or live price quotes).",
        "file_patterns": ["*claims*analysis*", "*shubham*"],
    },
    {
        "dataset_key": "claimsaathi_synthetic",
        "title": "ClaimSaathi Indian Health Insurance Claims Data",
        "source": "kaggle",
        "slug": "apurvpanchal/indian-health-insurance-claims-data",
        "url": "https://www.kaggle.com/datasets/apurvpanchal/indian-health-insurance-claims-data",
        "purpose": "charts_calculators_only",
        "approx_rows": None,
        "license": "Verify on Kaggle dataset page",
        "commercial_flag": "synthetic_demo_only",
        "is_synthetic": True,
        "download_cmd": "kaggle datasets download -d apurvpanchal/indian-health-insurance-claims-data --unzip",
        "notes": "Synthetic data — prominently label every chart/output as DEMO DATA.",
        "file_patterns": ["*claimsaathi*", "*claims*data*", "*apurv*"],
    },
    {
        "dataset_key": "irdai_india_2013_2022",
        "title": "IRDAI Health Insurance Dataset India (2013–2022)",
        "source": "kaggle",
        "slug": "balajiadithya/health-insurance-dataset-india-2022",
        "url": "https://www.kaggle.com/datasets/balajiadithya/health-insurance-dataset-india-2022",
        "purpose": "charts_calculators_only",
        "approx_rows": None,
        "license": "Verify on Kaggle dataset page",
        "commercial_flag": "historical_2013_2022",
        "is_synthetic": False,
        "download_cmd": "kaggle datasets download -d balajiadithya/health-insurance-dataset-india-2022 --unzip",
        "notes": "Company-level historical figures for 2013–2022 — clearly label as historical reference.",
        "file_patterns": ["*irdai*", "*2022*", "*balaji*"],
    },
    {
        "dataset_key": "premium_pred_inr_1000",
        "title": "Medical Insurance Premium Prediction (₹ INR, ~1,000 rows)",
        "source": "kaggle",
        "slug": "tejashvi14/medical-insurance-premium-prediction",
        "url": "https://www.kaggle.com/datasets/tejashvi14/medical-insurance-premium-prediction",
        "purpose": "charts_calculators_only",
        "approx_rows": 1000,
        "license": "Verify on Kaggle dataset page",
        "commercial_flag": "too_small_for_quotes",
        "is_synthetic": False,
        "download_cmd": "kaggle datasets download -d tejashvi14/medical-insurance-premium-prediction --unzip",
        "notes": "Only ~1,000 customers in ₹ INR — use only for exploratory calculators/charts, NEVER quote real policy prices from it.",
        "file_patterns": ["*premium*prediction*", "*tejashvi*"],
    },
]

# Hand-curated Hinglish & Indian insurance QA seeds for Gemini fine-tuning & chatbot grounding
CURATED_HINGLISH_INSURANCE_QA: list[dict[str, str]] = [
    {
        "question": "Bhai deductible aur co-payment mein kya difference hai health insurance mein?",
        "answer": (
            "**Deductible** woh fixed amount hai jo claim ke time pehle aap pay karte ho (e.g. ₹5,000), uske baad insurer cover deta hai. "
            "**Co-payment** ek percentage share hota hai (e.g. 10% ya 20%) har eligible hospital bill par. Always check both clauses in your Customer Information Sheet (CIS)."
        ),
        "language": "hinglish",
        "source": "covach_curated_hinglish",
    },
    {
        "question": "Papa 58 saal ke hain aur mummy 53, unke liye health insurance lete waqt kya dekhna chahiye?",
        "answer": (
            "Senior-age parents ke liye 5 cheezein check karein: (1) Pre-existing disease (PED) waiting period (typically 24–48 months), "
            "(2) Co-payment clause (kuch plans 60+ par 10–20% co-pay lagate hain), (3) Room rent limit ya capping, (4) Cashless network hospitals near their city, aur (5) Separate floater vs existing employer cover."
        ),
        "language": "hinglish",
        "source": "covach_curated_hinglish",
    },
    {
        "question": "Term insurance aur endowment plan mein kaunsa better hota hai protection ke liye?",
        "answer": (
            "Pure family protection ke liye **Term Insurance** bahut kam premium mein high Sum Assured (e.g. ₹1 Crore) deta hai. "
            "Endowment/savings plans protection aur investment ko mix karte hain jahan guaranteed vs non-guaranteed bonuses check karne ke liye official Benefit Illustration (4% & 8% IRR) dekhna zaroori hota hai."
        ),
        "language": "hinglish",
        "source": "covach_curated_hinglish",
    },
    {
        "question": "Mera health claim reject ho gaya hai, next step kya karoon?",
        "answer": (
            "Step 1: Insurer ka written rejection letter aur exact policy clause check karein. "
            "Step 2: Missing documents ya clarification ke saath insurer ke **Grievance Redressal Officer (GRO)** ko complaint karein (15 din timeline under IRDAI rules). "
            "Step 3: Resolve na ho toh **IRDAI Bima Bharosa** (`bimabharosa.irdai.gov.in` / 155255) ya **Insurance Ombudsman** (`cioins.co.in`) mein escalate karein."
        ),
        "language": "hinglish",
        "source": "covach_curated_hinglish",
    },
    {
        "question": "Car insurance mein IDV kam rakhne se premium bachta hai kya?",
        "answer": (
            "Haan, IDV (Insured Declared Value) kam karne se premium thoda kam hota hai, lekin agar car chori ya total loss ho gayi toh insurer aapko sirf wahi kam IDV pay karega. "
            "IDV hamesha car ki realistic depreciated market value ke aas-paas rakhna safe hota hai."
        ),
        "language": "hinglish",
        "source": "covach_curated_hinglish",
    },
    {
        "question": "Section 80D mein kitna tax deduction milta hai health insurance premium par?",
        "answer": (
            "Old Tax Regime mein Income Tax Act ke **Section 80D** ke under aap self/spouse/children ke health premium par ₹25,000 tak aur parents ke liye extra ₹25,000 (ya ₹50,000 agar parents 60+ senior citizen hain) claim kar sakte ho. "
            "Note: New Tax Regime mein usually Section 80D deductions available nahi hote — current rules `incometax.gov.in` par verify karein."
        ),
        "language": "hinglish",
        "source": "covach_curated_hinglish",
    },
]

_BITEXT_PLACEHOLDERS = {
    "{{WEBSITE_URL}}": "the insurer's official customer portal",
    "{{INSURANCE_TYPE}}": "your insurance policy",
    "{{INSURANCE_POLICY_SECTION}}": "the policy schedule & Terms and Conditions",
    "{{PAYMENTS_OPTION}}": "net banking, UPI, or authorized payment mandate",
    "{{TIME_FRAME}}": "the specified policy timeline",
    "{{COMPANY_NAME}}": "your insurer",
    "{{CUSTOMER_SERVICE_PHONE}}": "your insurer's official customer care number",
}


def find_local_dataset_files(raw_dir: Path | None = None) -> dict[str, list[str]]:
    """Scan `data/raw/` for manually or CLI-downloaded files matching each registered dataset."""
    root = raw_dir or get_settings().raw_data_dir
    found: dict[str, list[str]] = {d["dataset_key"]: [] for d in COVACH_DATASET_REGISTRY}
    if not root.exists():
        return found
    all_files = [
        p
        for p in root.rglob("*")
        if p.is_file() and p.suffix.lower() in {".csv", ".parquet", ".jsonl", ".json", ".xlsx", ".xls"}
    ]
    for d in COVACH_DATASET_REGISTRY:
        pats = [p.strip("*").lower() for p in d["file_patterns"]]
        for f in all_files:
            fn = f.name.lower()
            if any(pat in fn for pat in pats):
                found[d["dataset_key"]].append(str(f))
    return found


def get_dataset_governance_report(raw_dir: Path | None = None) -> list[dict[str, Any]]:
    local_map = find_local_dataset_files(raw_dir)
    report: list[dict[str, Any]] = []
    for d in COVACH_DATASET_REGISTRY:
        files = local_map.get(d["dataset_key"], [])
        report.append(
            {
                **d,
                "local_files_found": [Path(x).name for x in files],
                "status": "downloaded_locally" if files else "not_downloaded",
            }
        )
    return report


def rewrite_bitext_response(text: str) -> str:
    """Clean Bitext template placeholders and soften insurer impersonation into COVACH guidance."""
    out = (text or "").strip()
    for ph, repl in _BITEXT_PLACEHOLDERS.items():
        out = out.replace(ph, repl)
    out = re.sub(r"\{\{[^}]+\}\}", "your insurer's policy wording", out)
    out = re.sub(r"\b(?:our company|we at Bitext)\b", "an insurer", out, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", out).strip()


def _detect_qa_columns(df: pd.DataFrame) -> tuple[str, str] | None:
    cols = {c.lower().strip(): c for c in df.columns}
    q_candidates = ["question", "original_prompt", "instruction", "prompt", "query", "input", "user", "utterance"]
    a_candidates = [
        "answer",
        "original_completion",
        "enhanced_completion",
        "response",
        "output",
        "completion",
        "assistant",
        "reply",
    ]
    q_col = next((cols[c] for c in q_candidates if c in cols), None)
    a_col = next((cols[c] for c in a_candidates if c in cols), None)
    if q_col and a_col:
        return q_col, a_col
    return None


def _is_forbidden_training_filename(filename: str) -> bool:
    low = filename.lower()
    forbidden_tokens = [
        "bhasha",
        "claimsaathi",
        "claims_analysis",
        "claims-analysis",
        "health-insurance-dataset-india",
        "irdai",
        "medical-insurance-premium-prediction",
        "tejashvi",
    ]
    return any(tok in low for tok in forbidden_tokens)


_PROFANITY_RE = re.compile(r"\b(fuck(?:ing|ed|er|s)?|shit|bitch|asshole|damn)\b", re.I)
_UNSAFE_OR_US_RE = re.compile(
    r"\b(401k|roth ira|medicare|medicaid|state farm|geico|allstate|hipaa|"
    r"guarantee(?:d)?(?: to)? (?:be )?approv|100% claim|definitely approved|will always be approved|"
    r"provided context)\b",
    re.I,
)


def clean_and_export_gemini_jsonl(
    csv_or_parquet_paths: list[Path] | None = None,
    max_rows: int = 300,
    include_curated_hinglish: bool = True,
    output_jsonl_path: Path | None = None,
) -> dict[str, Any]:
    """Clean Indian Finance QA + Bitext CSV/Parquet + Hinglish pairs and convert to Gemini SFT JSONL."""
    cleaned_pairs: list[dict[str, str]] = []
    seen_questions: set[str] = set()
    seen_answers: set[str] = set()
    skipped_forbidden: list[str] = []
    sources_used: list[str] = []

    def _add_pair(q: str, a: str, source_tag: str) -> None:
        # For instruction files with pasted RAG context after the first line, keep only the user question line
        q_first = (q or "").split("\n")[0].strip() if "\n" in (q or "") and len((q or "").split("\n")[0].strip()) >= 15 else (q or "")
        q_clean = re.sub(r"\s+", " ", q_first).strip()
        a_clean = re.sub(r"\s+", " ", (a or "")).strip()
        if len(q_clean) < 6 or len(a_clean) < 20 or len(q_clean) > 450:
            return
        if _PROFANITY_RE.search(q_clean) or _PROFANITY_RE.search(a_clean):
            return
        if _UNSAFE_OR_US_RE.search(q_clean) or _UNSAFE_OR_US_RE.search(a_clean):
            return
        if "placeholder" in a_clean.lower() or "as an ai language model" in a_clean.lower():
            return
        norm_q = re.sub(r"[^a-z0-9 ]", "", q_clean.lower()).strip()
        norm_a = re.sub(r"[^a-z0-9 ]", "", a_clean.lower())[:140].strip()
        if not norm_q or norm_q in seen_questions or (norm_a and norm_a in seen_answers):
            return
        seen_questions.add(norm_q)
        if norm_a:
            seen_answers.add(norm_a)
        cleaned_pairs.append({"question": q_clean, "answer": a_clean, "source": source_tag})

    if include_curated_hinglish:
        sources_used.append("covach_curated_hinglish")
        for item in CURATED_HINGLISH_INSURANCE_QA:
            if len(cleaned_pairs) >= max_rows:
                break
            _add_pair(item["question"], item["answer"], item["source"])

    # Load explicit files or auto-discovered training files (Bitext capped first, India QA fills remaining up to max_rows)
    candidate_paths = list(csv_or_parquet_paths or [])
    if not candidate_paths:
        local_map = find_local_dataset_files()
        for key in ("bitext_insurance", "india_finance_qa"):
            candidate_paths.extend(Path(p) for p in local_map.get(key, []))

    # Split remaining budget across multiple training files (India QA gets larger share, Bitext diverse intents)
    valid_paths: list[Path] = []
    for path in candidate_paths:
        if not path.exists():
            continue
        if _is_forbidden_training_filename(path.name):
            skipped_forbidden.append(path.name)
            continue
        valid_paths.append(path)

    remaining = max(0, max_rows - len(cleaned_pairs))
    per_file_cap = max(1, remaining // max(1, len(valid_paths))) if valid_paths else remaining

    for idx, path in enumerate(valid_paths):
        ext = path.suffix.lower()
        if ext == ".csv":
            df = pd.read_csv(path)
        elif ext == ".parquet":
            df = pd.read_parquet(path)
        elif ext == ".jsonl":
            df = pd.read_json(path, lines=True)
        else:
            continue

        qa_cols = _detect_qa_columns(df)
        if not qa_cols:
            continue
        q_col, a_col = qa_cols
        cols_low = {c.lower(): c for c in df.columns}
        is_bitext = "bitext" in path.name.lower() or ("instruction" in cols_low and "intent" in cols_low)
        sources_used.append(f"{path.name} ({'CDLA-Sharing-1.0' if is_bitext else 'India-QA'})")

        added_here = 0
        intent_counts: dict[str, int] = {}
        target_for_file = (max_rows - len(cleaned_pairs)) if idx == len(valid_paths) - 1 else per_file_cap
        for _, row in df.iterrows():
            if is_bitext and "intent" in cols_low:
                intent_name = str(row[cols_low["intent"]] or "")
                if intent_counts.get(intent_name, 0) >= 2:
                    continue
            q_val = str(row[q_col] or "")
            a_val = str(row[a_col] or "")
            if is_bitext:
                a_val = rewrite_bitext_response(a_val)
            before = len(cleaned_pairs)
            _add_pair(q_val, a_val, path.name)
            if len(cleaned_pairs) > before:
                added_here += 1
                if is_bitext and "intent" in cols_low:
                    intent_name = str(row[cols_low["intent"]] or "")
                    intent_counts[intent_name] = intent_counts.get(intent_name, 0) + 1
            if added_here >= target_for_file or len(cleaned_pairs) >= max_rows:
                break
        if len(cleaned_pairs) >= max_rows:
            break

    gemini_records = [
        {
            "contents": [
                {"role": "user", "parts": [{"text": p["question"]}]},
                {"role": "model", "parts": [{"text": p["answer"]}]},
            ]
        }
        for p in cleaned_pairs[:max_rows]
    ]

    if output_jsonl_path is not None:
        output_jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        with output_jsonl_path.open("w", encoding="utf-8") as fh:
            for rec in gemini_records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    return {
        "rows_exported": len(gemini_records),
        "max_rows": max_rows,
        "sources_used": sources_used,
        "skipped_forbidden_eval_or_analytics_files": skipped_forbidden,
        "output_path": str(output_jsonl_path) if output_jsonl_path else None,
        "sample_gemini_jsonl": gemini_records[:3],
        "jsonl_preview": "\n".join(json.dumps(r, ensure_ascii=False) for r in gemini_records[:5]),
    }


def evaluate_bhashabench_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate COVACH retriever/KB on BhashaBench-Finance MCQ records (strictly for testing only)."""
    from app.database.db import SessionLocal
    from app.financial_kb.rag_retriever import financial_kb

    if not records:
        return {"evaluated": 0, "accuracy": 0.0, "note": "No BhashaBench records supplied."}

    correct = 0
    by_lang: dict[str, dict[str, int]] = {}
    with SessionLocal() as db:
        for row in records:
            lang = str(row.get("language") or "en").lower()
            if lang not in by_lang:
                by_lang[lang] = {"total": 0, "matched_concept": 0}
            by_lang[lang]["total"] += 1

            question = str(row.get("question") or "")
            options = row.get("options") or []
            answer = str(row.get("answer") or "")
            hits = financial_kb.search_terms(db, question, top_k=2)
            # Measure whether COVACH KB retrieves relevant ground-truth domain concept or matches answer option keywords
            kb_text = " ".join(f"{t.term} {t.simple_definition} {t.indian_context}".lower() for t, _ in hits)
            _STOP = {"the", "and", "for", "not", "with", "from", "that", "this", "are", "has", "have", "but", "can", "per"}
            ans_toks = [w for w in re.findall(r"[a-z0-9]{3,}", answer.lower()) if w not in _STOP]
            matched = bool(hits) and (
                (bool(ans_toks) and any(tok in kb_text for tok in ans_toks)) or hits[0][1] >= 0.45
            )
            if matched:
                correct += 1
                by_lang[lang]["matched_concept"] += 1
            elif options and not hits:
                pass

    return {
        "dataset": "bharatgenai/BhashaBench-Finance (Test Only)",
        "evaluated": len(records),
        "concept_grounding_rate": round(correct / len(records), 4),
        "by_language": by_lang,
    }


def compute_indian_analytics_benchmarks(raw_dir: Path | None = None) -> dict[str, Any]:
    """Summarize downloaded Indian claims & historical Kaggle datasets for charts/calculators ONLY."""
    local_map = find_local_dataset_files(raw_dir)
    out: dict[str, Any] = {
        "usage_policy": "For educational charts & calculators ONLY — NOT for chat fine-tuning or live policy price quotes.",
        "datasets": {},
    }

    for meta in COVACH_DATASET_REGISTRY:
        if meta["purpose"] != "charts_calculators_only":
            continue
        key = meta["dataset_key"]
        files = local_map.get(key, [])
        if not files:
            out["datasets"][key] = {
                "title": meta["title"],
                "status": "not_downloaded",
                "is_synthetic": meta["is_synthetic"],
                "disclosure": meta["notes"],
            }
            continue

        path = Path(files[0])
        if path.suffix.lower() in {".xlsx", ".xls"}:
            try:
                xl = pd.ExcelFile(path)
                out["datasets"][key] = {
                    "title": meta["title"],
                    "file": path.name,
                    "status": "loaded_excel",
                    "sheets": xl.sheet_names,
                    "is_synthetic": meta["is_synthetic"],
                    "badge": meta["notes"],
                }
            except Exception as exc:
                out["datasets"][key] = {
                    "title": meta["title"],
                    "file": path.name,
                    "status": "downloaded_needs_openpyxl",
                    "error": str(exc),
                    "is_synthetic": meta["is_synthetic"],
                    "badge": meta["notes"],
                }
            continue

        df = pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path)
        cols_low = {c.lower().strip(): c for c in df.columns}
        stats: dict[str, Any] = {
            "title": meta["title"],
            "file": path.name,
            "status": "loaded",
            "row_count": int(len(df)),
            "columns": list(df.columns),
            "is_synthetic": meta["is_synthetic"],
            "badge": "DEMO DATA (Synthetic)" if meta["is_synthetic"] else meta["notes"],
        }
        # Summarize numeric claim/premium distributions if present (never emit live quotes!)
        for cand in (
            "total_claim_amount",
            "claim_amount_inr",
            "settled_amount_inr",
            "hospital_bill_amount",
            "claim_amount",
            "amount",
            "premiumprice",
            "annual_premium_inr",
            "premium",
            "charges",
        ):
            if cand in cols_low:
                raw_col = df[cols_low[cand]].astype(str).str.replace(r"[₹,\s]", "", regex=True)
                ser = pd.to_numeric(raw_col, errors="coerce").dropna()
                if len(ser) > 0:
                    stats[f"{cand}_mean"] = round(float(ser.mean()), 2)
                    stats[f"{cand}_median"] = round(float(ser.median()), 2)
        out["datasets"][key] = stats

    return out
