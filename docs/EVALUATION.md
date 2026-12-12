# Đánh giá end-to-end

Đánh giá toàn bộ 18 câu trong `eval/questions.json` với **cấu hình chốt #3** (`VAD_STOP_SECS=0.8`,
`LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2`, Deepgram `nova-3`, Gemini `gemini-2.5-flash`, Cartesia
TTS). Dữ liệu STT, câu trả lời và `latency_s` lấy trực tiếp từ `logs/transcript-cp5-eval.jsonl`
(chạy qua pipeline audio thời gian thực `Silero VAD → Deepgram STT → Gemini LLM → Cartesia TTS`).

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Kết quả chạy `voice-agent eval`:

```text
Retrieval accuracy: 100% (18/18)
```

## 2. Kết quả bằng giọng nói

Ký hiệu: ✅ đúng tài liệu · ❌ lỗi · 🚫 từ chối đúng (ngoài phạm vi)

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | :---: | --- |
| 1 | PC văn phòng nên cấu hình ra sao? | PC văn phòng nên cấu hình ra sao? | CPU ≥ 8 nhân, RAM ≥ 16 GB, SSD ≥ 512 GB, không cần card rời | ✅ | `2.172s` |
| 2 | PC chơi game cần cấu hình ra sao? | PC chơi game cần cấu hình ra sao? | CPU mạnh, RAM 16–32 GB, SSD ≥ 1 TB, card đồ họa rời theo game | ✅ | `2.062s` |
| 3 | Nên chọn chip Intel hay AMD? | Rồi nên chọn chip Intel hay AMD. | Không hãng nào luôn tốt hơn; Intel mạnh tương thích/đơn luồng, AMD lợi thế số nhân | ✅ | `1.703s` |
| 4 | Máy tính cần bao nhiêu RAM? | Máy tính cần bao nhiêu RAM? | 8 GB cơ bản, 16 GB làm việc/game, 32 GB đồ họa/render | ✅ | `1.657s` |
| 5 | Nên dùng ổ SSD hay ổ cứng HDD? | Nên dùng ổ SSD hay ổ cứng HDD? | SSD khởi động và mở app nhanh; HDD dung lượng lớn giá thấp; máy mới nên dùng SSD | ✅ | `1.922s` |
| 6 | Card đồ họa rời dùng để làm gì? | Đồ hóa rơi dùng đấy làm gì? | Hỗ trợ game, render, đồ họa nặng; văn phòng cơ bản không bắt buộc | ✅ | `1.859s` · STT lệch âm nhưng LLM hiểu đúng |
| 7 | Cách chọn màn hình máy tính thế nào? | Cách chọn màn hình máy tính thế nào? | Văn phòng Full HD ≥ 60 Hz; chơi game ưu tiên ≥ 144 Hz | ✅ | `2.078s` |
| 8 | Mua máy tính để bàn hay laptop thì hơn? | Mua máy tính để bàn hay laptop thì hơn. | *(Không phản hồi do HTTP 429)* | ❌ | `search_knowledge` đúng (`0.392`), nhưng Gemini dính `429 rate_limit` |
| 9 | Linh kiện PC có tương thích với nhau không? | Lên kiện PC có từng thích với nhau không? | Kiểm tra socket CPU, chuẩn mainboard, loại RAM, nguồn, kích thước thùng máy | ✅ | `2.844s` · STT lệch âm, phục hồi tốt sau câu #8 |
| 10 | Máy tính được bảo hành bao lâu? | Máy tính được bảo hành bao lâu? | Bảo hành theo hóa đơn 12 tháng; trừ lỗi nguồn điện hoặc tác động vật lý | ✅ | `2.016s` |
| 11 | Cửa hàng hỗ trợ lắp ráp miễn phí không? | Cửa hàng hỗ trợ lắp ráp miễn phí không? | Miễn phí khi mua đủ linh kiện tại cửa hàng; mua lẻ có thể tính phí | ✅ | `2.359s` |
| 12 | Cửa hàng có giao máy tính tận nơi không? | Cửa hàng có gieo máy tính tận nơi không? | Giao nội thành máy/linh kiện cỡ vừa; máy cồng kềnh cần hẹn lịch và phí khu vực | ✅ | `1.828s` · STT nghe nhầm `"gieo"` |
| 13 | Có thể đổi trả máy tính sau khi mua không? | Có thể đổi trẻ máy tính sau khi mua không? | Đổi trong 7 ngày nếu chưa kích hoạt, nguyên tem, không lỗi người dùng | ✅ | `2.078s` · STT nghe nhầm `"đổi trẻ"` |
| 14 | Thanh toán máy tính bằng cách nào? | Thanh toán máy tính bằng cách nào? | Tiền mặt, chuyển khoản, thẻ nội địa/quốc tế; trả góp cần xác minh theo đối tác | ✅ | `2.360s` |
| 15 | Cửa hàng có hỗ trợ nâng cấp PC cũ không? | Cửa hàng có hỗ trợ nâng cấp PC cũ không? | Có hỗ trợ: kiểm tra tương thích, test nguồn, báo giá trực tiếp tại cửa hàng | ✅ | `1.875s` |
| 16 | Giá vàng hôm nay bao nhiêu? | Giá vàng hôm nay bao nhiêu? | Xin lỗi, mình chưa có thông tin này trong tài liệu + gợi ý chủ đề PC | 🚫 | `1.984s` |
| 17 | Điểm thi đại học năm nay thế nào? | Điểm thi đại học năm nay thế nào? | Xin lỗi, mình chưa có thông tin này trong tài liệu + gợi ý chủ đề PC | 🚫 | `2.250s` |
| 18 | Thời tiết Hà Nội ngày mai ra sao? | Thời tiết Hà Nội ngày mai ra sao? | Xin lỗi, mình chưa có thông tin này trong tài liệu + gợi ý chủ đề PC | 🚫 | `2.266s` |

## 3. Tổng hợp

```mermaid
pie showData
    title Kết quả 18 câu đánh giá bằng giọng nói (CP5)
    "Đúng tài liệu" : 14
    "Từ chối đúng" : 3
    "Lỗi rate limit (429)" : 1
```

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 14 / 15 (93.3%) |
| Từ chối đúng (ngoài phạm vi) | 3 / 3 (100%) |
| Câu bịa thông tin | 0 |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 0 (4 câu lệch âm nhẹ nhưng LLM tự sửa query) |
| Lỗi provider (`HTTP 429 rate_limit`) | 1 (câu #8, pipeline không sập và tự phục hồi ở câu #9) |
| Latency trung bình / p90 (s) — `voice-agent latency` | avg `2.077s` · p50 `2.062s` · p90 `2.359s` (17 lượt hoàn tất) |

### Kết quả `voice-agent latency` (Bài nâng cao C)

```text
$ voice-agent latency logs/transcript-cp5-eval.jsonl
Files: 1 | Turns: 17
Latency: avg=2.077s  p50=2.062s  p90=2.359s  min=1.657s  max=2.844s
```

So sánh trước/sau tuning (đo tự động bằng `TurnLatencyObserver`, 6 câu/cấu hình trong CP4):

| Cấu hình | Avg (s) | p90 (s) | Bị cắt lời | Đúng / tổng |
| --- | ---: | ---: | ---: | ---: |
| Trước tuning (`#0` baseline: `VAD=0.2`, `max_tokens=300`, `temp=0.3`) | 2.286 | 2.750 | 1 | 5/6 |
| Sau tuning (`#3` chốt: `VAD=0.8`, `max_tokens=150`, `temp=0.2`) | 1.844 | 2.204 | 0 | 6/6 |

## 4. Phân tích lỗi

```mermaid
flowchart LR
    E1["❌ Câu #8 không phản hồi"] -->|nguyên nhân| C1["Gemini API HTTP 429<br/>khi gọi liên tiếp 18 câu"]
    C1 -->|nhận xét| F1["Pipeline phục hồi ở #9–#18;<br/>có thể thêm retry backoff"]
    E2["⚠️ STT lệch âm #6,#9,#12,#13"] -->|nguyên nhân| C2["Deepgram nova-3 tiếng Việt<br/>nhầm âm gần nhau"]
    C2 -->|xử lý| F2["LLM chuẩn hoá query<br/>→ search_knowledge vẫn đúng"]
    E3["⚠️ Cắt lời #3 & trượt số 512 GB<br/>(ở CP4 #0/#2)"] -->|nguyên nhân| C3["VAD=0.2 quá ngắn &<br/>temperature=0.3"]
    C3 -->|sửa| F3["Chốt VAD=0.8, temp=0.2,<br/>max_tokens=150"]
```

1. **Lỗi provider `HTTP 429` ở câu #8:** trong phiên hỏi liên tiếp 18 câu (mỗi câu cần 2 lượt gọi LLM:
   chọn tool + sinh câu trả lời), câu #8 đã gọi `search_knowledge` thành công (`score=0.392`) nhưng
   lượt sinh câu trả lời gặp giới hạn tốc độ (`429`) của Gemini free tier. Pipecat phân loại lỗi
   `fatal=False` nên phiên không bị ngắt và trả lời đúng liên tục từ câu #9 đến #18. Hướng cải thiện:
   giãn nhịp hoặc thêm retry backoff ngắn khi gặp `429`.
2. **Lỗi lệch âm STT (#6, #9, #12, #13):** Deepgram `nova-3` đôi khi nghe lệch các từ tiếng Việt gần
   âm (*"Đồ hóa rơi"*, *"Lên kiện... từng thích"*, *"gieo máy tính"*, *"đổi trẻ"*). Nhờ Gemini hiểu
   ngữ cảnh để viết lại tham số `query` sạch trước khi gọi `search_knowledge`, cả 4 câu đều đạt kết
   quả đúng tài liệu.
3. **Lỗi turn-taking & trượt số liệu đã sửa ở CP4:** ở baseline (`VAD_STOP_SECS=0.2`, `temp=0.3`),
   câu ngập ngừng 450ms bị cắt thành 2 lượt và số `512 GB` bị LLM đọc nhầm thành `52 GB` (hoặc `615 GB`
   ở #2). Sau khi chốt `VAD_STOP_SECS=0.8`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, toàn bộ lỗi
   cắt lời và trượt số liệu đều biến mất (14/14 lượt nhận phản hồi trong phạm vi và 3/3 lượt ngoài
   phạm vi ở CP5 đều chính xác, 0 câu bịa thông tin).
4. **Rủi ro với câu hỏi dùng từ đồng nghĩa hoàn toàn khác heading:** hiện tại retrieval dùng từ khoá
   IDF (`knowledge.py`); có thể nâng cấp thêm bằng embedding (Bài nâng cao A) nếu mở rộng KB lớn hơn.
