"""Factory tạo service STT / LLM / TTS / VAD từ AgentConfig.

Muốn thêm provider mới: thêm nhánh trong hàm tương ứng, thêm tên vào
``*_PROVIDERS`` trong config.py, thêm API key vào ``API_KEY_ENV`` và viết test.
Constructor của Pipecat không mở kết nối mạng, nên test được với key giả.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from .config import AgentConfig

# Giới hạn cache thought_signature/extra_content để tránh rò rỉ bộ nhớ trên phiên dài.
_MAX_TOOL_EXTRA_ENTRIES = 256


def _language(code: str):
    from pipecat.transcriptions.language import Language

    return Language(code)


def _drop_empty(**kwargs: Any) -> dict[str, Any]:
    return {k: v for k, v in kwargs.items() if v not in (None, "")}


def _extract_tool_extra_content(tool_call: Any) -> Any:
    """Lấy trường mở rộng (vd: google.thought_signature) từ chunk tool_call nếu có."""
    extra = getattr(tool_call, "extra_content", None)
    if extra is not None:
        return extra
    model_extra = getattr(tool_call, "model_extra", None)
    if isinstance(model_extra, dict):
        return model_extra.get("extra_content")
    return None


class _NormalizedToolCallStream:
    """Bọc AsyncStream để chuẩn hoá tool_call.index=None và lưu extra_content.

    Một số endpoint tương thích OpenAI (như Google Gemini) trả ``tool_call.index=None``
    làm Pipecat tạo thêm một lời gọi hàm rỗng ``""``, đồng thời yêu cầu gửi lại
    ``extra_content.google.thought_signature`` ở lượt gọi kế tiếp.
    """

    def __init__(self, stream: Any, extra_content_by_id: dict[str, Any]) -> None:
        self._stream = stream
        self._extra_content_by_id = extra_content_by_id

    async def __aiter__(self) -> AsyncIterator[Any]:
        current_idx = -1
        current_id: str | None = None
        inner_iter = self._stream.__aiter__()
        try:
            async for chunk in inner_iter:
                choices = getattr(chunk, "choices", None)
                if choices:
                    delta = getattr(choices[0], "delta", None)
                    tool_calls = getattr(delta, "tool_calls", None) if delta else None
                    if tool_calls:
                        for tc in tool_calls:
                            tc_id = getattr(tc, "id", None)
                            if tc.index is None:
                                if current_idx < 0:
                                    current_idx = 0
                                    current_id = tc_id or current_id
                                elif tc_id and tc_id != current_id:
                                    current_idx += 1
                                    current_id = tc_id
                                tc.index = current_idx
                            else:
                                current_idx = tc.index
                                if tc_id:
                                    current_id = tc_id

                            extra = _extract_tool_extra_content(tc)
                            if tc_id and extra is not None:
                                self._extra_content_by_id[tc_id] = extra
                                if len(self._extra_content_by_id) > _MAX_TOOL_EXTRA_ENTRIES:
                                    oldest_key = next(iter(self._extra_content_by_id))
                                    del self._extra_content_by_id[oldest_key]
                yield chunk
        finally:
            aclose = getattr(inner_iter, "aclose", None)
            if aclose is not None:
                await aclose()

    async def close(self) -> None:
        close_fn = getattr(self._stream, "close", None)
        if close_fn is not None:
            await close_fn()
            return
        aclose_fn = getattr(self._stream, "aclose", None)
        if aclose_fn is not None:
            await aclose_fn()

    async def aclose(self) -> None:
        await self.close()


def _attach_tool_extra_content(
    messages: list[dict[str, Any]], extra_content_by_id: dict[str, Any]
) -> list[dict[str, Any]]:
    """Gắn lại ``extra_content`` vào tool_calls của assistant mà không sửa LLMContext gốc."""
    if not extra_content_by_id:
        return messages

    updated_messages: list[dict[str, Any]] | None = None
    for idx, msg in enumerate(messages):
        if msg.get("role") != "assistant":
            continue
        tool_calls = msg.get("tool_calls")
        if not isinstance(tool_calls, list):
            continue

        new_tool_calls: list[dict[str, Any]] | None = None
        for tc_idx, tc in enumerate(tool_calls):
            if not isinstance(tc, dict) or "extra_content" in tc:
                continue
            extra = extra_content_by_id.get(tc.get("id", ""))
            if extra is None:
                continue
            if new_tool_calls is None:
                new_tool_calls = list(tool_calls)
            new_tool_calls[tc_idx] = {**tc, "extra_content": extra}

        if new_tool_calls is not None:
            if updated_messages is None:
                updated_messages = list(messages)
            updated_messages[idx] = {**msg, "tool_calls": new_tool_calls}

    return updated_messages if updated_messages is not None else messages


def _make_openai_compatible_llm(api_key: str, base_url: str, common: dict[str, Any]):
    """Tạo OpenAILLMService tương thích endpoint bên thứ ba (Gemini, Groq, Ollama...)."""
    from pipecat.services.openai.llm import OpenAILLMService

    class OpenAICompatibleLLMService(OpenAILLMService):
        # Nhiều endpoint tương thích OpenAI không hỗ trợ role "developer" mới của OpenAI.
        supports_developer_role = False

        def __init__(self, **kwargs: Any) -> None:
            super().__init__(**kwargs)
            self._tool_call_extra_content: dict[str, Any] = {}

        async def get_chat_completions(self, context):
            stream = await super().get_chat_completions(context)
            return _NormalizedToolCallStream(stream, self._tool_call_extra_content)

        def build_chat_completion_params(self, params_from_context):
            params = super().build_chat_completion_params(params_from_context)
            messages = params.get("messages")
            if isinstance(messages, list):
                params["messages"] = _attach_tool_extra_content(
                    messages, self._tool_call_extra_content
                )
            return params

    return OpenAICompatibleLLMService(
        **_drop_empty(api_key=api_key, base_url=base_url),
        settings=OpenAICompatibleLLMService.Settings(**common),
    )


def build_stt(cfg: AgentConfig):
    """Khởi tạo STT service theo provider cấu hình trong AgentConfig."""
    model = cfg.model_for("stt")
    if cfg.stt_provider == "openai":
        from pipecat.services.openai.stt import OpenAISTTService

        return OpenAISTTService(
            api_key=cfg.api_key("openai"),
            settings=OpenAISTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    if cfg.stt_provider == "deepgram":
        from pipecat.services.deepgram.stt import DeepgramSTTService

        return DeepgramSTTService(
            api_key=cfg.api_key("deepgram"),
            settings=DeepgramSTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    raise ValueError(f"STT provider không hỗ trợ: {cfg.stt_provider}")


def build_llm(cfg: AgentConfig, system_instruction: str):
    """Khởi tạo LLM service, tự dùng lớp tương thích khi cấu hình ``LLM_BASE_URL``."""
    common = _drop_empty(
        model=cfg.model_for("llm"),
        system_instruction=system_instruction,
        temperature=cfg.llm_temperature,
        max_tokens=cfg.llm_max_tokens,
    )
    if cfg.llm_provider == "openai":
        if cfg.llm_base_url:
            return _make_openai_compatible_llm(cfg.api_key("openai"), cfg.llm_base_url, common)

        from pipecat.services.openai.llm import OpenAILLMService

        return OpenAILLMService(
            **_drop_empty(api_key=cfg.api_key("openai")),
            settings=OpenAILLMService.Settings(**common),
        )
    if cfg.llm_provider == "anthropic":
        from pipecat.services.anthropic.llm import AnthropicLLMService

        return AnthropicLLMService(
            api_key=cfg.api_key("anthropic"),
            settings=AnthropicLLMService.Settings(**common),
        )
    raise ValueError(f"LLM provider không hỗ trợ: {cfg.llm_provider}")


def build_tts(cfg: AgentConfig):
    """Khởi tạo TTS service theo provider cấu hình trong AgentConfig."""
    model = cfg.model_for("tts")
    if cfg.tts_provider == "openai":
        from pipecat.services.openai.tts import OpenAIRealtimeTTSService

        return OpenAIRealtimeTTSService(
            api_key=cfg.api_key("openai"),
            settings=OpenAIRealtimeTTSService.Settings(
                **_drop_empty(
                    model=model,
                    voice=cfg.tts_voice,
                    language=_language(cfg.language),
                    speed=cfg.tts_speed,
                    instructions=cfg.tts_instructions,
                )
            ),
        )
    if cfg.tts_provider == "cartesia":
        from pipecat.services.cartesia.tts import CartesiaTTSService

        return CartesiaTTSService(
            api_key=cfg.api_key("cartesia"),
            settings=CartesiaTTSService.Settings(
                **_drop_empty(model=model, voice=cfg.tts_voice, language=_language(cfg.language))
            ),
        )
    raise ValueError(f"TTS provider không hỗ trợ: {cfg.tts_provider}")


def build_vad(cfg: AgentConfig):
    """Khởi tạo Silero VAD analyzer từ tham số turn-taking trong AgentConfig."""
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.audio.vad.vad_analyzer import VADParams

    return SileroVADAnalyzer(
        params=VADParams(confidence=cfg.vad_confidence, stop_secs=cfg.vad_stop_secs)
    )
