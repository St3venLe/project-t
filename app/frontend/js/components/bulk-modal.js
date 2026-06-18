/* ===== Bulk Schedule Modal Component =====
 * Modal for pasting CSV-style lines and previewing before confirming.
 * Each line: "date, caption"
 */
"use strict";

window.App = window.App || {};
App.components = App.components || {};

App.components.renderBulkModal = function () {
  var svg = App.utils.svg;

  return (
    '<div class="modal-overlay" data-bulk-overlay>' +
    '<div class="card modal" data-bulk-modal style="max-width:640px;width:90vw;max-height:90vh;overflow-y:auto">' +
    '<div class="modal__head">' +
    '<h2 class="modal__title">Bulk schedule posts</h2>' +
    '<button type="button" class="icon-btn" data-close-bulk aria-label="Close">' +
    svg(
      '<path d="M18 6l-12 12M6 6l12 12" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
      20
    ) +
    "</button>" +
    "</div>" +
    '<p class="modal__hint">Paste one post per line in this format: <strong>date, caption</strong></p>' +
    '<p class="modal__hint" style="font-size:0.8rem;color:var(--c-muted);">Example: <code>2026-06-20T09:00, Exciting announcement coming soon!</code></p>' +
    '<div class="field">' +
    '<label class="field__label" for="bulk-textarea">Posts (one per line)</label>' +
    '<textarea id="bulk-textarea" class="field__input" data-bulk-textarea rows="8" placeholder="2026-06-20T09:00, Exciting news coming soon!&#10;2026-06-21T14:00, Behind the scenes look at our process&#10;2026-06-22T10:30, Customer testimonial: how we transformed their workflow"></textarea>' +
    "</div>" +
    '<div class="bulk-preview" data-bulk-preview style="display:none">' +
    '<h3 class="modal__subtitle">Preview</h3>' +
    '<div class="bulk-preview__list" data-bulk-preview-list></div>' +
    "</div>" +
    '<div class="modal__actions">' +
    '<span class="modal__count" data-bulk-count>0 posts ready</span>' +
    '<div class="modal__action-btns">' +
    '<button type="button" class="btn btn--ghost" data-close-bulk>Cancel</button>' +
    '<button type="button" class="btn btn--accent" data-bulk-confirm disabled>Schedule all</button>' +
    "</div>" +
    "</div>" +
    "</div>" +
    "</div>"
  );
};

App.components.renderBulkPreviewRow = function (item, index) {
  var esc = App.utils.escapeHtml;
  return (
    '<div class="bulk-preview__row" data-bulk-preview-row>' +
    '<span class="bulk-preview__index">#' + (index + 1) + "</span>" +
    '<span class="bulk-preview__date">' + esc(item.date) + "</span>" +
    '<span class="bulk-preview__caption">' + esc(item.caption.slice(0, 60)) + (item.caption.length > 60 ? "…" : "") + "</span>" +
    "</div>"
  );
};
