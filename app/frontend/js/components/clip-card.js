/* ===== Clip Card Component =====
 * Renders a video clip card with thumbnail, play button, duration,
 * caption, and "Send to Composer" action. Used in Shorts Maker view.
 */
"use strict";

window.App = window.App || {};
App.components = App.components || {};

App.components.renderClipCard = function (clip, fresh) {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;

  return (
    '<article class="clip-card">' +
    '<div class="clip-card__thumb" style="background:' + esc(clip.thumb) + '">' +
    '<span class="clip-card__play" aria-hidden="true">' +
    svg(
      '<path d="M9 7.5v9l7.5-4.5L9 7.5Z" fill="currentColor"/>',
      22
    ) +
    "</span>" +
    (fresh ? '<span class="clip-card__new">New</span>' : "") +
    '<span class="clip-card__dur">' + esc(clip.duration) + "</span>" +
    "</div>" +
    '<div class="clip-card__body">' +
    '<p class="clip-card__caption" lang="vi">' + esc(clip.caption) + "</p>" +
    '<button type="button" class="btn btn--ghost btn--sm clip-card__send" data-caption="' + esc(clip.caption) + '">' +
    svg(
      '<path d="M5 12l14-7-7 14-2-5-5-2Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>',
      15
    ) +
    "<span>Send to Composer</span>" +
    "</button>" +
    "</div>" +
    "</article>"
  );
};
