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

    # ── Local storage (Supabase Storage replaces this later) ──
    media_dir: Path = ROOT / "out" / "media"
    render_dir: Path = ROOT / "out" / "renders"

    # Force fakes even when credentials exist (useful for tests).
    force_fakes: bool = False

    @property
    def use_fake_stt(self) -> bool:
        return self.force_fakes or not self.sarvam_api_key

    @property
    def use_fake_llm(self) -> bool:
        return self.force_fakes or not self.gemini_api_key

    @property
    def use_fake_whatsapp(self) -> bool:
        return self.force_fakes or not (self.wa_token and self.wa_phone_number_id)

    def missing_credentials(self) -> list[str]:
        missing = []
        if not self.wa_token or not self.wa_phone_number_id:
            missing.append("WhatsApp Cloud API (WA_TOKEN, WA_PHONE_NUMBER_ID)")
        if not self.sarvam_api_key:
            missing.append("Sarvam STT (SARVAM_API_KEY)")
        if not self.gemini_api_key:
            missing.append("Gemini (GEMINI_API_KEY)")
        return missing


settings = Settings()
