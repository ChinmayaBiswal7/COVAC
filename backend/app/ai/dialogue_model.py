"""General Conversation Model trained on Kaggle conversational datasets:
1. elvinagammed/chatbots-intent-recognition-dataset (Intent.json - 22 conversational intents)
2. grafstor/simple-dialogs-for-chatbot (dialogs.txt - 3,725 human dialogue pairs)

Trained with scikit-learn (TfidfVectorizer + LogisticRegression + Cosine retrieval)
so general greetings, courtesy, thanks, goodbyes, and small talk respond naturally
without falling back to financial term definitions.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)


COVACH_PERSONA_RESPONSES: dict[str, tuple[str, list[str]]] = {
    "Greeting": (
        "Hi! I'm **Covach AI**. How can I help you today? You can ask me about insurance plans, financial terms like *ROI* or *CAGR*, upload a policy PDF, or use **Tools** below.",
        [
            "Find health insurance for my family",
            "What is ROI?",
            "Run Insurance Health Check",
        ],
    ),
    "CourtesyGreeting": (
        "I'm doing great, thanks for asking! How are you doing today? Whenever you're ready, tell me what you'd like to explore — insurance plans, policy checks, or any financial question.",
        [
            "I'm good! Help me find health insurance",
            "Explain a financial term simply",
        ],
    ),
    "NameQuery": (
        "I'm **Covach AI** — your conversational insurance and financial literacy assistant (*\"Covering you, not confusing you.\"*).",
        ["What can you help me with?", "Find health insurance for my family"],
    ),
    "RealNameQuery": (
        "You can call me **Covach AI**! I'm built to help you understand insurance, compare policies, and make sense of financial terms.",
        ["Find health insurance for my family", "Explain deductibles simply"],
    ),
    "Thanks": (
        "You're welcome! Let me know if you want to explore another insurance plan, upload a policy PDF, or ask about any financial term.",
        ["Compare insurance plans", "What is CAGR?"],
    ),
    "GoodBye": (
        "Take care! Feel free to come back anytime if you have insurance or finance questions.",
        ["Start a new insurance search"],
    ),
    "CourtesyGoodBye": (
        "Glad I could help — take care and reach out anytime!",
        ["Start a new insurance search"],
    ),
    "UnderstandQuery": (
        "Yes, I'm following you! Tell me in your own words — whether it's about an insurance plan, a policy document, or a financial term — and I'll break it down clearly.",
        ["Find health insurance for my family", "What is co-payment?"],
    ),
    "Clever": (
        "Thank you! I try to keep insurance and finance simple and honest. What would you like to look at next?",
        ["What is ROI?", "Scan a policy for red flags"],
    ),
    "Jokes": (
        "Here's a quick finance one: *Why did the insurance policy go to therapy? It had too many exclusions!* Whenever you're ready, ask me anything serious or simple.",
        ["Explain exclusions in simple words", "Find health insurance for my family"],
    ),
    "TimeQuery": (
        "I don't have your local wall clock directly, though your device clock is shown in your system bar — and I'm ready 24/7 whenever you want to check insurance or finance questions!",
        ["Find health insurance for my family", "What is CAGR?"],
    ),
    "NotTalking2U": (
        "No problem at all! Just ping me whenever you want to chat.",
        [],
    ),
    "Shutup": (
        "Got it — I'll stay quiet until you need something.",
        [],
    ),
    "Swearing": (
        "I'm here to help calmly whenever you're ready to talk about insurance or financial questions.",
        ["Find health insurance for my family", "Explain a financial term"],
    ),
    "SelfAware": (
        "I'm an AI assistant built specifically for insurance discovery, policy analysis, and plain-language financial education — not a conscious person, just a practical tool for you!",
        ["How does Covach work?", "Find health insurance for my family"],
    ),
}


class GeneralDialogueModel:
    """Trained conversational classifier + Kaggle dialog pair retriever."""

    def __init__(self) -> None:
        self._ready = False
        self._clf_vec: TfidfVectorizer | None = None
        self._clf: LogisticRegression | None = None
        self._dialog_vec: TfidfVectorizer | None = None
        self._dialog_prompts: list[str] = []
        self._dialog_replies: list[str] = []
        self._dataset_stats: dict[str, int] = {"intent_samples": 0, "dialog_pairs": 0}

    def ensure_trained(self) -> dict[str, int]:
        if self._ready:
            return self._dataset_stats

        train_texts: list[str] = []
        train_labels: list[str] = []

        # 1. Load Kaggle Intent.json (elvinagammed/chatbots-intent-recognition-dataset)
        intent_path = self._locate_intent_json()
        if intent_path and intent_path.exists():
            try:
                raw = json.loads(intent_path.read_text(encoding="utf-8"))
                for item in raw.get("intents", []):
                    tag = str(item.get("intent", "")).strip()
                    if not tag or tag not in COVACH_PERSONA_RESPONSES:
                        continue
                    for utt in item.get("text", []):
                        cleaned = str(utt).strip().lower()
                        if cleaned:
                            train_texts.append(cleaned)
                            train_labels.append(tag)
            except Exception as exc:
                logger.warning("Could not parse Intent.json: %s", exc)

        # Supplement common short casual greetings/acks that appear in live chat
        for tag, extras in [
            ("Greeting", ["hi", "hey", "hello", "hii", "hiii", "yo", "good morning", "good afternoon", "good evening", "namaste", "hola", "bro", "hi bro", "hey bro"]),
            ("CourtesyGreeting", ["how are you", "how r u", "how are you doing", "whats up", "what's up", "sup", "how is it going"]),
            ("Thanks", ["ok", "okay", "ok thanks", "thank you", "thx", "ty", "cool thanks", "got it thanks", "nice", "awesome", "great"]),
            ("GoodBye", ["bye", "goodbye", "cya", "see ya", "talk later"]),
            ("NameQuery", ["who are you", "what are you", "what is your name"]),
        ]:
            for ex in extras:
                train_texts.append(ex)
                train_labels.append(tag)

        # 2. Load Kaggle dialogs.txt (grafstor/simple-dialogs-for-chatbot, 3,725 pairs)
        dialogs_path = self._locate_dialogs_txt()
        if dialogs_path and dialogs_path.exists():
            try:
                for line in dialogs_path.read_text(encoding="utf-8", errors="replace").splitlines():
                    if "\t" not in line:
                        continue
                    p, r = line.split("\t", 1)
                    p_clean, r_clean = p.strip().lower(), r.strip()
                    if len(p_clean) >= 3 and len(r_clean) >= 3:
                        self._dialog_prompts.append(p_clean)
                        self._dialog_replies.append(r_clean)
                if self._dialog_prompts:
                    self._dialog_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
                    self._dialog_matrix = self._dialog_vec.fit_transform(self._dialog_prompts)
            except Exception as exc:
                logger.warning("Could not load dialogs.txt: %s", exc)

        if train_texts:
            self._clf_vec = TfidfVectorizer(ngram_range=(1, 2), analyzer="char_wb", min_df=1)
            X = self._clf_vec.fit_transform(train_texts)
            self._clf = LogisticRegression(max_iter=500, C=4.0)
            self._clf.fit(X, train_labels)

        self._dataset_stats = {
            "intent_samples": len(train_texts),
            "dialog_pairs": len(self._dialog_prompts),
        }
        self._ready = True
        return self._dataset_stats

    def _locate_intent_json(self) -> Path | None:
        bundled = Path(__file__).resolve().parents[1] / "data" / "dialogue" / "Intent.json"
        if bundled.exists():
            return bundled
        cache_base = Path.home() / ".cache" / "kagglehub" / "datasets" / "elvinagammed" / "chatbots-intent-recognition-dataset"
        if cache_base.exists():
            found = list(cache_base.rglob("Intent.json"))
            if found:
                return found[0]
        try:
            import kagglehub

            p = Path(kagglehub.dataset_download("elvinagammed/chatbots-intent-recognition-dataset"))
            cand = p / "Intent.json"
            if cand.exists():
                return cand
        except Exception:
            pass
        return None

    def _locate_dialogs_txt(self) -> Path | None:
        bundled = Path(__file__).resolve().parents[1] / "data" / "dialogue" / "dialogs.txt"
        if bundled.exists():
            return bundled
        cache_base = Path.home() / ".cache" / "kagglehub" / "datasets" / "grafstor" / "simple-dialogs-for-chatbot"
        if cache_base.exists():
            found = list(cache_base.rglob("dialogs.txt"))
            if found:
                return found[0]
        try:
            import kagglehub

            p = Path(kagglehub.dataset_download("grafstor/simple-dialogs-for-chatbot"))
            cand = p / "dialogs.txt"
            if cand.exists():
                return cand
        except Exception:
            pass
        return None

    def predict(self, message: str) -> dict[str, Any] | None:
        """Return natural response if message is general conversation (confidence-gated)."""
        self.ensure_trained()
        q = re.sub(r"[!?.,]+$", "", message.lower().strip())
        if not q or not self._clf or not self._clf_vec:
            return None

        # Never treat financial/insurance domain utterances as casual small talk
        domain_guards = [
            "insurance", "policy", "premium", "deductible", "claim", "coverage", "roi", "cagr",
            "emi", "sip", "nav", "tax", "80c", "80d", "mutual fund", "loan", "bank", "ppf",
            "nps", "epf", "ipo", "stock", "share", "nifty", "sensex", "idv", "copay", "co-pay",
            "waiting period", "exclusion", "health", "term", "life", "vehicle", "travel",
            "budget", "lakh", "crore", "calculate", "compare", "pdf", "red flag", "what if",
        ]
        if any(re.search(rf"\b{re.escape(g)}\b", q) for g in domain_guards):
            return None

        X = self._clf_vec.transform([q])
        probs = self._clf.predict_proba(X)[0]
        best_idx = int(np.argmax(probs))
        best_prob = float(probs[best_idx])
        best_tag = str(self._clf.classes_[best_idx])

        # High-confidence trained intent classification
        if best_prob >= 0.42 and best_tag in COVACH_PERSONA_RESPONSES:
            reply, follow_ups = COVACH_PERSONA_RESPONSES[best_tag]
            return {
                "tag": best_tag,
                "confidence": round(best_prob, 3),
                "source": "kaggle:elvinagammed/chatbots-intent-recognition-dataset",
                "content": reply,
                "follow_ups": follow_ups,
            }

        # Fallback: check high-similarity casual dialog retrieval from grafstor/simple-dialogs-for-chatbot
        if self._dialog_vec is not None and len(self._dialog_prompts) > 0:
            dq = self._dialog_vec.transform([q])
            sims = cosine_similarity(dq, self._dialog_matrix).flatten()
            top_i = int(np.argmax(sims))
            if float(sims[top_i]) >= 0.62:
                dialog_reply = self._dialog_replies[top_i]
                return {
                    "tag": "CasualDialog",
                    "confidence": round(float(sims[top_i]), 3),
                    "source": "kaggle:grafstor/simple-dialogs-for-chatbot",
                    "content": f"{dialog_reply.capitalize()} By the way, I'm **Covach AI** — ask me anything about insurance, policy PDFs, or financial terms whenever you're ready!",
                    "follow_ups": [
                        "Find health insurance for my family",
                        "What is ROI?",
                    ],
                }

        return None


dialogue_model = GeneralDialogueModel()
