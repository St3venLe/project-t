/* ===== Project T — Vietnamese i18n Module =====
 * App.i18n.t(key) returns the Vietnamese translation,
 * falling back to the key itself (English) if untranslated.
 */
"use strict";

(function () {
  window.App = window.App || {};

  var phrases = {
    /* ── Navigation ── */
    Dashboard: "Bảng tin",
    Inbox: "Hộp thư",
    Composer: "Soạn bài",
    Calendar: "Lịch",
    "Shorts Maker": "Video Ngắn",
    Library: "Thư viện",
    "Apps & accounts": "Ứng dụng & tài khoản",
    Settings: "Cài đặt",
    "Help & support": "Trợ giúp",

    /* ── Topbar ── */
    "Create post": "Tạo bài viết",
    "Social manager": "Quản lý mạng xã hội",
    "Search posts, messages…": "Tìm kiếm bài viết, tin nhắn…",
    Notifications: "Thông báo",
    Logout: "Đăng xuất",
    "Toggle theme": "Giao diện",

    /* ── Dashboard ── */
    "Welcome back": "Chào mừng trở lại",
    "Here's what's happening with your social channels today.":
      "Cập nhật kênh mạng xã hội của bạn hôm nay.",
    Followers: "Người theo dõi",
    "Scheduled posts": "Bài đã lên lịch",
    "Engagement rate": "Tỷ lệ tương tác",
    "Social score": "Điểm mạng xã hội",
    "Analytics & insights": "Phân tích & thống kê",
    "Engagement trend": "Xu hướng tương tác",
    "Best posting times": "Thời điểm đăng tốt nhất",
    "Platform breakdown": "Phân tích theo nền tảng",
    "Top posts": "Bài viết nổi bật",
    "Content mix": "Phân bổ nội dung",
    "Trending topics": "Chủ đề thịnh hành",
    "Connected accounts": "Tài khoản đã kết nối",
    Connected: "Đã kết nối",
    Disconnected: "Chưa kết nối",
    "no posts yet": "chưa có bài viết",
    likes: "lượt thích",
    comments: "bình luận",
    shares: "chia sẻ",
    views: "lượt xem",

    /* ── Inbox ── */
    "Unified Inbox": "Hộp thư chung",
    "All messages from your connected platforms in one place.":
      "Tất cả tin nhắn từ các nền tảng đã kết nối.",
    All: "Tất cả",
    "No messages match this filter.": "Không có tin nhắn nào phù hợp.",
    "All caught up! No messages right now.":
      "Đã xong! Không có tin nhắn mới.",
    "Could not load messages.": "Không thể tải tin nhắn.",
    Retry: "Thử lại",
    Like: "Thích",
    Reply: "Trả lời",
    Archive: "Lưu trữ",
    "Marked as liked": "Đã thích",
    "Marked as archived": "Đã lưu trữ",

    /* ── Composer ── */
    "AI Composer": "Soạn bài với AI",
    "Craft a post, schedule it, and let AI polish your copy.":
      "Soạn bài viết, lên lịch và để AI tinh chỉnh.",
    "Draft once, tailor everywhere — with an AI assistant on hand.":
      "Soạn một lần, tinh chỉnh cho từng kênh với trợ lý AI.",
    "Start writing": "Bắt đầu viết",
    "Link accounts": "Liên kết tài khoản",
    "Post to": "Đăng lên",
    "Choose where this post goes.": "Chọn nơi bài viết sẽ được đăng.",
    Caption: "Nội dung",
    "Post details": "Chi tiết bài viết",
    "Write your caption — or let AI start it.": "Viết nội dung hoặc để AI bắt đầu.",
    "Write something worth sharing…": "Viết điều gì đó đáng chia sẻ…",
    "The preview refreshes instantly for each selected app.":
      "Bản xem trước cập nhật ngay cho từng ứng dụng đã chọn.",
    "AI Assistants": "Trợ lý AI",
    "AI assistant": "Trợ lý AI",
    "Draft, polish, tag, and tune the post without leaving the composer.":
      "Tạo nháp, chỉnh giọng, thêm thẻ và tối ưu bài viết ngay trong trình soạn.",
    "Generate caption": "Tạo nội dung",
    "Suggest hashtags": "Gợi ý hashtag",
    "Rewrite in 3 tones": "Viết lại (3 giọng)",
    "Boost engagement": "Tăng tương tác",
    "Pick a tone to apply": "Chọn giọng để áp dụng",
    Professional: "Chuyên nghiệp",
    Casual: "Thân mật",
    Bold: "Táo bạo",
    Witty: "Hài hước",
    Preview: "Xem trước",
    "Live preview": "Xem trước",
    "Preview device": "Thiết bị xem trước",
    "Preview platform": "Nền tảng xem trước",
    Schedule: "Lên lịch",
    "Schedule for later": "Lên lịch sau",
    "Publish date & time": "Ngày & giờ đăng",
    Publish: "Đăng ngay",
    "Publishing…": "Đang đăng…",
    "Post published!": "Đã đăng bài!",
    "Post scheduled!": "Đã lên lịch!",
    "Media upload": "Tải ảnh/video",
    Media: "Media",
    "Share a photo or a video.": "Chia sẻ ảnh hoặc video.",
    "Add photo": "Thêm ảnh",
    "Add video": "Thêm video",
    "Drag, drop, or click to attach media": "Kéo thả hoặc bấm để đính kèm media",
    Templates: "Mẫu",
    "Start from a template": "Bắt đầu từ mẫu",
    "Publish to platforms": "Đăng lên nền tảng",
    characters: "ký tự",
    "Scheduling is on": "Lên lịch: BẬT",
    "Scheduling is off": "Lên lịch: TẮT",
    "Schedule date & time": "Ngày & giờ đăng",
    "AI generated a caption.": "AI đã tạo nội dung.",
    "AI suggested hashtags.": "AI đã gợi ý hashtag.",
    "AI rewrote the caption.": "AI đã viết lại nội dung.",
    "Optimized for engagement": "Đã tối ưu tương tác",
    "Apps & features": "Ứng dụng & tính năng",
    Manage: "Quản lý",
    "Link social accounts": "Liên kết tài khoản mạng xã hội",
    "Connect TikTok, Facebook, YouTube and prepare more channels.":
      "Kết nối TikTok, Facebook, YouTube và chuẩn bị thêm kênh.",
    "Platform-safe limits": "Giới hạn theo nền tảng",
    "The counter follows the tightest selected app limit.":
      "Bộ đếm dùng giới hạn chặt nhất trong các ứng dụng đã chọn.",
    "Publishing queue": "Hàng chờ đăng",
    "Schedule later or publish now from one clean action row.":
      "Lên lịch hoặc đăng ngay trong một hàng thao tác rõ ràng.",
    "Per-app previews": "Xem trước từng ứng dụng",
    "Check the exact channel card before anything goes live.":
      "Kiểm tra thẻ hiển thị của từng kênh trước khi đăng.",

    /* ── Template names ── */
    "Product Launch": "Ra mắt sản phẩm",
    "Behind the Scenes": "Hậu trường",
    "Customer Testimonial": "Đánh giá khách hàng",
    "Tip/How-To": "Mẹo/Hướng dẫn",
    "Poll/Question": "Khảo sát/Câu hỏi",
    "Holiday Greeting": "Lời chúc ngày lễ",

    /* ── Calendar ── */
    "Content Calendar": "Lịch nội dung",
    "See your scheduled posts at a glance.":
      "Xem nhanh các bài viết đã lên lịch.",
    Today: "Hôm nay",
    Previous: "Trước",
    Next: "Sau",
    Sun: "CN",
    Mon: "T2",
    Tue: "T3",
    Wed: "T4",
    Thu: "T5",
    Fri: "T6",
    Sat: "T7",
    "No posts on this day.": "Không có bài viết nào.",
    "posts on": "bài vào",
    "Select a date to see posts": "Chọn ngày để xem bài viết",

    /* ── Shorts Maker ── */
    "AI Shorts Maker": "Tạo Video Ngắn",
    "Turn long-form content into short clips ready for TikTok, Reels, and Shorts.":
      "Chuyển nội dung dài thành clip ngắn cho TikTok, Reels, Shorts.",
    "YouTube video URL": "URL video YouTube",
    "or drop a video file here": "hoặc kéo thả file video",
    "Paste a YouTube link and let AI extract the best moments.":
      "Dán link YouTube và để AI tìm những khoảnh khắc hay nhất.",
    "Generate shorts": "Tạo video ngắn",
    "Generating…": "Đang tạo…",
    "No clips yet.": "Chưa có clip nào.",
    "Send to Composer": "Gửi sang Soạn bài",
    Transcribing: "Đang chép lời",
    "Finding highlights": "Đang tìm điểm nổi bật",
    "Rendering 9:16": "Đang dựng 9:16",
    New: "Mới",
    "Generating shorts": "Đang tạo video ngắn",
    "Generated shorts": "Video ngắn đã tạo",
    "Suggested shorts": "Gợi ý video ngắn",
    "Preparing…": "Đang chuẩn bị…",
    "Couldn't generate shorts": "Không thể tạo video ngắn",
    "The video couldn't be processed. Check the link or try uploading the file directly.":
      "Không xử lý được video này. Hãy kiểm tra lại đường link hoặc thử tải file lên trực tiếp.",
    "Still working on your video": "Vẫn đang xử lý video của bạn",
    "This long video is taking a while. Generate again in a moment to see the finished clips.":
      "Video dài cần thêm thời gian. Hãy tạo lại sau giây lát để xem các clip đã hoàn tất.",
    "Drop in a long video and let AI cut scroll-stopping 9:16 shorts.":
      "Thả vào một video dài và để AI cắt thành các clip 9:16 cuốn hút.",

    /* ── Library ── */
    "Content Library": "Thư viện nội dung",
    "All your posts in one place. Search, filter, and reuse.":
      "Tất cả bài viết. Tìm kiếm, lọc và tái sử dụng.",
    Published: "Đã đăng",
    Scheduled: "Đã lên lịch",
    Draft: "Bản nháp",
    "Search posts…": "Tìm kiếm bài viết…",
    "No posts found.": "Không tìm thấy bài viết.",
    Delete: "Xóa",
    "Post deleted.": "Đã xóa bài.",
    "Bulk schedule": "Lên lịch hàng loạt",
    "Bulk Schedule Posts": "Lên lịch hàng loạt",
    "Paste CSV rows (date, caption) — one per line, date first, then a comma, then the caption.":
      "Dán dòng CSV (ngày, nội dung) — mỗi dòng một bài, ngày trước, dấu phẩy, nội dung sau.",
    "Schedule all": "Lên lịch tất cả",
    "Scheduled N posts.": "Đã lên lịch N bài.",
    Previewing: "Xem trước",

    /* ── Settings ── */
    "Workspace Settings": "Cài đặt không gian",
    "Manage your workspace preferences.": "Quản lý tùy chọn không gian.",
    "Manage your workspace and account preferences.":
      "Quản lý tùy chọn không gian và tài khoản.",
    "Workspace name": "Tên không gian",
    Timezone: "Múi giờ",
    Save: "Lưu",
    "Settings saved.": "Đã lưu cài đặt.",
    "Could not save settings.": "Không thể lưu cài đặt.",
    Language: "Ngôn ngữ",
    "Select language": "Chọn ngôn ngữ",
    "Tiếng Việt": "Tiếng Việt",
    English: "English",
    "Connected Platforms": "Nền tảng đã kết nối",
    "Connect your social media accounts to manage them from one place.":
      "Kết nối tài khoản mạng xã hội để quản lý từ một nơi.",
    "Link account": "Liên kết tài khoản",
    "Link social accounts, then use AI tools across the composer, inbox, calendar, and shorts workflow.":
      "Liên kết tài khoản mạng xã hội, rồi dùng công cụ AI trong trình soạn, hộp thư, lịch và video ngắn.",
    "Open Composer": "Mở trình soạn",
    "Checking connected apps…": "Đang kiểm tra ứng dụng đã kết nối…",
    "apps connected": "ứng dụng đã kết nối",
    "Coming soon": "Sắp có",
    "What becomes available once accounts are connected.":
      "Các tính năng mở ra sau khi tài khoản được kết nối.",
    "Unified publishing": "Đăng hợp nhất",
    "Post once, tailor captions per app, and send it to every linked channel.":
      "Soạn một lần, chỉnh nội dung theo từng ứng dụng và gửi đến mọi kênh đã liên kết.",
    "AI inbox triage": "AI phân loại hộp thư",
    "Merge comments, DMs, and mentions into one response queue.":
      "Gộp bình luận, tin nhắn và lượt nhắc vào một hàng chờ phản hồi.",
    "Shorts handoff": "Chuyển tiếp video ngắn",
    "Send generated clips and captions straight into Composer.":
      "Đưa clip và caption đã tạo thẳng sang trình soạn.",
    "Calendar sync": "Đồng bộ lịch",
    "Schedule posts with channel status visible before publishing.":
      "Lên lịch bài viết với trạng thái kênh hiển thị trước khi đăng.",
    "OAuth setup is not configured for this workspace yet.":
      "OAuth chưa được cấu hình cho không gian này.",
    "Could not start account linking.": "Không thể bắt đầu liên kết tài khoản.",
    "Account disconnected.": "Đã ngắt kết nối tài khoản.",
    "Could not disconnect account.": "Không thể ngắt kết nối tài khoản.",
    "Could not load connected accounts.": "Không thể tải tài khoản đã kết nối.",
    "Connection status unavailable": "Không có trạng thái kết nối",
    "Working…": "Đang xử lý…",
    Connect: "Kết nối",
    Disconnect: "Ngắt kết nối",
    "Not connected": "Chưa kết nối",

    /* ── Help ── */
    "Help & Support": "Trợ giúp & Hỗ trợ",
    "Guides, keyboard shortcuts, and how to reach us.":
      "Hướng dẫn, phím tắt, và cách liên hệ.",
    "Getting started guide": "Hướng dẫn bắt đầu",
    "Keyboard shortcuts": "Phím tắt",
    "Contact support": "Liên hệ hỗ trợ",

    /* ── Shortcuts ── */
    "⌘K  Search": "⌘K  Tìm kiếm",
    "⌘B  Toggle sidebar": "⌘B  Mở/đóng thanh bên",
  };

  App.i18n = {
    current: "vi",

    setLanguage: function (lang) {
      this.current = lang;
      try { localStorage.setItem("project-t-language", lang); } catch (e) {}
      window.location.reload();
    },

    /**
     * Returns the translated string for key, or key itself if no translation.
     * @param {string} key
     * @returns {string}
     */
    t: function (key) {
      if (this.current === "en") return key;
      return phrases[key] || key;
    },

    /**
     * Returns a Vietnamese date string.
     * @param {string|Date} date
     * @returns {string}
     */
    formatDate: function (date) {
      var d = date instanceof Date ? date : new Date(date);
      if (isNaN(d.getTime())) return String(date);
      var day = d.getDate();
      var month = d.getMonth() + 1;
      var year = d.getFullYear();
      return "Ngày " + day + " tháng " + month + ", " + year;
    },

    /**
     * Returns abbreviated Vietnamese day-of-week.
     * @param {number} dayIndex  0=Sun … 6=Sat
     * @returns {string}
     */
    dayOfWeek: function (dayIndex) {
      return ["CN", "T2", "T3", "T4", "T5", "T6", "T7"][dayIndex] || "";
    },

    /**
     * Returns abbreviated Vietnamese month name.
     * @param {number} month  1-12
     * @returns {string}
     */
    monthName: function (month) {
      return (
        "Tháng " +
        [
          "",
          "1",
          "2",
          "3",
          "4",
          "5",
          "6",
          "7",
          "8",
          "9",
          "10",
          "11",
          "12",
        ][month]
      );
    },

    /**
     * Format number with Vietnamese thousands separator (dot).
     * @param {number} n
     * @returns {string}
     */
    formatNumber: function (n) {
      return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    },
  };

  // Restore saved language preference
  try {
    var savedLang = localStorage.getItem("project-t-language");
    if (savedLang) App.i18n.current = savedLang;
  } catch (e) {}

})();
