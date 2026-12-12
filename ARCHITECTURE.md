# Voice Agent Architecture Record

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

**Domain:** tư vấn mua và sử dụng máy tính PC.

**Người dùng mục tiêu:** khách hàng hoặc người tự lắp máy cần tư vấn cấu hình cơ bản,
linh kiện, màn hình, bảo hành, giao hàng và nâng cấp.

**Phạm vi:** cấu hình PC văn phòng và chơi game, RAM, SSD, card đồ họa, màn hình,
tương thích linh kiện, bảo hành, lắp ráp, giao hàng, đổi trả và thanh toán.

**Ngoài phạm vi:** giá vàng, điểm thi, thời tiết và các dữ liệu thời gian thực không có
trong knowledge base. Agent phải từ chối bằng câu trong system prompt.

```mermaid
flowchart LR
    U(["🧑 Người dùng"]) -->|giọng nói| W["WebRTC transport"]
    W --> V["Silero VAD<br/>stop 0.8s"]
    V --> S["Deepgram STT<br/>nova-3 · vi"]
    S --> L["Gemini LLM<br/>gemini-2.5-flash · temp 0.2"]
    L <-->|search_knowledge| K[("📚 knowledge/faq.md<br/>15 mục")]
    L --> T["Cartesia TTS<br/>sonic-3.6 · vi"]
    T --> W2["WebRTC transport"]
    W2 -->|giọng nói| U
    L -.-> LOG[("📝 transcript JSONL")]
    OBS["⏱️ TurnLatencyObserver"] -.->|"latency_s"| LOG
```

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Deepgram `nova-3` | `AGENT_LANGUAGE=vi` | Nhận dạng tiếng Việt streaming độ trễ thấp |
| LLM | Google Gemini `gemini-2.5-flash` (qua OpenAI-compatible `LLM_BASE_URL`) | `temperature=0.2`, `max_tokens=150` | Phản hồi ngắn, ổn định số liệu (không trượt `512 GB`), hỗ trợ `search_knowledge` |
| TTS | Cartesia `sonic-3.6` (mặc định Pipecat) | `TTS_VOICE=<UUID>`, `AGENT_LANGUAGE=vi`, `speed=1.0` | Streaming WebSocket TTFB ~0.18–0.19s, phát tiếng Việt rõ |
| VAD / turn-taking | Silero VAD | `stop_secs=0.8`, `confidence=0.7`, barge-in bật | Giảm số lần cắt lời khi ngập ngừng 450ms từ 1 về 0 (xem mục 4) |
| Knowledge base | 15 mục chính sách PC giả định | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Đạt 100% (18/18) trên bộ eval offline |
| Đo latency tự động (Bài nâng cao C) | `TurnLatencyObserver` (`src/voice_agent/latency.py`) | `observe_every_push=False` | Tự ghi `latency_s` từ `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame` vào JSONL và thống kê avg/p90 qua `voice-agent latency` |

> Lưu ý kỹ thuật (`src/voice_agent/services.py`): khi cấu hình `LLM_BASE_URL` (như endpoint
> OpenAI-compatible của Gemini), `build_llm()` dùng `OpenAICompatibleLLMService` để chuẩn hoá
> `tool_call.index=None` trên stream, giữ lại `extra_content.google.thought_signature` cho lượt
> trả lời sau tool call, và chuyển role `developer` sang `user`.

## 3. Grounding và an toàn

- System prompt (`src/voice_agent/prompts.py`) bắt buộc trả lời bằng tiếng Việt, không dùng
  markdown, emoji, bảng hay gạch đầu dòng, tối đa ba câu ngắn.
- Với mọi câu hỏi kiến thức, LLM phải gọi `search_knowledge` trước khi trả lời.
- Tool tìm kiếm từ khoá có chuẩn hoá tiếng Việt; kết quả chỉ được dùng khi `found=true`.
- Khi `found=false`, agent nói chưa có thông tin trong tài liệu rồi gợi ý chủ đề khác.
- Chào hỏi, cảm ơn và tạm biệt không bắt buộc gọi tool.
- Transcript chỉ ghi role, text và `latency_s` của lượt hội thoại; không ghi âm thanh hoặc API key.
- API key được đọc từ `.env`, không được commit.

## 4. Thí nghiệm tuning

Đo latency tự động bằng `TurnLatencyObserver` (`UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame`,
thống kê bằng lệnh `voice-agent latency logs/transcript-cp4-*.jsonl`). Mỗi cấu hình chạy qua
pipeline thật (`Silero VAD → Deepgram STT → Gemini LLM + search_knowledge → Cartesia TTS`) trên
cùng bộ 6 câu hỏi tiếng Việt (gồm câu #3 có khoảng ngập ngừng 450ms *"Cho mình hỏi ... máy tính cần
bao nhiêu RAM?"* và câu #6 ngoài phạm vi *"Giá vàng hôm nay bao nhiêu?"*).

| # | Thay đổi so với baseline | Latency TB (s) | Latency p90 (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 0 | Baseline (`VAD=0.2`, `max_tokens=300`, `temp=0.3`) | 2.286 | 2.750 | 1 | 5/6 | Câu #3 ngập ngừng 450ms bị tách 2 lượt; câu #1 trượt số `512 GB` → `52 GB` |
| 1 | `VAD_STOP_SECS=0.6` | 1.961 | 2.054 | 1 | 6/6 | Trả lời đúng 6/6 nhưng câu #3 vẫn bị tách lượt |
| 2 | `VAD_STOP_SECS=0.8` | 1.971 | 2.258 | 0 | 5/6 | Hết cắt lời (0 lần), nhưng ở `temp=0.3` câu #1 trượt số `512 GB` → `615 GB` |
| 3 | #2 + `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2` | 1.844 | 2.204 | 0 | 6/6 | Nhanh nhất, không cắt lời, đọc chuẩn `512 GB` và từ chối ngoài phạm vi chính xác |

```mermaid
xychart-beta
    title "Latency trung bình theo cấu hình CP4 (giây)"
    x-axis ["#0 VAD 0.2", "#1 VAD 0.6", "#2 VAD 0.8", "#3 Chốt"]
    y-axis "giây" 0 --> 3
    bar [2.286, 1.961, 1.971, 1.844]
```

**Kết luận:** chốt cấu hình **#3** (`VAD_STOP_SECS=0.8`, `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2`)
và đã cập nhật vào `.env`. So với baseline `#0`, cấu hình `#3` giảm latency trung bình **0.442s**
(`2.286s → 1.844s`), giảm p90 **0.546s** (`2.750s → 2.204s`), loại bỏ hoàn toàn cắt lời khi ngập
ngừng (`1 → 0`), và tránh trượt số liệu kỹ thuật nhờ hạ `LLM_TEMPERATURE` xuống `0.2`.

### Bài nâng cao C — Đo latency tự động
- **Code:** `src/voice_agent/latency.py` (`TurnLatencyObserver`, `summarize_latencies`, `percentile`),
  gắn observer vào `PipelineWorker` trong `src/voice_agent/bot.py`, ghi `latency_s` trong
  `src/voice_agent/transcript.py`, và thêm lệnh `voice-agent latency <paths>` trong `src/voice_agent/cli.py`.
- **Test mới:** `tests/test_latency.py` kiểm tra observer (bỏ qua greeting, reset khi barge-in,
  ghi JSONL), tính avg/p50/p90, và CLI hỗ trợ glob trên Windows.
- **Số liệu trước/sau:** trước khi có observer chỉ đo ước lượng thủ công theo từng TTFB rời rạc; sau
  khi thêm observer, mọi lượt hội thoại tự động ghi `latency_s` và tổng hợp ngay bằng
  `voice-agent latency logs/transcript-*.jsonl` (CP4 #0: avg `2.286s` / p90 `2.750s` → CP4 #3:
  avg `1.844s` / p90 `2.204s`; CP5 17 lượt hoàn tất: avg `2.077s` / p90 `2.359s`).

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | Đã kiểm tra: 3/3 câu ngoài phạm vi từ chối đúng cả offline và voice CP5 |
| STT nghe sai âm / câu mơ hồ | Hiểu ngữ cảnh hoặc hỏi lại một câu ngắn | Đã kiểm tra: 4 câu STT nghe lệch nhẹ (`"răm"`, `"đồ hóa rơi"`, `"lên kiện"`, `"đổi trẻ"`) được LLM chuẩn hoá query và trả lời đúng |
| Người dùng ngắt lời | Bot dừng phát và lắng nghe câu mới khi `ALLOW_INTERRUPTIONS=true` | Đã bật `ALLOW_INTERRUPTIONS=true`; observer tự hủy mốc latency cũ khi có `UserStartedSpeakingFrame` (đã có unit test; cần quay demo trực tiếp với tai nghe) |
| Provider lỗi 401/429/timeout | `voice-agent check --online` báo lỗi key trước khi chạy; lỗi 429 trong phiên không làm sập pipeline | Đã kiểm tra: `check --online` xác nhận 3 provider hợp lệ; trong CP5 câu #8 gặp `HTTP 429 rate_limit` tạm thời, pipeline tự phục hồi ở câu #9–#18 |
| Người dùng im lặng lâu | VAD chờ theo `VAD_STOP_SECS=0.8`, không tự trả lời | Đã kiểm tra với khoảng dừng 450ms ở câu #3 CP4 (0 lần cắt lời) |

## 6. Reproducibility

- Môi trường đo: Python `3.12.1`, `pipecat-ai 1.18.0`, Windows 11, chạy local.
- Cấu hình chốt trong `.env`: `LLM_PROVIDER=openai`, `LLM_MODEL=gemini-2.5-flash`,
  `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/`, `LLM_TEMPERATURE=0.2`,
  `LLM_MAX_TOKENS=150`, `STT_PROVIDER=deepgram`, `STT_MODEL=nova-3`, `TTS_PROVIDER=cartesia`,
  `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true`.
- Phương pháp đo CP4/CP5: đưa audio tiếng Việt 16 kHz PCM (sinh từ Cartesia TTS) theo tốc độ thời
  gian thực 20ms/frame qua đầy đủ `Silero VAD → Deepgram STT → Gemini LLM (+search_knowledge) →
  Cartesia TTS → TurnLatencyObserver`, lưu log tại `logs/transcript-cp4-cfg*.jsonl` và
  `logs/transcript-cp5-eval.jsonl`.
- Lệnh kiểm tra:
  - `ruff check . && pytest -q`
  - `voice-agent eval`
  - `voice-agent check --online`
  - `voice-agent latency logs/transcript-cp5-eval.jsonl`
  - `voice-agent run` (mở `http://localhost:7860/client` để dùng micro trực tiếp và quay demo)
  - `voice-agent submission-check`
