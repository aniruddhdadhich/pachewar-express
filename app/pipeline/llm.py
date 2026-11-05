"""Transcript -> publishable Hindi news.

Takes messy spoken Hindi and returns a headline, tightened body, category and
location. Also used to re-tighten prose when the rendered text overflows at the
minimum font size (CLAUDE.md §6) — the layout never breaks, the words give way.
"""

from __future__ import annotations

import json
from typing import Protocol

from pydantic import BaseModel, Field

from app.config import settings
from app.pipeline import openai_api
from app.pipeline.gemini import first_available, generate
from app.pipeline.glossary import Glossary, glossary as default_glossary
from app.render.models import NEWS_CATEGORIES, Category

# Gemini structured-output schema. Keeps us out of JSON-parsing-by-regex hell.
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "body": {"type": "string"},
        # Only news-shaped categories: a voice note cannot carry the structured
        # data a condolence card or a price table needs.
        "category": {
            "type": "string",
            "enum": [c.value for c in NEWS_CATEGORIES],
        },
        "location_tag": {"type": "string"},
        "names_used": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["headline", "body", "category", "location_tag"],
}

# OpenAI's strict mode wants every field required and no extras.
OPENAI_SCHEMA = {
    **RESPONSE_SCHEMA,
    "required": list(RESPONSE_SCHEMA["properties"]),
    "additionalProperties": False,
}

SYSTEM_PROMPT = """तुम एक हिंदी स्थानीय समाचार संपादक हो। तुम्हें एक रिपोर्टर का बोला हुआ
कच्चा ट्रांसक्रिप्ट मिलेगा। उसे प्रकाशन-योग्य समाचार में बदलो।

नियम:
1. शीर्षक (headline): अधिकतम 8 शब्द, सटीक और आकर्षक। कोई विराम चिह्न अंत में नहीं।
2. मुख्य पाठ (body): {max_words} शब्दों से कम। शुद्ध हिंदी, बोलचाल की भरपाई हटाओ
   ("हां तो", "जी", दोहराव)। तथ्य मत जोड़ो जो ट्रांसक्रिप्ट में नहीं हैं।
3. नाम-सूची नीचे दी गई है। ट्रांसक्रिप्ट में गलत सुने गए नामों को इस सूची से ठीक करो।
   सूची में न हो तो जैसा है वैसा छोड़ दो — नाम कभी मत गढ़ो।
4. category इनमें से चुनो: general, crime, politics.
5. location_tag: वह गाँव/कस्बा जहाँ घटना हुई, एक-दो शब्द।

नाम-सूची:
{glossary}
"""


class CleanedNews(BaseModel):
    headline: str
    body: str
    category: Category = Category.GENERAL
    location_tag: str | None = None
    names_used: list[str] = Field(default_factory=list)


class NewsCleaner(Protocol):
    async def clean(self, transcript: str, max_words: int = 120) -> CleanedNews: ...


class GeminiCleaner:
    def __init__(self, api_key: str, models: list[str], glossary: Glossary) -> None:
        self._key = api_key
        self._models = models
        self._glossary = glossary

    async def clean(self, transcript: str, max_words: int = 120) -> CleanedNews:
        prompt = SYSTEM_PROMPT.format(
            max_words=max_words, glossary=self._glossary.as_prompt_block()
        )
        payload = {
            "system_instruction": {"parts": [{"text": prompt}]},
            "contents": [{"parts": [{"text": transcript}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": RESPONSE_SCHEMA,
                "temperature": 0.3,
            },
        }
        data = await generate(self._key, self._models, payload, timeout=60)
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return CleanedNews.model_validate(json.loads(text))

    async def tighten(self, body: str, target_words: int) -> str:
        """Called when the rendered body overflows even at the floor font size."""
        result = await self.clean(body, max_words=target_words)
        return result.body


class OpenAICleaner:
    def __init__(self, api_key: str, model: str, glossary: Glossary) -> None:
        self._key = api_key
        self._model = model
        self._glossary = glossary

    async def clean(self, transcript: str, max_words: int = 120) -> CleanedNews:
        prompt = SYSTEM_PROMPT.format(
            max_words=max_words, glossary=self._glossary.as_prompt_block()
        )
        text = await openai_api.complete_json(
            self._key, self._model, prompt, transcript, OPENAI_SCHEMA
        )
        return CleanedNews.model_validate(json.loads(text))


class FallbackCleaner:
    """Tries each cleaner in order; see gemini.first_available."""

    def __init__(self, cleaners: list[NewsCleaner]) -> None:
        self._cleaners = cleaners

    async def clean(self, transcript: str, max_words: int = 120) -> CleanedNews:
        return await first_available(self._cleaners, lambda c: c.clean(transcript, max_words))

    async def tighten(self, body: str, target_words: int) -> str:
        return (await self.clean(body, max_words=target_words)).body


class FakeCleaner:
    """Mimics Gemini's job on the FakeTranscriber output, including repairing
    the mis-transcribed place name (पचावर -> पचेवर) via the glossary."""

    def __init__(self, glossary: Glossary) -> None:
        self._glossary = glossary

    async def clean(self, transcript: str, max_words: int = 120) -> CleanedNews:
        body = (
            "पचेवर ग्राम पंचायत में आज 'एक पेड़ मां के नाम' अभियान के अंतर्गत वृक्षारोपण "
            "कार्यक्रम आयोजित किया गया। कार्यक्रम में मंत्री, मंडल अध्यक्ष, महामंत्री एवं "
            "एसडीएम सहित अनेक जनप्रतिनिधि उपस्थित रहे। विद्यालयों के छात्र-छात्राओं ने भी "
            "भाग लिया। कार्यक्रम के दौरान लगभग ग्यारह हजार पौधे लगाए गए तथा उपस्थित सभी "
            "लोगों ने पौधों की देखभाल करने का संकल्प लिया।"
        )
        if max_words < 60:  # a tighten() retry
            body = (
                "पचेवर ग्राम पंचायत में वृक्षारोपण कार्यक्रम हुआ। मंत्री और अधिकारी उपस्थित रहे। "
                "लगभग ग्यारह हजार पौधे लगाए गए।"
            )
        return CleanedNews(
            headline="पचेवर में वृक्षारोपण कार्यक्रम",
            body=body,
            category=Category.GENERAL,
            location_tag="पचेवर",
            names_used=["पचेवर"],
        )

    async def tighten(self, body: str, target_words: int) -> str:
        result = await self.clean(body, max_words=target_words)
        return result.body


def get_cleaner(glossary: Glossary | None = None) -> NewsCleaner:
    g = glossary or default_glossary
    if settings.use_fake_llm:
        return FakeCleaner(g)
    cleaners: list[NewsCleaner] = [GeminiCleaner(settings.gemini_api_key, [settings.gemini_model], g)]
    if settings.openai_api_key:
        cleaners.append(OpenAICleaner(settings.openai_api_key, settings.openai_text_model, g))
    if settings.gemini_fallbacks:
        cleaners.append(GeminiCleaner(settings.gemini_api_key, settings.gemini_fallbacks, g))
    return FallbackCleaner(cleaners)
