/* ===== Toast Notification Utility =====
 * App.notify(message, type) — shows a fixed-position toast.
 * Types: 'success' | 'error' | 'info' (default 'info')
 * Auto-dismisses after 3s. Stacking with offset.
 */
"use strict";

window.App = window.App || {};

App.notify = (function () {
  var TOAST_DURATION = 3000; // 3 seconds

  function _icon(type) {
    if (type === "success") return '<svg width="16" height="16" viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.5"/><path d="M5 8l2 2 4-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    if (type === "error")   return '<svg width="16" height="16" viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.5"/><path d="M5.5 5.5l5 5M10.5 5.5l-5 5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>';
    return '<svg width="16" height="16" viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.5"/><line x1="8" y1="5" x2="8" y2="10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><circle cx="8" cy="12" r="1" fill="currentColor"/></svg>';
  }

  function _escape(str) {
    if (App.utils && App.utils.escapeHtml) return App.utils.escapeHtml(String(str));
    return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  /**
   * Show a toast notification.
   * @param {string} message
   * @param {'success'|'error'|'info'} [type='info']
   * @param {number} [duration=3000] — ms before auto-dismiss (0 = manual only)
   */
  function notify(message, type, duration) {
    if (!message) return;

    type = type || "info";
    duration = duration !== undefined ? duration : TOAST_DURATION;

    var container = document.getElementById("toast-container");
    if (!container) {
      // Fallback: create container on the fly
      container = document.createElement("div");
      container.className = "toast-container";
      container.id = "toast-container";
      document.body.appendChild(container);
    }

    var toast = document.createElement("div");
    toast.className = "toast toast--" + type;
    toast.setAttribute("role", "status");
    toast.innerHTML =
      '<span class="toast__icon" aria-hidden="true">' + _icon(type) + "</span>" +
      '<span class="toast__body">' + _escape(message) + "</span>" +
      '<button class="toast__dismiss" aria-label="Dismiss">&times;</button>';

    var dismissBtn = toast.querySelector(".toast__dismiss");
    var timer = null;

    function dismiss() {
      if (timer) clearTimeout(timer);
      toast.classList.add("toast--exiting");
      toast.addEventListener("animationend", function () {
        if (toast.parentNode) toast.parentNode.removeChild(toast);
      });
    }

    dismissBtn.addEventListener("click", function (e) {
      e.stopPropagation();
      dismiss();
    });

    toast.addEventListener("click", function () {
      dismiss();
    });

    if (duration > 0) {
      timer = setTimeout(dismiss, duration);
    }

    container.appendChild(toast);
  }

  /** Convenience: App.notify.success(msg) */
  notify.success = function (msg) { notify(msg, "success"); };
  /** Convenience: App.notify.error(msg) */
  notify.error   = function (msg) { notify(msg, "error"); };
  /** Convenience: App.notify.info(msg) */
  notify.info    = function (msg) { notify(msg, "info"); };

  return notify;
})();
