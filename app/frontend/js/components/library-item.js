/* ===== Library Post Card Component =====
 * Renders a post card for the Content Library grid.
 * Shows thumbnail area, caption preview, platform badges, date, and status.
 */
"use strict";

window.App = window.App || {};
App.components = App.components || {};

App.components.renderLibraryCard = function (post) {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;

  var platformBadges = (post.platforms || []).map(function (id) {
    var info = LIBRARY_PLATFORM_INFO[id] || LIBRARY_PLATFORM_INFO.facebook;
    return (
      '<span class="lib-card__badge" style="background:' + info.bg + '" title="' + esc(info.label) + '">' +
      svg(info.mark, 13) +
      "</span>"
    );
  }).join("");

  var statusClass = "lib-card__status--" + (post.status || "draft");
  var statusLabel = (post.status || "draft").charAt(0).toUpperCase() + (post.status || "draft").slice(1);

  var dateStr = post.created_at ? post.created_at.split("T")[0] : "";
  var captionPreview = (post.caption || "").slice(0, 120);
  if ((post.caption || "").length > 120) captionPreview += "…";

  return (
    '<article class="card lib-card" data-post-id="' + post.id + '">' +
    '<div class="lib-card__thumb">' +
    svg(
      '<rect x="3" y="5" width="18" height="14" rx="2.5" stroke="currentColor" stroke-width="1.6"/><circle cx="8.5" cy="10" r="1.5" stroke="currentColor" stroke-width="1.6"/><path d="M5 17l4.5-4 3 2.5L16 11l3 3" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>',
      32
    ) +
    "</div>" +
    '<div class="lib-card__body">' +
    '<div class="lib-card__badges">' + platformBadges + "</div>" +
    '<p class="lib-card__caption">' + esc(captionPreview) + "</p>" +
    '<div class="lib-card__meta">' +
    '<span class="lib-card__date">' + esc(dateStr) + "</span>" +
    '<span class="lib-card__status ' + statusClass + '">' + statusLabel + "</span>" +
    "</div>" +
    '<div class="lib-card__actions">' +
    '<button type="button" class="btn btn--ghost btn--sm lib-card__expand" data-expand-post>View details</button>' +
    '<button type="button" class="btn btn--ghost btn--sm lib-card__delete" data-delete-post aria-label="Delete post">' +
    svg(
      '<path d="M4 7h16M10 11v5M14 11v5M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
      15
    ) +
    "</button>" +
    "</div>" +
    "</div>" +
    "</article>"
  );
};

/* Platform info for library badges (subset of all platforms) */
var LIBRARY_PLATFORM_INFO = {
  facebook: {
    label: "Facebook",
    bg: "#1877f2",
    mark: '<path fill="#fff" d="M14 9h2.5l.5-3H14V4.5c0-.9.3-1.5 1.6-1.5H17V.3C16.7.2 15.7 0 14.6 0 12.2 0 10.6 1.5 10.6 4.2V6H8v3h2.6v9H14V9Z"/>',
  },
  x: {
    label: "X",
    bg: "#000",
    mark: '<path fill="#fff" d="M18.2 2h3.3l-7.2 8.3L23 22h-6.6l-5.2-6.8L5.3 22H2l7.7-8.8L1.7 2h6.8l4.7 6.2L18.2 2Zm-1.2 18h1.8L7.1 3.9H5.2L17 20Z"/>',
  },
  instagram: {
    label: "Instagram",
    bg: "linear-gradient(45deg, #f9ce34, #ee2a7b 50%, #6228d7)",
    mark: '<rect x="3" y="3" width="18" height="18" rx="5" stroke="#fff" stroke-width="2"/><circle cx="12" cy="12" r="4" stroke="#fff" stroke-width="2"/><circle cx="17.5" cy="6.5" r="1.3" fill="#fff"/>',
  },
  youtube: {
    label: "YouTube",
    bg: "#ff0000",
    mark: '<path fill="#fff" d="M9.7 8.4v7.2l6.2-3.6-6.2-3.6Z"/>',
  },
  tiktok: {
    label: "TikTok",
    bg: "#000",
    mark: '<path fill="#fff" d="M16.5 2c.3 2.1 1.6 3.8 3.5 4.2v2.6c-1.3.1-2.5-.2-3.6-.8v5.7c0 3.3-2.5 5.6-5.6 5.6-2.9 0-5.3-2.1-5.3-5 0-3 2.4-5 5.2-5 .3 0 .6 0 .9.1v2.8c-.3-.1-.6-.2-.9-.2-1.2 0-2.2.9-2.2 2.3 0 1.3 1 2.2 2.2 2.2 1.3 0 2.4-1 2.4-2.6V2h3.4Z"/>',
  },
  linkedin: {
    label: "LinkedIn",
    bg: "#0a66c2",
    mark: '<path fill="#fff" d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5ZM3 9h4v12H3V9Zm6 0h3.8v1.7h.05c.53-1 1.83-2.05 3.76-2.05 4 0 4.74 2.64 4.74 6.07V21h-4v-5.4c0-1.29-.02-2.95-1.8-2.95-1.8 0-2.07 1.4-2.07 2.85V21H9V9Z"/>',
  },
};

/* Post detail / expanded view */
App.components.renderLibraryDetail = function (post) {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;

  var platformNames = (post.platforms || []).map(function (id) {
    var info = LIBRARY_PLATFORM_INFO[id];
    return info ? esc(info.label) : id;
  }).join(", ") || "No platforms";

  return (
    '<div class="lib-detail-overlay">' +
    '<div class="card lib-detail">' +
    '<div class="lib-detail__head">' +
    '<h2 class="lib-detail__title">Post #' + post.id + "</h2>" +
    '<button type="button" class="icon-btn lib-detail__close" data-close-detail aria-label="Close">' +
    svg(
      '<path d="M18 6l-12 12M6 6l12 12" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
      20
    ) +
    "</button>" +
    "</div>" +
    '<div class="lib-detail__body">' +
    '<div class="lib-detail__section">' +
    '<span class="lib-detail__label">Caption</span>' +
    '<p class="lib-detail__caption">' + esc(post.caption || "(No caption)") + "</p>" +
    "</div>" +
    '<div class="lib-detail__section">' +
    '<span class="lib-detail__label">Platforms</span>' +
    '<p class="lib-detail__value">' + platformNames + "</p>" +
    "</div>" +
    '<div class="lib-detail__section">' +
    '<span class="lib-detail__label">Status</span>' +
    '<p class="lib-detail__value">' + esc((post.status || "draft").charAt(0).toUpperCase() + (post.status || "draft").slice(1)) + "</p>" +
    "</div>" +
    (post.scheduled_at
      ? '<div class="lib-detail__section"><span class="lib-detail__label">Scheduled at</span><p class="lib-detail__value">' + esc(post.scheduled_at.replace("T", " ")) + "</p></div>"
      : "") +
    '<div class="lib-detail__section">' +
    '<span class="lib-detail__label">Created at</span>' +
    '<p class="lib-detail__value">' + esc(post.created_at ? post.created_at.replace("T", " ") : "") + "</p>" +
    "</div>" +
    "</div>" +
    "</div>" +
    "</div>"
  );
};
