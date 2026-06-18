/* ===== Empty State Component =====
 * Renders a placeholder for empty lists with an icon, title,
 * and description. Used when filtered or loaded data is empty.
 */
"use strict";

window.App = window.App || {};
App.components = App.components || {};

App.components.renderEmptyState = function (opts) {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;
  return (
    '<div class="empty-state">' +
    '<div class="empty-state__icon">' +
    svg(opts.icon, 40) +
    "</div>" +
    '<h3 class="empty-state__title">' + esc(opts.title) + "</h3>" +
    '<p class="empty-state__desc">' + esc(opts.desc) + "</p>" +
    "</div>"
  );
};
