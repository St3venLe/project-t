/* ===== Dashboard View =====
 * Fetches stats from API, renders stat grid, insights section,
 * trending topics, and connected accounts.
 * Layout: CampaignHub-inspired 3-column split with progress ring.
 */
"use strict";

window.App = window.App || {};
App.views = App.views || {};

App.views.dashboard = (function () {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;
  var t = App.i18n ? App.i18n.t.bind(App.i18n) : function (k) { return k; };

  function mount(container) {
    container.innerHTML =
      '<div class="view__head">' +
      '<h1 class="view__title">' + t("Welcome back") + '</h1>' +
      '<p class="view__sub">Linh Nguyễn · Thương Hiệu Việt</p>' +
      "</div>" +
      App.components.renderSkeletonStatCards(4);

    App.state.setLoading("dashboard", true);
    Promise.all([App.api.fetchDashboard(), App.api.fetchInsights()])
      .then(function (results) {
        App.state.set("dashData", results[0]);
        App.state.set("insights", results[1]);
        App.state.setLoading("dashboard", false);
        renderContent(container, results[0], results[1]);
      })
      .catch(function (err) {
        App.state.setLoading("dashboard", false);
        App.state.setError("dashboard", App.api.normalizeError(err).message);
        container.innerHTML =
          '<div class="view__head">' +
          '<h1 class="view__title">' + t("Welcome back") + '</h1>' +
          '<p class="view__sub">Linh Nguyễn · Thương Hiệu Việt</p>' +
          "</div>" +
          '<div class="error-banner">' +
          "<span>" + esc(App.state.getError("dashboard") || "Không thể tải bảng tin") + "</span>" +
          '<button class="btn btn--ghost btn--sm" onclick="App.router.navigate(\'dashboard\')">' + t("Retry") + "</button>" +
          "</div>";
      });

    return null;
  }

  /* ── Stat card icons ── */
  var STAT_ICONS = {
    followers:
      '<svg viewBox="0 0 24 24" width="18" height="18" fill="none">' +
      '<circle cx="9" cy="7" r="4" stroke="currentColor" stroke-width="1.8"/>' +
      '<path d="M3 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2" stroke="currentColor" stroke-width="1.8"/>' +
      '<path d="M16 3.13a4 4 0 0 1 0 7.75M21 21v-2a4 4 0 0 0-3-3.85" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>' +
      "</svg>",
    scheduled:
      '<svg viewBox="0 0 24 24" width="18" height="18" fill="none">' +
      '<rect x="3" y="4" width="18" height="18" rx="2" stroke="currentColor" stroke-width="1.8"/>' +
      '<path d="M16 2v4M8 2v4M3 10h18" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>' +
      '<path d="M9 16l2 2 4-4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>' +
      "</svg>",
    engagement:
      '<svg viewBox="0 0 24 24" width="18" height="18" fill="none">' +
      '<path d="M22 22H2V12" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>' +
      '<path d="M5 20l6-8 4 3 6-6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<circle cx="5" cy="20" r="1.5" fill="currentColor"/>' +
      "</svg>",
    score:
      '<svg viewBox="0 0 24 24" width="18" height="18" fill="none">' +
      '<path d="M12 20V10M18 20V4M6 20v-4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>' +
      "</svg>",
  };

  /* ========== Main render ========== */

  function renderContent(container, data, insights) {
    var stats = data.stats;
    var trending = data.trending;
    var accounts = data.accounts;

    // Attach icons to stats
    var iconKeys = ["followers", "scheduled", "engagement", "score"];
    for (var i = 0; i < stats.length; i++) {
      stats[i].icon = STAT_ICONS[iconKeys[i]] || "";
    }

    var statCards = stats
      .map(function (s, i) {
        return App.components.renderStatCard(s, i);
      })
      .join("");

    /* ---- Trending topics ---- */
    var trendRows = trending
      .map(function (tr, i) {
        return (
          '<li class="trend-row stagger-' + (i + 1) + '">' +
          '<span class="trend-row__info">' +
          '<span class="trend-row__title">' + esc(tr.title) + "</span>" +
          '<span class="trend-row__vol">' + esc(tr.vol) + " bài viết</span>" +
          "</span>" +
          '<button class="btn btn--ghost btn--sm" data-create-draft type="button">' +
          t("Create post") +
          "</button>" +
          "</li>"
        );
      })
      .join("");

    /* ---- Connected accounts ---- */
    var connectedCount = accounts.filter(function (a) { return a.connected; }).length;
    var accountRows = accounts
      .map(function (a) {
        var p = PLATFORM_ICONS[a.platform] || PLATFORM_ICONS.facebook;
        var dotClass = a.connected ? "status-dot--on" : "status-dot--off";
        var pillClass = a.connected ? "pill--on" : "pill--off";
        var pillText = a.connected ? t("Connected") : t("Disconnected");
        var iconClass =
          a.platform === "instagram" ? "account-row__icon account-row__icon--ig" : "account-row__icon";
        return (
          '<li class="account-row">' +
          '<span class="' + iconClass + '" style="background:' + p.bg + '" aria-hidden="true">' +
          svg(p.mark, a.platform === "x" ? 16 : 18) +
          "</span>" +
          '<span class="account-row__name">' + esc(a.name) + "</span>" +
          '<span class="status-dot ' + dotClass + '" aria-hidden="true"></span>' +
          '<span class="pill ' + pillClass + '">' + pillText + "</span>" +
          "</li>"
        );
      })
      .join("");

    /* ---- Engagement rate for progress ring ---- */
    var engRate = 41; // default
    if (stats && stats[2] && stats[2].value) {
      engRate = parseFloat(String(stats[2].value).replace(",", ".")) || 41;
    }

    /* ---- Layout ── */
    container.innerHTML =
      '<div class="view__head">' +
      '<h1 class="view__title">' + t("Welcome back") + '</h1>' +
      '<p class="view__sub">Linh Nguyễn · Thương Hiệu Việt</p>' +
      "</div>" +
      '<div class="stat-grid">' + statCards + "</div>" +
      renderInsightsSection(insights) +
      /* 3-column split: 2/3 left + 1/3 right */
      '<div class="dash-split">' +
      /* Left column (2/3): trending */
      '<article class="card panel stagger-5">' +
      '<div class="panel__head">' +
      '<h2 class="panel__title">' + t("Trending topics") + '</h2>' +
      '<span class="panel__hint panel__hint--inline">Cập nhật 10 phút trước</span>' +
      "</div>" +
      '<ul class="list trend-list">' + trendRows + "</ul>" +
      "</article>" +
      /* Right column (1/3): progress ring + accounts */
      '<div class="dash-sidebar">' +
      /* Progress ring */
      '<article class="card panel stagger-5">' +
      '<div class="panel__head">' +
      '<h2 class="panel__title">' + t("Engagement rate") + '</h2>' +
      "</div>" +
      renderProgressRing(engRate) +
      "</article>" +
      /* Connected accounts */
      '<article class="card panel stagger-6">' +
      '<div class="panel__head">' +
      '<h2 class="panel__title">' + t("Connected accounts") + '</h2>' +
      '<span class="panel__hint panel__hint--inline">' +
      connectedCount + " / " + accounts.length + " hoạt động" +
      "</span>" +
      "</div>" +
      '<ul class="list account-list">' + accountRows + "</ul>" +
      "</article>" +
      "</div>" +
      "</div>";

    // Re-bind "Create draft post" buttons
    Array.from(container.querySelectorAll("[data-create-draft]")).forEach(function (btn) {
      btn.addEventListener("click", function () {
        App.router.navigate("composer");
      });
    });
  }

  /* ---- Progress ring (CampaignHub pattern) ---- */
  function renderProgressRing(pct) {
    var r = 52;
    var circumference = 2 * Math.PI * r;
    var offset = circumference - (pct / 100) * circumference;
    return (
      '<div class="progress-ring">' +
      '<svg class="progress-ring__svg" width="140" height="140" viewBox="0 0 120 120">' +
      '<circle class="progress-ring__bg" cx="60" cy="60" r="' + r + '" stroke-width="8"/>' +
      '<circle class="progress-ring__fill" cx="60" cy="60" r="' + r + '" stroke-width="8"' +
      ' stroke-dasharray="' + circumference + '" stroke-dashoffset="' + offset + '"/>' +
      "</svg>" +
      '<span class="progress-ring__value">' + pct + '%</span>' +
      '<span class="progress-ring__label">' + t("Engagement rate") + '</span>' +
      "</div>"
    );
  }

  /* ========== Insights section ========== */

  function renderInsightsSection(insights) {
    if (!insights) {
      return (
        '<section class="insight-section">' +
        '<h2 class="insight-section__title">' + t("Analytics & insights") + '</h2>' +
        '<div class="insight-grid">' +
        '<div class="card insight-card"><div style="display:flex;flex-direction:column;gap:10px;padding:16px"><span class="skeleton" style="width:100px;height:14px"></span><span class="skeleton" style="width:100%;height:160px;border-radius:var(--radius)"></span><span class="skeleton" style="width:60%;height:12px"></span></div></div>' +
        '<div class="card insight-card"><div style="display:flex;flex-direction:column;gap:10px;padding:16px"><span class="skeleton" style="width:120px;height:14px"></span><span class="skeleton" style="width:100%;height:160px;border-radius:var(--radius)"></span><span class="skeleton" style="width:50%;height:12px"></span></div></div>' +
        '<div class="card insight-card"><div style="display:flex;flex-direction:column;gap:10px;padding:16px"><span class="skeleton" style="width:90px;height:14px"></span><div style="display:flex;gap:4px;align-items:flex-end">' +
        Array.from({ length: 7 }).map(function () { return '<span class="skeleton" style="flex:1;height:80px;border-radius:var(--radius-sm)"></span>'; }).join("") +
        '</div></div></div>' +
        '<div class="card insight-card"><div style="display:flex;flex-direction:column;gap:10px;padding:16px"><span class="skeleton" style="width:110px;height:14px"></span><span class="skeleton" style="width:100%;height:160px;border-radius:var(--radius)"></span></div></div>' +
        '<div class="card insight-card"><div style="display:flex;flex-direction:column;gap:10px;padding:16px"><span class="skeleton" style="width:100px;height:14px"></span><span class="skeleton" style="width:100%;height:160px;border-radius:var(--radius)"></span></div></div>' +
        "</div>" +
        "</section>"
      );
    }

    return (
      '<section class="insight-section">' +
      '<h2 class="insight-section__title">' + t("Analytics & insights") + '</h2>' +
      '<div class="insight-grid">' +
      renderEngagementTrend(insights.engagement_trend) +
      renderBestPostingTimes(insights.best_posting_times) +
      renderPlatformBreakdown(insights.platform_breakdown) +
      renderTopPosts(insights.top_posts) +
      renderContentMix(insights.content_mix) +
      "</div>" +
      "</section>"
    );
  }

  /* ---- Engagement trend: vertical bar chart ---- */
  function renderEngagementTrend(trend) {
    if (!trend || trend.length === 0) {
      return '<article class="card insight-card"><div class="empty-state"><p>Không có dữ liệu xu hướng</p></div></article>';
    }
    var maxRate = 0;
    for (var i = 0; i < trend.length; i++) {
      if (trend[i].rate > maxRate) maxRate = trend[i].rate;
    }
    var maxHeight = maxRate > 0 ? maxRate : 1;
    var barsHtml = "";
    for (var j = 0; j < trend.length; j++) {
      var pt = trend[j];
      var pct = Math.round((pt.rate / maxHeight) * 100);
      var parts = pt.date.split("-");
      var shortDate = months[parseInt(parts[1], 10) - 1] + " " + parseInt(parts[2], 10);
      var opacity = (0.3 + (pct / 100) * 0.7).toFixed(2);
      barsHtml +=
        '<div class="bar-chart__col">' +
        '<div class="bar-chart__bar" style="height:' + pct + '%;opacity:' + opacity + '" title="' + pt.rate + '%"></div>' +
        '<span class="bar-chart__label">' + shortDate + "</span>" +
        '<span class="bar-chart__val">' + pt.rate + "%</span>" +
        "</div>";
    }
    return (
      '<article class="card insight-card insight-card--wide">' +
      '<div class="insight-card__head">' +
      '<h3 class="insight-card__title">' + t("Engagement trend") + '</h3>' +
      '<span class="insight-card__hint">' + trend.length + " ngày qua</span>" +
      "</div>" +
      '<div class="bar-chart">' + barsHtml + "</div>" +
      "</article>"
    );
  }

  /* ---- Best posting times: compact heatmap ---- */
  function renderBestPostingTimes(times) {
    if (!times || times.length === 0) {
      return '<article class="card insight-card"><div class="empty-state"><p>Không có dữ liệu</p></div></article>';
    }
    var DAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
    var BLOCKS = [
      { label: "0-4", start: 0, end: 4 },
      { label: "4-8", start: 4, end: 8 },
      { label: "8-12", start: 8, end: 12 },
      { label: "12-16", start: 12, end: 16 },
      { label: "16-20", start: 16, end: 20 },
      { label: "20-24", start: 20, end: 24 },
    ];
    var grid = {};
    for (var d = 0; d < DAYS.length; d++) {
      grid[DAYS[d]] = {};
      for (var b = 0; b < BLOCKS.length; b++) {
        grid[DAYS[d]][BLOCKS[b].label] = { sum: 0, count: 0 };
      }
    }
    for (var t2 = 0; t2 < Math.min(times.length, 500); t2++) {
      var pt2 = times[t2];
      for (var bi = 0; bi < BLOCKS.length; bi++) {
        var block = BLOCKS[bi];
        if (pt2.hour >= block.start && pt2.hour < block.end) {
          if (!grid[pt2.day_of_week]) grid[pt2.day_of_week] = {};
          if (!grid[pt2.day_of_week][block.label]) {
            grid[pt2.day_of_week][block.label] = { sum: 0, count: 0 };
          }
          grid[pt2.day_of_week][block.label].sum += pt2.avg_engagement;
          grid[pt2.day_of_week][block.label].count += 1;
        }
      }
    }
    var maxAvg = 0;
    for (var dd = 0; dd < DAYS.length; dd++) {
      for (var bb = 0; bb < BLOCKS.length; bb++) {
        var cell = grid[DAYS[dd]][BLOCKS[bb].label];
        if (cell && cell.count > 0) {
          var avg = cell.sum / cell.count;
          if (avg > maxAvg) maxAvg = avg;
        }
      }
    }
    maxAvg = maxAvg > 0 ? maxAvg : 1;
    var heatmapHtml =
      '<div class="heatmap-grid">' +
      '<div class="heatmap-row heatmap-row--head">' +
      '<span class="heatmap-cell heatmap-cell--label"></span>';
    for (var bi2 = 0; bi2 < BLOCKS.length; bi2++) {
      heatmapHtml += '<span class="heatmap-cell heatmap-cell--head">' + BLOCKS[bi2].label + "</span>";
    }
    heatmapHtml += "</div>";
    for (var di = 0; di < DAYS.length; di++) {
      heatmapHtml += '<div class="heatmap-row">';
      heatmapHtml += '<span class="heatmap-cell heatmap-cell--label">' + DAYS[di] + "</span>";
      for (var bj = 0; bj < BLOCKS.length; bj++) {
        var c = grid[DAYS[di]][BLOCKS[bj].label];
        var avgVal = 0;
        if (c && c.count > 0) avgVal = c.sum / c.count;
        var intensity = avgVal / maxAvg;
        var tint = Math.round(0.08 + intensity * 0.25);
        heatmapHtml += '<span class="heatmap-cell heatmap-cell--data" style="background:oklch(0.45 0.12 195 / ' + tint.toFixed(2) + ')"></span>';
      }
      heatmapHtml += "</div>";
    }
    heatmapHtml += "</div>";
    // Find top 3 optimal windows
    var topWindows = [];
    for (var dd2 = 0; dd2 < DAYS.length; dd2++) {
      for (var bb2 = 0; bb2 < BLOCKS.length; bb2++) {
        var c2 = grid[DAYS[dd2]][BLOCKS[bb2].label];
        if (c2 && c2.count > 0) {
          topWindows.push({ day: DAYS[dd2], block: BLOCKS[bb2].label, avg: c2.sum / c2.count });
        }
      }
    }
    topWindows.sort(function (a, b) { return b.avg - a.avg; });
    topWindows = topWindows.slice(0, 3);

    var recommendationsHtml = "";
    for (var tw = 0; tw < topWindows.length; tw++) {
      var medal = tw === 0 ? "🥇" : tw === 1 ? "🥈" : "🥉";
      recommendationsHtml +=
        '<div class="best-time-row">' +
        '<span class="best-time-medal">' + medal + '</span>' +
        '<span class="best-time-label">' + topWindows[tw].day + " · " + topWindows[tw].block + "h" + '</span>' +
        "</div>";
    }

    return (
      '<article class="card insight-card">' +
      '<div class="insight-card__head">' +
      '<h3 class="insight-card__title">' + t("Best posting times") + '</h3>' +
      '<span class="insight-card__hint">Hoạt động trong tuần</span>' +
      "</div>" +
      heatmapHtml +
      '<div class="best-time-recommendations">' +
      '<h4 class="best-time-label-title">' + t("Top 3 optimal windows") + '</h4>' +
      recommendationsHtml +
      "</div>" +
      "</article>"
    );
  }

  /* ---- Platform breakdown ---- */
  function renderPlatformBreakdown(breakdown) {
    if (!breakdown || breakdown.length === 0) {
      return '<article class="card insight-card"><div class="empty-state"><p>Không có dữ liệu</p></div></article>';
    }
    var maxPosts = 1;
    for (var i = 0; i < breakdown.length; i++) {
      if (breakdown[i].posts > maxPosts) maxPosts = breakdown[i].posts;
    }
    var rows = breakdown
      .map(function (pb) {
        var pct = Math.round((pb.posts / maxPosts) * 100);
        var p = PLATFORM_ICONS[pb.platform] || PLATFORM_ICONS.facebook;
        var followersDisplay = pb.followers >= 1000
          ? (pb.followers / 1000).toFixed(1) + "N"
          : String(pb.followers);
        return (
          '<div class="bar-row">' +
          '<span class="bar-row__icon" style="background:' + p.bg + '" aria-hidden="true">' +
          App.utils.svg(p.mark, 14) +
          "</span>" +
          '<span class="bar-row__name">' + esc(pb.platform) + "</span>" +
          '<div class="bar-row__track">' +
          '<span class="bar-row__fill" style="width:' + pct + '%"></span>' +
          "</div>" +
          '<span class="bar-row__count">' + pb.posts + " bài</span>" +
          '<span class="bar-row__meta">' + followersDisplay + "</span>" +
          "</div>"
        );
      })
      .join("");
    return (
      '<article class="card insight-card insight-card--wide">' +
      '<div class="insight-card__head">' +
      '<h3 class="insight-card__title">' + t("Platform breakdown") + '</h3>' +
      '<span class="insight-card__hint">Bài viết & người theo dõi</span>' +
      "</div>" +
      '<div class="bar-list">' + rows + "</div>" +
      "</article>"
    );
  }

  /* ---- Top posts ---- */
  function renderTopPosts(posts) {
    if (!posts || posts.length === 0) {
      return '<article class="card insight-card"><div class="empty-state"><p>Không có dữ liệu</p></div></article>';
    }
    var rows = posts
      .map(function (post, idx) {
        var p = PLATFORM_ICONS[post.platform] || PLATFORM_ICONS.facebook;
        var engDisplay = post.engagement >= 1000
          ? (post.engagement / 1000).toFixed(1) + "N"
          : String(post.engagement);
        return (
          '<div class="top-post-row">' +
          '<span class="top-post-row__rank">#' + (idx + 1) + "</span>" +
          '<span class="top-post-row__icon" style="background:' + p.bg + '" aria-hidden="true">' +
          App.utils.svg(p.mark, 12) +
          "</span>" +
          '<span class="top-post-row__snippet">' + esc(post.caption) + "</span>" +
          '<span class="top-post-row__engagement">' + engDisplay + "</span>" +
          "</div>"
        );
      })
      .join("");
    return (
      '<article class="card insight-card">' +
      '<div class="insight-card__head">' +
      '<h3 class="insight-card__title">' + t("Top posts") + '</h3>' +
      '<span class="insight-card__hint">Theo tương tác</span>' +
      "</div>" +
      '<div class="top-post-list">' + rows + "</div>" +
      "</article>"
    );
  }

  /* ---- Content mix ---- */
  function renderContentMix(mix) {
    if (!mix) {
      return '<article class="card insight-card"><div class="empty-state"><p>Không có dữ liệu</p></div></article>';
    }
    var COLOR_MAP = {
      images: "oklch(0.45 0.12 195)",
      videos: "oklch(0.75 0.16 75)",
      text: "oklch(0.55 0.22 280)",
      links: "oklch(0.55 0.15 150)",
    };
    var LABEL_MAP = {
      images: "Ảnh",
      videos: "Video",
      text: "Văn bản",
      links: "Liên kết",
    };
    var items = ["images", "videos", "text", "links"];
    var rows = items
      .map(function (key) {
        var val = mix[key] || 0;
        var color = COLOR_MAP[key];
        var label = LABEL_MAP[key];
        return (
          '<div class="cm-row">' +
          '<span class="cm-row__label">' + label + "</span>" +
          '<div class="cm-row__track">' +
          '<span class="cm-row__fill" style="width:' + val + '%;background:' + color + '"></span>' +
          "</div>" +
          '<span class="cm-row__pct">' + val + "%</span>" +
          "</div>"
        );
      })
      .join("");
    return (
      '<article class="card insight-card">' +
      '<div class="insight-card__head">' +
      '<h3 class="insight-card__title">' + t("Content mix") + '</h3>' +
      '<span class="insight-card__hint">Loại bài viết</span>' +
      "</div>" +
      '<div class="cm-list">' + rows + "</div>" +
      '<div class="cm-bar">' +
      '<span class="cm-bar__seg" style="width:' + (mix.images || 0) + '%;background:' + COLOR_MAP.images + '"></span>' +
      '<span class="cm-bar__seg" style="width:' + (mix.videos || 0) + '%;background:' + COLOR_MAP.videos + '"></span>' +
      '<span class="cm-bar__seg" style="width:' + (mix.text || 0) + '%;background:' + COLOR_MAP.text + '"></span>' +
      '<span class="cm-bar__seg" style="width:' + (mix.links || 0) + '%;background:' + COLOR_MAP.links + '"></span>' +
      "</div>" +
      '<div class="cm-legend">' +
      '<span class="cm-legend__item"><span class="cm-legend__dot" style="background:' + COLOR_MAP.images + '"></span>Ảnh</span>' +
      '<span class="cm-legend__item"><span class="cm-legend__dot" style="background:' + COLOR_MAP.videos + '"></span>Video</span>' +
      '<span class="cm-legend__item"><span class="cm-legend__dot" style="background:' + COLOR_MAP.text + '"></span>Văn bản</span>' +
      '<span class="cm-legend__item"><span class="cm-legend__dot" style="background:' + COLOR_MAP.links + '"></span>Liên kết</span>' +
      "</div>" +
      "</article>"
    );
  }

  var months = ["Th1", "Th2", "Th3", "Th4", "Th5", "Th6", "Th7", "Th8", "Th9", "Th10", "Th11", "Th12"];

  var PLATFORM_ICONS = {
    facebook: {
      bg: "#1877f2",
      mark: '<path fill="#fff" d="M14 9h2.5l.5-3H14V4.5c0-.9.3-1.5 1.6-1.5H17V.3C16.7.2 15.7 0 14.6 0 12.2 0 10.6 1.5 10.6 4.2V6H8v3h2.6v9H14V9Z"/>',
    },
    x: {
      bg: "#000",
      mark: '<path fill="#fff" d="M18.2 2h3.3l-7.2 8.3L23 22h-6.6l-5.2-6.8L5.3 22H2l7.7-8.8L1.7 2h6.8l4.7 6.2L18.2 2Zm-1.2 18h1.8L7.1 3.9H5.2L17 20Z"/>',
    },
    instagram: {
      bg: "linear-gradient(45deg, #f9ce34, #ee2a7b 50%, #6228d7)",
      mark: '<rect x="3" y="3" width="18" height="18" rx="5" stroke="#fff" stroke-width="2"/><circle cx="12" cy="12" r="4" stroke="#fff" stroke-width="2"/><circle cx="17.5" cy="6.5" r="1.3" fill="#fff"/>',
    },
    youtube: {
      bg: "#ff0000",
      mark: '<path fill="#fff" d="M9.7 8.4v7.2l6.2-3.6-6.2-3.6Z"/>',
    },
    tiktok: {
      bg: "#000",
      mark: '<path fill="#fff" d="M16.5 2c.3 2.1 1.6 3.8 3.5 4.2v2.6c-1.3.1-2.5-.2-3.6-.8v5.7c0 3.3-2.5 5.6-5.6 5.6-2.9 0-5.3-2.1-5.3-5 0-3 2.4-5 5.2-5 .3 0 .6 0 .9.1v2.8c-.3-.1-.6-.2-.9-.2-1.2 0-2.2.9-2.2 2.3 0 1.3 1 2.2 2.2 2.2 1.3 0 2.4-1 2.4-2.6V2h3.4Z"/>',
    },
  };

  return { mount: mount };
})();
