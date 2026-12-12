"""Smoke test phần Pipecat: dựng service và context mà không cần mạng hay mic.

Fail ở đây thường do (1) đổi provider mà chưa cập nhật services.py, hoặc
(2) nâng version Pipecat làm đổi API.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from voice_agent.config import load_config
from voice_agent.prompts import build_system_prompt
from voice_agent.services import (
    _attach_tool_extra_content,
    _NormalizedToolCallStream,
    build_llm,
    build_stt,
    build_tts,
    build_vad,
)
from voice_agent.tools import SEARCH_KNOWLEDGE, knowledge_tool_schema, make_knowledge_handler


def test_bot_module_imports():
    import voice_agent.bot as bot

    assert callable(bot.bot)


@pytest.mark.parametrize(
    ("overrides", "stt_cls", "llm_cls", "tts_cls"),
    [
        ({}, "OpenAISTTService", "OpenAILLMService", "OpenAIRealtimeTTSService"),
        (
            {
                "LLM_PROVIDER": "anthropic",
                "ANTHROPIC_API_KEY": "sk-ant-test",
                "STT_PROVIDER": "deepgram",
                "DEEPGRAM_API_KEY": "dg-test",
                "STT_MODEL": "",
                "TTS_PROVIDER": "cartesia",
                "CARTESIA_API_KEY": "ck-test",
                "TTS_MODEL": "",
                "TTS_VOICE": "71a7ad14-091c-4e8e-a314-022ece01c121",
            },
            "DeepgramSTTService",
            "AnthropicLLMService",
            "CartesiaTTSService",
        ),
    ],
)
def test_service_factory(base_env, overrides, stt_cls, llm_cls, tts_cls):
    cfg = load_config({**base_env, **overrides})
    cfg.validate()
    assert type(build_stt(cfg)).__name__ == stt_cls
    assert type(build_llm(cfg, build_system_prompt(cfg))).__name__ == llm_cls
    assert type(build_tts(cfg)).__name__ == tts_cls
    assert build_vad(cfg) is not None


def test_openai_compatible_base_url(base_env):
    cfg = load_config({**base_env, "LLM_BASE_URL": "http://localhost:11434/v1"})
    llm = build_llm(cfg, "x")
    assert "localhost:11434" in str(llm._client.base_url)


def test_tool_registers_on_llm(base_env):
    from voice_agent.knowledge import KnowledgeBase

    cfg = load_config(base_env)
    llm = build_llm(cfg, "x")
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    llm.register_function(SEARCH_KNOWLEDGE, make_knowledge_handler(kb, cfg))
    assert llm.has_function(SEARCH_KNOWLEDGE)
    assert knowledge_tool_schema().name == SEARCH_KNOWLEDGE


async def test_tool_handler_returns_result(base_env):
    from voice_agent.knowledge import KnowledgeBase

    cfg = load_config(base_env)
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    captured = {}

    class Params:
        arguments = {"query": "câu hỏi"}

        @staticmethod
        async def result_callback(result):
            captured.update(result)

    await make_knowledge_handler(kb, cfg)(Params())
    assert captured["found"] is True


def test_system_prompt_enforces_voice_and_grounding(base_env):
    prompt = build_system_prompt(load_config({**base_env, "AGENT_NAME": "Mai"}))
    assert "Mai" in prompt
    assert SEARCH_KNOWLEDGE in prompt
    assert "markdown" in prompt


async def test_normalized_tool_call_stream_fixes_none_index_and_captures_extra():
    class FakeStream:
        def __init__(self, chunks):
            self._chunks = chunks
            self.closed = False

        async def __aiter__(self):
            for c in self._chunks:
                yield c

        async def close(self):
            self.closed = True

    tc1 = SimpleNamespace(
        index=None,
        id="call_1",
        extra_content={"google": {"thought_signature": "sig-1"}},
    )
    tc2 = SimpleNamespace(
        index=None,
        id="call_2",
        model_extra={"extra_content": {"google": {"thought_signature": "sig-2"}}},
    )
    chunks = [
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(tool_calls=[tc1]))]),
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(tool_calls=[tc2]))]),
    ]
    raw = FakeStream(chunks)
    extras: dict[str, object] = {}
    wrapped = _NormalizedToolCallStream(raw, extras)

    seen = [c async for c in wrapped]
    await wrapped.close()

    assert [c.choices[0].delta.tool_calls[0].index for c in seen] == [0, 1]
    assert extras == {
        "call_1": {"google": {"thought_signature": "sig-1"}},
        "call_2": {"google": {"thought_signature": "sig-2"}},
    }
    assert raw.closed is True


def test_attach_tool_extra_content_preserves_original_context(base_env):
    original_tc = {"id": "call_1", "type": "function", "function": {"name": "search_knowledge"}}
    messages = [{"role": "assistant", "tool_calls": [original_tc]}]
    extras = {"call_1": {"google": {"thought_signature": "sig-1"}}}

    attached = _attach_tool_extra_content(messages, extras)

    assert attached[0]["tool_calls"][0]["extra_content"] == extras["call_1"]
    assert "extra_content" not in original_tc

    cfg = load_config(
        {
            **base_env,
            "LLM_BASE_URL": "https://generativelanguage.googleapis.com/v1beta/openai/",
            "LLM_MODEL": "gemini-2.5-flash",
        }
    )
    llm = build_llm(cfg, "sys")
    assert llm.supports_developer_role is False
    llm._tool_call_extra_content.update(extras)
    params = llm.build_chat_completion_params({"messages": messages})
    assert params["messages"][0]["tool_calls"][0]["extra_content"] == extras["call_1"]
