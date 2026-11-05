"""Speech-to-text.

Sarvam AI (Saarika) rather than Whisper — it handles Hindi with a Rajasthani
accent markedly better, which is the entire input surface for this system.
"""

from __future__ import annotations

import base64
from typing import Protocol

import httpx

from app.config import settings
from app.pipeline import openai_api
from app.pipeline.gemini import first_available, generate

SARVAM_URL = "https://api.sarvam.ai/speech-to-text"


class Transcriber(Protocol):
    async def transcribe(self, audio: bytes, mime_type: str = "audio/ogg") -> str: ...


class SarvamTranscriber:
    def __init__(self, api_key: str, model: str) -> None:
        self._key = api_key
        self._model = model

    async def transcribe(self, audio: bytes, mime_type: str = "audio/ogg") -> str:
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                SARVAM_URL,
                headers={"api-subscription-key": self._key},
                files={"file": ("note.ogg", audio, mime_type)},
                data={"model": self._model, "language_code": "hi-IN"},
            )
            response.raise_for_status()
            return response.json()["transcript"].strip()


class GeminiTranscriber:
    """Gemini 2.x Flash accepts audio natively, so it can do the job Sarvam does
    without a second vendor or a second key.

    Kept as a plain Transcriber (audio -> text) rather than folded into the
    cleanup call, because the pipeline needs the raw transcript: a correction
    re-runs cleanup on `transcript + सुधार`, with no audio in hand.

    Sarvam was chosen for Rajasthani-accented Hindi and stays available — run
    both on his real voice notes before settling on either.
    """

    PROMPT = (
        "इस ऑडियो को हिंदी (देवनागरी) में अक्षरशः लिखो। "
        "कोई अनुवाद, सारांश, टिप्पणी या विराम-सुधार मत जोड़ो। "
        "सिर्फ़ बोला गया पाठ लौटाओ।"
    )

    def __init__(self, api_key: str, models: list[str]) -> None:
        self._key = api_key
        self._models = models

    async def transcribe(self, audio: bytes, mime_type: str = "audio/ogg") -> str:
        payload = {
            "contents": [
                {
                    "parts": [
                        {"inline_data": {"mime_type": mime_type,
                                         "data": base64.b64encode(audio).decode()}},
                        {"text": self.PROMPT},
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.0},
        }
        data = await generate(self._key, self._models, payload, timeout=120)
        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini returned no transcript (audio may be unsupported)")
        return candidates[0]["content"]["parts"][0]["text"].strip()


class OpenAITranscriber:
    def __init__(self, api_key: str, model: str) -> None:
        self._key = api_key
        self._model = model

    async def transcribe(self, audio: bytes, mime_type: str = "audio/ogg") -> str:
        return await openai_api.transcribe(self._key, self._model, audio, mime_type)


class FallbackTranscriber:
    """Tries each transcriber in order; see gemini.first_available."""

    def __init__(self, transcribers: list[Transcriber]) -> None:
        self._transcribers = transcribers

    async def transcribe(self, audio: bytes, mime_type: str = "audio/ogg") -> str:
        return await first_available(self._transcribers, lambda t: t.transcribe(audio, mime_type))


class FakeTranscriber:
    """Stands in for Sarvam. Deliberately returns messy, run-on speech with a
    mangled place name, because that is what the LLM cleanup step must fix."""

    TRANSCRIPT = (
        "हां तो आज पचावर ग्राम पंचायत में एक पेड़ मां के नाम कार्यक्रम हुआ है वृक्षारोपण का "
        "कार्यक्रम था उसमें मंत्री जी आए थे और मंडल अध्यक्ष महामंत्री एसडीएम साहब भी थे "
        "स्कूल के बच्चे भी थे छात्र छात्राएं और लगभग ग्यारह हजार पौधे लगाए गए हैं "
        "सब लोगों ने पौधों की देखभाल करने का संकल्प भी लिया है"
    )

    def __init__(self, transcript: str | None = None) -> None:
        self.transcript = transcript or self.TRANSCRIPT

    async def transcribe(self, audio: bytes, mime_type: str = "audio/ogg") -> str:
        return self.transcript


def get_transcriber() -> Transcriber:
    """Sarvam if provisioned, else Gemini audio, else the fake. This ordering
    means the MVP runs on one Gemini key, and adding a Sarvam key later switches
    transcription over without touching any other code."""
    if settings.force_fakes:
        return FakeTranscriber()
    if settings.sarvam_api_key:
        return SarvamTranscriber(settings.sarvam_api_key, settings.sarvam_model)
    if settings.gemini_api_key:
        chain: list[Transcriber] = [GeminiTranscriber(settings.gemini_api_key, [settings.gemini_model])]
        if settings.openai_api_key:
            chain.append(OpenAITranscriber(settings.openai_api_key, settings.openai_transcribe_model))
        if settings.gemini_fallbacks:
            chain.append(GeminiTranscriber(settings.gemini_api_key, settings.gemini_fallbacks))
        return FallbackTranscriber(chain)
    return FakeTranscriber()
