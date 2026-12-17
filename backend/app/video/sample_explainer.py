"""Sample animated video explainer storyboard & offline WAV narration generator."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)


def get_sample_storyboard(lang: str = "en") -> dict[str, Any]:
    """Return a 4-scene, 40-second code-animated explainer storyboard in the user's language."""
    is_hi = lang.lower().startswith("hi")
    if is_hi:
        return {
            "video_id": "sample_deductible_hi",
            "title": "डेडक्टिबल (Deductible) और हेल्थ क्लेम कैसे काम करता है?",
            "subtitle": "₹50,000 के अस्पताल बिल का सरल उदाहरण • कोड-एनिमेटेड डेमो",
            "language": "hi",
            "total_duration_sec": 40,
            "engine": "covach-canvas-code-animator-v1",
            "scenes": [
                {
                    "id": "scene_1",
                    "duration_sec": 9,
                    "title": "1. प्रीमियम बनाम कवरेज",
                    "visual_type": "shield_flow",
                    "narration": "आप हर साल एक छोटा प्रीमियम, जैसे 15,000 रुपये देते हैं, और बीमा कंपनी 10 लाख रुपये तक का सुरक्षा कवच देती है।",
                    "caption": "सालाना प्रीमियम ₹15,000 → ₹10 लाख सुरक्षा कवच",
                    "labels": {"premium": "₹15,000 / वर्ष", "coverage": "₹10,00,000 कवरेज"},
                },
                {
                    "id": "scene_2",
                    "duration_sec": 10,
                    "title": "2. अस्पताल का बिल आता है",
                    "visual_type": "bill_split",
                    "narration": "मान लीजिए 50,000 रुपये का अस्पताल बिल आता है और आपकी पॉलिसी में 5,000 रुपये का डेडक्टिबल है।",
                    "caption": "कुल बिल ₹50,000 • पॉलिसी डेडक्टिबल ₹5,000",
                    "labels": {"bill": 50000, "deductible": 5000, "covered": 45000},
                },
                {
                    "id": "scene_3",
                    "duration_sec": 11,
                    "title": "3. कौन कितना देगा? (सटीक गणित)",
                    "visual_type": "math_payout",
                    "narration": "पहले 5,000 रुपये आप अपनी जेब से देते हैं, और बाकी 45,000 रुपये बीमा कंपनी सीधे चुकाती है।",
                    "caption": "₹50,000 − ₹5,000 (आप) = ₹45,000 (बीमा कंपनी)",
                    "labels": {"bill": 50000, "deductible": 5000, "covered": 45000},
                },
                {
                    "id": "scene_4",
                    "duration_sec": 10,
                    "title": "4. प्लान चुनने का नियम",
                    "visual_type": "tradeoff_bars",
                    "narration": "जीरो डेडक्टिबल प्लान में सालाना प्रीमियम थोड़ा ज्यादा होता है, जबकि डेडक्टिबल वाला प्लान प्रीमियम कम रखता है।",
                    "caption": "₹0 डेडक्टिबल = पहले रुपये से क्लेम | ₹5,000 डेडक्टिबल = कम प्रीमियम",
                    "labels": {"zero_prem": 18900, "ded_prem": 13500},
                },
            ],
        }

    return {
        "video_id": "sample_deductible_en",
        "title": "How a Deductible & Health Claim Works",
        "subtitle": "₹50,000 Hospital Bill Walkthrough • Exact Code-Drawn Animation",
        "language": "en",
        "total_duration_sec": 40,
        "engine": "covach-canvas-code-animator-v1",
        "scenes": [
            {
                "id": "scene_1",
                "duration_sec": 9,
                "title": "1. Premium vs. Coverage Pool",
                "visual_type": "shield_flow",
                "narration": "You pay a predictable yearly premium, such as 15,000 rupees, to unlock up to 10 lakh rupees in hospital protection.",
                "caption": "Annual Premium ₹15,000 → unlocks ₹10,00,000 Protection Shield",
                "labels": {"premium": "₹15,000 / yr", "coverage": "₹10,00,000 Cover"},
            },
            {
                "id": "scene_2",
                "duration_sec": 10,
                "title": "2. A ₹50,000 Hospital Bill Arrives",
                "visual_type": "bill_split",
                "narration": "Suppose an approved hospital bill is 50,000 rupees, and your policy has a 5,000 rupee deductible.",
                "caption": "Hospital Invoice: ₹50,000 • Your Deductible Slice: ₹5,000",
                "labels": {"bill": 50000, "deductible": 5000, "covered": 45000},
            },
            {
                "id": "scene_3",
                "duration_sec": 11,
                "title": "3. Who Pays What? (Exact Math)",
                "visual_type": "math_payout",
                "narration": "You pay the first 5,000 rupees out of pocket. Your insurer then covers the remaining 45,000 rupees.",
                "caption": "₹50,000 Bill − ₹5,000 You Pay = ₹45,000 Insurer Pays (90%)",
                "labels": {"bill": 50000, "deductible": 5000, "covered": 45000},
            },
            {
                "id": "scene_4",
                "duration_sec": 10,
                "title": "4. Choosing Your Tradeoff",
                "visual_type": "tradeoff_bars",
                "narration": "A zero deductible plan covers claims from the first rupee, while a small deductible lowers your yearly premium.",
                "caption": "₹0 Deductible: ₹18,900/yr (1st-rupee cover) vs ₹5,000 Deductible: ₹13,500/yr",
                "labels": {"zero_prem": 18900, "ded_prem": 13500},
            },
        ],
    }


def synthesize_narration_wav(text: str, cache_key: str) -> Path | None:
    """Synthesize offline WAV audio via pyttsx3 (SAPI5) with disk cache."""
    settings = get_settings()
    cache_dir = settings.raw_data_dir.parent / "video_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{cache_key}:{text}".encode("utf-8")).hexdigest()[:16]
    out_path = cache_dir / f"{cache_key}_{digest}.wav"
    if out_path.exists() and out_path.stat().st_size > 1000:
        return out_path

    try:
        import pyttsx3

        engine = pyttsx3.init()
        engine.setProperty("rate", 168)
        engine.save_to_file(text, str(out_path))
        engine.runAndWait()
        if out_path.exists() and out_path.stat().st_size > 1000:
            return out_path
    except Exception as exc:
        logger.warning("Offline TTS synthesis unavailable: %s", exc)
    return None
