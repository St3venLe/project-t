/* ===== Shared Utilities =====
 * SVG icon helper, HTML escape, shuffle, and other shared functions.
 * Loaded BEFORE view modules since views use App.utils.svg.
 */
"use strict";

window.App = window.App || {};
App.utils = App.utils || {};

App.utils.svg = function (inner, size) {
  return (
    '<svg viewBox="0 0 24 24" width="' +
    size +
    '" height="' +
    size +
    '" fill="none" aria-hidden="true">' +
    inner +
    "</svg>"
  );
};

App.utils.escapeHtml = function (str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
};

App.utils.shuffle = function (arr) {
  var out = arr.slice();
  for (var i = out.length - 1; i > 0; i--) {
    var j = Math.floor(Math.random() * (i + 1));
    var tmp = out[i];
    out[i] = out[j];
    out[j] = tmp;
  }
  return out;
};

/**
 * Debounce a function call. Returns a wrapped function that delays
 * execution until `wait` ms have elapsed since the last invocation.
 * @param {Function} fn
 * @param {number} wait — milliseconds
 * @returns {Function}
 */
App.utils.debounce = function (fn, wait) {
  var timer = null;
  return function () {
    var context = this;
    var args = arguments;
    if (timer) window.clearTimeout(timer);
    timer = window.setTimeout(function () {
      timer = null;
      fn.apply(context, args);
    }, wait);
  };
};
