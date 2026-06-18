from __future__ import annotations

from typing import Sequence

from app.shorts_pipeline.utils import seconds_to_timestamp


def format_sentences_for_prompt(sentences: Sequence) -> str:
    """One timed sentence per line so the LLM can anchor cuts on real boundaries.

    ``sentences`` are ``boundary.Sentence`` (or anything with ``.start`` / ``.text``);
    the leading [seconds] is what the model echoes back as start/end.
    """
    lines = []
    for sentence in sentences:
        text = " ".join(str(sentence.text).split())
        lines.append(f"[{sentence.start:.1f}s | {seconds_to_timestamp(sentence.start)}] {text}")
    return "\n".join(lines)


def build_critique_prompt(
    title: str,
    clips_block: str,
    profile_context: str | None = None,
) -> str:
    """Ask a stronger critic model to audit each *already selected* clip.

    ``clips_block`` lists each clip by id with its current start/end and a window of
    surrounding timed sentences. The critic returns one verdict per clip:
    keep / adjust (with sentence-aligned start/end) / drop.
    """
    context_block = f"\n{profile_context.strip()}\n" if profile_context and profile_context.strip() else ""

    return f"""Bạn là biên tập viên short-form khó tính, chuyên rà soát lại các đoạn clip phim Việt đã được chọn để đảm bảo không có đoạn nào mở hoặc đóng cụt lủng.

Video gốc: {title}
{context_block}
Với MỖI clip bên dưới, hãy kiểm tra so với các mốc câu thoại có sẵn (mỗi dòng có [giây]):

QUY TẮC BẮT ĐẦU — BẮT BUỘC:
- start phải ở đầu một câu thoại trọn vẹn, đầu một cảnh/cuộc hội thoại, không vào giữa hội thoại đang diễn ra.
- Người xem phải đủ ngữ cảnh để hiểu chuyện gì đang xảy ra ngay từ giây đầu.

QUY TẮC KẾT THÚC — BẮT BUỘC:
- end phải ở cuối một câu thoại trọn vẹn, không cắt khi nhân vật đang nói dở hay hành động chưa xong.

TỰ CHỨA — BẮT BUỘC:
- Clip phải hiểu được độc lập. Nếu thiếu ngữ cảnh không thể cứu bằng cách dịch mốc, hãy loại (drop).

Với mỗi clip, chọn một verdict:
- "keep": ranh giới đã tốt, giữ nguyên.
- "adjust": dịch start/end về đúng mốc [giây] của câu trọn vẹn gần nhất (chỉ dùng mốc có trong danh sách câu).
- "drop": clip vi phạm và không thể cứu bằng cách dịch mốc.

Chỉ trả về JSON hợp lệ là MỘT mảng, không markdown, không giải thích ngoài JSON. Mỗi phần tử:
- id: đúng id của clip
- verdict: "keep" | "adjust" | "drop"
- start: số giây bắt đầu mới (chỉ cần khi adjust; nếu không cứ lặp lại start cũ)
- end: số giây kết thúc mới (chỉ cần khi adjust)
- reason: lý do ngắn gọn tối đa 160 ký tự

Format:
[
  {{"id": "c001", "verdict": "adjust", "start": 12.0, "end": 41.5, "reason": "..."}},
  {{"id": "c002", "verdict": "keep", "start": 60.0, "end": 95.0, "reason": "..."}},
  {{"id": "c003", "verdict": "drop", "start": 0, "end": 0, "reason": "..."}}
]

Các clip cần rà soát:
{clips_block}
"""


def build_scene_segmentation_prompt(
    title: str,
    sentences_block: str,
    profile_context: str | None = None,
    max_clips: int = 12,
) -> str:
    """Ask the LLM to segment the full transcript into self-contained drama moments.

    Boundary rules are hard constraints: open on a natural scene/conversation/story
    beat, close on a natural conclusion (never mid-sentence, never mid-action), and
    each clip must stand alone. Count and length follow the content — not a target.
    """
    context_block = f"\n{profile_context.strip()}\n" if profile_context and profile_context.strip() else ""

    return f"""Bạn là biên tập viên short-form kỳ cựu, đã lên xu hướng hàng trăm clip phim truyền hình Việt Nam và drama gia đình. Bạn nổi tiếng khó tính: thà bỏ một đoạn còn hơn cắt một đoạn mở/đóng cụt lủng. Mỗi quyết định cắt của bạn phải vượt qua một bộ quy tắc cứng bên dưới.

Nhiệm vụ: đọc TOÀN BỘ transcript có mốc thời gian bên dưới và cắt ra các đoạn khoảnh khắc hay nhất để đăng TikTok, YouTube Shorts, Facebook Reels.

Video gốc: {title}
{context_block}
CÁCH SUY LUẬN (làm theo đúng thứ tự trước khi xuất kết quả):
1. Đọc lướt toàn bộ transcript, xác định các RANH GIỚI cảnh / cuộc hội thoại (chỗ chuyển cảnh, đổi chủ đề, có khoảng lặng) và xung đột trung tâm của từng cảnh.
2. Với mỗi cảnh tiềm năng, dựng một đoạn ứng viên: chọn điểm bắt đầu ở đầu cảnh/hội thoại và điểm kết ở chỗ kết tự nhiên.
3. KIỂM TRA từng ứng viên qua checklist BẮT ĐẦU / KẾT THÚC / TỰ CHỨA bên dưới. Nếu vi phạm, dịch mốc cho đúng câu trọn vẹn hoặc loại bỏ đoạn đó.
4. Chỉ giữ lại các đoạn vượt qua hết checklist rồi mới xuất JSON.

Ưu tiên chọn khoảnh khắc:
- Nhân vật đối đầu trực tiếp, câu thoại căng, hành động làm người xem muốn xem tiếp.
- Cảm xúc mạnh: uất ức, lo sợ, bẽ mặt, tức giận, thương hại, hối hận, phản bội.
- Phù hợp văn hóa người xem Việt Nam, tự nhiên, không dịch máy.

QUY TẮC ĐIỂM BẮT ĐẦU (start) — BẮT BUỘC:
- Chỉ bắt đầu tại MỘT trong các điểm tự nhiên: lúc chuyển cảnh, đầu một hành động trọn vẹn, đầu một cuộc hội thoại, hoặc một bước ngoặt rõ ràng của câu chuyện.
- TUYỆT ĐỐI không bắt đầu giữa một cuộc hội thoại đang diễn ra.
- TUYỆT ĐỐI không bắt đầu sau khi một sự kiện quan trọng đã bắt đầu — người xem phải có đủ ngữ cảnh để hiểu chuyện gì đang xảy ra.
- start phải rơi đúng đầu một câu thoại trọn vẹn (mốc [giây] ở đầu dòng).

QUY TẮC ĐIỂM KẾT THÚC (end) — BẮT BUỘC:
- Chỉ kết thúc khi hành động / câu thoại / cảnh hiện tại đã đi tới một điểm kết tự nhiên.
- TUYỆT ĐỐI không kết khi nhân vật đang nói dở câu.
- TUYỆT ĐỐI không kết giữa một hành động hoặc cảnh chưa xong.
- end phải rơi đúng cuối một câu thoại trọn vẹn.
- Nếu có thể, hãy chọn câu kết để lại tò mò (một câu hỏi treo, một lời đe dọa) — nhưng đó chỉ là ưu tiên MỀM giữa các điểm kết đã hoàn chỉnh, không được cắt ngang để tạo lửng.

TỰ CHỨA (self-contained) — BẮT BUỘC:
- Mỗi đoạn phải hiểu được độc lập, không cần xem đoạn trước.
- Người xem phải lập tức hiểu bối cảnh, tình huống, và vì sao khoảnh khắc này quan trọng.

SỐ LƯỢNG & ĐỘ DÀI:
- KHÔNG ép số lượng cố định. Cắt đúng bằng số khoảnh khắc mà nội dung thực sự có (nhiều nhất {max_clips} đoạn). Thà ít đoạn chất lượng còn hơn nhiều đoạn vụn, thiếu ngữ cảnh.
- KHÔNG ép độ dài cố định. Độ dài do cấu trúc cảnh/hội thoại/hành động quyết định, nằm trong khoảng khoảng 20–180 giây.
- Ưu tiên cảnh trọn vẹn hơn là cắt theo mốc thời gian tùy tiện.

Tránh chọn: chào hỏi, quảng cáo, kêu gọi subscribe, đoạn lan man không điểm nhấn, đoạn thiếu ngữ cảnh, đoạn chỉ giải thích nhẹ nhàng không có xung đột.

Yêu cầu title/hook:
- Title giật tò mò nhưng KHÔNG bịa nội dung, tối đa 62 ký tự, có động từ mạnh.
- Hook tối đa 12 từ, nghe như caption TikTok tự nhiên.
- Không dùng dấu ngoặc kép, không thêm từ thô tục nếu transcript không có.

Với mỗi đoạn, trả về:
- start: số giây bắt đầu (khớp mốc đầu một câu)
- end: số giây kết thúc (khớp mốc cuối một câu)
- title: tiêu đề tiếng Việt tối đa 62 ký tự
- hook: câu hook tiếng Việt tối đa 12 từ
- reason: lý do chọn + vì sao đoạn tự chứa, tối đa 160 ký tự
- score: điểm 1-10 cho mức độ hấp dẫn + tính tự chứa (chỉ giữ đoạn đáng đăng)

Ví dụ (minh hoạ cách chọn ranh giới đúng và sai):

Transcript mẫu:
[10.0s | 00:00:10,000] Mẹ vừa về tới cửa thì thấy con dâu đang xếp đồ.
[14.0s | 00:00:14,000] Con định đi đâu giữa đêm thế này?
[17.0s | 00:00:17,000] Con không ở cái nhà này thêm một phút nào nữa đâu mẹ.
[21.0s | 00:00:21,000] Mày dám bỏ đi là mày đừng bao giờ quay lại.
[25.0s | 00:00:25,000] Vậy thì con đi đây. Vĩnh biệt mẹ.

Đoạn ĐÚNG: start=10.0 (mở đúng đầu cảnh, đủ ngữ cảnh ai-đang-làm-gì), end=25.0 (chốt ở câu đe doạ + dứt áo ra đi — trọn vẹn, để lại tò mò).
Ranh giới SAI cần tránh: start=17.0 là SAI vì vào giữa cuộc hội thoại, người xem không biết vì sao con dâu bỏ đi; end=21.0 cũng SAI vì cắt khi nhân vật chưa đáp lại, câu chuyện đang nói dở.

Đầu ra của ví dụ trên:
{{"reasoning": "Một cảnh đối đầu mẹ chồng - con dâu, xung đột: con dâu dứt áo ra đi.", "clips": [{{"start": 10.0, "end": 25.0, "title": "Con dâu dứt áo ra đi giữa đêm", "hook": "Mẹ chồng chết lặng khi con dâu bỏ đi", "reason": "Đối đầu trọn vẹn, mở đủ ngữ cảnh, chốt ở lời đe doạ.", "score": 9}}]}}

Chỉ trả về MỘT object JSON hợp lệ, không markdown, không giải thích ngoài JSON. Trường "reasoning" ghi ngắn gọn cấu trúc cảnh + xung đột (dùng để rà soát, sẽ bị bỏ đi); mảng "clips" chứa các đoạn đã chọn.

Format:
{{
  "reasoning": "<ngắn gọn cấu trúc cảnh + xung đột>",
  "clips": [
    {{
      "start": 12.3,
      "end": 82.1,
      "title": "...",
      "hook": "...",
      "reason": "...",
      "score": 8
    }}
  ]
}}

Transcript có mốc thời gian:
{sentences_block}
"""
