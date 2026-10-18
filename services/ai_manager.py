"""
AI Manager Module (services/ai_manager.py)
Multi-Provider Universal AI Engine for YouTube Niche & Analyze Pro.

Supports:
1. Google Gemini API (gemini-1.5-flash, gemini-1.5-pro, gemini-2.0-flash, etc.)
2. OpenAI ChatGPT (gpt-4o, gpt-4o-mini, gpt-3.5-turbo, etc.)
3. DeepSeek (deepseek-chat, deepseek-reasoner, deepseek-v3, deepseek-r1)
4. Custom Base URL (OpenAI-compatible endpoints: ChiaSeGPU, ViLao AI, OpenRouter, Ollama, vLLM, etc.)

Features:
- Secure config load/save to config.json with atomic writing.
- Unified interface `generate_text` returning structured AIResponse.
- Safe API key masking for UI display.
- One-click `test_connection` to verify provider status.
- Cross-platform compatible (macOS & Windows).
"""

import json
import logging
import os
import tempfile
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import requests

logger = logging.getLogger(__name__)


class AIProvider(str, Enum):
    """Supported AI Providers."""
    GEMINI = "gemini"
    OPENAI = "openai"
    DEEPSEEK = "deepseek"
    CUSTOM = "custom"


# Recommended model choices per provider
RECOMMENDED_MODELS: Dict[str, List[str]] = {
    AIProvider.GEMINI.value: [
        "gemini-3.5-flash",
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-1.5-flash",
    ],
    AIProvider.OPENAI.value: [
        "gpt-4o-mini",
        "gpt-4o",
        "gpt-3.5-turbo",
        "o1-mini",
    ],
    AIProvider.DEEPSEEK.value: [
        "deepseek-chat",
        "deepseek-reasoner",
    ],
    AIProvider.CUSTOM.value: [
        "gpt-4o-mini",
        "gpt-4o",
        "deepseek-chat",
        "claude-3-5-sonnet",
        "llama-3.1-70b",
    ],
}

# Default endpoints and settings
DEFAULT_PROVIDER_SETTINGS: Dict[str, Dict[str, Any]] = {
    AIProvider.GEMINI.value: {
        "model": "gemini-3.5-flash",
        "base_url": "https://generativelanguage.googleapis.com",
        "timeout": 60,
        "temperature": 0.7,
        "max_tokens": 4096,
    },
    AIProvider.OPENAI.value: {
        "model": "gpt-4o-mini",
        "base_url": "https://api.openai.com/v1",
        "timeout": 60,
        "temperature": 0.7,
        "max_tokens": 4096,
    },
    AIProvider.DEEPSEEK.value: {
        "model": "deepseek-chat",
        "base_url": "https://api.deepseek.com",
        "timeout": 60,
        "temperature": 0.7,
        "max_tokens": 4096,
    },
    AIProvider.CUSTOM.value: {
        "model": "gpt-4o-mini",
        "base_url": "",
        "timeout": 60,
        "temperature": 0.7,
        "max_tokens": 4096,
    },
}


@dataclass
class ProviderConfig:
    """Configuration for a specific AI provider."""
    provider: str
    api_key: str = ""
    model: str = ""
    base_url: str = ""
    timeout: int = 60
    temperature: float = 0.7
    max_tokens: int = 4096

    def to_dict(self) -> Dict[str, Any]:
        return {
            "api_key": self.api_key,
            "model": self.model,
            "base_url": self.base_url,
            "timeout": self.timeout,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }

    @classmethod
    def from_dict(cls, provider: str, data: Dict[str, Any]) -> "ProviderConfig":
        defaults = DEFAULT_PROVIDER_SETTINGS.get(provider, {})
        return cls(
            provider=provider,
            api_key=data.get("api_key", ""),
            model=data.get("model") or defaults.get("model", ""),
            base_url=data.get("base_url") if "base_url" in data else defaults.get("base_url", ""),
            timeout=int(data.get("timeout") or defaults.get("timeout", 60)),
            temperature=float(data.get("temperature", defaults.get("temperature", 0.7))),
            max_tokens=int(data.get("max_tokens") or defaults.get("max_tokens", 4096)),
        )


@dataclass
class AIResponse:
    """Standardized response from any AI provider."""
    text: str
    provider: str
    model: str
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    latency_sec: float = 0.0
    success: bool = True
    error: Optional[str] = None
    raw_response: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def mask_api_key(key: str) -> str:
    """
    Mask an API key for safe UI display or logging.
    e.g., 'AIzaSyAB1234567890XYZ' -> 'AIza...0XYZ'
    """
    if not key:
        return ""
    key = key.strip()
    if len(key) <= 8:
        return "***"
    return f"{key[:4]}...{key[-4:]}"


class AIManager:
    """
    Universal Multi-AI Engine and Configuration Manager.
    Handles communication with Google Gemini, OpenAI, DeepSeek, and Custom Base URLs.
    Persists configuration safely to config.json.
    """

    DEFAULT_CONFIG_PATH = Path("config.json")

    def __init__(self, config_path: Optional[Union[str, Path]] = None):
        """
        Initialize AIManager.
        :param config_path: Optional custom path to config.json.
        """
        self.config_path = Path(config_path) if config_path else self.DEFAULT_CONFIG_PATH
        self.active_provider: str = AIProvider.GEMINI.value
        self.providers: Dict[str, ProviderConfig] = {}
        self.youtube_api_keys: List[str] = []
        self.app_settings: Dict[str, Any] = {
            "theme": "dark",
            "default_region": "VN",
        }
        
        # Initialize default provider configs
        self._init_defaults()
        
        # Load from disk if exists
        self.load_config()

    def _init_defaults(self) -> None:
        """Initialize empty default provider configurations."""
        for prov in AIProvider:
            val = prov.value
            defs = DEFAULT_PROVIDER_SETTINGS[val]
            self.providers[val] = ProviderConfig(
                provider=val,
                api_key="",
                model=defs["model"],
                base_url=defs["base_url"],
                timeout=defs["timeout"],
                temperature=defs["temperature"],
                max_tokens=defs["max_tokens"],
            )

    def load_config(self, custom_path: Optional[Union[str, Path]] = None) -> bool:
        """
        Load configuration securely from config.json.
        :return: True if loaded successfully from file, False if file doesn't exist or failed.
        """
        path = Path(custom_path) if custom_path else self.config_path
        if not path.is_file():
            logger.info("Config file '%s' not found. Using defaults.", path)
            return False

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            if not isinstance(data, dict):
                logger.warning("Config file '%s' does not contain a JSON object.", path)
                return False

            # Active AI Provider
            loaded_active = data.get("active_ai_provider") or data.get("active_provider")
            if loaded_active in [p.value for p in AIProvider]:
                self.active_provider = loaded_active

            # Providers configuration
            ai_configs = data.get("ai_providers") or data.get("ai_configs") or {}
            for prov_name, prov_data in ai_configs.items():
                if isinstance(prov_data, dict):
                    self.providers[prov_name] = ProviderConfig.from_dict(prov_name, prov_data)

            # YouTube API keys
            yt_keys = data.get("youtube_api_keys")
            if isinstance(yt_keys, list):
                self.youtube_api_keys = [str(k).strip() for k in yt_keys if str(k).strip()]

            # General App Settings
            for k in ["theme", "default_region"]:
                if k in data:
                    self.app_settings[k] = data[k]

            logger.info("Successfully loaded config from '%s'. Active AI: %s", path, self.active_provider)
            return True

        except Exception as exc:
            logger.error("Error reading config from '%s': %s", path, exc)
            return False

    def save_config(self, custom_path: Optional[Union[str, Path]] = None) -> bool:
        """
        Save configuration atomically to config.json.
        Preserves other top-level keys if the file already exists.
        :return: True if saved successfully.
        """
        path = Path(custom_path) if custom_path else self.config_path
        
        # Load existing data to avoid erasing other potential settings
        existing_data: Dict[str, Any] = {}
        if path.is_file():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    content = json.load(f)
                    if isinstance(content, dict):
                        existing_data = content
            except Exception as e:
                logger.warning("Could not parse existing config '%s' before saving: %s", path, e)

        # Merge our current state
        existing_data["active_ai_provider"] = self.active_provider
        existing_data["ai_providers"] = {
            name: cfg.to_dict() for name, cfg in self.providers.items()
        }
        existing_data["youtube_api_keys"] = self.youtube_api_keys
        existing_data["theme"] = self.app_settings.get("theme", "dark")
        existing_data["default_region"] = self.app_settings.get("default_region", "VN")

        # Atomic write: write to temp file in the same directory, then rename
        target_dir = path.parent if path.parent.as_posix() != "" else Path(".")
        target_dir.mkdir(parents=True, exist_ok=True)

        try:
            with tempfile.NamedTemporaryFile(
                "w",
                dir=str(target_dir),
                delete=False,
                encoding="utf-8",
                suffix=".tmp",
            ) as tmp_file:
                json.dump(existing_data, tmp_file, indent=2, ensure_ascii=False)
                temp_name = tmp_file.name

            # Atomic replace
            os.replace(temp_name, path)
            logger.info("Saved configuration atomically to '%s'", path)
            return True
        except Exception as exc:
            logger.error("Failed to save config to '%s': %s", path, exc)
            return False

    # -------------------------------------------------------------------------
    # Configuration Getters & Setters
    # -------------------------------------------------------------------------

    def set_active_provider(self, provider: Union[AIProvider, str]) -> None:
        """Change the active AI provider."""
        prov_val = provider.value if isinstance(provider, AIProvider) else str(provider).lower()
        if prov_val not in [p.value for p in AIProvider]:
            raise ValueError(f"Provider không hợp lệ: '{provider}'. Hỗ trợ: {[p.value for p in AIProvider]}")
        self.active_provider = prov_val

    def get_provider_config(self, provider: Optional[str] = None) -> ProviderConfig:
        """Get the configuration for a provider (default: active provider)."""
        prov_name = provider or self.active_provider
        if prov_name not in self.providers:
            # Create default if not present
            defaults = DEFAULT_PROVIDER_SETTINGS.get(prov_name, {})
            self.providers[prov_name] = ProviderConfig(
                provider=prov_name,
                model=defaults.get("model", ""),
                base_url=defaults.get("base_url", ""),
            )
        return self.providers[prov_name]

    def update_provider_config(
        self,
        provider: str,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[int] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> ProviderConfig:
        """
        Update specific configuration parameters for a provider.
        """
        cfg = self.get_provider_config(provider)
        if api_key is not None:
            cfg.api_key = api_key.strip()
        if model is not None:
            cfg.model = model.strip()
        if base_url is not None:
            cfg.base_url = base_url.strip()
        if timeout is not None:
            cfg.timeout = int(timeout)
        if temperature is not None:
            cfg.temperature = float(temperature)
        if max_tokens is not None:
            cfg.max_tokens = int(max_tokens)
        return cfg

    def get_masked_config(self) -> Dict[str, Any]:
        """
        Return a safe representation of configuration for UI display,
        with secret keys masked.
        """
        masked_providers = {}
        for name, cfg in self.providers.items():
            d = cfg.to_dict()
            d["api_key_masked"] = mask_api_key(cfg.api_key)
            d["has_key"] = bool(cfg.api_key.strip())
            masked_providers[name] = d

        return {
            "active_ai_provider": self.active_provider,
            "ai_providers": masked_providers,
            "recommended_models": RECOMMENDED_MODELS,
            "youtube_api_keys_count": len(self.youtube_api_keys),
        }

    def get_recommended_models(self, provider: Optional[str] = None) -> List[str]:
        """Get recommended model list for dropdown selection."""
        prov_name = provider or self.active_provider
        return RECOMMENDED_MODELS.get(prov_name, [])

    # -------------------------------------------------------------------------
    # Core AI Generation Engine
    # -------------------------------------------------------------------------

    def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        timeout: Optional[int] = None,
    ) -> AIResponse:
        """
        Generate text using the configured AI provider.
        
        :param prompt: User prompt text.
        :param system_prompt: Optional system instruction.
        :param provider: Specific provider to use (default: active_provider).
        :param model: Specific model to override default.
        :param temperature: Optional temperature override (0.0 to 1.0).
        :param max_tokens: Optional max tokens override.
        :param timeout: Optional timeout override in seconds.
        :return: Standardized AIResponse.
        """
        prov_name = provider or self.active_provider
        cfg = self.get_provider_config(prov_name)

        if not cfg.api_key.strip():
            error_msg = (
                f"Chưa cấu hình API Key cho nhà cung cấp '{prov_name.upper()}'. "
                f"Vui lòng vào tab Cài Đặt (Settings) để nhập API Key."
            )
            logger.error(error_msg)
            return AIResponse(
                text="",
                provider=prov_name,
                model=model or cfg.model,
                success=False,
                error=error_msg,
            )

        active_model = model or cfg.model
        active_temp = temperature if temperature is not None else cfg.temperature
        active_max_tokens = max_tokens if max_tokens is not None else cfg.max_tokens
        active_timeout = timeout if timeout is not None else cfg.timeout

        start_time = time.time()

        try:
            if prov_name == AIProvider.GEMINI.value:
                response = self._call_gemini(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    cfg=cfg,
                    model=active_model,
                    temperature=active_temp,
                    max_tokens=active_max_tokens,
                    timeout=active_timeout,
                )
            elif prov_name in [AIProvider.OPENAI.value, AIProvider.DEEPSEEK.value, AIProvider.CUSTOM.value]:
                response = self._call_openai_compatible(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    cfg=cfg,
                    provider_name=prov_name,
                    model=active_model,
                    temperature=active_temp,
                    max_tokens=active_max_tokens,
                    timeout=active_timeout,
                )
            else:
                raise ValueError(f"Nhà cung cấp không được hỗ trợ: {prov_name}")

            response.latency_sec = round(time.time() - start_time, 2)
            return response

        except requests.exceptions.Timeout:
            latency = round(time.time() - start_time, 2)
            error_msg = f"Yêu cầu tới {prov_name.upper()} bị quá thời gian ({active_timeout}s timeout)."
            logger.error(error_msg)
            return AIResponse(
                text="",
                provider=prov_name,
                model=active_model,
                latency_sec=latency,
                success=False,
                error=error_msg,
            )
        except requests.exceptions.RequestException as e:
            latency = round(time.time() - start_time, 2)
            error_msg = self._format_request_error(e, prov_name)
            logger.error("RequestException in %s: %s", prov_name, error_msg)
            return AIResponse(
                text="",
                provider=prov_name,
                model=active_model,
                latency_sec=latency,
                success=False,
                error=error_msg,
            )
        except Exception as exc:
            latency = round(time.time() - start_time, 2)
            error_msg = f"Lỗi xử lý {prov_name.upper()}: {str(exc)}"
            logger.exception("Unexpected error in %s", prov_name)
            return AIResponse(
                text="",
                provider=prov_name,
                model=active_model,
                latency_sec=latency,
                success=False,
                error=error_msg,
            )

    # -------------------------------------------------------------------------
    # Provider Implementations
    # -------------------------------------------------------------------------

    def _call_gemini(
        self,
        prompt: str,
        system_prompt: Optional[str],
        cfg: ProviderConfig,
        model: str,
        temperature: float,
        max_tokens: int,
        timeout: int,
    ) -> AIResponse:
        """Call Google Gemini API via REST generateContent."""
        base_url = (cfg.base_url or "https://generativelanguage.googleapis.com").rstrip("/")
        endpoint = f"{base_url}/v1beta/models/{model}:generateContent"

        params = {"key": cfg.api_key}
        headers = {"Content-Type": "application/json"}

        # Build contents
        contents: List[Dict[str, Any]] = [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ]

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }

        # System Instruction supported on Gemini 1.5+
        if system_prompt:
            payload["systemInstruction"] = {
                "parts": [{"text": system_prompt}]
            }

        resp = requests.post(
            endpoint,
            params=params,
            headers=headers,
            json=payload,
            timeout=timeout,
        )

        # Handle fallback if model doesn't support systemInstruction (400 Bad Request)
        if resp.status_code == 400 and system_prompt and "systemInstruction" in resp.text:
            logger.info("Gemini model %s does not support systemInstruction, falling back to merged prompt.", model)
            merged_prompt = f"INSTRUCTION:\n{system_prompt}\n\nUSER PROMPT:\n{prompt}"
            payload["contents"] = [{"role": "user", "parts": [{"text": merged_prompt}]}]
            payload.pop("systemInstruction", None)
            resp = requests.post(
                endpoint,
                params=params,
                headers=headers,
                json=payload,
                timeout=timeout,
            )

        resp.raise_for_status()
        data = resp.json()

        # Parse text
        candidates = data.get("candidates", [])
        if not candidates:
            return AIResponse(
                text="",
                provider=AIProvider.GEMINI.value,
                model=model,
                success=False,
                error="Gemini không trả về phản hồi nào (Empty candidates).",
                raw_response=data,
            )

        first_cand = candidates[0]
        finish_reason = first_cand.get("finishReason")
        parts = first_cand.get("content", {}).get("parts", [])
        text_pieces = [p.get("text", "") for p in parts if "text" in p]
        text_content = "".join(text_pieces).strip()

        # Extract tokens
        usage = data.get("usageMetadata", {})
        prompt_tokens = usage.get("promptTokenCount")
        completion_tokens = usage.get("candidatesTokenCount")
        total_tokens = usage.get("totalTokenCount")

        return AIResponse(
            text=text_content,
            provider=AIProvider.GEMINI.value,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            success=True,
            raw_response=data,
        )

    def _call_openai_compatible(
        self,
        prompt: str,
        system_prompt: Optional[str],
        cfg: ProviderConfig,
        provider_name: str,
        model: str,
        temperature: float,
        max_tokens: int,
        timeout: int,
    ) -> AIResponse:
        """
        Call OpenAI-compatible chat completions endpoint.
        Used for OpenAI, DeepSeek, and Custom Base URLs.
        """
        base_url = cfg.base_url.strip() if cfg.base_url else ""

        if not base_url:
            if provider_name == AIProvider.OPENAI.value:
                base_url = "https://api.openai.com/v1"
            elif provider_name == AIProvider.DEEPSEEK.value:
                base_url = "https://api.deepseek.com"
            else:
                raise ValueError("Vui lòng nhập Base URL cho Custom AI Endpoint!")

        base_url = base_url.rstrip("/")
        
        # Build endpoint: handle case if user already entered /chat/completions or /v1
        if base_url.endswith("/chat/completions"):
            endpoint = base_url
        elif base_url.endswith("/v1"):
            endpoint = f"{base_url}/chat/completions"
        else:
            # If standard DeepSeek, deepseek.com/chat/completions works directly
            endpoint = f"{base_url}/chat/completions"

        headers = {
            "Authorization": f"Bearer {cfg.api_key}",
            "Content-Type": "application/json",
        }

        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        resp = requests.post(
            endpoint,
            headers=headers,
            json=payload,
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()

        choices = data.get("choices", [])
        if not choices:
            return AIResponse(
                text="",
                provider=provider_name,
                model=model,
                success=False,
                error=f"{provider_name.upper()} không trả về nội dung nào (Empty choices).",
                raw_response=data,
            )

        message = choices[0].get("message", {})
        text_content = message.get("content", "").strip()

        usage = data.get("usage", {})
        prompt_tokens = usage.get("prompt_tokens")
        completion_tokens = usage.get("completion_tokens")
        total_tokens = usage.get("total_tokens")

        return AIResponse(
            text=text_content,
            provider=provider_name,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            success=True,
            raw_response=data,
        )

    # -------------------------------------------------------------------------
    # Helper & Verification
    # -------------------------------------------------------------------------

    def test_connection(self, provider: Optional[str] = None) -> Tuple[bool, str]:
        """
        Verify connection and validity of the selected provider.
        Sends a minimal prompt ("Say OK") to check authentication and response.
        :return: (is_success, status_message)
        """
        prov_name = provider or self.active_provider
        cfg = self.get_provider_config(prov_name)

        if not cfg.api_key.strip():
            return False, f"Chưa cấu hình API Key cho {prov_name.upper()}."

        test_prompt = "Hãy trả lời duy nhất từ: OK"
        res = self.generate_text(
            prompt=test_prompt,
            provider=prov_name,
            max_tokens=20,
            temperature=0.0,
            timeout=15,
        )

        if res.success:
            reply = res.text[:50].replace("\n", " ")
            msg = f"Kết nối {prov_name.upper()} thành công! Phản hồi từ model [{res.model}]: \"{reply}\" ({res.latency_sec}s)"
            return True, msg
        else:
            return False, f"Lỗi kết nối {prov_name.upper()}: {res.error}"

    def _format_request_error(self, exc: requests.exceptions.RequestException, provider: str) -> str:
        """Format HTTP errors into friendly Vietnamese diagnostic messages."""
        if exc.response is not None:
            status = exc.response.status_code
            text = exc.response.text
            
            # Try to extract clean message from JSON error body
            detail = text
            try:
                err_json = exc.response.json()
                if "error" in err_json:
                    err_obj = err_json["error"]
                    if isinstance(err_obj, dict):
                        detail = err_obj.get("message") or err_obj.get("detail") or str(err_obj)
                    else:
                        detail = str(err_obj)
            except Exception:
                detail = text[:200]

            if status == 401:
                return f"Lỗi 401: API Key {provider.upper()} không hợp lệ hoặc đã hết hạn. ({detail})"
            elif status == 403:
                return f"Lỗi 403: Bị từ chối truy cập hoặc chưa kích hoạt API {provider.upper()}. ({detail})"
            elif status == 404:
                return f"Lỗi 404: Không tìm thấy Model hoặc URL endpoint không đúng. ({detail})"
            elif status == 429:
                return f"Lỗi 429: Vượt quá giới hạn tốc độ (Rate Limit / Quota Exceeded) của {provider.upper()}. ({detail})"
            elif status >= 500:
                return f"Lỗi {status}: Máy chủ {provider.upper()} đang gặp sự cố tạm thời. ({detail})"
            return f"Lỗi HTTP {status} ({provider.upper()}): {detail}"

        return f"Lỗi mạng ({provider.upper()}): {str(exc)}"
