"""Speech-to-text.

Sarvam AI (Saarika) rather than Whisper — it handles Hindi with a Rajasthani
accent markedly better, which is the entire input surface for this system.
"""

from __future__ import annotations

from typing import Protocol

import httpx

from app.config import settings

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
    if settings.use_fake_stt:
        return FakeTranscriber()
    return SarvamTranscriber(settings.sarvam_api_key, settings.sarvam_model)
