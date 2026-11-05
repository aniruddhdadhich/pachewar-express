"""Settings.

Every external service has a fake. If a credential is missing the adapter falls
back to its fake automatically, so the full loop runs end-to-end with nothing
provisioned. Going live is setting env vars — not changing code.
"""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ── WhatsApp Cloud API (Meta) ──
    wa_token: str = ""
    wa_phone_number_id: str = ""
    wa_verify_token: str = "dev-verify-token"
    wa_app_secret: str = ""
    wa_api_version: str = "v21.0"

    # ── Sarvam AI (Saarika) — Hindi + Rajasthani accent STT ──
    sarvam_api_key: str = ""
    sarvam_model: str = "saarika:v2.5"

    # ── Gemini ──
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    # Tried in order when a model is out of quota or overloaded. Each model has
    # its own daily quota. Comma-separated. Before adding one, check it stays
    # faithful: gemini-3.1-flash-lite invented "मुख्य अतिथि" in a test story.
    gemini_fallback_models: str = "gemini-2.5-flash-lite"

    # ── OpenAI — first fallback once Gemini's free quota is gone ──
    openai_api_key: str = ""
    # Chosen on Hindi test notes, not price. gpt-4o-mini-transcribe and
    # gpt-transcribe heard "नई सड़क" as "नए सरपंच"; gpt-4o-mini invented whole
    # paragraphs. Re-test faithfulness before swapping either.
    openai_transcribe_model: str = "gpt-4o-transcribe"
    openai_text_model: str = "gpt-5.4-mini"

    # ── Distribution ──
    # Off by default: right now the only distribution channel is the WhatsApp
    # Channel, which he forwards to by hand. The Instagram and Facebook
    # adapters are written and tested but dormant until these flip on — see
    # CLAUDE.md. Turning them on also requires the Meta credentials below.
    enable_instagram: bool = False
    enable_facebook: bool = False

    # ── Meta Graph API — Instagram + Facebook Page publishing ──
    meta_page_id: str = ""
    meta_page_token: str = ""  # Page access token, NOT the WhatsApp token
    meta_ig_user_id: str = ""  # IG Business/Creator account id linked to the Page

    # ── Supabase Storage ──
    # Not optional for Instagram: the Graph API takes only a public image_url,
    # never raw bytes. No public bucket means no IG publishing, full stop.
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "pamphlets"

    # ── Pamphlet design ──
    # Theme for news stories (general / crime / politics): a file in
    # app/templates/themes/. Cards and tables keep their own templates.
    pamphlet_theme: str = "akhbaar_leheriya"

    # ── Local storage (source photos, render archive) ──
    media_dir: Path = ROOT / "out" / "media"
    render_dir: Path = ROOT / "out" / "renders"

    # Force fakes even when credentials exist (useful for tests).
    force_fakes: bool = False

    @property
    def gemini_fallbacks(self) -> list[str]:
        return [m.strip() for m in self.gemini_fallback_models.split(",") if m.strip()]

    @property
    def use_fake_stt(self) -> bool:
        # Gemini transcribes audio natively, so a Gemini key alone is enough.
        return self.force_fakes or not (self.sarvam_api_key or self.gemini_api_key)

    @property
    def use_fake_llm(self) -> bool:
        return self.force_fakes or not self.gemini_api_key

    @property
    def use_fake_whatsapp(self) -> bool:
        return self.force_fakes or not (self.wa_token and self.wa_phone_number_id)

    @property
    def use_fake_storage(self) -> bool:
        return self.force_fakes or not (self.supabase_url and self.supabase_service_key)

    @property
    def use_fake_instagram(self) -> bool:
        return self.force_fakes or not (self.meta_ig_user_id and self.meta_page_token)

    @property
    def use_fake_facebook(self) -> bool:
        return self.force_fakes or not (self.meta_page_id and self.meta_page_token)

    @property
    def active_platforms(self) -> list[str]:
        """Which social platforms auto-publish. Empty means Channel-only."""
        enabled = []
        if self.enable_instagram:
            enabled.append("instagram")
        if self.enable_facebook:
            enabled.append("facebook")
        return enabled

    def missing_credentials(self) -> list[str]:
        missing = []
        if not self.wa_token or not self.wa_phone_number_id:
            missing.append("WhatsApp Cloud API (WA_TOKEN, WA_PHONE_NUMBER_ID)")
        if not (self.sarvam_api_key or self.gemini_api_key):
            missing.append("Speech-to-text (SARVAM_API_KEY, or GEMINI_API_KEY for Gemini audio)")
        if not self.gemini_api_key:
            missing.append("Gemini (GEMINI_API_KEY)")
        if not (self.supabase_url and self.supabase_service_key):
            missing.append("Supabase Storage (SUPABASE_URL, SUPABASE_SERVICE_KEY)")
        if not self.meta_page_token:
            missing.append("Meta Graph API (META_PAGE_TOKEN, META_PAGE_ID, META_IG_USER_ID)")
        return missing


settings = Settings()
