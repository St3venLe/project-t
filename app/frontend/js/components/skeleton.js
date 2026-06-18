/* ===== Skeleton Loading Components =====
 * Layout-aware skeleton placeholders that match each view's content shape.
 * Staggered shimmer timing for organic feel.
 */
"use strict";

window.App = window.App || {};
App.components = App.components || {};

/* ---- Helper: build a skeleton span ---- */
function _skel(w, h, extra) {
  extra = extra || "";
  return '<span class="skeleton" style="width:' + w + ';height:' + h + ';' + extra + '"></span>';
}

/* ---- Dashboard: 4-card stat grid (3 normal + 1 wide with sparkline) ---- */
App.components.renderSkeletonStatCards = function (count) {
  var cards = "";
  for (var i = 0; i < count; i++) {
    var isLast = i === count - 1;
    var delay = "animation-delay:" + (i * 80) + "ms";
    if (isLast) {
      cards +=
        '<article class="card stat-card stat-card--wide" style="' + delay + '">' +
        '<div class="stat-card__body" style="display:flex;flex-direction:column;gap:8px">' +
        _skel("80px", "14px") +
        _skel("60px", "28px") +
        _skel("100px", "12px") +
        "</div>" +
        '<div class="stat-card__sparkline" style="display:flex;flex-direction:column;gap:6px;align-items:flex-end">' +
        _skel("100%", "8px", "border-radius:999px") +
        _skel("50px", "14px") +
        "</div>" +
        "</article>";
    } else {
      cards +=
        '<article class="card stat-card" style="' + delay + '">' +
        '<div style="display:flex;flex-direction:column;gap:8px;flex:1">' +
        _skel("80px", "14px") +
        _skel("60px", "28px") +
        _skel("100px", "12px") +
        "</div>" +
        "</article>";
    }
  }
  return '<div class="stat-grid">' + cards + "</div>";
};

/* ---- Inbox: 5 feed-item shaped skeletons ---- */
App.components.renderSkeletonInbox = function (count) {
  var items = "";
  for (var i = 0; i < count; i++) {
    var delay = "animation-delay:" + (i * 100) + "ms";
    items +=
      '<article class="feed-item" style="' + delay + '">' +
      _skel("36px", "36px", "border-radius:50%;flex-shrink:0") +
      '<div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:6px">' +
      '<div style="display:flex;gap:8px;align-items:center">' +
      _skel("90px", "14px") +
      _skel("60px", "11px", "border-radius:999px") +
      '<span style="margin-left:auto">' + _skel("32px", "11px") + "</span>" +
      "</div>" +
      _skel("100%", "13px") +
      _skel("75%", "13px") +
      "</div>" +
      "</article>";
  }
  return items;
};

/* ---- Calendar: month grid skeleton ---- */
App.components.renderSkeletonCalendar = function () {
  var header = _skel("120px", "18px");
  var days = "";
  // 7 day-of-week headers
  for (var d = 0; d < 7; d++) {
    days += '<span class="skeleton" style="width:24px;height:14px;justify-self:center"></span>';
  }
  // 5 rows x 7 days
  for (var r = 0; r < 5; r++) {
    for (var c = 0; c < 7; c++) {
      var delay = "animation-delay:" + ((r * 7 + c) * 50) + "ms";
      days +=
        '<div class="calendar__day" style="' + delay + '">' +
        _skel("22px", "22px", "border-radius:50%;margin-bottom:4px") +
        _skel("80%", "6px", "border-radius:999px") +
        _skel("60%", "6px", "border-radius:999px;margin-top:2px") +
        "</div>";
    }
  }
  return (
    '<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:16px">' +
    '<span class="skeleton" style="width:36px;height:36px;border-radius:6px"></span>' +
    header +
    '<span class="skeleton" style="width:36px;height:36px;border-radius:6px"></span>' +
    "</div>" +
    '<div class="calendar__grid">' + days + "</div>"
  );
};

/* ---- Composer: left/right panel skeleton ---- */
App.components.renderSkeletonComposer = function () {
  return (
    '<div class="composer" style="display:grid;grid-template-columns:1fr 320px;gap:24px">' +
    '<div style="display:flex;flex-direction:column;gap:16px">' +
    '<div style="display:flex;gap:8px">' +
    _skel("90px", "32px", "border-radius:999px") +
    _skel("90px", "32px", "border-radius:999px") +
    _skel("90px", "32px", "border-radius:999px") +
    "</div>" +
    _skel("100%", "160px", "border-radius:var(--radius-lg)") +
    '<div style="display:flex;gap:8px">' +
    _skel("110px", "32px", "border-radius:999px") +
    _skel("110px", "32px", "border-radius:999px") +
    _skel("110px", "32px", "border-radius:999px") +
    "</div>" +
    "</div>" +
    '<div style="display:flex;flex-direction:column;gap:16px">' +
    _skel("100%", "200px", "border-radius:var(--radius-lg)") +
    _skel("100%", "140px", "border-radius:var(--radius-lg)") +
    "</div>" +
    "</div>"
  );
};

/* ---- Library: card grid skeleton ---- */
App.components.renderSkeletonLibrary = function (count) {
  var cards = "";
  for (var i = 0; i < count; i++) {
    var delay = "animation-delay:" + (i * 80) + "ms";
    cards +=
      '<article class="card" style="' + delay + ';display:flex;flex-direction:column;gap:10px">' +
      _skel("100%", "120px", "border-radius:var(--radius)") +
      _skel("80%", "14px") +
      _skel("100%", "12px") +
      _skel("60%", "12px") +
      '<div style="display:flex;gap:6px;margin-top:auto">' +
      _skel("50px", "22px", "border-radius:999px") +
      _skel("50px", "22px", "border-radius:999px") +
      "</div>" +
      "</article>";
  }
  return '<div class="library-grid">' + cards + "</div>";
};

/* ---- Generic feed skeleton (backward compat) ---- */
App.components.renderSkeletonFeed = function (count) {
  return App.components.renderSkeletonInbox(count);
};
