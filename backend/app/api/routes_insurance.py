"""Insurance catalogue, Kaggle dataset exploration, and ingestion status endpoints."""

from __future__ import annotations

import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes_auth import AuthUser, require_admin
from app.config import get_settings
from app.data.dataset_pipeline import (
    clean_and_export_gemini_jsonl,
    compute_indian_analytics_benchmarks,
    get_dataset_governance_report,
)
from app.data.ingest import get_medical_cost_insights, run_full_ingestion
from app.database.db import get_db
from app.financial_kb.ingest_kb import ingest_financial_kb
from app.financial_kb.rag_retriever import financial_kb
from app.models.entities import DatasetIngestionLog, FinancialTerm, InsurancePlan, KaggleMarketplacePlan
from app.recommendations.engine import plan_to_schema
from app.schemas.schemas import DatasetStatusSchema, InsurancePlanSchema

router = APIRouter(prefix="/api", tags=["insurance"])


@router.get("/plans", response_model=list[InsurancePlanSchema])
def list_plans(
    category: str | None = Query(default=None),
    classification: str | None = Query(default=None),  # synthetic_demo | kaggle_reference | verified
    q: str | None = Query(default=None),
    max_premium: float | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(InsurancePlan)
    if category and category != "all":
        stmt = stmt.where(InsurancePlan.category == category)
    if classification and classification != "all":
        stmt = stmt.where(InsurancePlan.data_classification == classification)
    if max_premium is not None:
        stmt = stmt.where((InsurancePlan.premium <= max_premium) | (InsurancePlan.premium.is_(None)))
    plans = list(db.scalars(stmt.order_by(InsurancePlan.is_demo.desc(), InsurancePlan.plan_id)).all())
    if q:
        needle = q.strip().lower()
        plans = [
            p
            for p in plans
            if needle in p.plan_name.lower()
            or needle in p.provider.lower()
            or any(needle in str(b).lower() for b in (p.benefits_json or []))
        ]
    return [plan_to_schema(p) for p in plans]


@router.get("/plans/{plan_id}", response_model=InsurancePlanSchema)
def get_plan(plan_id: str, db: Session = Depends(get_db)):
    plan = db.get(InsurancePlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    return plan_to_schema(plan)


@router.get("/datasets/status", response_model=list[DatasetStatusSchema])
def get_dataset_status(db: Session = Depends(get_db)):
    logs = list(db.scalars(select(DatasetIngestionLog).order_by(DatasetIngestionLog.dataset_key)).all())
    return [
        DatasetStatusSchema(
            dataset_key=l.dataset_key,
            dataset_name=l.dataset_name,
            source_url=l.source_url,
            classification=l.classification,
            status=l.status,
            records_loaded=l.records_loaded,
            notes=l.notes,
            ingested_at=l.ingested_at,
        )
        for l in logs
    ]


@router.post("/datasets/refresh")
def refresh_datasets(
    _admin: AuthUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    summary = run_full_ingestion(db, force=True)
    return {"refreshed": True, "summary": summary}


@router.get("/kaggle/medical-insights")
def medical_insights(db: Session = Depends(get_db)):
    return get_medical_cost_insights(db)


@router.get("/kaggle/marketplace-sample")
def marketplace_sample(
    state: str | None = Query(default=None),
    metal_level: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(KaggleMarketplacePlan)
    if state:
        stmt = stmt.where(KaggleMarketplacePlan.state_code == state.upper())
    if metal_level:
        stmt = stmt.where(KaggleMarketplacePlan.metal_level.ilike(f"%{metal_level}%"))
    rows = list(db.scalars(stmt.limit(limit)).all())
    return [
        {
            "plan_id": r.plan_id,
            "business_year": r.business_year,
            "state_code": r.state_code,
            "plan_marketing_name": r.plan_marketing_name,
            "metal_level": r.metal_level,
            "plan_type": r.plan_type,
            "deductible_individual_usd": r.deductible_individual_usd,
            "moop_individual_usd": r.moop_individual_usd,
            "out_of_country_coverage": r.out_of_country_coverage,
            "source": r.source,
        }
        for r in rows
    ]


@router.get("/financial-kb/search")
def search_financial_kb(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    hits = financial_kb.search_terms(db, q, top_k=limit)
    return [
        {**financial_kb._term_to_card(term), "score": round(score, 3)}
        for term, score in hits
    ]


@router.post("/financial-kb/refresh")
def refresh_financial_kb(
    _admin: AuthUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    count = ingest_financial_kb(db, force=True)
    financial_kb.reload(db)
    return {"refreshed": True, "terms_loaded": count}


@router.get("/datasets/covach-registry")
def covach_dataset_registry():
    """Return license, purpose, and local availability status of the 7 curated Kaggle & HF datasets."""
    return {
        "registry": get_dataset_governance_report(),
        "rules": {
            "evaluation_only": ["bhashabench_finance"],
            "charts_calculators_only": [
                "claims_2018_2024",
                "claimsaathi_synthetic",
                "irdai_india_2013_2022",
                "premium_pred_inr_1000",
            ],
            "training_qa": ["india_finance_qa", "bitext_insurance"],
        },
    }


@router.get("/datasets/analytics-benchmarks")
def covach_indian_analytics_benchmarks():
    """Return descriptive statistics from Indian claims/IRDAI/INR analytics CSVs (never live quotes)."""
    return compute_indian_analytics_benchmarks()


@router.post("/datasets/export-gemini-jsonl")
async def export_gemini_sft_jsonl(
    file: UploadFile | None = File(default=None),
    max_rows: int = Form(default=300),
    include_curated_hinglish: bool = Form(default=True),
    as_download: bool = Form(default=False),
    _admin: AuthUser = Depends(require_admin),
):
    """Clean uploaded CSV/Parquet + curated Hinglish pairs and export Gemini supervised tuning JSONL."""
    if max_rows < 1 or max_rows > 5000:
        raise HTTPException(status_code=400, detail="max_rows must be between 1 and 5000.")

    settings = get_settings()
    temp_path: Path | None = None
    paths: list[Path] | None = None
    if file is not None:
        fname = Path(file.filename or "qa.csv").name
        ext = Path(fname).suffix.lower()
        if ext not in {".csv", ".parquet", ".jsonl"}:
            raise HTTPException(status_code=400, detail="Upload .csv, .parquet, or .jsonl QA files only.")
        temp_path = settings.raw_data_dir / f"tmp_{uuid.uuid4().hex[:8]}_{fname}"
        content = await file.read()
        if len(content) > 25 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Uploaded dataset file exceeds 25 MB limit.")
        temp_path.write_bytes(content)
        paths = [temp_path]

    try:
        out_file = settings.raw_data_dir / "covach_gemini_sft.jsonl"
        res = clean_and_export_gemini_jsonl(
            csv_or_parquet_paths=paths,
            max_rows=max_rows,
            include_curated_hinglish=include_curated_hinglish,
            output_jsonl_path=out_file,
        )
        if as_download:
            return PlainTextResponse(out_file.read_text(encoding="utf-8"), media_type="application/jsonl")
        return res
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
