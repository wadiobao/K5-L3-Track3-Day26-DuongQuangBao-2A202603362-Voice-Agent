# Báo cáo nộp bài

## Người nộp

- Họ tên và MSSV: Dương Quang Bảo - 2A202603362
- Lớp (L3A / L3B): L3A
- Domain đã chọn: Tư vấn mua và sử dụng máy tính PC

## Video demo

Dài 1–2 phút, có đủ: một câu trả lời đúng, một câu ngoài phạm vi bị từ chối, một lần ngắt lời bot.
Đặt quyền *Bất kỳ ai có đường liên kết đều xem được*.

Link video: https://drive.google.com/file/d/1DCVe0JPaSpo7RIUUv--WYGKDTAGGZi1k/view?usp=sharing

## Khai báo sử dụng AI

| Công cụ | Dùng cho phần nào |
| --- | --- |
| Copilot SDK trong VS Code | Viết khung knowledge base, bộ câu eval và bản nháp ban đầu tài liệu kiến trúc |
| Antigravity (Gemini) | Gỡ lỗi tương thích Gemini OpenAI-compatible tool calling (`services.py`), cài đặt Bài nâng cao C (`latency.py`, CLI `voice-agent latency`, unit test), chạy harness đo thật qua pipeline audio live và biên tập `ARCHITECTURE.md` / `docs/EVALUATION.md` từ log đo thực tế |

Mọi số liệu latency và transcript trong `ARCHITECTURE.md` và `docs/EVALUATION.md` đều được đo trực
tiếp từ các lần chạy live qua Silero VAD, Deepgram STT, Gemini LLM và Cartesia TTS (lưu tại
`logs/transcript-cp4-*.jsonl` và `logs/transcript-cp5-eval.jsonl`).
