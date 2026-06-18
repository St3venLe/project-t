/* ===== Stat Card Component =====
 * Renders a metric card with icon, label, value, and trend indicator.
 * Wide variant (index === 3) adds a sparkline bar for Social Score.
 * Used by the dashboard view.
 */
"use strict";

window.App = window.App || {};
App.components = App.components || {};

App.components.renderStatCard = function (stat, index) {
  var esc = App.utils.escapeHtml;
  var t = App.i18n ? App.i18n.t.bind(App.i18n) : function (k) { return k; };
  var stagger = (index || 0) + 1;

  if (index === 3) {
    /* Wide variant — Social Score with sparkline bar */
    var score = parseInt(stat.value, 10) || 0;
    return (
      '<div class="card stat-card stat-card--wide stagger-' + stagger + '">' +
      '<div class="stat-card__body">' +
      '<span class="stat-card__label">' + t(stat.label) + "</span>" +
      '<span class="stat-card__value">' + esc(stat.value) + "</span>" +
      '<span class="stat-card__trend ' + (stat.trend === "down" ? "stat-card__trend--down" : "stat-card__trend--up") + '">' +
      esc(stat.delta) +
      "</span>" +
      "</div>" +
      '<div class="stat-card__sparkline">' +
      '<div class="stat-bar">' +
      '<span class="stat-bar__fill" style="width:' + score + '%"></span>' +
      "</div>" +
      '<span class="stat-card__sparkline-value">' + score + " / 100</span>" +
      "</div>" +
      "</div>"
    );
  }

  var trendHtml = "";
  if (stat.delta) {
    var dir = stat.trend === "down" ? "down" : "up";
    trendHtml =
      '<span class="stat-card__trend stat-card__trend--' + dir + '">' +
      esc(stat.delta) +
      "</span>";
  }

  var iconHtml = "";
  if (stat.icon) {
    iconHtml = '<span class="stat-card__icon">' + stat.icon + "</span>";
  }

  return (
    '<div class="card stat-card card--interactive stagger-' + stagger + '">' +
    iconHtml +
    '<span class="stat-card__label">' + t(stat.label) + "</span>" +
    '<span class="stat-card__value">' + esc(stat.value) + "</span>" +
    trendHtml +
    "</div>"
  );
};

/** Render 4 skeleton stat cards for loading state. */
App.components.renderSkeletonStatCards = function (count) {
  count = count || 4;
  var html = '<div class="stat-grid">';
  for (var i = 0; i < count; i++) {
    html +=
      '<div class="card stat-card">' +
      '<div class="skeleton" style="width:36px;height:36px;border-radius:8px;margin-bottom:4px"></div>' +
      '<div class="skeleton" style="width:80px;height:12px"></div>' +
      '<div class="skeleton" style="width:110px;height:28px;margin-top:4px"></div>' +
      '<div class="skeleton" style="width:100px;height:12px;margin-top:4px"></div>' +
      "</div>";
  }
  html += "</div>";
  return html;
};
