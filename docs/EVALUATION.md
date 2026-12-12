# Đánh giá end-to-end

Hỏi bằng **giọng nói** toàn bộ câu trong `eval/questions.json` (cấu hình chốt trong
`ARCHITECTURE.md`). Lấy câu STT nghe được và câu bot trả lời từ `logs/transcript-*.jsonl`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Dán kết quả dòng cuối của `voice-agent eval`:

```text
Retrieval accuracy: 100% (18/18)
```

## 2. Kết quả bằng giọng nói

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | PC văn phòng nên cấu hình ra sao? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 2 | PC chơi game cần cấu hình thế nào? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 3 | Nên chọn Intel hay AMD? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 4 | Máy cần bao nhiêu RAM? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 5 | Nên dùng SSD hay HDD? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 6 | Card đồ họa rời để làm gì? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 7 | Chọn màn hình máy tính thế nào? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 8 | Mua máy để bàn hay laptop? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 9 | Linh kiện có tương thích không? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 10 | Máy tính bảo hành bao lâu? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 11 | Cửa hàng lắp ráp miễn phí không? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 12 | Giao máy tính tận nơi không? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 13 | Có thể đổi máy sau khi mua không? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 14 | Thanh toán bằng cách nào? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 15 | Có nâng cấp PC cũ không? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Cần session chạy thật |
| 16 | Giá vàng hôm nay bao nhiêu? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Câu ngoài phạm vi |
| 17 | Điểm thi đại học năm nay? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Câu ngoài phạm vi |
| 18 | Thời tiết Hà Nội ngày mai? | Chưa chạy giọng nói | Chưa có transcript | Chưa kiểm tra | Câu ngoài phạm vi |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | Chưa đo / 15 |
| Từ chối đúng (ngoài phạm vi) | Chưa đo / 3 |
| Câu bịa thông tin | Chưa đo |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | Chưa đo |
| Latency trung bình (s) | Chưa đo |

## 4. Phân tích lỗi

1. **Retrieval out-of-scope:** eval offline đã xác nhận ba câu ngoài phạm vi đều trả về
   `found=false`, nên không có dữ liệu để LLM bịa câu trả lời.
2. **Ngữ pháp và từ đồng nghĩa:** cần kiểm tra thêm bằng giọng nói; STT có thể bỏ dấu hoặc
   viết "RAM" thành "ram", retrieval đã hỗ trợ bỏ dấu và không phân biệt chữ hoa.
3. **Rủi ro chưa đo:** latency, cắt lời và TTS vẫn cần session thực. Không ghi số đo giả;
   cần lấy từ TTFB terminal và `logs/transcript-*.jsonl`.
