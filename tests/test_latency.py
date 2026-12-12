"""Test cho đo latency tự động (Bài nâng cao C): observer + CLI `voice-agent latency`."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import FramePushed
from pipecat.processors.frame_processor import FrameDirection

from voice_agent.cli import main as cli_main
from voice_agent.latency import (
    build_latency_observer,
    extract_latencies,
    percentile,
    resolve_transcript_paths,
    summarize_latencies,
)
from voice_agent.transcript import TranscriptLogger, read_transcript


def _push(frame, timestamp_ns: int) -> FramePushed:
    src = SimpleNamespace(name="src")
    dst = SimpleNamespace(name="dst")
    return FramePushed(
        source=src,
        destination=dst,
        frame=frame,
        direction=FrameDirection.DOWNSTREAM,
        timestamp=timestamp_ns,
        first_push=True,
    )


async def test_latency_observer_records_turn_and_ignores_greeting(tmp_path):
    transcript = TranscriptLogger("lat1", log_dir=tmp_path)
    observer = build_latency_observer(transcript)

    # Greeting khi mới kết nối (chưa có UserStoppedSpeakingFrame) -> không tính latency.
    await observer.on_push_frame(_push(BotStartedSpeakingFrame(), 500_000_000))
    assert observer.latencies == []

    # Lượt 1: user dừng lúc 2.000s, bot nói lúc 3.250s -> 1.250s.
    await observer.on_push_frame(_push(UserStartedSpeakingFrame(), 1_000_000_000))
    await observer.on_push_frame(_push(UserStoppedSpeakingFrame(), 2_000_000_000))
    await observer.on_push_frame(_push(BotStartedSpeakingFrame(), 3_250_000_000))

    # Lượt 2 bị user nói chen trước khi bot kịp trả lời -> hủy mốc 5.000s, đo từ 6.000s -> 7.400s.
    await observer.on_push_frame(_push(UserStoppedSpeakingFrame(), 5_000_000_000))
    await observer.on_push_frame(_push(UserStartedSpeakingFrame(), 5_300_000_000))
    await observer.on_push_frame(_push(UserStoppedSpeakingFrame(), 6_000_000_000))
    await observer.on_push_frame(_push(BotStartedSpeakingFrame(), 7_400_000_000))

    assert observer.latencies == [1.25, 1.4]
    rows = read_transcript(transcript.path)
    assert len(rows) == 2
    assert [r["latency_s"] for r in rows] == [1.25, 1.4]
    assert rows[0]["event"] == "latency"


def test_percentile_and_summary():
    values = [1.0, 1.2, 1.4, 1.6, 2.0]
    summary = summarize_latencies(values)
    assert summary.count == 5
    assert summary.avg_s == pytest.approx(1.44)
    assert summary.p50_s == pytest.approx(1.4)
    assert summary.p90_s == pytest.approx(percentile(values, 90))
    assert summary.p90_s == pytest.approx(1.84)
    assert summary.min_s == 1.0
    assert summary.max_s == 2.0


def test_cli_latency_supports_glob_and_reports_errors(tmp_path, capsys):
    log1 = TranscriptLogger("s1", log_dir=tmp_path)
    log1.write("user", "xin chào")
    log1.write_latency(1.1)
    log1.write_latency(1.5)

    log2 = TranscriptLogger("s2", log_dir=tmp_path)
    log2.write_latency(2.0)

    pattern = str(tmp_path / "transcript-*.jsonl")
    assert len(resolve_transcript_paths([pattern])) == 2
    assert extract_latencies(resolve_transcript_paths([pattern])) == [1.1, 1.5, 2.0]

    code = cli_main(["latency", pattern])
    out = capsys.readouterr().out
    assert code == 0
    assert "Turns: 3" in out
    assert "avg=1.533s" in out
    assert "p90=1.900s" in out

    # File không có metric latency_s -> trả về 1.
    empty_log = TranscriptLogger("empty", log_dir=tmp_path)
    empty_log.write("user", "hello")
    assert cli_main(["latency", str(empty_log.path)]) == 1
    assert cli_main(["latency", str(tmp_path / "does-not-exist-*.jsonl")]) == 1
