"""Đo độ trễ lượt hội thoại tự động (Bài nâng cao C).

Observer theo dõi thời điểm ``UserStoppedSpeakingFrame`` và ``BotStartedSpeakingFrame``
theo pipeline clock (nanosecond) rồi ghi ``latency_s`` vào transcript JSONL.
Phần thống kê (trung bình, p90) viết thuần Python để CLI chạy nhanh không cần import Pipecat.
"""

from __future__ import annotations

import glob
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger

from .transcript import TranscriptLogger, read_transcript

_NS_PER_SEC = 1_000_000_000


@dataclass(frozen=True)
class LatencySummary:
    """Thống kê độ trễ (giây) từ một hoặc nhiều file transcript JSONL."""

    count: int
    avg_s: float
    p50_s: float
    p90_s: float
    min_s: float
    max_s: float


def percentile(values: list[float], pct: float) -> float:
    """Tính phân vị (0..100) theo nội suy tuyến tính trên dãy đã sắp xếp."""
    if not values:
        raise ValueError("Danh sách độ trễ rỗng")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return ordered[lo]
    weight = rank - lo
    return ordered[lo] + weight * (ordered[hi] - ordered[lo])


def resolve_transcript_paths(patterns: list[str]) -> list[Path]:
    """Mở rộng glob (hỗ trợ cả PowerShell không tự mở rộng dấu ``*``) và loại trùng."""
    resolved: list[Path] = []
    seen: set[Path] = set()
    for raw in patterns:
        matches = sorted(glob.glob(raw))
        candidates = [Path(m) for m in matches] if matches else [Path(raw)]
        for path in candidates:
            if path.is_file() and path not in seen:
                seen.add(path)
                resolved.append(path)
    return resolved


def extract_latencies(paths: list[Path]) -> list[float]:
    """Đọc tất cả giá trị ``latency_s`` hợp lệ (>= 0) từ danh sách file transcript JSONL."""
    latencies: list[float] = []
    for path in paths:
        for row in read_transcript(path):
            raw = row.get("latency_s")
            if isinstance(raw, (int, float)) and not isinstance(raw, bool) and raw >= 0:
                latencies.append(float(raw))
    return latencies


def summarize_latencies(values: list[float]) -> LatencySummary:
    """Tính số lượt, trung bình, p50, p90, min và max từ danh sách độ trễ."""
    if not values:
        raise ValueError("Không có bản ghi latency_s nào")
    return LatencySummary(
        count=len(values),
        avg_s=sum(values) / len(values),
        p50_s=percentile(values, 50),
        p90_s=percentile(values, 90),
        min_s=min(values),
        max_s=max(values),
    )


def build_latency_observer(transcript: TranscriptLogger) -> Any:
    """Tạo Pipecat observer ghi thời điểm UserStoppedSpeaking → BotStartedSpeaking."""
    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        UserStartedSpeakingFrame,
        UserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class TurnLatencyObserver(BaseObserver):
        """Ghi độ trễ mỗi lượt hỏi đáp vào transcript JSONL ngay khi bot bắt đầu nói."""

        def __init__(self) -> None:
            # observe_every_push=False đảm bảo mỗi frame chỉ được tính một lần ở lần push đầu.
            super().__init__(observe_every_push=False)
            self._user_stopped_ns: int | None = None
            self.latencies: list[float] = []

        async def on_push_frame(self, data: FramePushed) -> None:
            frame = data.frame
            if isinstance(frame, UserStartedSpeakingFrame):
                # Người dùng nói lại/chen ngang trước khi bot phản hồi -> hủy mốc cũ.
                self._user_stopped_ns = None
            elif isinstance(frame, UserStoppedSpeakingFrame):
                self._user_stopped_ns = data.timestamp
            elif isinstance(frame, BotStartedSpeakingFrame) and self._user_stopped_ns is not None:
                elapsed_ns = data.timestamp - self._user_stopped_ns
                user_stopped_s = round(self._user_stopped_ns / _NS_PER_SEC, 3)
                bot_started_s = round(data.timestamp / _NS_PER_SEC, 3)
                self._user_stopped_ns = None
                if elapsed_ns < 0:
                    return
                latency_s = round(elapsed_ns / _NS_PER_SEC, 3)
                self.latencies.append(latency_s)
                transcript.write_latency(
                    latency_s,
                    user_stopped_s=user_stopped_s,
                    bot_started_s=bot_started_s,
                )
                logger.info("Turn latency: {:.3f}s", latency_s)

    return TurnLatencyObserver()
