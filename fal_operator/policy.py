from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class TaskProfile:
    intent: str
    category: str | None
    modality: str
    query: str
    keywords: list[str]
    needs_media_input: bool


def classify_task(intent: str, files: list[str] | None = None) -> TaskProfile:
    text = intent.lower().strip()
    file_exts = [Path(item).suffix.lower() for item in (files or [])]
    has_media_file = bool(file_exts)

    def has_any(*parts: str) -> bool:
        return any(part in text for part in parts)

    if has_any("transcribe", "speech to text", "speech-to-text", "ocr audio", "subtitle"):
        return TaskProfile(intent, "speech-to-text", "audio", text, ["speech-to-text", "transcription"], True)
    if has_any("text to speech", "tts", "voice over", "voiceover", "narration", "speak"):
        return TaskProfile(intent, "text-to-speech", "audio", text, ["text-to-speech", "voice"], False)
    if has_any("image to video", "animate", "turn this image into video") or (
        has_any("video") and any(ext in {".png", ".jpg", ".jpeg", ".webp"} for ext in file_exts)
    ):
        return TaskProfile(intent, "image-to-video", "video", text, ["image-to-video", "video"], True)
    if has_any("video") and not any(ext in {".png", ".jpg", ".jpeg", ".webp"} for ext in file_exts):
        return TaskProfile(intent, "text-to-video", "video", text, ["text-to-video", "video"], False)
    if has_any("edit", "restyle", "inpaint", "remove background", "remove object", "background removal") or (
        has_media_file and has_any("background", "style transfer", "restyle")
    ):
        return TaskProfile(intent, "image-to-image", "image", text, ["image editing", "image-to-image"], True)
    if has_any("upscale", "super resolution", "enhance"):
        return TaskProfile(intent, None, "image", text, ["upscale", "super resolution"], True)
    if has_any("restore", "deblur", "denoise", "face restoration"):
        return TaskProfile(intent, None, "image", text, ["restore", "deblur", "denoise"], True)
    if has_any("try-on", "try on", "garment", "fashion"):
        return TaskProfile(intent, None, "image", text, ["try-on", "fashion", "garment"], True)
    if has_any("3d", "mesh", "model generation"):
        return TaskProfile(intent, None, "3d", text, ["3d", "mesh", "image-to-3d"], bool(file_exts))
    if has_any("vision", "ocr", "analyze image", "detect", "segment", "caption", "what is in this"):
        return TaskProfile(intent, None, "vision", text, ["vision", "ocr", "detection", "caption"], True)
    if has_any("train", "lora", "fine-tune", "finetune"):
        return TaskProfile(intent, None, "train", text, ["training", "lora", "fine-tune"], True)
    if any(ext in {".png", ".jpg", ".jpeg", ".webp"} for ext in file_exts):
        return TaskProfile(intent, "image-to-image", "image", text, ["image-to-image", "image editing"], True)
    return TaskProfile(intent, "text-to-image", "image", text, ["text-to-image", "image"], False)


def rank_candidates(
    models: list[dict[str, Any]],
    profile: TaskProfile,
    *,
    budget: float | None = None,
) -> list[dict[str, Any]]:
    ranked: list[dict[str, Any]] = []
    for model in models:
        endpoint = str(model.get("endpoint_id", ""))
        title = str(model.get("display_name", endpoint))
        category = str(model.get("category", "") or "")
        text_blob = " ".join(
            str(part)
            for part in (
                endpoint,
                title,
                model.get("description", ""),
                " ".join(model.get("tags", []) or []),
                category,
            )
        ).lower()
        score = 0.0
        reasons: list[str] = []

        if profile.category and category == profile.category:
            score += 40
            reasons.append(f"category matches {profile.category}")
        elif profile.category and profile.category in text_blob:
            score += 20
            reasons.append("category-related match")

        hits = sum(1 for keyword in profile.keywords if keyword.lower() in text_blob)
        if hits:
            score += hits * 10
            reasons.append(f"matched {hits} task keywords")

        pricing = extract_pricing(model)
        if pricing["unit_price"] is not None:
            if budget is not None:
                if pricing["unit_price"] <= budget:
                    score += 8
                    reasons.append("within budget")
                else:
                    score -= 8
                    reasons.append("above stated budget")
            score += max(0.0, 12.0 - min(pricing["unit_price"], 12.0))
        else:
            reasons.append("pricing unavailable")

        if model.get("is_public") is True:
            score += 2
        if model.get("featured") or model.get("highlighted"):
            score += 4
            reasons.append("featured")

        ranked.append(
            {
                **model,
                "score": round(score, 2),
                "ranking_reasons": reasons,
                "pricing_summary": pricing,
            }
        )

    ranked.sort(key=lambda item: (item.get("score", 0.0), _pricing_sort_key(item)), reverse=True)
    return ranked


def choose_probe_candidate(candidates: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not candidates:
        return None
    return min(candidates, key=lambda item: (_probe_price(item), -float(item.get("score", 0.0))))


def is_async_task(profile: TaskProfile, arguments: dict[str, Any]) -> bool:
    if profile.modality in {"video", "3d", "train"}:
        return True
    duration = arguments.get("duration")
    if isinstance(duration, str) and duration.isdigit():
        return int(duration) > 5
    if isinstance(duration, (int, float)):
        return duration > 5
    return False


def should_confirm_expensive_run(candidate: dict[str, Any], *, budget: float | None = None) -> bool:
    pricing = extract_pricing(candidate)
    unit_price = pricing["unit_price"]
    unit = pricing["unit"] or ""
    if unit_price is None:
        return False
    if budget is not None and unit_price > budget:
        return True
    if "second" in unit:
        return unit_price >= 0.2
    return unit_price >= 0.05


def extract_pricing(model: dict[str, Any]) -> dict[str, Any]:
    pricing = model.get("pricing") or model
    if isinstance(pricing, list) and pricing:
        pricing = pricing[0]
    unit_price = None
    unit = None
    currency = None
    if isinstance(pricing, dict):
        for key in ("unit_price", "price"):
            value = pricing.get(key)
            if isinstance(value, (int, float)):
                unit_price = float(value)
                break
            if isinstance(value, str):
                try:
                    unit_price = float(value)
                    break
                except ValueError:
                    pass
        unit = pricing.get("unit") or pricing.get("billing_unit")
        currency = pricing.get("currency", "USD")
    return {"unit_price": unit_price, "unit": unit, "currency": currency}


def _probe_price(item: dict[str, Any]) -> tuple[float, float]:
    pricing = extract_pricing(item)
    value = pricing["unit_price"]
    if value is None:
        return (9999.0, -float(item.get("score", 0.0)))
    return (value, -float(item.get("score", 0.0)))


def _pricing_sort_key(item: dict[str, Any]) -> float:
    pricing = extract_pricing(item)
    value = pricing["unit_price"]
    return 0.0 if value is None else 100.0 - value
