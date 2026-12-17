"""Hybrid Financial Knowledge RAG Retriever (Exact + RapidFuzz + ChromaDB/TF-IDF) & Multi-Level Explainer."""

from __future__ import annotations

import logging
import re
from typing import Any

import numpy as np
from rapidfuzz import fuzz, process
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm_provider import LLMService
from app.financial_kb.ingest_kb import ingest_financial_kb
from app.models.entities import FinancialTerm

logger = logging.getLogger(__name__)


class FinancialKBRetriever:
    """Hybrid search and multi-level explanation engine over 8 financial domains."""

    def __init__(self) -> None:
        self._terms: list[FinancialTerm] = []
        self._lookup_map: dict[str, FinancialTerm] = {}
        self._tfidf_vec: TfidfVectorizer | None = None
        self._tfidf_mat = None
        self._chroma_coll = None
        self._chroma_checked = False
        self._llm = LLMService()

    def _get_chroma_collection(self):
        if self._chroma_checked:
            return self._chroma_coll
        self._chroma_checked = True
        try:
            import chromadb
            from app.config import get_settings

            chroma_dir = get_settings().raw_data_dir.parent / "chroma_kb"
            if chroma_dir.exists():
                client = chromadb.PersistentClient(path=str(chroma_dir))
                self._chroma_coll = client.get_collection("covach_financial_kb")
        except Exception:
            self._chroma_coll = None
        return self._chroma_coll

    def ensure_loaded(self, db: Session) -> None:
        if self._terms:
            return
        ingest_financial_kb(db, force=False)
        self.reload(db)

    def reload(self, db: Session) -> None:
        self._terms = list(db.scalars(select(FinancialTerm).order_by(FinancialTerm.term)).all())
        self._lookup_map = {}
        corpus: list[str] = []
        for t in self._terms:
            self._lookup_map[t.term.lower().strip()] = t
            self._lookup_map[t.slug.lower().strip()] = t
            if t.full_form:
                self._lookup_map[t.full_form.lower().strip()] = t
            for al in (t.aliases_json or []):
                self._lookup_map[str(al).lower().strip()] = t
            corpus.append(
                f"{t.term} {t.full_form} {' '.join(t.aliases_json or [])} {t.domain} "
                f"{t.simple_definition} {t.detailed_explanation} {t.indian_context}"
            )
        if corpus:
            self._tfidf_vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
            self._tfidf_mat = self._tfidf_vec.fit_transform(corpus)

    def _clean_query_phrase(self, query: str) -> str:
        q = query.lower().strip()
        prefixes = [
            "what is the meaning of",
            "what does",
            "what is a",
            "what is an",
            "what is",
            "what are",
            "explain",
            "define",
            "meaning of",
            "tell me about",
            "how does",
            "in simple words",
            "in simple language",
            "in hindi",
            "with an example",
            "with example",
            "show the formula for",
            "show formula for",
            "formula for",
            "mean",
        ]
        for p in prefixes:
            q = re.sub(rf"\b{re.escape(p)}\b", " ", q)
        q = re.sub(r"[?.,!\"'`]", " ", q)
        return re.sub(r"\s+", " ", q).strip()

    def search_terms(self, db: Session, query: str, top_k: int = 3) -> list[tuple[FinancialTerm, float]]:
        """Hybrid lookup: exact/alias -> RapidFuzz typo matching -> TF-IDF + ChromaDB semantic search."""
        self.ensure_loaded(db)
        if not self._terms:
            return []

        cleaned = self._clean_query_phrase(query)
        q_low = query.lower().strip()

        # 1. Direct exact / alias match on cleaned phrase or embedded key
        for probe in [cleaned, q_low]:
            if probe in self._lookup_map:
                return [(self._lookup_map[probe], 1.0)]

        # Check if any multi-word or distinct acronym appears verbatim inside the query
        exact_hits: list[tuple[int, int, FinancialTerm, float]] = []
        for key, term_obj in self._lookup_map.items():
            if len(key) >= 2:
                m = re.search(rf"\b{re.escape(key)}\b", q_low)
                if m:
                    pos = m.start()
                    score = 0.96 if key == term_obj.term.lower() else 0.92
                    exact_hits.append((pos, -len(key), term_obj, score))
        if exact_hits:
            # Prefer earliest matching subject term in the query, then longest matched alias
            dedup: dict[str, tuple[FinancialTerm, float]] = {}
            for _, _, t_obj, sc in sorted(exact_hits, key=lambda x: (x[0], x[1])):
                if t_obj.slug not in dedup:
                    dedup[t_obj.slug] = (t_obj, sc)
            return list(dedup.values())[:top_k]

        # 2. RapidFuzz typo / misspelling / Hinglish alias match (avoid WRatio substring noise on long sentences)
        if cleaned and len(cleaned) >= 3:
            keys = list(self._lookup_map.keys())
            scorer = fuzz.WRatio if len(cleaned.split()) <= 2 else fuzz.token_sort_ratio
            threshold = 82 if len(cleaned.split()) <= 2 else 74
            fuzzy = process.extract(cleaned, keys, scorer=scorer, limit=5)
            fuzzy_hits: dict[str, tuple[FinancialTerm, float]] = {}
            for match_key, score, _ in fuzzy:
                if score >= threshold and len(match_key) >= 3:
                    t_obj = self._lookup_map[match_key]
                    norm_sc = round(score / 100.0, 3)
                    if t_obj.slug not in fuzzy_hits or norm_sc > fuzzy_hits[t_obj.slug][1]:
                        fuzzy_hits[t_obj.slug] = (t_obj, norm_sc)
            if fuzzy_hits:
                return sorted(fuzzy_hits.values(), key=lambda x: x[1], reverse=True)[:top_k]

        # 3. Hybrid semantic TF-IDF + ChromaDB
        scores: dict[str, float] = {}
        if self._tfidf_vec is not None and self._tfidf_mat is not None:
            qv = self._tfidf_vec.transform([cleaned or q_low])
            sims = cosine_similarity(qv, self._tfidf_mat).flatten()
            for idx in np.argsort(sims)[::-1][: top_k * 2]:
                if float(sims[idx]) >= 0.16:
                    t_obj = self._terms[int(idx)]
                    scores[t_obj.slug] = float(sims[idx])

        try:
            coll = self._get_chroma_collection()
            if coll is not None:
                res = coll.query(
                    query_texts=[cleaned or q_low],
                    n_results=min(top_k, 3),
                    include=["distances"],
                )
                ids_list = (res.get("ids") or [[]])[0]
                dists_list = (res.get("distances") or [[]])[0]
                for slug, dist in zip(ids_list, dists_list):
                    if dist <= 1.15:
                        sim_score = max(0.0, 1.0 - dist * 0.65)
                        scores[slug] = max(scores.get(slug, 0.0), sim_score)
        except Exception:
            pass

        if not scores:
            return []

        by_slug = {t.slug: t for t in self._terms}
        ranked = sorted(
            [(by_slug[s], sc) for s, sc in scores.items() if s in by_slug],
            key=lambda x: x[1],
            reverse=True,
        )
        return ranked[:top_k]

    def find_comparison_pair(self, db: Session, query: str) -> tuple[FinancialTerm, FinancialTerm] | None:
        """Extract two financial terms from 'difference between X and Y' / 'X vs Y' / 'compare X with Y'."""
        self.ensure_loaded(db)
        q = query.lower()
        m = re.search(
            r"(?:difference\s+between|compare)\s+(.+?)\s+(?:and|vs\.?|with)\s+(.+?)(?:[?.,!]|$)",
            q,
        )
        if not m:
            m = re.search(r"(.+?)\s+vs\.?\s+(.+?)(?:[?.,!]|$)", q)
        if m:
            left_hits = self.search_terms(db, m.group(1), top_k=1)
            right_hits = self.search_terms(db, m.group(2), top_k=1)
            if left_hits and right_hits and left_hits[0][0].slug != right_hits[0][0].slug:
                return left_hits[0][0], right_hits[0][0]
        return None

    async def format_term_explanation(
        self,
        term: FinancialTerm,
        user_query: str,
        level: str = "beginner",
        language: str = "en",
        attached_doc_snippet: str = "",
    ) -> dict[str, Any]:
        """Render multi-level, plain-language or Hindi response + structured card payload."""
        q_low = user_query.lower()

        if "hindi" in q_low or language == "hi":
            llm_hi = await self._llm.generate(
                "You are Covach AI. Explain this financial term clearly in simple conversational Hindi (Devanagari) using the exact facts below. Never invent formulas or tax rules.",
                f"Term: {term.term} ({term.full_form})\nSimple meaning: {term.simple_definition}\nFormula: {term.formula}\nExample: {term.numerical_example or term.real_life_example}\nIndian context: {term.indian_context}",
            )
            text = llm_hi or (
                f"### {term.term} (सरल हिंदी में)\n\n"
                f"**सरल अर्थ:** {term.simple_definition}\n\n"
                + (f"**फॉर्मूला:** `{term.formula}`\n\n" if term.formula else "")
                + (f"**उदाहरण:** {term.numerical_example or term.real_life_example}\n\n" if (term.numerical_example or term.real_life_example) else "")
                + (f"**भारतीय संदर्भ ({term.regulatory_authority}):** {term.indian_context}" if term.indian_context else "")
            )
            return {
                "content": text,
                "card": self._term_to_card(term),
                "follow_ups": ["Explain in English", "Give me a numerical example", "Show the formula"],
            }

        lines: list[str] = []
        title = (
            f"{term.term} ({term.full_form})"
            if term.full_form and term.full_form.lower() not in term.term.lower()
            else term.term
        )
        lines.append(f"### {title}")

        if level == "simple_only":
            lines.append(f"**In the simplest words:** {term.simple_definition}")
            if term.real_life_example or term.numerical_example:
                lines.append(f"**Everyday example:** {term.real_life_example or term.numerical_example}")
        elif level == "formula":
            lines.append(term.simple_definition)
            if term.formula:
                lines.append(f"**Formula:** `{term.formula}`")
            else:
                lines.append("This is a qualitative/regulatory concept without a single fixed mathematical formula.")
            if term.step_by_step_calculation:
                lines.append(f"**Step-by-step calculation:**\n{term.step_by_step_calculation}")
            if term.numerical_example:
                lines.append(f"**Worked example:** {term.numerical_example}")
        elif level == "example":
            lines.append(f"**Simple meaning:** {term.simple_definition}")
            ex = term.numerical_example or term.real_life_example
            if ex:
                lines.append(f"**Real-life / Numerical example:** {ex}")
            if term.step_by_step_calculation:
                lines.append(f"**How the math works:**\n{term.step_by_step_calculation}")
        elif level == "technical":
            lines.append(f"**Technical overview ({term.difficulty}):** {term.detailed_explanation}")
            if term.formula:
                lines.append(f"**Formula:** `{term.formula}`")
            if term.risks_limitations:
                lines.append(f"**Limitations & caveats:** {term.risks_limitations}")
            if term.indian_context:
                lines.append(f"**Indian regulatory context ({term.regulatory_authority}):** {term.indian_context}")
        else:
            # Default: Beginner-friendly + practical example + optional formula + Indian context
            lines.append(f"**Simple meaning:** {term.simple_definition}")
            if term.detailed_explanation and term.detailed_explanation != term.simple_definition:
                lines.append(term.detailed_explanation)
            if term.formula:
                lines.append(f"**Formula:** `{term.formula}`")
            if term.numerical_example or term.real_life_example:
                lines.append(f"**Example:** {term.numerical_example or term.real_life_example}")
            if term.why_it_matters:
                lines.append(f"**Why it matters:** {term.why_it_matters}")
            if term.indian_context:
                lines.append(f"**In India:** {term.indian_context}")

        if attached_doc_snippet:
            lines.append(f"\n**In your uploaded policy document:**\n{attached_doc_snippet}")

        follow_ups = ["Explain more simply", "Give me an example"]
        if term.formula:
            follow_ups.append("Show the formula")
        elif term.related_terms_json:
            follow_ups.append(f"Compare with {term.related_terms_json[0]}")
        follow_ups.append("Explain in Hindi")

        return {
            "content": "\n\n".join(lines),
            "card": self._term_to_card(term),
            "follow_ups": follow_ups[:4],
        }

    def format_comparison(self, term_a: FinancialTerm, term_b: FinancialTerm) -> dict[str, Any]:
        content = (
            f"### {term_a.term} vs. {term_b.term}\n\n"
            f"| Feature | {term_a.term} | {term_b.term} |\n"
            f"|---|---|---|\n"
            f"| **Simple Meaning** | {term_a.simple_definition} | {term_b.simple_definition} |\n"
            f"| **Formula / Rule** | {term_a.formula or 'Qualitative / Policy rule'} | {term_b.formula or 'Qualitative / Policy rule'} |\n"
            f"| **Example** | {term_a.numerical_example or term_a.real_life_example or '—'} | {term_b.numerical_example or term_b.real_life_example or '—'} |\n"
            f"| **Domain & Regulator** | {term_a.domain.title()} ({term_a.regulatory_authority or 'General'}) | {term_b.domain.title()} ({term_b.regulatory_authority or 'General'}) |\n\n"
            f"**Key takeaway:** **{term_a.term}** focuses on {term_a.simple_definition[0].lower() + term_a.simple_definition[1:]} "
            f"whereas **{term_b.term}** focuses on {term_b.simple_definition[0].lower() + term_b.simple_definition[1:]}"
        )
        return {
            "content": content,
            "cards": [self._term_to_card(term_a), self._term_to_card(term_b)],
            "follow_ups": [
                f"Give me a numerical example of {term_a.term}",
                f"Explain {term_b.term} more simply",
                "Explain in Hindi",
            ],
        }

    def _term_to_card(self, t: FinancialTerm) -> dict[str, Any]:
        return {
            "slug": t.slug,
            "term": t.term,
            "full_form": t.full_form,
            "domain": t.domain,
            "difficulty": t.difficulty,
            "simple_definition": t.simple_definition,
            "formula": t.formula,
            "numerical_example": t.numerical_example or t.real_life_example,
            "common_misconceptions": list(t.common_misconceptions_json or []),
            "related_terms": list(t.related_terms_json or []),
            "indian_context": t.indian_context,
            "regulatory_authority": t.regulatory_authority,
            "source_name": t.source_name,
            "source_url": t.source_url,
            "jurisdiction": t.jurisdiction,
            "applicable_period": t.applicable_period,
            "last_verified": t.last_verified,
        }


financial_kb = FinancialKBRetriever()
