/* ===== Feed Item Component =====
 * Renders an inbox feed message with avatar, author, kind, time,
 * snippet, and action buttons (reply, like, archive).
 * Used in the Inbox view.
 */
"use strict";

window.App = window.App || {};
App.components = App.components || {};

App.components.renderFeedItem = function (msg, index, platforms, kindLabels) {
  var t = App.i18n ? App.i18n.t.bind(App.i18n) : function (k) { return k; };
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;
  var platform = platforms[msg.platform];
  var kindText = kindLabels[msg.kind] || msg.kind;

  var replySvg =
    '<path d="M9 17l-5-5 5-5M4 12h11a4 4 0 0 1 4 4v2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>';

  var likeSvg = msg.liked
    ? '<path fill="currentColor" d="M12 20s-7-4.3-7-9a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 4.7-7 9-7 9Z"/>'
    : '<path d="M12 20s-7-4.3-7-9a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 4.7-7 9-7 9Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>';

  var archiveSvg =
    '<rect x="3" y="4" width="18" height="4" rx="1" stroke="currentColor" stroke-width="1.7"/><path d="M5 8v11a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8M10 12h4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>';

  var actionsHtml =
    '<button type="button" class="feed-action" data-feed-action="reply" aria-label="' +
    esc(t("Reply") + " — " + msg.author) +
    '">' +
    svg(replySvg, 16) +
    '<span class="feed-action__label">' + t("Reply") + '</span></button>' +
    '<button type="button" class="feed-action' +
    (msg.liked ? " is-liked" : "") +
    '" data-feed-action="like" aria-label="' +
    esc((msg.liked ? t("Marked as liked") : t("Like")) + " — " + msg.author) +
    '">' +
    svg(likeSvg, 16) +
    '<span class="feed-action__label">' +
    (msg.liked ? t("Marked as liked") : t("Like")) +
    "</span></button>" +
    '<button type="button" class="feed-action' +
    (msg.archived ? " is-archived" : "") +
    '" data-feed-action="archive" aria-label="' +
    esc((msg.archived ? t("Marked as archived") : t("Archive")) + " — " + msg.author) +
    '">' +
    svg(archiveSvg, 16) +
    '<span class="feed-action__label">' +
    (msg.archived ? t("Marked as archived") : t("Archive")) +
    "</span></button>";

  return (
    '<article class="feed-item' +
    (msg.archived ? " is-archived" : "") +
    '" data-feed-item-id="' +
    esc(msg.id) +
    '">' +
    '<span class="feed-item__avatar" style="background:' +
    platform.bg +
    '">' +
    svg(platform.mark, 20) +
    "</span>" +
    '<div class="feed-item__body">' +
    '<div class="feed-item__top">' +
    '<span class="feed-item__author">' +
    esc(msg.author) +
    "</span>" +
    '<span class="feed-item__kind">' +
    esc(kindText) +
    "</span>" +
    '<span class="feed-item__time">' +
    esc(msg.time) +
    "</span>" +
    "</div>" +
    '<p class="feed-item__snippet">' +
    esc(msg.snippet) +
    "</p>" +
    '<div class="feed-item__actions">' +
    actionsHtml +
    "</div>" +
    "</div>" +
    "</article>"
  );
};
