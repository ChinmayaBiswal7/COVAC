"""Video explainer API endpoints (sample preview + scene audio narration)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.video.sample_explainer import get_sample_storyboard, synthesize_narration_wav

router = APIRouter(prefix="/api/video", tags=["video"])


@router.get("/sample")
def get_sample_video(lang: str = Query(default="en")):
    storyboard = get_sample_storyboard(lang=lang)
    for scene in storyboard["scenes"]:
        scene["audio_url"] = f"/api/video/sample/audio/{scene['id']}?lang={storyboard['language']}"
    return storyboard


@router.get("/sample/audio/{scene_id}")
def get_sample_scene_audio(scene_id: str, lang: str = Query(default="en")):
    storyboard = get_sample_storyboard(lang=lang)
    target = next((s for s in storyboard["scenes"] if s["id"] == scene_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Scene not found")
    wav_path = synthesize_narration_wav(target["narration"], f"{storyboard['video_id']}_{scene_id}")
    if not wav_path:
        raise HTTPException(status_code=503, detail="Audio synthesis unavailable on this host")
    return FileResponse(path=str(wav_path), media_type="audio/wav", filename=f"{scene_id}.wav")
