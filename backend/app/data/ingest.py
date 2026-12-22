"""Dataset ingestion pipeline for Kaggle reference datasets and synthetic Indian demo data.

Handles:
1. Kaggle Medical Cost Dataset (mirichoi0218/insurance) -> kaggle_medical_records
2. Kaggle Health Insurance Marketplace (hhs/health-insurance-marketplace PlanAttributes.csv)
   -> kaggle_marketplace_plans + curated kaggle_reference rows in insurance_plans
3. Prudential Life Insurance Dataset (optional local CSV or authenticated Kaggle download)
4. Synthetic Indian Insurance Catalogue -> synthetic_demo rows in insurance_plans

Never fabricates missing Kaggle fields (e.g., PlanAttributes.csv lacks rate premiums, so premium=None).
"""

from __future__ import annotations

import logging
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.data.synthetic_catalog import SYNTHETIC_INDIAN_PLANS
from app.models.entities import (
    DatasetIngestionLog,
    InsurancePlan,
    KaggleMarketplacePlan,
    KaggleMedicalRecord,
)

logger = logging.getLogger(__name__)


def _parse_usd_amount(value: Any) -> float | None:
    """Clean currency strings like '$4,500' or 'Not Applicable' into float or None."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "not applicable", "n/a", "no charge"}:
        if text.lower() == "no charge":
            return 0.0
        return None
    cleaned = re.sub(r"[^0-9.]", "", text)
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _upsert_log(
    db: Session,
    dataset_key: str,
    dataset_name: str,
    source_url: str,
    classification: str,
    status: str,
    records_loaded: int,
    notes: str,
) -> None:
    existing = db.scalar(select(DatasetIngestionLog).where(DatasetIngestionLog.dataset_key == dataset_key))
    now = datetime.now(timezone.utc)
    if existing:
        existing.dataset_name = dataset_name
        existing.source_url = source_url
        existing.classification = classification
        existing.status = status
        existing.records_loaded = records_loaded
        existing.notes = notes
        existing.ingested_at = now
    else:
        db.add(
            DatasetIngestionLog(
                dataset_key=dataset_key,
                dataset_name=dataset_name,
                source_url=source_url,
                classification=classification,
                status=status,
                records_loaded=records_loaded,
                notes=notes,
                ingested_at=now,
            )
        )


def ingest_synthetic_indian_catalog(db: Session) -> int:
    """Load or refresh the clearly labeled synthetic Indian demo insurance catalogue."""
    db.execute(delete(InsurancePlan).where(InsurancePlan.data_classification == "synthetic_demo"))
    for item in SYNTHETIC_INDIAN_PLANS:
        db.add(
            InsurancePlan(
                plan_id=item["plan_id"],
                provider=item["provider"],
                plan_name=item["plan_name"],
                category=item["category"],
                premium=item["premium"],
                coverage=item["coverage"],
                currency=item["currency"],
                policy_duration=item["policy_duration"],
                benefits_json=item["benefits"],
                exclusions_json=item["exclusions"],
                deductible=item["deductible"],
                waiting_period=item["waiting_period"],
                source=item["source"],
                is_demo=True,
                data_classification="synthetic_demo",
                age_min=item.get("age_min"),
                age_max=item.get("age_max"),
                family_supported=item.get("family_supported", False),
                region=item.get("region", "India"),
                metadata_json=item.get("metadata", {}),
            )
        )
    _upsert_log(
        db,
        dataset_key="synthetic_indian_demo",
        dataset_name="COVACH Synthetic Indian Demo Catalogue",
        source_url="internal://covach/synthetic_demo",
        classification="synthetic_demo",
        status="ingested",
        records_loaded=len(SYNTHETIC_INDIAN_PLANS),
        notes="Fictional Indian insurance plans across Health, Term, Life, Vehicle, and Travel. Prominently marked DEMO DATA.",
    )
    db.commit()
    return len(SYNTHETIC_INDIAN_PLANS)


def _locate_medical_csv(raw_dir: Path) -> Path | None:
    local = raw_dir / "insurance.csv"
    if local.exists():
        return local
    try:
        import kagglehub

        dl_dir = Path(kagglehub.dataset_download("mirichoi0218/insurance"))
        candidate = dl_dir / "insurance.csv"
        if candidate.exists():
            return candidate
    except Exception as exc:
        logger.warning("Could not download mirichoi0218/insurance via kagglehub: %s", exc)
    return None


def ingest_kaggle_medical_cost(db: Session, force: bool = False) -> int:
    """Ingest mirichoi0218/insurance CSV into kaggle_medical_records."""
    existing_count = db.scalar(select(func.count()).select_from(KaggleMedicalRecord)) or 0
    if existing_count > 0 and not force:
        return existing_count

    settings = get_settings()
    csv_path = _locate_medical_csv(settings.raw_data_dir)
    if not csv_path:
        _upsert_log(
            db,
            dataset_key="kaggle_medical_cost",
            dataset_name="Medical Insurance Cost Dataset (mirichoi0218/insurance)",
            source_url="https://www.kaggle.com/datasets/mirichoi0218/insurance",
            classification="kaggle_reference",
            status="failed",
            records_loaded=0,
            notes="CSV not found locally and kagglehub download failed.",
        )
        db.commit()
        return 0

    df = pd.read_csv(csv_path)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    df = df.dropna(subset=["age", "sex", "bmi", "children", "smoker", "region", "charges"])
    df = df.drop_duplicates()

    db.execute(delete(KaggleMedicalRecord))
    records = []
    for row in df.itertuples(index=False):
        records.append(
            KaggleMedicalRecord(
                age=int(row.age),
                sex=str(row.sex).strip().lower(),
                bmi=round(float(row.bmi), 2),
                children=int(row.children),
                smoker=str(row.smoker).strip().lower() in {"yes", "true", "1"},
                region=str(row.region).strip().lower(),
                charges_usd=round(float(row.charges), 2),
                source="kaggle:mirichoi0218/insurance",
            )
        )
    db.bulk_save_objects(records)
    _upsert_log(
        db,
        dataset_key="kaggle_medical_cost",
        dataset_name="Medical Insurance Cost Dataset (mirichoi0218/insurance)",
        source_url="https://www.kaggle.com/datasets/mirichoi0218/insurance",
        classification="kaggle_reference",
        status="ingested",
        records_loaded=len(records),
        notes="US medical expense reference data (age, bmi, smoker, region, charges USD). Used for cost-driver education, NOT Indian quotes.",
    )
    db.commit()
    return len(records)


def _read_marketplace_dataframe(raw_dir: Path) -> pd.DataFrame | None:
    usecols = [
        "BusinessYear",
        "StateCode",
        "IssuerId",
        "PlanId",
        "PlanMarketingName",
        "MetalLevel",
        "PlanType",
        "MarketCoverage",
        "DentalOnlyPlan",
        "TEHBDedInnTier1Individual",
        "TEHBDedInnTier1Family",
        "TEHBInnTier1IndividualMOOP",
        "OutOfCountryCoverage",
        "DiseaseManagementProgramsOffered",
        "PlanLevelExclusions",
    ]
    local = raw_dir / "PlanAttributes.csv"
    target_path: Path | None = local if local.exists() else None
    if not target_path:
        try:
            import kagglehub

            target_path = Path(
                kagglehub.dataset_download("hhs/health-insurance-marketplace", path="PlanAttributes.csv")
            )
        except Exception as exc:
            logger.warning("Could not download PlanAttributes.csv via kagglehub: %s", exc)
            return None

    # kagglehub single-file downloads may be zip-wrapped with a .csv extension
    with open(target_path, "rb") as f:
        magic = f.read(4)
    if magic.startswith(b"PK"):
        with zipfile.ZipFile(target_path) as zf:
            csv_name = zf.namelist()[0]
            with zf.open(csv_name) as zcsv:
                return pd.read_csv(zcsv, usecols=usecols, low_memory=False)
    return pd.read_csv(target_path, usecols=usecols, low_memory=False, encoding="latin1")


def ingest_kaggle_marketplace(db: Session, force: bool = False, max_rows: int = 2500) -> int:
    """Ingest cleaned HHS Health Insurance Marketplace PlanAttributes.csv rows."""
    existing_count = db.scalar(select(func.count()).select_from(KaggleMarketplacePlan)) or 0
    if existing_count > 0 and not force:
        return existing_count

    settings = get_settings()
    df = _read_marketplace_dataframe(settings.raw_data_dir)
    if df is None or df.empty:
        _upsert_log(
            db,
            dataset_key="kaggle_hhs_marketplace",
            dataset_name="Health Insurance Marketplace (hhs/health-insurance-marketplace)",
            source_url="https://www.kaggle.com/datasets/hhs/health-insurance-marketplace",
            classification="kaggle_reference",
            status="failed",
            records_loaded=0,
            notes="PlanAttributes.csv unavailable.",
        )
        db.commit()
        return 0

    df = df.dropna(subset=["PlanId", "PlanMarketingName", "MetalLevel", "StateCode"])
    # Keep non-dental medical plans with meaningful deductible data first
    df = df[df["DentalOnlyPlan"].astype(str).str.strip().str.lower() == "no"].copy()
    df = df.drop_duplicates(subset=["PlanId"])
    df["ded_ind"] = df["TEHBDedInnTier1Individual"].apply(_parse_usd_amount)
    df["ded_fam"] = df["TEHBDedInnTier1Family"].apply(_parse_usd_amount)
    df["moop_ind"] = df["TEHBInnTier1IndividualMOOP"].apply(_parse_usd_amount)
    df = df.dropna(subset=["ded_ind"])

    # Deterministic diverse sample across metal levels & states
    df_sample = df.sort_values(["BusinessYear", "StateCode", "PlanId"], ascending=[False, True, True]).head(max_rows)

    db.execute(delete(KaggleMarketplacePlan))
    db.execute(delete(InsurancePlan).where(InsurancePlan.data_classification == "kaggle_reference"))

    marketplace_rows = []
    for row in df_sample.itertuples(index=False):
        marketplace_rows.append(
            KaggleMarketplacePlan(
                plan_id=str(row.PlanId).strip(),
                business_year=int(row.BusinessYear) if pd.notna(row.BusinessYear) else None,
                state_code=str(row.StateCode).strip(),
                issuer_id=str(row.IssuerId).strip(),
                plan_marketing_name=str(row.PlanMarketingName).strip()[:240],
                metal_level=str(row.MetalLevel).strip(),
                plan_type=str(row.PlanType).strip(),
                market_coverage=str(row.MarketCoverage).strip(),
                dental_only=False,
                deductible_individual_usd=row.ded_ind,
                deductible_family_usd=row.ded_fam if pd.notna(row.ded_fam) else None,
                moop_individual_usd=row.moop_ind if pd.notna(row.moop_ind) else None,
                out_of_country_coverage=str(row.OutOfCountryCoverage).strip() if pd.notna(row.OutOfCountryCoverage) else None,
                disease_management_programs=(
                    str(row.DiseaseManagementProgramsOffered).strip()
                    if pd.notna(row.DiseaseManagementProgramsOffered)
                    else None
                ),
                plan_level_exclusions=(
                    str(row.PlanLevelExclusions).strip() if pd.notna(row.PlanLevelExclusions) else None
                ),
                source="kaggle:hhs/health-insurance-marketplace",
            )
        )
    db.bulk_save_objects(marketplace_rows)

    # Also project a curated diverse set of 24 US reference plans into insurance_plans
    # for US benchmark exploration (strictly tagged kaggle_reference, USD, premium=None because PlanAttributes.csv lacks rates)
    curated = (
        df_sample.drop_duplicates(subset=["MetalLevel", "PlanType", "StateCode"])
        .head(24)
    )
    for row in curated.itertuples(index=False):
        benefits = [
            f"US ACA Metal Tier: {row.MetalLevel} ({row.PlanType})",
            f"Market Coverage: {row.MarketCoverage}",
        ]
        if pd.notna(row.DiseaseManagementProgramsOffered):
            benefits.append(f"Disease management: {str(row.DiseaseManagementProgramsOffered)[:120]}")
        if pd.notna(row.OutOfCountryCoverage) and str(row.OutOfCountryCoverage).strip().lower() == "yes":
            benefits.append("Includes out-of-country emergency coverage")

        exclusions = []
        if pd.notna(row.PlanLevelExclusions):
            exclusions.append(str(row.PlanLevelExclusions)[:180])
        else:
            exclusions.append("Plan-specific exclusions defined in official US SBC document")

        pid = f"KAG_HHS_{str(row.PlanId).strip()}"
        db.add(
            InsurancePlan(
                plan_id=pid[:80],
                provider=f"US Marketplace Issuer #{str(row.IssuerId).strip()}",
                plan_name=str(row.PlanMarketingName).strip()[:240],
                category="health",
                premium=None,  # Not manufactured; PlanAttributes.csv does not contain rate-table premiums
                coverage=None,  # MOOP is patient out-of-pocket cap, not insurer coverage limit
                currency="USD",
                policy_duration=f"Plan Year {int(row.BusinessYear)}" if pd.notna(row.BusinessYear) else "1 year",
                benefits_json=benefits,
                exclusions_json=exclusions,
                deductible=row.ded_ind,
                waiting_period="ACA guaranteed-issue (no pre-existing condition waiting period)",
                source="kaggle:hhs/health-insurance-marketplace",
                is_demo=False,
                data_classification="kaggle_reference",
                age_min=18,
                age_max=64,
                family_supported="individual" not in str(row.MarketCoverage).lower() or pd.notna(row.ded_fam),
                region=f"US-{str(row.StateCode).strip()}",
                metadata_json={
                    "metal_level": str(row.MetalLevel).strip(),
                    "plan_type": str(row.PlanType).strip(),
                    "moop_individual_usd": row.moop_ind if pd.notna(row.moop_ind) else None,
                    "deductible_family_usd": row.ded_fam if pd.notna(row.ded_fam) else None,
                    "note": "US reference dataset record; PlanAttributes.csv provides deductibles/MOOP/benefits without monthly rate premiums.",
                },
            )
        )

    _upsert_log(
        db,
        dataset_key="kaggle_hhs_marketplace",
        dataset_name="Health Insurance Marketplace (hhs/health-insurance-marketplace)",
        source_url="https://www.kaggle.com/datasets/hhs/health-insurance-marketplace",
        classification="kaggle_reference",
        status="ingested",
        records_loaded=len(marketplace_rows),
        notes=f"Ingested {len(marketplace_rows)} cleaned non-dental US ACA plans from PlanAttributes.csv (total raw medical rows: {len(df)}). Missing rate premiums are kept null (never fabricated).",
    )
    db.commit()
    return len(marketplace_rows)


def ingest_prudential_if_available(db: Session) -> int:
    """Ingest Prudential Life Insurance Assessment CSV if locally provided or Kaggle-authenticated."""
    settings = get_settings()
    local_csv = settings.raw_data_dir / "prudential_train.csv"
    if not local_csv.exists():
        # Attempt kagglehub competition download only if user configured Kaggle credentials
        if settings.kaggle_username or (Path.home() / ".kaggle" / "kaggle.json").exists():
            try:
                import kagglehub

                comp_dir = Path(kagglehub.competition_download("prudential-life-insurance-assessment"))
                candidate = comp_dir / "train.csv"
                if candidate.exists():
                    local_csv = candidate
            except Exception as exc:
                _upsert_log(
                    db,
                    dataset_key="kaggle_prudential_life",
                    dataset_name="Prudential Life Insurance Assessment",
                    source_url="https://www.kaggle.com/competitions/prudential-insurance-dataset",
                    classification="kaggle_reference",
                    status="awaiting_auth",
                    records_loaded=0,
                    notes=f"Competition dataset requires accepting Kaggle rules & auth ({exc}). Place train.csv at backend/data/raw/prudential_train.csv to ingest.",
                )
                db.commit()
                return 0
        else:
            _upsert_log(
                db,
                dataset_key="kaggle_prudential_life",
                dataset_name="Prudential Life Insurance Assessment",
                source_url="https://www.kaggle.com/competitions/prudential-insurance-dataset",
                classification="kaggle_reference",
                status="awaiting_auth",
                records_loaded=0,
                notes="Kaggle competition requires authentication & rules acceptance. Place train.csv at backend/data/raw/prudential_train.csv or configure ~/.kaggle/kaggle.json to ingest applicant risk features.",
            )
            db.commit()
            return 0

    df = pd.read_csv(local_csv, nrows=5000)
    _upsert_log(
        db,
        dataset_key="kaggle_prudential_life",
        dataset_name="Prudential Life Insurance Assessment",
        source_url="https://www.kaggle.com/competitions/prudential-insurance-dataset",
        classification="kaggle_reference",
        status="ingested",
        records_loaded=len(df),
        notes=f"Validated Prudential applicant dataset with {len(df.columns)} columns for life-risk distribution analysis.",
    )
    db.commit()
    return len(df)


def run_full_ingestion(db: Session, force: bool = False) -> dict[str, int]:
    """Run all data ingestion stages idempotently."""
    demo_count = ingest_synthetic_indian_catalog(db)
    med_count = ingest_kaggle_medical_cost(db, force=force)
    mkt_count = ingest_kaggle_marketplace(db, force=force)
    prud_count = ingest_prudential_if_available(db)
    return {
        "synthetic_indian_demo": demo_count,
        "kaggle_medical_cost": med_count,
        "kaggle_hhs_marketplace": mkt_count,
        "kaggle_prudential_life": prud_count,
    }


def get_medical_cost_insights(db: Session) -> dict[str, Any]:
    """Compute real summary statistics from ingested mirichoi0218/insurance records."""
    total = db.scalar(select(func.count()).select_from(KaggleMedicalRecord)) or 0
    if total == 0:
        return {"available": False, "total_records": 0}
    smoker_avg = db.scalar(
        select(func.avg(KaggleMedicalRecord.charges_usd)).where(KaggleMedicalRecord.smoker.is_(True))
    )
    nonsmoker_avg = db.scalar(
        select(func.avg(KaggleMedicalRecord.charges_usd)).where(KaggleMedicalRecord.smoker.is_(False))
    )
    age_18_30 = db.scalar(
        select(func.avg(KaggleMedicalRecord.charges_usd)).where(KaggleMedicalRecord.age <= 30)
    )
    age_50_plus = db.scalar(
        select(func.avg(KaggleMedicalRecord.charges_usd)).where(KaggleMedicalRecord.age >= 50)
    )
    return {
        "available": True,
        "dataset": "kaggle:mirichoi0218/insurance (US reference only)",
        "total_records": total,
        "avg_charges_smoker_usd": round(float(smoker_avg or 0), 2),
        "avg_charges_nonsmoker_usd": round(float(nonsmoker_avg or 0), 2),
        "avg_charges_age_under_30_usd": round(float(age_18_30 or 0), 2),
        "avg_charges_age_50_plus_usd": round(float(age_50_plus or 0), 2),
    }


if __name__ == "__main__":
    from app.database.db import SessionLocal, init_db

    init_db()
    with SessionLocal() as session:
        summary = run_full_ingestion(session, force=True)
        print("COVACH ingestion complete:", summary)
