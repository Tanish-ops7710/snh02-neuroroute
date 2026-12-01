from dataclasses import dataclass
import time
from typing import Any, Optional, Type
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import BaseModel

from app.core.config import Settings, get_settings


class GeminiServiceError(Exception):
    """Base exception for Gemini service failures."""


class GeminiConfigurationError(GeminiServiceError):
    """Raised when Gemini API key or model configuration is missing."""


class GeminiTimeoutError(GeminiServiceError):
    """Raised when a Gemini API request times out."""


class GeminiAPIError(GeminiServiceError):
    """Raised when the Gemini API returns an error."""


class GeminiMalformedResponseError(GeminiServiceError):
    """Raised when Gemini returns an empty or unparseable response."""


@dataclass
class GeminiTextResult:
    """Text generation output along with optional token usage metadata."""

    text: str
    model: str
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None


class GeminiService:
    """Modular wrapper around the official google-genai SDK."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        client: Optional[Any] = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = client

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client

        api_key = self._settings.GEMINI_API_KEY.strip()
        if not api_key or api_key == "your_gemini_api_key_here":
            raise GeminiConfigurationError(
                "GEMINI_API_KEY is not configured on the backend."
            )

        timeout_ms = max(1000, int(self._settings.GEMINI_TIMEOUT_SECONDS * 1000))
        self._client = genai.Client(
            api_key=api_key,
            http_options=genai_types.HttpOptions(timeout=timeout_ms),
        )
        return self._client

    @property
    def model_name(self) -> str:
        return self._settings.GEMINI_MODEL

    @property
    def fast_model_name(self) -> str:
        return self._settings.GEMINI_FAST_MODEL

    def _call_with_retry(
        self,
        model: str,
        prompt: str,
        config: genai_types.GenerateContentConfig,
    ) -> Any:
        client = self._get_client()
        max_retries = max(0, self._settings.GEMINI_MAX_RETRIES)
        base_delay = max(0.1, self._settings.GEMINI_RETRY_BASE_DELAY_SECONDS)
        last_exc: Optional[Exception] = None

        for attempt in range(max_retries + 1):
            try:
                return client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=config,
                )
            except TimeoutError as exc:
                last_exc = GeminiTimeoutError("Gemini API request timed out.")
                last_exc.__cause__ = exc
            except genai_errors.APIError as exc:
                status_code = getattr(exc, "code", None)
                message = getattr(exc, "message", None) or str(exc)
                is_timeout = (
                    "timeout" in message.lower()
                    or "deadline" in message.lower()
                    or status_code == 504
                )
                is_transient = status_code in (429, 503, 504) or is_timeout
                last_exc = (
                    GeminiTimeoutError("Gemini API request timed out.")
                    if is_timeout
                    else GeminiAPIError(f"Gemini API error ({status_code}): {message}")
                )
                last_exc.__cause__ = exc
                if not is_transient:
                    raise last_exc from exc
            except Exception as exc:
                if "timeout" in str(exc).lower():
                    last_exc = GeminiTimeoutError("Gemini API request timed out.")
                    last_exc.__cause__ = exc
                else:
                    raise GeminiAPIError(f"Unexpected Gemini client error: {exc}") from exc

            if attempt < max_retries:
                time.sleep(base_delay * (2**attempt))

        assert last_exc is not None
        raise last_exc

    def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        model_override: Optional[str] = None,
        temperature: float = 0.2,
    ) -> GeminiTextResult:
        """Generate a text response using Gemini and extract token usage if present."""
        target_model = model_override or self._settings.GEMINI_MODEL
        config = genai_types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_instruction,
        )
        response = self._call_with_retry(target_model, prompt, config)
        text = getattr(response, "text", None)
        if not text or not text.strip():
            raise GeminiMalformedResponseError("Gemini returned an empty response.")

        usage = getattr(response, "usage_metadata", None)
        return GeminiTextResult(
            text=text.strip(),
            model=target_model,
            prompt_tokens=getattr(usage, "prompt_token_count", None) if usage else None,
            completion_tokens=(
                getattr(usage, "candidates_token_count", None) if usage else None
            ),
            total_tokens=getattr(usage, "total_token_count", None) if usage else None,
        )

    def generate_multimodal(
        self,
        prompt: str,
        media_bytes: bytes,
        mime_type: str,
        system_instruction: Optional[str] = None,
        model_override: Optional[str] = None,
        temperature: float = 0.2,
    ) -> GeminiTextResult:
        """Generate a response from text + image/audio bytes using Gemini."""
        target_model = model_override or self._settings.GEMINI_MODEL
        config = genai_types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_instruction,
        )
        media_part = genai_types.Part.from_bytes(
            data=media_bytes, mime_type=mime_type
        )
        client = self._get_client()
        max_retries = max(0, self._settings.GEMINI_MAX_RETRIES)
        base_delay = max(0.1, self._settings.GEMINI_RETRY_BASE_DELAY_SECONDS)
        last_exc: Optional[Exception] = None

        for attempt in range(max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=target_model,
                    contents=[prompt, media_part],
                    config=config,
                )
                break
            except TimeoutError as exc:
                last_exc = GeminiTimeoutError("Gemini API request timed out.")
                last_exc.__cause__ = exc
            except genai_errors.APIError as exc:
                status_code = getattr(exc, "code", None)
                message = getattr(exc, "message", None) or str(exc)
                is_timeout = (
                    "timeout" in message.lower()
                    or "deadline" in message.lower()
                    or status_code == 504
                )
                is_transient = status_code in (429, 503, 504) or is_timeout
                last_exc = (
                    GeminiTimeoutError("Gemini API request timed out.")
                    if is_timeout
                    else GeminiAPIError(f"Gemini API error ({status_code}): {message}")
                )
                last_exc.__cause__ = exc
                if not is_transient:
                    raise last_exc from exc
            except Exception as exc:
                if "timeout" in str(exc).lower():
                    last_exc = GeminiTimeoutError("Gemini API request timed out.")
                    last_exc.__cause__ = exc
                else:
                    raise GeminiAPIError(f"Unexpected Gemini client error: {exc}") from exc

            if attempt < max_retries:
                time.sleep(base_delay * (2**attempt))
        else:
            assert last_exc is not None
            raise last_exc

        text = getattr(response, "text", None)
        if not text or not text.strip():
            raise GeminiMalformedResponseError("Gemini returned an empty response.")

        usage = getattr(response, "usage_metadata", None)
        return GeminiTextResult(
            text=text.strip(),
            model=target_model,
            prompt_tokens=getattr(usage, "prompt_token_count", None) if usage else None,
            completion_tokens=(
                getattr(usage, "candidates_token_count", None) if usage else None
            ),
            total_tokens=getattr(usage, "total_token_count", None) if usage else None,
        )

    def generate_structured(
        self,
        prompt: str,
        response_schema: Type[BaseModel],
        system_instruction: Optional[str] = None,
    ) -> str:
        """Call Gemini and return raw JSON text constrained by response_schema."""
        client = self._get_client()
        config = genai_types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=response_schema,
            temperature=0.1,
            system_instruction=system_instruction,
        )

        max_retries = max(0, self._settings.GEMINI_MAX_RETRIES)
        base_delay = max(0.1, self._settings.GEMINI_RETRY_BASE_DELAY_SECONDS)
        last_exc: Optional[Exception] = None

        for attempt in range(max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=self._settings.GEMINI_MODEL,
                    contents=prompt,
                    config=config,
                )
                break
            except TimeoutError as exc:
                last_exc = GeminiTimeoutError("Gemini API request timed out.")
                last_exc.__cause__ = exc
            except genai_errors.APIError as exc:
                status_code = getattr(exc, "code", None)
                message = getattr(exc, "message", None) or str(exc)
                is_timeout = "timeout" in message.lower() or "deadline" in message.lower() or status_code == 504
                is_transient = status_code in (429, 503, 504) or is_timeout
                last_exc = (
                    GeminiTimeoutError("Gemini API request timed out.")
                    if is_timeout
                    else GeminiAPIError(f"Gemini API error ({status_code}): {message}")
                )
                last_exc.__cause__ = exc
                if not is_transient:
                    raise last_exc from exc
            except Exception as exc:
                if "timeout" in str(exc).lower():
                    last_exc = GeminiTimeoutError("Gemini API request timed out.")
                    last_exc.__cause__ = exc
                else:
                    raise GeminiAPIError(f"Unexpected Gemini client error: {exc}") from exc

            if attempt < max_retries:
                time.sleep(base_delay * (2**attempt))
        else:
            assert last_exc is not None
            raise last_exc

        text = getattr(response, "text", None)
        if not text or not text.strip():
            raise GeminiMalformedResponseError(
                "Gemini returned an empty response."
            )
        usage = getattr(response, "usage_metadata", None)
        self._last_structured_usage = (
            self._settings.GEMINI_MODEL,
            getattr(usage, "prompt_token_count", None) if usage else None,
            getattr(usage, "candidates_token_count", None) if usage else None,
            getattr(usage, "total_token_count", None) if usage else None,
        )
        return text
