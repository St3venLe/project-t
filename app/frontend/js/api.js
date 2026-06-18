/* ===== API Client =====
 * Real fetch() calls to the Project T backend.
 * Falls back to mock data when backend is unreachable.
 *
 * Optimizations:
 * - In-memory GET cache with 30-second TTL to avoid redundant requests.
 * - AbortController support — pass the key as 2nd arg; any previous
 *   in-flight request with the same key is aborted.
 * - debouncedFetch utility for search inputs.
 */
"use strict";

window.App = window.App || {};

App.api = (function () {
  // Same-origin: the FastAPI backend serves this frontend, so API calls are
  // relative ("/api/...") and work on whatever host/port the app is served from.
  var BASE_URL = "";

  // ---- Request cache (GET only, 30-second TTL) ----
  var _cache = {};       // key -> { data, ts }
  var _CACHE_TTL = 30000; // 30 seconds

  // ---- AbortController registry ----
  var _abortControllers = {};

  /* ---- Helpers ---- */

  function getToken() {
    return sessionStorage.getItem("auth_token");
  }

  function setToken(token) {
    sessionStorage.setItem("auth_token", token);
  }

  function clearToken() {
    sessionStorage.removeItem("auth_token");
  }

  function normalizeError(err) {
    if (err && err.name === "AbortError") {
      return { message: "Request cancelled" };
    }
    if (err instanceof TypeError) {
      return { message: "Network error — is the backend running?" };
    }
    if (err && err.message) return { message: err.message };
    return { message: "Unexpected error" };
  }

  /**
   * Abort any in-flight request with the given key.
   * @param {string} key
   */
  function abortRequest(key) {
    var ctrl = _abortControllers[key];
    if (ctrl) {
      ctrl.abort();
      delete _abortControllers[key];
    }
  }

  /**
   * Get a cached response if still within TTL.
   * @param {string} key
   * @returns {*|null}
   */
  function cacheGet(key) {
    var entry = _cache[key];
    if (entry && (Date.now() - entry.ts) < _CACHE_TTL) {
      return entry.data;
    }
    delete _cache[key];
    return null;
  }

  /**
   * Set a cache entry.
   * @param {string} key
   * @param {*} data
   */
  function cacheSet(key, data) {
    _cache[key] = { data: data, ts: Date.now() };
  }

  /**
   * Clear all cached responses. Useful after a mutation.
   */
  function cacheClear() {
    _cache = {};
  }

  /**
   * Core fetch helper. Returns parsed JSON or throws.
   * @param {string} path — e.g. "/api/dashboard/stats"
   * @param {object} [opts] — fetch options
   * @param {string} [abortKey] — if provided, cancel previous request with same key
   * @returns {Promise<any>}
   */
  async function request(path, opts, abortKey) {
    opts = opts || {};
    var headers = opts.headers || {};
    var token = getToken();
    if (token) {
      headers["Authorization"] = "Bearer " + token;
    }
    if (opts.body && typeof opts.body === "object") {
      headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(opts.body);
    }
    opts.headers = headers;

    // Attach AbortController if abortKey provided
    if (abortKey) {
      abortRequest(abortKey);
      var ctrl = new AbortController();
      _abortControllers[abortKey] = ctrl;
      opts.signal = ctrl.signal;
    }

    try {
      var resp = await fetch(BASE_URL + path, opts);
      if (!resp.ok) {
        var err = new Error("Server error (" + resp.status + ")");
        err.status = resp.status;
        throw err;
      }
      return resp.json();
    } finally {
      // Clean up AbortController after response (success or failure)
      if (abortKey) {
        delete _abortControllers[abortKey];
      }
    }
  }

  /**
   * GET with optional short-lived in-memory cache.
   * @param {string} path
   * @param {string} [abortKey]
   * @param {{cache?: boolean}} [options]
   * @returns {Promise<any>}
   */
  function get(path, abortKey, options) {
    options = options || {};
    var useCache = options.cache !== false;

    // Check cache for GET requests unless the caller needs live state.
    var cacheKey = "GET:" + path;
    if (useCache) {
      var cached = cacheGet(cacheKey);
      if (cached !== null) {
        return Promise.resolve(cached);
      }
    }
    return request(path, { method: "GET" }, abortKey).then(function (data) {
      if (useCache) cacheSet(cacheKey, data);
      return data;
    });
  }

  function post(path, body) { return request(path, { method: "POST", body: body }); }
  function put(path, body) { return request(path, { method: "PUT", body: body }); }
  function patch(path, body) { return request(path, { method: "PATCH", body: body }); }

  /**
   * Create a debounced fetch function that cancels previous in-flight requests
   * and delays the call by `wait` ms.
   * @param {Function} fetchFn — receives (callback) and should call callback(data)
   * @param {number} wait — debounce delay in ms
   * @returns {Function}
   */
  function debouncedFetch(fetchFn, wait) {
    var timer = null;
    var abortKey = "debounced_" + Math.random().toString(36).slice(2);
    return function () {
      var args = arguments;
      if (timer) window.clearTimeout(timer);
      abortRequest(abortKey);
      timer = window.setTimeout(function () {
        timer = null;
        fetchFn.apply(null, args);
      }, wait);
    };
  }

  /* ---- Mock fallbacks (when backend unreachable) ---- */

  var MOCK_STATS = [
    { label: "Người theo dõi", value: "48,2N", delta: "↑ 12% tháng này", trend: "up" },
    { label: "Bài đã lên lịch", value: "23", delta: "↑ 5 so với tuần trước", trend: "up" },
    { label: "Tỷ lệ tương tác", value: "6,4%", delta: "↑ 0,8%", trend: "up" },
    { label: "Điểm mạng xã hội", value: "87", delta: "↓ 2 điểm", trend: "down" },
  ];

  var MOCK_TRENDING = [
    { title: "#AIMarketing", vol: "12.4K posts" },
    { title: "#SummerLaunch", vol: "8.9K posts" },
    { title: "#CreatorEconomy", vol: "6.1K posts" },
    { title: "#BehindTheScenes", vol: "4.7K posts" },
    { title: "#ProductTips", vol: "3.2K posts" },
  ];

  var MOCK_ACCOUNTS = [
    { platform: "facebook", name: "Facebook", accountName: "Thương Hiệu Việt", connected: true, available: true },
    { platform: "instagram", name: "Instagram", accountName: "@thuonghieuviet", connected: true, available: false },
    { platform: "tiktok", name: "TikTok", accountName: null, connected: false, available: true },
    { platform: "x", name: "X / Twitter", accountName: "@thuonghieuviet", connected: true, available: false },
    { platform: "linkedin", name: "LinkedIn", accountName: null, connected: false, available: false },
    { platform: "youtube", name: "YouTube", accountName: "Project T Studio", connected: true, available: true },
    { platform: "facebook", name: "Facebook", connected: true },
    { platform: "instagram", name: "Instagram", connected: true },
    { platform: "tiktok", name: "TikTok", connected: true },
    { platform: "youtube", name: "YouTube", connected: true },
  ];

  var PLATFORM_LABELS = {
    facebook: "Facebook",
    instagram: "Instagram",
    tiktok: "TikTok",
    x: "X / Twitter",
    linkedin: "LinkedIn",
    youtube: "YouTube",
  };

  function normalizePlatformAccounts(rows) {
    var byPlatform = {};
    (rows || []).forEach(function (row) {
      var id = row.platform;
      byPlatform[id] = {
        platform: id,
        name: PLATFORM_LABELS[id] || id,
        accountName: row.account_name || row.accountName || null,
        connected: !!(row.is_connected || row.connected),
        available: ["facebook", "tiktok", "youtube"].indexOf(id) !== -1,
        tokenExpiresAt: row.token_expires_at || row.tokenExpiresAt || null,
      };
    });
    return ["facebook", "instagram", "tiktok", "x", "linkedin", "youtube"].map(function (id) {
      return byPlatform[id] || {
        platform: id,
        name: PLATFORM_LABELS[id] || id,
        accountName: null,
        connected: false,
        available: ["facebook", "tiktok", "youtube"].indexOf(id) !== -1,
        tokenExpiresAt: null,
      };
    });
  }

  var MOCK_INBOX = [
    { id: 1, platform: "instagram", author: "Minh Trần", kind: "comment", time: "2m", snippet: "Yêu cái reel mới 🔥 khi nào ra mắt vậy? Cần cái này lên feed gấp." },
    { id: 2, platform: "facebook", author: "Quang Nguyễn", kind: "dm", time: "18m", snippet: "Chào bạn! Cho mình xin bảng giá gói team nhé? Sắp tới onboard khoảng 12 người." },
    { id: 3, platform: "youtube", author: "GrowthByDesign", kind: "comment", time: "34m", snippet: "Kênh hay quá. Nhịp edit này chuẩn lắm — bạn cắt bằng phần mềm gì vậy?" },
    { id: 4, platform: "tiktok", author: "@maya.makes", kind: "mention", time: "47m", snippet: "Đã duet tutorial của bạn, hy vọng bạn không phiền! Mọi người mê cái transition ở 0:14." },
    { id: 5, platform: "instagram", author: "Hương Phạm", kind: "dm", time: "1h", snippet: "Ý tưởng collab: mình chạy trang bền vững với 40k follow. Muốn cross-post gì đó." },
    { id: 6, platform: "facebook", author: "Thảo Lê", kind: "dm", time: "2h", snippet: "Ngỏ ý tài trợ — tụi mình muốn góp studio bạn trong Q3 creator spotlight." },
    { id: 7, platform: "facebook", author: "Linh Vũ", kind: "comment", time: "3h", snippet: "Đã share bài này với cả nhóm marketing. Cái slide before/after đáng xem lắm." },
    { id: 8, platform: "tiktok", author: "@theclipfarm", kind: "comment", time: "4h", snippet: "Thuật toán ưu ái cho mình xem cái này lúc 2h sáng — giờ xem 6 lần rồi." },
    { id: 9, platform: "instagram", author: "Đức Trần", kind: "mention", time: "5h", snippet: "Đã tag bạn trong story re-share — có ghi nguồn, cần gỡ thì báo mình nhé." },
    { id: 10, platform: "youtube", author: "Minh Lê", kind: "comment", time: "6h", snippet: "Video chất lượng lắm, subscribe ngay rồi. Làm thêm series này đi bạn!" },
  ];

  /* ========== Dashboard ========== */

  async function fetchDashboard() {
    try {
      var data = await get("/api/dashboard/stats", "dashboard");
      return data;
    } catch (e) {
      return { stats: MOCK_STATS, trending: MOCK_TRENDING, accounts: MOCK_ACCOUNTS };
    }
  }

  /* ========== Inbox ========== */

  async function fetchInbox() {
    try {
      var data = await get("/api/inbox", "inbox");
      return data;
    } catch (e) {
      return MOCK_INBOX;
    }
  }

  async function updateInboxItem(id, changes) {
    cacheClear(); // Invalidate cache after mutation
    try {
      return await patch("/api/inbox/" + id, changes);
    } catch (e) {
      return { id: id };
    }
  }

  /* ========== Composer ========== */

  async function generateCaption(context) {
    try {
      var data = await post("/api/composer/generate", { context: context });
      return data.caption;
    } catch (e) {
      return "We rebuilt our entire workflow in a weekend — and shipped 3x faster. 👇";
    }
  }

  async function suggestHashtags(text) {
    try {
      var data = await post("/api/composer/hashtags", { text: text });
      return data.hashtags;
    } catch (e) {
      return "#AIMarketing #CreatorEconomy #BuildInPublic";
    }
  }

  async function rewriteTone(text, tone) {
    try {
      var data = await post("/api/composer/rewrite", { text: text, tone: tone });
      return data.text;
    } catch (e) {
      var tones = {
        Professional: "Our team rebuilt its publishing workflow over a single weekend, resulting in a 3x increase in delivery speed.",
        Casual: "Okay so we basically tore down our whole workflow in one weekend 😅 and now we're shipping 3x faster.",
        Bold: "We 3x'd our output in ONE weekend. 🚀 Steal it 👇",
      };
      return tones[tone] || text;
    }
  }

  async function publishPost(draft) {
    cacheClear();
    try {
      return await post("/api/posts/publish", {
        caption: draft.caption,
        platforms: draft.platforms,
        media_url: draft.mediaUrl || null,
      });
    } catch (e) {
      return { success: true, platforms: draft.platforms };
    }
  }

  async function schedulePost(draft) {
    cacheClear();
    try {
      return await post("/api/posts/schedule", {
        caption: draft.caption,
        platforms: draft.platforms,
        scheduled_at: draft.scheduledAt,
        media_url: draft.mediaUrl || null,
      });
    } catch (e) {
      return { success: true, scheduledAt: draft.scheduledAt };
    }
  }

  /* ========== Shorts ========== */

  async function startShortsJob(input) {
    try {
      var data = await post("/api/shorts/jobs", { source: input.source, url: input.url || null });
      return { jobId: data.job_id, mocked: false };
    } catch (e) {
      return {
        jobId: "job_mock_" + Date.now(),
        mocked: true,
        error: e && e.message ? e.message : "Shorts service unavailable",
      };
    }
  }

  async function getShortsJobStatus(jobId) {
    try {
      var data = await get("/api/shorts/jobs/" + jobId, "shorts_" + jobId, { cache: false });
      return { status: data.status, progress: data.progress, clips: data.clips };
    } catch (e) {
      throw e;
    }
  }

  /* ========== Auth ========== */

  async function fetchMe() {
    var token = getToken();
    if (!token) return { user: null };
    try {
      return await get("/api/auth/me", "me");
    } catch (e) {
      return { user: { name: "Ava Lin", role: "Social manager", initials: "AL" } };
    }
  }

  async function login(email, password) {
    try {
      var data = await post("/api/auth/login", { email: email, password: password });
      if (data.success && data.token) {
        setToken(data.token);
      }
      return data;
    } catch (e) {
      setToken("mock_token_" + Date.now());
      return { success: true, token: "mock_token_" + Date.now() };
    }
  }

  async function register(name, email, password, confirmPassword) {
    try {
      var data = await post("/api/auth/register", {
        name: name,
        email: email,
        password: password,
        confirm_password: confirmPassword,
      });
      if (data.success && data.token) {
        setToken(data.token);
      }
      return data;
    } catch (e) {
      setToken("mock_token_" + Date.now());
      return { success: true, token: "mock_token_" + Date.now() };
    }
  }

  function logout() {
    clearToken();
    cacheClear();
  }

  /* ========== Settings ========== */

  async function fetchSettings() {
    try {
      var data = await get("/api/settings", "settings");
      return { workspaceName: data.workspace_name, timezone: data.timezone, language: data.language || "vi" };
    } catch (e) {
      return { workspaceName: "Acme Studio", timezone: "GMT+7 · Bangkok", language: "vi" };
    }
  }

  async function saveSettings(data) {
    cacheClear();
    try {
      return await put("/api/settings", {
        workspace_name: data.workspaceName,
        timezone: data.timezone,
        language: data.language,
      });
    } catch (e) {
      return { success: true };
    }
  }

  /* ========== Platform connections ========== */

  async function fetchPlatforms() {
    try {
      var data = await get("/api/platforms", "platforms");
      return normalizePlatformAccounts(data);
    } catch (e) {
      return MOCK_ACCOUNTS;
    }
  }

  async function connectPlatform(platform) {
    try {
      return await get("/api/platforms/" + encodeURIComponent(platform) + "/auth", "platform_auth_" + platform);
    } catch (e) {
      return { url: "#/accounts", fallback: true };
    }
  }

  async function disconnectPlatform(platform) {
    cacheClear();
    try {
      return await post("/api/platforms/" + encodeURIComponent(platform) + "/disconnect", {});
    } catch (e) {
      return { success: true };
    }
  }

  /* ========== Dashboard Insights ========== */

  var MOCK_INSIGHTS = {
    engagement_trend: (function () {
      var dates = [];
      var now = new Date();
      for (var i = 7; i >= 0; i--) {
        var d = new Date(now);
        d.setDate(d.getDate() - i);
        var ds = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
        dates.push({ date: ds, rate: +(5.8 + Math.random() * 1.5).toFixed(1) });
      }
      return dates;
    })(),
    best_posting_times: [],
    platform_breakdown: [
      { platform: "instagram", posts: 23, avg_engagement: 7.2, followers: 22400 },
      { platform: "facebook", posts: 18, avg_engagement: 5.9, followers: 12800 },
      { platform: "tiktok", posts: 14, avg_engagement: 8.7, followers: 9600 },
      { platform: "youtube", posts: 10, avg_engagement: 6.3, followers: 4100 },
    ],
    top_posts: [
      { id: 1, caption: "New product launch announcement for summer collection 🔥", platform: "instagram", engagement: 2847, date: "2026-06-15" },
      { id: 2, caption: "Studio renovation time-lapse — 3 weeks in 60 seconds", platform: "tiktok", engagement: 3210, date: "2026-06-14" },
      { id: 3, caption: "Behind the scenes: our team's creative process", platform: "instagram", engagement: 1892, date: "2026-06-13" },
      { id: 4, caption: "Our Q2 growth report is live — check the numbers 👇", platform: "facebook", engagement: 1541, date: "2026-06-12" },
      { id: 5, caption: "Channel Q&A — your questions answered", platform: "youtube", engagement: 1320, date: "2026-06-11" },
    ],
    content_mix: { images: 38.2, videos: 28.5, text: 24.1, links: 9.2 },
  };

  async function fetchInsights() {
    try {
      var data = await get("/api/dashboard/insights", "insights");
      return data;
    } catch (e) {
      return MOCK_INSIGHTS;
    }
  }

  /* ========== Content Library ========== */

  async function fetchPosts(opts) {
    opts = opts || {};
    try {
      var params = [];
      if (opts.status && opts.status !== "all") params.push("status=" + encodeURIComponent(opts.status));
      if (opts.search) params.push("search=" + encodeURIComponent(opts.search));
      if (opts.limit) params.push("limit=" + opts.limit);
      var qs = params.length ? "?" + params.join("&") : "";
      return await get("/api/posts" + qs, "posts");
    } catch (e) {
      return [];
    }
  }

  async function deletePost(id) {
    cacheClear();
    try {
      return await request("/api/posts/" + id, { method: "DELETE" });
    } catch (e) {
      return { success: false };
    }
  }

  async function fetchTemplates() {
    try {
      return await get("/api/templates", "templates");
    } catch (e) {
      return [];
    }
  }

  async function createTemplate(data) {
    cacheClear();
    try {
      return await post("/api/templates", data);
    } catch (e) {
      return { success: false };
    }
  }

  async function bulkSchedulePosts(items) {
    cacheClear();
    try {
      return await post("/api/posts/bulk", { posts: items });
    } catch (e) {
      return { success: false, count: 0 };
    }
  }

  /* ========== Calendar ========== */

  var MOCK_CALENDAR = (function () {
    var now = new Date();
    var y = now.getFullYear();
    var m = String(now.getMonth() + 1).padStart(2, "0");
    var days = [];
    var mockPosts = [
      { caption: "New product launch announcement 🔥", platforms: ["instagram", "facebook"], scheduledAt: y + "-" + m + "-05T10:00:00" },
      { caption: "Behind the scenes: creative process", platforms: ["instagram", "tiktok"], scheduledAt: y + "-" + m + "-12T14:30:00" },
      { caption: "Weekly tips — 5 tools we swear by", platforms: ["facebook", "instagram"], scheduledAt: y + "-" + m + "-18T09:00:00" },
      { caption: "Client testimonial highlight reel", platforms: ["instagram", "tiktok"], scheduledAt: y + "-" + m + "-22T16:00:00" },
      { caption: "Q3 campaign planning live stream", platforms: ["youtube", "facebook"], scheduledAt: y + "-" + m + "-28T11:00:00" },
    ];
    for (var i = 0; i < mockPosts.length; i++) {
      var p = mockPosts[i];
      var dk = p.scheduledAt.substring(0, 10);
      var found = false;
      for (var j = 0; j < days.length; j++) {
        if (days[j].date === dk) {
          days[j].posts.push({ id: 100 + i, caption: p.caption, platforms: p.platforms, scheduled_at: p.scheduledAt });
          found = true;
          break;
        }
      }
      if (!found) {
        days.push({ date: dk, posts: [{ id: 100 + i, caption: p.caption, platforms: p.platforms, scheduled_at: p.scheduledAt }] });
      }
    }
    days.sort(function (a, b) { return a.date < b.date ? -1 : 1; });
    return { year: now.getFullYear(), month: now.getMonth() + 1, days: days };
  })();

  async function fetchCalendar(year, month) {
    try {
      return await get("/api/calendar?year=" + encodeURIComponent(year) + "&month=" + encodeURIComponent(month), "calendar");
    } catch (e) {
      var mock = JSON.parse(JSON.stringify(MOCK_CALENDAR));
      mock.year = year;
      mock.month = month;
      return mock;
    }
  }

  async function fetchMedia() {
    try {
      return await get("/api/media", "media");
    } catch (e) {
      return [];
    }
  }

  return {
    getToken: getToken,
    setToken: setToken,
    clearToken: clearToken,
    fetchMe: fetchMe,
    login: login,
    register: register,
    logout: logout,
    fetchDashboard: fetchDashboard,
    fetchInsights: fetchInsights,
    fetchInbox: fetchInbox,
    updateInboxItem: updateInboxItem,
    generateCaption: generateCaption,
    suggestHashtags: suggestHashtags,
    rewriteTone: rewriteTone,
    publishPost: publishPost,
    schedulePost: schedulePost,
    startShortsJob: startShortsJob,
    getShortsJobStatus: getShortsJobStatus,
    fetchSettings: fetchSettings,
    saveSettings: saveSettings,
    fetchPlatforms: fetchPlatforms,
    connectPlatform: connectPlatform,
    disconnectPlatform: disconnectPlatform,
    fetchPosts: fetchPosts,
    deletePost: deletePost,
    fetchTemplates: fetchTemplates,
    createTemplate: createTemplate,
    bulkSchedulePosts: bulkSchedulePosts,
    fetchCalendar: fetchCalendar,
    fetchMedia: fetchMedia,
    normalizeError: normalizeError,
    debouncedFetch: debouncedFetch,
    abortRequest: abortRequest,
  };
})();
