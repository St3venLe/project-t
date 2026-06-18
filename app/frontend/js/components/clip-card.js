/* ===== Clip Card Component =====
 * Renders a generated short: 9:16 video (plays inline when a real clip URL is
 * present, gradient poster otherwise), duration, caption, "Send to Composer".
 * Also exposes a loading skeleton used while a job is generating.
 */
"use strict";

window.App = window.App || {};
App.components = App.components || {};

App.components.renderClipCard = function (clip, fresh) {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;

  var hasVideo = !!clip.videoUrl;
  var thumbInner = hasVideo
    ? '<video class="clip-card__video" src="' + esc(clip.videoUrl) + '" controls preload="metadata" playsinline ' +
      'aria-label="' + esc(clip.caption || "Generated short") + '"></video>'
    : '<span class="clip-card__play" aria-hidden="true">' +
      svg('<path d="M9 7.5v9l7.5-4.5L9 7.5Z" fill="currentColor"/>', 22) +
      "</span>";

  // With native controls the bottom edge is busy — float the duration up top.
  var durClass = "clip-card__dur" + (hasVideo ? " clip-card__dur--top" : "");

  return (
    '<article class="clip-card">' +
    '<div class="clip-card__thumb" style="background:' + esc(clip.thumb) + '">' +
    thumbInner +
    (fresh ? '<span class="clip-card__new">' + esc(App.i18n ? App.i18n.t("New") : "New") + "</span>" : "") +
    (clip.duration ? '<span class="' + durClass + '">' + esc(clip.duration) + "</span>" : "") +
    "</div>" +
    '<div class="clip-card__body">' +
    '<p class="clip-card__caption" lang="vi">' + esc(clip.caption) + "</p>" +
    '<button type="button" class="btn btn--ghost btn--sm clip-card__send" data-caption="' + esc(clip.caption) + '">' +
    svg(
      '<path d="M5 12l14-7-7 14-2-5-5-2Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>',
      15
    ) +
    "<span>" + esc(App.i18n ? App.i18n.t("Send to Composer") : "Send to Composer") + "</span>" +
    "</button>" +
    "</div>" +
    "</article>"
  );
};

/* Loading placeholder — one per expected clip while a job runs. */
App.components.renderClipSkeleton = function () {
  return (
    '<article class="clip-card clip-card--skeleton" aria-hidden="true">' +
    '<div class="clip-card__thumb skeleton"></div>' +
    '<div class="clip-card__body">' +
    '<span class="skeleton skeleton-line" style="width:90%"></span>' +
    '<span class="skeleton skeleton-line" style="width:60%"></span>' +
    "</div>" +
    "</article>"
  );
};
