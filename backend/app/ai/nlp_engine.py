"""High-end statistical & semantic NLP engine backed by scikit-learn and Kaggle datasets."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.knowledge_base import INSURANCE_CONCEPTS
from app.models.entities import InsurancePlan, KaggleMarketplacePlan, KaggleMedicalRecord

logger = logging.getLogger(__name__)

# Curated multi-intent training utterances for semantic intent classification
INTENT_EXEMPLARS: list[tuple[str, str]] = [
    ("find health insurance for my family parents budget", "recommendation_flow"),
    ("i need life insurance cover for dependents", "recommendation_flow"),
    ("looking for term plan 1 crore pure protection", "recommendation_flow"),
    ("car insurance zero depreciation bike two wheeler", "recommendation_flow"),
    ("travel insurance trip europe schengen usa days", "recommendation_flow"),
    ("find a plan within my budget affordable cheap", "recommendation_flow"),
    ("recommend best insurance options for me", "recommendation_flow"),
    ("my age is 21 budget is 15000", "recommendation_flow"),
    ("compare insurance plans side by side differences", "compare_request"),
    ("which plan is better among these options vs", "compare_request"),
    ("what is a deductible premium waiting period copay", "explain_concept"),
    ("explain insurance in simple language beginner", "explain_concept"),
    ("difference between life and health insurance", "explain_concept"),
    ("what happens if i miss a premium payment grace period", "explain_concept"),
    ("why do i have to pay part of the hospital bill", "explain_concept"),
    ("what does term insurance mean how does it work", "explain_concept"),
    ("how does covach make money 10 percent fee business model", "business_model"),
    ("are you a broker commission transparent pricing", "business_model"),
    ("kaggle dataset medical cost us marketplace smoker charges", "kaggle_data_insight"),
    ("how much does smoking or age increase medical bills in data", "kaggle_data_insight"),
    ("show us marketplace plans metal level deductible moop", "kaggle_data_insight"),
    ("summarize uploaded pdf document exclusions waiting period", "document_qa"),
    ("what does my policy file say about claims", "document_qa"),
    ("hi hello hey good morning who are you", "general_greeting"),
]


class CovachNLPEngine:
    """Singleton-style NLP service providing semantic intent, concept matching, plan search, and Kaggle ML insights."""

    def __init__(self) -> None:
        self._intent_vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
        self._intent_texts = [t for t, _ in INTENT_EXEMPLARS]
        self._intent_labels = [lbl for _, lbl in INTENT_EXEMPLARS]
        self._intent_matrix = self._intent_vec.fit_transform(self._intent_texts)

        # Concept semantic index
        self._concept_vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
        self._concept_docs = [
            f"{c['title']} {' '.join(c['keys'])} {c['answer']}" for c in INSURANCE_CONCEPTS
        ]
        self._concept_matrix = self._concept_vec.fit_transform(self._concept_docs)

        # Kaggle medical regressor cache
        self._med_model: RandomForestRegressor | None = None
        self._med_feature_cols: list[str] = []
        self._med_r2: float = 0.0
        self._med_count: int = 0

    def classify_intent(self, text: str) -> tuple[str, float]:
        """Return (best_intent, cosine_confidence)."""
        if not text.strip():
            return "general_greeting", 0.0
        q_vec = self._intent_vec.transform([text.lower()])
        sims = cosine_similarity(q_vec, self._intent_matrix).flatten()
        best_idx = int(np.argmax(sims))
        return self._intent_labels[best_idx], float(sims[best_idx])

    def match_concept(self, text: str, threshold: float = 0.14) -> dict | None:
        """Semantic TF-IDF concept matcher over insurance explainers."""
        q_vec = self._concept_vec.transform([text.lower()])
        sims = cosine_similarity(q_vec, self._concept_matrix).flatten()
        best_idx = int(np.argmax(sims))
        if float(sims[best_idx]) >= threshold:
            return INSURANCE_CONCEPTS[best_idx]
        return None

    def semantic_search_plans(
        self,
        db: Session,
        query: str,
        category: str | None = None,
        limit: int = 5,
    ) -> list[tuple[InsurancePlan, float]]:
        """Semantic TF-IDF search over normalized InsurancePlan rows."""
        stmt = select(InsurancePlan).where(InsurancePlan.data_classification == "synthetic_demo")
        if category:
            stmt = stmt.where(InsurancePlan.category == category)
        plans = list(db.scalars(stmt).all())
        if not plans or not query.strip():
            return [(p, 0.0) for p in plans[:limit]]

        docs = [
            " ".join(
                [
                    p.provider,
                    p.plan_name,
                    p.category,
                    " ".join(p.benefits_json or []),
                    " ".join(p.exclusions_json or []),
                    p.waiting_period or "",
                    str(p.metadata_json or {}),
                ]
            )
            for p in plans
        ]
        vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        mat = vec.fit_transform(docs + [query])
        sims = cosine_similarity(mat[-1], mat[:-1]).flatten()
        ranked = sorted(zip(plans, sims), key=lambda x: float(x[1]), reverse=True)
        return [(p, float(s)) for p, s in ranked[:limit]]

    def search_kaggle_marketplace(
        self, db: Session, query: str, limit: int = 5
    ) -> list[KaggleMarketplacePlan]:
        """Search ingested US HHS Marketplace plans using state/metal/keyword NLP matching."""
        q_low = query.lower()
        stmt = select(KaggleMarketplacePlan)
        for metal in ["bronze", "silver", "gold", "platinum", "catastrophic"]:
            if metal in q_low:
                stmt = stmt.where(KaggleMarketplacePlan.metal_level.ilike(f"%{metal}%"))
                break
        candidates = list(db.scalars(stmt.limit(400)).all())
        if not candidates:
            return []
        docs = [
            f"{c.plan_marketing_name} {c.metal_level} {c.plan_type} {c.state_code} {c.disease_management_programs or ''}"
            for c in candidates
        ]
        vec = TfidfVectorizer(stop_words="english")
        mat = vec.fit_transform(docs + [query])
        sims = cosine_similarity(mat[-1], mat[:-1]).flatten()
        order = np.argsort(sims)[::-1][:limit]
        return [candidates[int(i)] for i in order]

    def ensure_medical_model(self, db: Session) -> bool:
        """Train a RandomForestRegressor on cleaned Kaggle mirichoi0218/insurance records."""
        if self._med_model is not None:
            return True
        rows = list(db.scalars(select(KaggleMedicalRecord)).all())
        if len(rows) < 50:
            return False

        df = pd.DataFrame(
            [
                {
                    "age": r.age,
                    "bmi": r.bmi,
                    "children": r.children,
                    "smoker": 1 if r.smoker else 0,
                    "sex_male": 1 if r.sex == "male" else 0,
                    "charges": r.charges_usd,
                }
                for r in rows
            ]
        )
        feature_cols = ["age", "bmi", "children", "smoker", "sex_male"]
        X = df[feature_cols]
        y = df["charges"]
        model = RandomForestRegressor(n_estimators=60, max_depth=8, random_state=42)
        model.fit(X, y)
        self._med_model = model
        self._med_feature_cols = feature_cols
        self._med_r2 = float(model.score(X, y))
        self._med_count = len(df)
        return True

    def estimate_kaggle_medical_benchmark(
        self,
        db: Session,
        age: int = 25,
        children: int = 0,
        smoker: bool = False,
        bmi: float = 24.5,
    ) -> dict[str, Any] | None:
        """Estimate US medical charge benchmark from Kaggle mirichoi0218/insurance ML model."""
        if not self.ensure_medical_model(db) or self._med_model is None:
            return None
        row = pd.DataFrame(
            [{"age": age, "bmi": bmi, "children": children, "smoker": 1 if smoker else 0, "sex_male": 1}]
        )
        pred_non_smoker = float(self._med_model.predict(row.assign(smoker=0))[0])
        pred_smoker = float(self._med_model.predict(row.assign(smoker=1))[0])
        return {
            "dataset": "kaggle:mirichoi0218/insurance",
            "records_trained": self._med_count,
            "model_r2": round(self._med_r2, 3),
            "age": age,
            "estimated_us_annual_charge_nonsmoker_usd": round(pred_non_smoker, 0),
            "estimated_us_annual_charge_smoker_usd": round(pred_smoker, 0),
        }


nlp_engine = CovachNLPEngine()
