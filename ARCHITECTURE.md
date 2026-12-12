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
    W --> V["Silero VAD"]
    V --> S["STT"]
    S --> L["LLM"]
    L <-->|search_knowledge| K[("📚 knowledge/faq.md<br/>15 mục")]
    L --> T["TTS"]
    T --> W2["WebRTC transport"]
    W2 -->|giọng nói| U
    L -.-> LOG[("📝 transcript JSONL")]
```

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | OpenAI `gpt-4o-transcribe` | `AGENT_LANGUAGE=vi` | Kết hợp trực tiếp với key OpenAI duy nhất cho cấu hình baseline |
| LLM | OpenAI `gpt-4.1-mini` | `temperature=0.3`, `max_tokens=300` | Cân bằng tốc độ và độ ổn định cho câu trả lời ngắn |
| TTS | OpenAI `gpt-realtime-2.1-mini` | `voice=marin`, `speed=1.0` | Giọng tiếng Việt rõ, streaming audio cho độ trễ thấp |
| VAD / turn-taking | Silero VAD | `stop_secs=0.2`, `confidence=0.7`, barge-in bật | Cấu hình mặc định ban đầu; cần thử 0.6–1.0 để giảm cắt lời |
| Knowledge base | 15 mục chính sách PC giả định | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Đủ cho ngữ cảnh FAQ, có thể giảm top-k để prompt ngắn |

## 3. Grounding và an toàn

- System prompt bắt buộc trả lời bằng tiếng Việt, không dùng markdown, emoji, bảng hay
  gạch đầu dòng, tối đa ba câu ngắn.
- Với mọi câu hỏi kiến thức, LLM phải gọi `search_knowledge` trước khi trả lời.
- Tool tìm kiếm từ khoá có chuẩn hoá tiếng Việt; kết quả chỉ được dùng khi `found=true`.
- Khi `found=false`, agent nói chưa có thông tin trong tài liệu rồi gợi ý chủ đề khác.
- Chào hỏi, cảm ơn và tạm biệt không bắt buộc gọi tool.
- Transcript chỉ ghi role và text của lượt hội thoại; không ghi âm thanh hoặc API key.
- API key được đọc từ `.env`, không được commit.

## 4. Thí nghiệm tuning

Đo latency = từ lúc ngừng nói đến lúc nghe tiếng đầu tiên của bot (bấm giờ hoặc đọc TTFB
trong log). Mỗi cấu hình hỏi cùng ≥ 5 câu.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline (`.env.example`) | Chưa đo | Chưa đo | Chưa đo | Cần `.env` thật và 5–6 lượt hỏi bằng giọng |
| 1 | `VAD_STOP_SECS=0.6` | Chưa đo | Chưa đo | Chưa đo | Hướng tới giảm cắt lời khi người dùng ngập ngừng |
| 2 | `VAD_STOP_SECS=0.8` | Chưa đo | Chưa đo | Chưa đo | Hướng tới turn-taking tự nhiên hơn |
| 3 | Cấu hình #2 + `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2` | Chưa đo | Chưa đo | Chưa đo | Câu ngắn có thể giảm thời gian phát |

Cấu hình chốt chưa được xác nhận bằng số đo chạy thật. Không có kết quả latency nào được
điền để thay thế dữ liệu chưa đo; cần chạy đủ ba cấu hình trên cùng một bộ câu trước nộp.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | Đã kiểm tra bằng eval offline |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn | Chưa đo end-to-end do thiếu `.env` |
| Người dùng ngắt lời | Bot dừng phát và lắng nghe câu mới khi `ALLOW_INTERRUPTIONS=true` | Chưa quay demo |
| Provider lỗi 401/429/timeout | `voice-agent check --online` báo lỗi key hoặc quota trước khi chạy | Đã có logic kiểm tra trong CLI |
| Người dùng im lặng lâu | VAD chờ theo `VAD_STOP_SECS`, không tự trả lời | Chưa đo end-to-end |

## 6. Reproducibility

- Phiên bản Python hỗ trợ: 3.11–3.14 theo `pyproject.toml`.
- Framework: `pipecat-ai>=1.18,<2`.
- Lệnh offline: `voice-agent eval`.
- Lệnh chạy: copy `.env.example` thành `.env`, điền key rồi chạy `voice-agent run`.
- Lệnh kiểm tra: `ruff check . && pytest -q && voice-agent submission-check`.
- Hardware và mạng phải ghi lại tại lần đo latency thật; môi trường hiện tại chưa có
  API key nên chưa thực hiện đo end-to-end.
