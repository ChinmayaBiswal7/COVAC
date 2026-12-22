"""Financial Knowledge Base ingestion pipeline (SQLite + ChromaDB vector index)."""

from __future__ import annotations

import logging
from pathlib import Path
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.financial_kb.catalog_a_insurance import INSURANCE_TERMS
from app.financial_kb.catalog_b_investment import INVESTMENT_TERMS
from app.financial_kb.catalog_c_banking_loans import BANKING_AND_LOAN_TERMS
from app.financial_kb.catalog_d_personal_tax_retire_markets import PERSONAL_TAX_RETIRE_MARKET_TERMS
from app.models.entities import DatasetIngestionLog, FinancialTerm

logger = logging.getLogger(__name__)


def collect_all_financial_terms() -> list[dict]:
    """Combine and deduplicate all 8 domains of structured financial terms."""
    combined = (
        INSURANCE_TERMS
        + INVESTMENT_TERMS
        + BANKING_AND_LOAN_TERMS
        + PERSONAL_TAX_RETIRE_MARKET_TERMS
    )
    seen: dict[str, dict] = {}
    for item in combined:
        slug = item["slug"]
        if slug in seen:
            logger.warning("Duplicate FinancialTerm slug ignored during ingest: %s (%s)", slug, item.get("term"))
            continue
        seen[slug] = item
    return list(seen.values())


def sync_chroma_collection(terms: list[dict]) -> int:
    """Populate a local persistent ChromaDB collection for semantic vector retrieval."""
    try:
        import chromadb

        settings = get_settings()
        chroma_dir = settings.raw_data_dir.parent / "chroma_kb"
        chroma_dir.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(chroma_dir))
        coll = client.get_or_create_collection(name="covach_financial_kb")

        existing = coll.count()
        if existing == len(terms):
            return existing

        # Upsert all terms cleanly in batches
        ids = [t["slug"] for t in terms]
        docs = [
            f"{t['term']} ({t.get('full_form', '')}) [{t['domain']}]. "
            f"Aliases: {', '.join(t.get('aliases_json', []))}. "
            f"{t['simple_definition']} {t.get('detailed_explanation', '')} {t.get('indian_context', '')}"
            for t in terms
        ]
        metas = [
            {
                "term": t["term"],
                "domain": t["domain"],
                "difficulty": t["difficulty"],
                "regulatory_authority": t.get("regulatory_authority", ""),
            }
            for t in terms
        ]
        coll.upsert(ids=ids, documents=docs, metadatas=metas)
        return len(ids)
    except Exception as exc:
        logger.warning("ChromaDB indexing skipped (TF-IDF + RapidFuzz fallback active): %s", exc)
        return 0


def ingest_financial_kb(db: Session, force: bool = False) -> int:
    """Load/refresh structured financial knowledge base into SQLite and ChromaDB."""
    existing_count = db.scalar(select(func.count()).select_from(FinancialTerm)) or 0
    terms = collect_all_financial_terms()

    if existing_count >= len(terms) and not force:
        return existing_count

    db.execute(delete(FinancialTerm))
    for item in terms:
        db.add(FinancialTerm(**item))

    # Log ingestion
    log_row = db.scalar(select(DatasetIngestionLog).where(DatasetIngestionLog.dataset_key == "covach_financial_kb"))
    notes = (
        f"Loaded {len(terms)} structured financial terms across 8 domains "
        "(Insurance, Investment, Banking, Loans, Personal Finance, Taxation, Retirement, Markets) "
        "with RBI, SEBI, IRDAI, AMFI, PFRDA, and Income Tax India context."
    )
    if log_row:
        log_row.records_loaded = len(terms)
        log_row.status = "ingested"
        log_row.notes = notes
    else:
        db.add(
            DatasetIngestionLog(
                dataset_key="covach_financial_kb",
                dataset_name="COVACH Financial & Insurance Knowledge Base (8 Domains)",
                source_url="https://www.rbi.org.in/ | https://investor.sebi.gov.in/ | https://irdai.gov.in/",
                classification="verified",
                status="ingested",
                records_loaded=len(terms),
                notes=notes,
            )
        )
    db.commit()
    sync_chroma_collection(terms)
    return len(terms)


if __name__ == "__main__":
    from app.database.db import SessionLocal, init_db

    init_db()
    with SessionLocal() as session:
        count = ingest_financial_kb(session, force=True)
        print(f"Ingested {count} financial terms into SQLite + ChromaDB.")
