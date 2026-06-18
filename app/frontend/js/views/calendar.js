/* ===== Content Calendar View =====
 * Month-by-month calendar grid showing scheduled posts.
 * Click a day to see posts scheduled for that date.
 */
"use strict";

var t = App.i18n ? App.i18n.t.bind(App.i18n) : function(k) { return k; };

window.App = window.App || {};
App.views = App.views || {};

App.views.calendar = (function () {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;

  var DAY_NAMES = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"];
  var MONTH_NAMES = ["Tháng 1","Tháng 2","Tháng 3","Tháng 4","Tháng 5","Tháng 6","Tháng 7","Tháng 8","Tháng 9","Tháng 10","Tháng 11","Tháng 12"];

  /* ---- Platform brand colours for dots and icons ---- */
  var PLATFORMS = {
    facebook:  { bg: "#1877f2", mark: '<path fill="#fff" d="M14 9h2.5l.5-3H14V4.5c0-.9.3-1.5 1.6-1.5H17V.3C16.7.2 15.7 0 14.6 0 12.2 0 10.6 1.5 10.6 4.2V6H8v3h2.6v9H14V9Z"/>' },
    x:          { bg: "#000",    mark: '<path fill="#fff" d="M18.2 2h3.3l-7.2 8.3L23 22h-6.6l-5.2-6.8L5.3 22H2l7.7-8.8L1.7 2h6.8l4.7 6.2L18.2 2Zm-1.2 18h1.8L7.1 3.9H5.2L17 20Z"/>' },
    instagram:  { bg: "#e1306c", mark: '<rect x="3" y="3" width="18" height="18" rx="5" stroke="#fff" stroke-width="2"/><circle cx="12" cy="12" r="4" stroke="#fff" stroke-width="2"/><circle cx="17.5" cy="6.5" r="1.3" fill="#fff"/>' },
    youtube:    { bg: "#ff0000", mark: '<path fill="#fff" d="M9.7 8.4v7.2l6.2-3.6-6.2-3.6Z"/>' },
    tiktok:     { bg: "#000",    mark: '<path fill="#fff" d="M12.53.02C13.84 0 15.14.01 16.44 0c.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44.05-2.89-.25-4.2-.9-.57-.3-1.12-.65-1.63-1.02L16.47 14h-4.16l.01-11.08-.23-2.63-.7-1.16L12.53.02Z"/>' },
    linkedin:   { bg: "#0a66c2", mark: '<path fill="#fff" d="M19 3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14zm-.5 15.5v-5.3a3.26 3.26 0 0 0-3.26-3.26c-.85 0-1.84.52-2.32 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 0 1 1.4 1.4v4.93h2.79zM6.88 8.56a1.68 1.68 0 0 0 1.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 0 0-1.69 1.69c0 .93.76 1.68 1.69 1.68zm1.39 9.94v-8.37H5.5v8.37h2.77z"/>' },
  };

  /* ---- Internal state ---- */
  var today = new Date();
  var todayStr = _fmtDate(today);
  var currYear = today.getFullYear();
  var currMonth = today.getMonth(); // 0-indexed
  var selectedDate = null;           // "YYYY-MM-DD" or null
  var calData = null;                // API response {year, month, days}

  /* ---- Date helpers ---- */
  function _pad(n) {
    return n < 10 ? "0" + n : "" + n;
  }

  function _fmtDate(d) {
    return d.getFullYear() + "-" + _pad(d.getMonth() + 1) + "-" + _pad(d.getDate());
  }

  function _sameDay(a, b) {
    return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
  }

  /* ---- Get posts for a date string from calData ---- */
  function _postsForDate(dateStr) {
    if (!calData || !calData.days) return null;
    for (var i = 0; i < calData.days.length; i++) {
      if (calData.days[i].date === dateStr) {
        return calData.days[i].posts;
      }
    }
    return null;
  }

  /* ---- Format a time from ISO string (e.g. "14:30" from "2026-06-18T14:30:00") ---- */
  function _fmtTime(iso) {
    if (!iso) return "";
    var parts = iso.split("T");
    if (parts.length < 2) return "";
    var timePart = parts[1];
    // Extract HH:MM (handle "14:30:00" or "14:30")
    var hm = timePart.substring(0, 5);
    return hm;
  }

  /* ---- Render loading skeleton ---- */
  function _renderSkeleton() {
    return (
      '<div class="view__head">' +
      '<h1 class="view__title">' + t("Content Calendar") + '</h1>' +
      '<p class="view__sub">' + t("See your scheduled posts at a glance.") + '</p>' +
      '</div>' +
      '<div class="cal">' +
      App.components.renderSkeletonCalendar() +
      '</div>'
    );
  }

  /* ---- Render the full calendar ---- */
  function _renderCalendar(container) {
    var year = currYear;
    var month = currMonth;
    var firstDay = new Date(year, month, 1);
    var lastDay = new Date(year, month + 1, 0);
    var startDow = firstDay.getDay(); // 0=Sun
    var daysInMonth = lastDay.getDate();

    // Build day cells
    var cells = [];

    // Empty cells before the first day
    for (var i = 0; i < startDow; i++) {
      cells.push('<div class="cal__cell cal__cell--empty"></div>');
    }

    // Day cells
    for (var d = 1; d <= daysInMonth; d++) {
      var dateStr = year + "-" + _pad(month + 1) + "-" + _pad(d);
      var cls = "cal__cell";
      if (dateStr === todayStr) cls += " cal__cell--today";
      if (dateStr === selectedDate) cls += " cal__cell--selected";

      var posts = _postsForDate(dateStr);
      var dots = "";
      if (posts && posts.length > 0) {
        // Collect unique platforms
        var seen = {};
        var platforms = [];
        for (var pi = 0; pi < posts.length; pi++) {
          var pp = posts[pi].platforms || [];
          for (var pj = 0; pj < pp.length; pj++) {
            if (!seen[pp[pj]]) {
              seen[pp[pj]] = true;
              platforms.push(pp[pj]);
            }
          }
        }
        // Limit to 4 dots max
        var maxDots = Math.min(platforms.length, 4);
        for (var di = 0; di < maxDots; di++) {
          var pf = PLATFORMS[platforms[di]] || { bg: "#888" };
          dots += '<span class="cal__dot" style="background:' + pf.bg + '" title="' + esc(platforms[di]) + '"></span>';
        }
        if (platforms.length > 4) {
          dots += '<span class="cal__dot-more">+' + (platforms.length - 4) + '</span>';
        }
        dots = '<span class="cal__dots">' + dots + '</span>';
      }

      cells.push(
        '<div class="' + cls + '" data-date="' + dateStr + '">' +
        '<span class="cal__date">' + d + '</span>' +
        dots +
        '</div>'
      );
    }

    // Pad to complete last row (7 columns)
    var total = startDow + daysInMonth;
    var rem = total % 7;
    if (rem !== 0) {
      for (var p = 0; p < 7 - rem; p++) {
        cells.push('<div class="cal__cell cal__cell--empty"></div>');
      }
    }

    var monthLabel = MONTH_NAMES[month] + " " + year;

    container.innerHTML =
      '<div class="view__head">' +
      '<h1 class="view__title">' + t("Content Calendar") + '</h1>' +
      '<p class="view__sub">' + t("See your scheduled posts at a glance.") + '</p>' +
      '</div>' +
      '<div class="cal">' +
      '<div class="cal__head">' +
      '<div class="cal__nav">' +
      '<button class="icon-btn cal__nav-btn" data-cal-prev type="button" aria-label="Previous month">' +
      svg('<path d="M15 18l-6-6 6-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>', 20) +
      '</button>' +
      '<h2 class="cal__month" data-cal-label>' + esc(monthLabel) + '</h2>' +
      '<button class="icon-btn cal__nav-btn" data-cal-next type="button" aria-label="Next month">' +
      svg('<path d="M9 18l6-6-6-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>', 20) +
      '</button>' +
      '</div>' +
      '<button class="btn btn--ghost btn--sm" data-cal-today type="button">' + t("Today") + '</button>' +
      '</div>' +
      '<div class="cal__filters" data-cal-filters>' +
      '<button class="chip filter-chip is-active" data-filter="all">' + t("All") + '</button>' +
      '<button class="chip filter-chip" data-filter="facebook">Facebook</button>' +
      '<button class="chip filter-chip" data-filter="instagram">Instagram</button>' +
      '<button class="chip filter-chip" data-filter="tiktok">TikTok</button>' +
      '<button class="chip filter-chip" data-filter="youtube">YouTube</button>' +
      '<button class="chip filter-chip" data-filter="x">X</button>' +
      '</div>' +
      '<div class="cal__grid">' +
      DAY_NAMES.map(function (d) { return '<div class="cal__day-head">' + d + '</div>'; }).join("") +
      cells.join("") +
      '</div>' +
      '<div class="cal__detail" data-cal-detail></div>' +
      '</div>';

    // If a date is selected, render its detail
    if (selectedDate) {
      _renderDetail(container, selectedDate);
    }

    // Bind events
    _bindEvents(container);
  }

  /* ---- Render detail panel for a selected date ---- */
  function _renderDetail(container, dateStr) {
    var detailEl = container.querySelector("[data-cal-detail]");
    if (!detailEl) return;

    var posts = _postsForDate(dateStr);
    if (!posts || posts.length === 0) {
      detailEl.innerHTML =
        '<div class="cal__detail-empty">' +
        '<span class="cal__detail-date">' + esc(dateStr) + '</span>' +
        '<p>' + t("No posts on this day.") + '</p>' +
        '</div>';
      return;
    }

    // Format a readable date (e.g. "June 18, 2026")
    var parts = dateStr.split("-");
    var dObj = new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1, parseInt(parts[2], 10));
    var readableDate = MONTH_NAMES[dObj.getMonth()] + " " + dObj.getDate() + ", " + dObj.getFullYear();

    var listHtml = posts.map(function (post) {
      var platformsHtml = (post.platforms || []).map(function (pf) {
        var info = PLATFORMS[pf];
        if (!info) return "";
        return '<span class="cal__detail-chip" style="background:' + info.bg + '" title="' + esc(pf) + '">' +
          svg(info.mark, 12) +
          "</span>";
      }).join("");

      var timeStr = _fmtTime(post.scheduled_at);
      var caption = post.caption || "";

      return (
        '<div class="cal__detail-post">' +
        '<div class="cal__detail-post-head">' +
        '<span class="cal__detail-time">' + esc(timeStr) + '</span>' +
        '<span class="cal__detail-platforms">' + platformsHtml + '</span>' +
        '</div>' +
        '<p class="cal__detail-caption">' + esc(caption) + '</p>' +
        '</div>'
      );
    }).join("");

    detailEl.innerHTML =
      '<div class="cal__detail-head">' +
      '<h3 class="cal__detail-title">' + esc(readableDate) + '</h3>' +
      '<span class="cal__detail-count">' + posts.length + ' ' + (posts.length !== 1 ? t("posts") : t("post")) + '</span>' +
      '</div>' +
      '<div class="cal__detail-list">' + listHtml + '</div>';
  }

  /* ---- Bind click events ---- */
  function _bindEvents(container) {
    // Day cell clicks
    Array.from(container.querySelectorAll(".cal__cell[data-date]")).forEach(function (cell) {
      cell.addEventListener("click", function () {
        var dateStr = cell.dataset.date;
        if (dateStr === selectedDate) {
          // Deselect
          selectedDate = null;
        } else {
          selectedDate = dateStr;
        }
        _renderCalendar(container);
      });
    });

    // Previous month
    var prevBtn = container.querySelector("[data-cal-prev]");
    if (prevBtn) {
      prevBtn.addEventListener("click", function () {
        currMonth--;
        if (currMonth < 0) {
          currMonth = 11;
          currYear--;
        }
        selectedDate = null;
        _reload(container);
      });
    }

    // Next month
    var nextBtn = container.querySelector("[data-cal-next]");
    if (nextBtn) {
      nextBtn.addEventListener("click", function () {
        currMonth++;
        if (currMonth > 11) {
          currMonth = 0;
          currYear++;
        }
        selectedDate = null;
        _reload(container);
      });
    }

    // Today button
    var todayBtn = container.querySelector("[data-cal-today]");
    if (todayBtn) {
      todayBtn.addEventListener("click", function () {
        currYear = today.getFullYear();
        currMonth = today.getMonth();
        selectedDate = todayStr;
        _reload(container);
      });
    }
  }

  /* ---- Reload calendar data and re-render ---- */
  function _reload(container) {
    // Show skeleton in the grid area but keep the head
    var calEl = container.querySelector(".cal");
    var gridEl = container.querySelector(".cal__grid");
    var detailEl = container.querySelector("[data-cal-detail]");
    if (gridEl) gridEl.innerHTML = DAY_NAMES.map(function (d) { return '<div class="cal__day-head">' + d + '</div>'; }).join("") +
      '<div style="grid-column:1/-1;padding:60px 0;text-align:center;color:var(--muted)">Loading…</div>';
    if (detailEl) detailEl.innerHTML = "";

    App.api.fetchCalendar(currYear, currMonth + 1)
      .then(function (data) {
        calData = data;
        _renderCalendar(container);
      })
      .catch(function () {
        if (calEl) {
          if (gridEl) gridEl.innerHTML = DAY_NAMES.map(function (d) { return '<div class="cal__day-head">' + d + '</div>'; }).join("") +
            '<div style="grid-column:1/-1;padding:60px 0;text-align:center;color:var(--muted)">Could not load calendar.</div>';
        }
      });
  }

  /* ---- Public API ---- */
  function mount(container) {
    // Reset to today on fresh mount
    today = new Date();
    todayStr = _fmtDate(today);
    currYear = today.getFullYear();
    currMonth = today.getMonth();
    selectedDate = null;
    calData = null;

    // Show skeleton
    container.innerHTML = _renderSkeleton();

    // Fetch data
    App.api.fetchCalendar(currYear, currMonth + 1)
      .then(function (data) {
        calData = data;
        _renderCalendar(container);
      })
      .catch(function () {
        container.innerHTML =
          '<div class="view__head">' +
          '<h1 class="view__title">' + t("Content Calendar") + '</h1>' +
          '<p class="view__sub">' + t("See your scheduled posts at a glance.") + '</p>' +
          '</div>' +
          '<div class="error-banner"><span>' + t("Failed to load calendar.") + ' ' + t("Please try again.") + '</span>' +
          '<button class="btn btn--ghost btn--sm" onclick="App.router.navigate(\'calendar\')">Retry</button>' +
          '</div>';
      });

    return null;
  }

  return { mount: mount };
})();
