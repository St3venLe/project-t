/* ===== Composer View =====
 * Multi-platform AI-assisted post composer.
 * Left: sectioned form (Post to / Media / Post details + AI assist / Schedule).
 * Right: device-toggleable, per-platform live feed preview.
 * AI buttons + Schedule/Publish call the real API (with mock fallbacks).
 */
"use strict";

window.App = window.App || {};
App.views = App.views || {};

App.views.composer = (function () {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;
  var t = App.i18n ? App.i18n.t.bind(App.i18n) : function (k) { return k; };

  var COMPOSER_PLATFORMS = {
    tiktok: {
      label: "TikTok",
      handle: "@acme.studio",
      limit: 2200,
      bg: "#000",
      mark: '<path fill="#fff" d="M16.5 2c.3 2.1 1.6 3.8 3.5 4.2v2.6c-1.3.1-2.5-.2-3.6-.8v5.7c0 3.3-2.5 5.6-5.6 5.6-2.9 0-5.3-2.1-5.3-5 0-3 2.4-5 5.2-5 .3 0 .6 0 .9.1v2.8c-.3-.1-.6-.2-.9-.2-1.2 0-2.2.9-2.2 2.3 0 1.3 1 2.2 2.2 2.2 1.3 0 2.4-1 2.4-2.6V2h3.4Z"/>',
      actions: ["Like", "Comment", "Share"],
    },
    instagram: {
      label: "Instagram",
      handle: "@acme.studio",
      limit: 2200,
      bg: "linear-gradient(45deg, #f9ce34, #ee2a7b 50%, #6228d7)",
      mark: '<rect x="3" y="3" width="18" height="18" rx="5" stroke="#fff" stroke-width="2"/><circle cx="12" cy="12" r="4" stroke="#fff" stroke-width="2"/><circle cx="17.5" cy="6.5" r="1.3" fill="#fff"/>',
      actions: ["Like", "Comment", "Share"],
    },
    x: {
      label: "X",
      handle: "@acmestudio",
      limit: 280,
      bg: "#000",
      mark: '<path fill="#fff" d="M18.2 2h3.3l-7.2 8.3L23 22h-6.6l-5.2-6.8L5.3 22H2l7.7-8.8L1.7 2h6.8l4.7 6.2L18.2 2Zm-1.2 18h1.8L7.1 3.9H5.2L17 20Z"/>',
      actions: ["Reply", "Repost", "Like"],
    },
    linkedin: {
      label: "LinkedIn",
      handle: "Acme Studio",
      limit: 3000,
      bg: "#0a66c2",
      mark: '<path fill="#fff" d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5ZM3 9h4v12H3V9Zm6 0h3.8v1.7h.05c.53-1 1.83-2.05 3.76-2.05 4 0 4.74 2.64 4.74 6.07V21h-4v-5.4c0-1.29-.02-2.95-1.8-2.95-1.8 0-2.07 1.4-2.07 2.85V21H9V9Z"/>',
      actions: ["Like", "Comment", "Repost", "Send"],
    },
  };

  var PLATFORM_ORDER = ["tiktok", "instagram", "x", "linkedin"];

  /* Icons reused in a couple of places */
  var ICON_IMAGE =
    '<rect x="3" y="5" width="18" height="14" rx="2.5" stroke="currentColor" stroke-width="1.7"/><circle cx="8.5" cy="10" r="1.6" stroke="currentColor" stroke-width="1.7"/><path d="M5 17l4.5-4 3 2.5L16 11l3 3" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>';

  function workspaceName() {
    var el = document.querySelector("[data-workspace-name]");
    return el ? el.textContent.trim() : "Acme Studio";
  }

  function initialsOf(name) {
    var parts = name.split(/\s+/).filter(Boolean);
    var s = (parts[0] ? parts[0][0] : "") + (parts[1] ? parts[1][0] : "");
    return (s || "A").toUpperCase();
  }

  /* Pad a number to 2 digits for datetime-local values */
  function pad2(n) { return (n < 10 ? "0" : "") + n; }

  /* Format a Date as the YYYY-MM-DDTHH:MM string datetime-local expects */
  function toLocalInput(d) {
    return (
      d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate()) +
      "T" + pad2(d.getHours()) + ":" + pad2(d.getMinutes())
    );
  }

  /* Human-readable schedule label, e.g. "Jun 18, 3:45 PM" */
  function humanTime(d) {
    try {
      return d.toLocaleString(undefined, {
        month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
      });
    } catch (e) {
      return d.toISOString();
    }
  }

  /* Escape then lightly highlight #hashtags and @mentions for realism. */
  function renderCaptionHtml(text) {
    var safe = esc(text);
    return safe.replace(/(^|[\s(])([#@][\p{L}0-9_]+)/gu, function (m, pre, tag) {
      return pre + '<span class="cmp-pv__tag">' + tag + "</span>";
    });
  }

  function mount(container) {
    container.innerHTML = buildShell();

    var chipsEl = container.querySelector("[data-platform-chips]");
    var draftEl = container.querySelector("[data-draft]");
    var counterEl = container.querySelector("[data-counter]");
    var statusEl = container.querySelector("[data-ai-status]");
    var tonesWrap = container.querySelector("[data-tones]");
    var toneListEl = container.querySelector("[data-tone-list]");
    var aiActionsEl = container.querySelector("[data-ai-actions]");
    var tabsEl = container.querySelector("[data-preview-tabs]");
    var stageEl = container.querySelector("[data-preview-stage]");
    var deviceEl = container.querySelector("[data-device-toggle]");
    var schedToggleEl = container.querySelector("[data-schedule-toggle]");
    var schedFieldEl = container.querySelector("[data-schedule-field]");
    var schedInputEl = container.querySelector("[data-schedule-input]");
    var scheduleBtn = container.querySelector("[data-schedule]");
    var publishBtn = container.querySelector("[data-publish]");
    var mediaSlotEl = container.querySelector("[data-media-slot]");
    var dropZoneEl = container.querySelector("[data-dropzone]");
    var linkAccountBtns = container.querySelectorAll("[data-link-accounts]");
    var focusCaptionBtns = container.querySelectorAll("[data-focus-caption]");

    /* ---- State ---- */
    var active = { tiktok: true, instagram: true };
    var previewPlatform = "tiktok";
    var device = "desktop";
    var scheduleOn = false;
    var media = null; // { url, name, type, isImage }

    var name = workspaceName();
    var initials = initialsOf(name);

    /* Default schedule = now + 1h */
    var defaultSched = new Date(Date.now() + 3600000);
    if (schedInputEl) {
      schedInputEl.value = toLocalInput(defaultSched);
      schedInputEl.min = toLocalInput(new Date());
    }

    function activeIds() {
      return PLATFORM_ORDER.filter(function (id) { return active[id]; });
    }

    function tightestLimit() {
      var ids = activeIds();
      if (!ids.length) return 280;
      return Math.min.apply(null, ids.map(function (id) { return COMPOSER_PLATFORMS[id].limit; }));
    }

    /* ---- Platform chips (Post to) ---- */
    function renderChips() {
      chipsEl.innerHTML = PLATFORM_ORDER
        .map(function (id) {
          var p = COMPOSER_PLATFORMS[id];
          var on = !!active[id];
          return (
            '<button type="button" class="cmp-chip' + (on ? " is-active" : "") +
            '" data-platform="' + id + '" aria-pressed="' + on + '">' +
            '<span class="cmp-chip__icon" style="background:' + p.bg + '">' + svg(p.mark, 13) + "</span>" +
            "<span>" + esc(p.label) + "</span>" +
            (on
              ? '<span class="cmp-chip__check" aria-hidden="true">' +
                svg('<path d="M5 12l4.5 4.5L19 7" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>', 13) +
                "</span>"
              : "") +
            "</button>"
          );
        })
        .join("");
    }

    /* ---- Counter ---- */
    function updateCounter() {
      var len = draftEl.value.length;
      var limit = tightestLimit();
      counterEl.textContent = len.toLocaleString() + " / " + limit.toLocaleString();
      counterEl.classList.toggle("is-warning", len >= limit * 0.85 && len < limit);
      counterEl.classList.toggle("is-danger", len >= limit);
    }

    /* ---- Preview tabs ---- */
    function renderTabs() {
      var ids = activeIds();
      if (ids.indexOf(previewPlatform) === -1) {
        previewPlatform = ids[0] || null;
      }
      if (!ids.length) {
        tabsEl.innerHTML = "";
        return;
      }
      tabsEl.innerHTML = ids
        .map(function (id) {
          var p = COMPOSER_PLATFORMS[id];
          var sel = id === previewPlatform;
          return (
            '<button type="button" class="cmp-tab' + (sel ? " is-active" : "") +
            '" data-tab="' + id + '" aria-selected="' + sel + '">' +
            '<span class="cmp-tab__icon" style="background:' + p.bg + '">' + svg(p.mark, 11) + "</span>" +
            esc(p.label) + "</button>"
          );
        })
        .join("");
    }

    /* ---- Live preview card ---- */
    function renderPreview() {
      var ids = activeIds();
      if (!ids.length || !previewPlatform) {
        stageEl.innerHTML =
          '<div class="cmp-pv__empty">' + t("Select a platform under") + ' <strong>' + t("Post to") + '</strong> ' + t("to preview your post.") + '</div>';
        return;
      }
      var p = COMPOSER_PLATFORMS[previewPlatform];
      var text = draftEl.value;
      var len = text.length;
      var over = len > p.limit;

      var captionHtml = text.trim()
        ? '<p class="cmp-pv__caption">' + renderCaptionHtml(text) + "</p>"
        : '<p class="cmp-pv__caption is-empty">' + t("Your caption will appear here as you type…") + '</p>';

      var mediaHtml;
      if (media && media.isImage) {
        mediaHtml = '<div class="cmp-pv__media"><img src="' + media.url + '" alt="' + esc(t("Attached preview")) + '" /></div>';
      } else if (media) {
        mediaHtml =
          '<div class="cmp-pv__media cmp-pv__media--file">' +
          '<span class="cmp-pv__media-icon">' +
          svg('<path d="M8 5v14l11-7L8 5Z" fill="currentColor"/>', 26) + "</span>" +
          '<span class="cmp-pv__media-name">' + esc(media.name) + "</span></div>";
      } else {
        mediaHtml =
          '<div class="cmp-pv__media cmp-pv__media--empty" aria-hidden="true">' +
          svg(ICON_IMAGE, 32) + "</div>";
      }

      var actions = p.actions
        .map(function (a) { return '<span class="cmp-pv__action">' + esc(a) + "</span>"; })
        .join("");

      stageEl.innerHTML =
        '<article class="cmp-pv">' +
        '<header class="cmp-pv__head">' +
        '<span class="cmp-pv__avatar">' + esc(initials) + "</span>" +
        '<span class="cmp-pv__id">' +
        '<span class="cmp-pv__name">' + esc(name) + "</span>" +
        '<span class="cmp-pv__sub">' + esc(p.handle) + " · " + t("Just now") + " · 🌐</span>" +
        "</span>" +
        '<span class="cmp-pv__brand" style="background:' + p.bg + '">' + svg(p.mark, 15) + "</span>" +
        "</header>" +
        '<div class="cmp-pv__body">' + captionHtml + "</div>" +
        mediaHtml +
        '<footer class="cmp-pv__foot">' + actions + "</footer>" +
        (over
          ? '<p class="cmp-pv__limit is-danger">' + len.toLocaleString() + " / " + p.limit.toLocaleString() + " · " + t("over") + " " + esc(p.label) + " " + t("limit") + "</p>"
          : "") +
        "</article>";
    }

    /* ---- Action button enable/disable ---- */
    function updateActions() {
      var hasText = !!draftEl.value.trim();
      var hasPlatform = activeIds().length > 0;
      publishBtn.disabled = !(hasText && hasPlatform);

      var schedValid = hasText && hasPlatform && scheduleOn &&
        schedInputEl && schedInputEl.value &&
        new Date(schedInputEl.value).getTime() > Date.now();
      scheduleBtn.disabled = !schedValid;
      scheduleBtn.title = scheduleOn
        ? (schedValid ? "" : t("Add a caption, a platform, and a future time"))
        : t("Turn on \"Schedule for later\" to pick a time");
    }

    function refresh() {
      updateCounter();
      renderTabs();
      renderPreview();
      updateActions();
    }

    function setDraft(value) {
      draftEl.value = value;
      refresh();
    }

    /* ---- Status flash ---- */
    var flashTimer = 0;
    function flashStatus(message, kind) {
      if (!statusEl) return;
      statusEl.textContent = message;
      statusEl.dataset.kind = kind || "info";
      window.clearTimeout(flashTimer);
      flashTimer = window.setTimeout(function () {
        statusEl.textContent = "";
        statusEl.removeAttribute("data-kind");
      }, 3200);
    }

    /* ---- AI button loading state ---- */
    function setAiBtnLoading(btn, loading) {
      if (loading) {
        btn._origHtml = btn.innerHTML;
        btn.disabled = true;
        btn.classList.add("is-loading");
        btn.innerHTML =
          '<span class="cmp-ai-btn__icon"><span class="cmp-spinner"></span></span>' +
          '<span class="cmp-ai-btn__label">' + t("Generating…") + '</span>';
      } else {
        btn.disabled = false;
        btn.classList.remove("is-loading");
        if (btn._origHtml) btn.innerHTML = btn._origHtml;
      }
    }

    /* ---- AI actions ---- */
    var aiActions = {
      caption: function () {
        return App.api.generateCaption(draftEl.value).then(function (text) {
          setDraft(text);
          flashStatus(t("AI generated a caption."), "success");
        }).catch(function () { flashStatus(t("Couldn't generate a caption"), "error"); });
      },
      hashtags: function () {
        return App.api.suggestHashtags(draftEl.value).then(function (tags) {
          var base = draftEl.value.trim();
          setDraft(base ? base + "\n\n" + tags : tags);
          flashStatus(t("AI suggested hashtags."), "success");
        }).catch(function () { flashStatus(t("Couldn't suggest hashtags"), "error"); });
      },
      tones: function () {
        if (!tonesWrap || !toneListEl) return;
        var show = tonesWrap.hidden;
        tonesWrap.hidden = !show;
        if (show) {
          toneListEl.innerHTML = ["Professional", "Casual", "Bold"]
            .map(function (tone) {
              return '<button type="button" class="cmp-tone-chip" data-tone="' + tone + '">' + esc(t(tone)) + "</button>";
            })
            .join("");
          flashStatus(t("Pick a tone to apply"), "info");
        }
      },
      engagement: function () {
        return App.api.generateCaption(draftEl.value).then(function (text) {
          var base = draftEl.value.trim() || text;
          var boosted = "🚀 " + base.replace(/[🚀👇]/g, "").trim() +
            "\n\n💬 Which part surprised you most? Drop a comment 👇";
          setDraft(boosted);
          flashStatus(t("Optimized for engagement"), "success");
        }).catch(function () { flashStatus(t("Couldn't optimize engagement"), "error"); });
      },
    };

    /* ---- Media handling ---- */
    function clearMedia() {
      if (media && media.url) { try { URL.revokeObjectURL(media.url); } catch (e) {} }
      media = null;
      renderMediaSlot();
      renderPreview();
    }

    function setMedia(file) {
      if (media && media.url) { try { URL.revokeObjectURL(media.url); } catch (e) {} }
      var isImage = /^image\//.test(file.type);
      media = {
        url: URL.createObjectURL(file),
        name: file.name,
        type: file.type || "file",
        isImage: isImage,
      };
      renderMediaSlot();
      renderPreview();
      flashStatus(file.name + " " + t("attached"), "success");
    }

    function renderMediaSlot() {
      if (!mediaSlotEl) return;
      if (!media) { mediaSlotEl.hidden = true; mediaSlotEl.innerHTML = ""; return; }
      mediaSlotEl.hidden = false;
      var sizeNote = "";
      mediaSlotEl.innerHTML =
        '<div class="cmp-attachment">' +
        '<span class="cmp-attachment__thumb">' +
        (media.isImage
          ? '<img src="' + media.url + '" alt="' + esc(t("Attachment preview")) + '" />'
          : svg('<path d="M8 5v14l11-7L8 5Z" fill="currentColor"/>', 22)) +
        "</span>" +
        '<span class="cmp-attachment__meta">' +
        '<span class="cmp-attachment__name">' + esc(media.name) + "</span>" +
        '<span class="cmp-attachment__type">' + esc(media.type) + sizeNote + "</span>" +
        "</span>" +
        '<button type="button" class="cmp-attachment__remove" data-media-remove aria-label="' + t("Remove attachment") + '">' +
        svg('<path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>', 16) +
        "</button>" +
        "</div>";
    }

    /* Hidden file inputs for photo / video pickers */
    var photoInput = document.createElement("input");
    photoInput.type = "file"; photoInput.accept = "image/*"; photoInput.style.display = "none";
    var videoInput = document.createElement("input");
    videoInput.type = "file"; videoInput.accept = "video/*"; videoInput.style.display = "none";
    container.appendChild(photoInput);
    container.appendChild(videoInput);

    function bindFileInput(input) {
      input.addEventListener("change", function () {
        if (input.files && input.files[0]) setMedia(input.files[0]);
        input.value = "";
      });
    }
    bindFileInput(photoInput);
    bindFileInput(videoInput);

    /* ---- Wiring ---- */
    chipsEl.addEventListener("click", function (e) {
      var chip = e.target.closest("[data-platform]");
      if (!chip) return;
      var id = chip.dataset.platform;
      if (active[id] && activeIds().length > 1) delete active[id];
      else active[id] = true;
      renderChips();
      refresh();
    });

    draftEl.addEventListener("input", function () {
      updateCounter();
      renderPreview();
      updateActions();
      // Auto-save: debounce 2s to localStorage
      _scheduleAutoSave();
    });

    /* ---- Auto-save draft ---- */
    var DRAFT_KEY = "pt_composer_draft";
    var _autoSaveTimer = null;
    function _scheduleAutoSave() {
      if (_autoSaveTimer) clearTimeout(_autoSaveTimer);
      _autoSaveTimer = setTimeout(_saveDraft, 2000);
    }
    function _saveDraft() {
      try {
        var platforms = [];
        chipsEl.querySelectorAll(".cmp-chip.is-active").forEach(function (c) { platforms.push(c.dataset.platform); });
        localStorage.setItem(DRAFT_KEY, JSON.stringify({ caption: draftEl.value, platforms: platforms, savedAt: Date.now() }));
      } catch (e) {}
    }
    function _clearDraft() { try { localStorage.removeItem(DRAFT_KEY); } catch (e) {} }

    // Restore draft on mount if exists
    (function _restoreDraft() {
      try {
        var raw = localStorage.getItem(DRAFT_KEY);
        if (!raw) return;
        var draft = JSON.parse(raw);
        if (!draft.caption && !(draft.platforms && draft.platforms.length)) return;
        if (draft.caption) setDraft(draft.caption);
        if (draft.platforms && draft.platforms.length) {
          active = {};
          draft.platforms.forEach(function (pid) {
            if (COMPOSER_PLATFORMS[pid]) active[pid] = true;
          });
          if (!activeIds().length) active.tiktok = true;
          renderChips();
          refresh();
        }
        var savedAt = new Date(draft.savedAt), h = String(savedAt.getHours()).padStart(2, "0"), m = String(savedAt.getMinutes()).padStart(2, "0");
        flashStatus("Draft restored from " + h + ":" + m, "info");
        _clearDraft();
      } catch (e) {}
    })();

    if (aiActionsEl) {
      aiActionsEl.addEventListener("click", function (e) {
        var btn = e.target.closest("[data-ai]");
        if (!btn || btn.disabled) return;
        var action = aiActions[btn.dataset.ai];
        if (!action) return;
        var result = action();
        if (result && typeof result.then === "function") {
          setAiBtnLoading(btn, true);
          result.then(function () { setAiBtnLoading(btn, false); });
        }
      });
    }

    if (toneListEl) {
      // Track pre-rewrite text for diff/revert
      var _preToneText = "";
      var _revertBtnEl = container.querySelector("[data-revert-tone]");

      function _showRevert() {
        if (_revertBtnEl) {
          _revertBtnEl.style.display = "";
          _revertBtnEl.textContent = "↩ " + t("Revert to original");
        }
      }

      function _hideRevert() {
        if (_revertBtnEl) _revertBtnEl.style.display = "none";
        _preToneText = "";
      }

      if (_revertBtnEl) {
        _revertBtnEl.addEventListener("click", function () {
          if (_preToneText) {
            setDraft(_preToneText);
            flashStatus(t("Reverted to your original caption."), "info");
            updateCounter();
            renderPreview();
          }
          _hideRevert();
        });
      }

      toneListEl.addEventListener("click", function (e) {
        var chip = e.target.closest("[data-tone]");
        if (!chip || chip.disabled) return;
        var tone = chip.dataset.tone;
        chip.disabled = true;
        chip.classList.add("is-loading");

        // Save original for revert
        _preToneText = draftEl.value;

        App.api.rewriteTone(draftEl.value, tone).then(function (text) {
          setDraft(text);
          flashStatus(t("AI rewrote in") + " " + tone.toLowerCase() + " " + t("tone") + ".", "success");
          _showRevert();
          tonesWrap.hidden = true;
        }).catch(function () {
          flashStatus(t("Couldn't rewrite tone"), "error");
          _preToneText = "";
        }).then(function () {
          chip.disabled = false;
          chip.classList.remove("is-loading");
        });
      });
    }

    /* Media buttons + drag & drop */
    container.querySelectorAll("[data-add-photo]").forEach(function (b) {
      b.addEventListener("click", function () { photoInput.click(); });
    });
    container.querySelectorAll("[data-add-video]").forEach(function (b) {
      b.addEventListener("click", function () { videoInput.click(); });
    });
    if (mediaSlotEl) {
      mediaSlotEl.addEventListener("click", function (e) {
        if (e.target.closest("[data-media-remove]")) clearMedia();
      });
    }
    if (dropZoneEl) {
      ["dragenter", "dragover"].forEach(function (ev) {
        dropZoneEl.addEventListener(ev, function (e) {
          e.preventDefault();
          dropZoneEl.classList.add("is-drag");
        });
      });
      ["dragleave", "drop"].forEach(function (ev) {
        dropZoneEl.addEventListener(ev, function (e) {
          e.preventDefault();
          if (ev === "dragleave" && dropZoneEl.contains(e.relatedTarget)) return;
          dropZoneEl.classList.remove("is-drag");
        });
      });
      dropZoneEl.addEventListener("drop", function (e) {
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
          setMedia(e.dataTransfer.files[0]);
        }
      });
    }

    linkAccountBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        App.router.navigate("accounts");
      });
    });

    focusCaptionBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        draftEl.focus();
      });
    });

    /* Device toggle */
    if (deviceEl) {
      deviceEl.addEventListener("click", function (e) {
        var btn = e.target.closest("[data-device]");
        if (!btn) return;
        device = btn.dataset.device;
        deviceEl.querySelectorAll("[data-device]").forEach(function (b) {
          var on = b.dataset.device === device;
          b.classList.toggle("is-active", on);
          b.setAttribute("aria-selected", on);
        });
        stageEl.classList.toggle("is-mobile", device === "mobile");
      });
    }

    /* Preview tabs */
    if (tabsEl) {
      tabsEl.addEventListener("click", function (e) {
        var tab = e.target.closest("[data-tab]");
        if (!tab) return;
        previewPlatform = tab.dataset.tab;
        renderTabs();
        renderPreview();
      });
    }

    /* Schedule toggle + datetime */
    if (schedToggleEl) {
      schedToggleEl.addEventListener("change", function () {
        scheduleOn = schedToggleEl.checked;
        if (schedFieldEl) schedFieldEl.hidden = !scheduleOn;
        updateActions();
      });
    }
    if (schedInputEl) {
      schedInputEl.addEventListener("input", updateActions);
    }

    /* Schedule / Publish */
    if (scheduleBtn) {
      scheduleBtn.addEventListener("click", function () {
        if (scheduleBtn.disabled) return;
        var when = new Date(schedInputEl.value);
        var targets = activeIds().map(function (id) { return COMPOSER_PLATFORMS[id].label; }).join(", ");
        setBtnBusy(scheduleBtn, true);
        App.api.schedulePost({
          caption: draftEl.value,
          platforms: activeIds(),
          scheduledAt: when.toISOString(),
          mediaUrl: media ? media.url : null,
        }).then(function () {
          flashStatus(t("Scheduled for") + " " + humanTime(when) + " · " + targets, "success");
        }).catch(function () {
          flashStatus(t("Couldn't schedule the post"), "error");
        }).then(function () { setBtnBusy(scheduleBtn, false); updateActions(); });
      });
    }

    if (publishBtn) {
      publishBtn.addEventListener("click", function () {
        if (publishBtn.disabled) return;
        var targets = activeIds().map(function (id) { return COMPOSER_PLATFORMS[id].label; }).join(", ");
        setBtnBusy(publishBtn, true);
        App.api.publishPost({
          caption: draftEl.value,
          platforms: activeIds(),
          mediaUrl: media ? media.url : null,
        }).then(function () {
          flashStatus(t("Published to") + " " + targets, "success");
        }).catch(function () {
          flashStatus(t("Couldn't publish the post"), "error");
        }).then(function () { setBtnBusy(publishBtn, false); updateActions(); });
      });
    }

    function setBtnBusy(btn, busy) {
      if (busy) {
        btn._label = btn.innerHTML;
        btn.disabled = true;
        btn.classList.add("is-busy");
        btn.innerHTML = '<span class="cmp-spinner cmp-spinner--light"></span>' +
          (btn === publishBtn ? t("Publishing…") : t("Scheduling…"));
      } else {
        btn.classList.remove("is-busy");
        if (btn._label) btn.innerHTML = btn._label;
      }
    }

    /* ---- Templates ---- */
    var templatesEl = container.querySelector("[data-templates]");
    var templateListEl = container.querySelector("[data-template-list]");

    function loadTemplates() {
      App.api.fetchTemplates().then(function (tpls) {
        if (!tpls || tpls.length === 0) { templatesEl.hidden = true; return; }
        templatesEl.hidden = false;
        templateListEl.innerHTML = tpls.map(function (tpl) {
          return '<button type="button" class="cmp-template-chip" data-template-id="' + tpl.id +
            '" title="' + esc(tpl.caption.slice(0, 80)) + '">' + esc(t(tpl.name)) + "</button>";
        }).join("");
      }).catch(function () { templatesEl.hidden = true; });
    }

    if (templateListEl) {
      templateListEl.addEventListener("click", function (e) {
        var chip = e.target.closest("[data-template-id]");
        if (!chip) return;
        var id = parseInt(chip.dataset.templateId, 10);
        App.api.fetchTemplates().then(function (tpls) {
          var tpl = null;
          for (var i = 0; i < tpls.length; i++) { if (tpls[i].id === id) { tpl = tpls[i]; break; } }
          if (!tpl) return;
          if (tpl.platforms && tpl.platforms.length > 0) {
            active = {};
            tpl.platforms.forEach(function (pid) { if (COMPOSER_PLATFORMS[pid]) active[pid] = true; });
            if (!activeIds().length) active.tiktok = true;
            renderChips();
          }
          setDraft(tpl.caption);
          flashStatus(t("Template applied —") + ' "' + t(tpl.name) + '"', "success");
        }).catch(function () { flashStatus(t("Couldn't load the template"), "error"); });
      });
    }

    /* ---- Initial render ---- */
    renderChips();
    renderMediaSlot();
    refresh();
    loadTemplates();

    return null;
  }

  /* ---- Shell markup ---- */
  function buildShell() {
    return (
      '<div class="view__head composer-hero">' +
      '<div>' +
      '<h1 class="view__title">' + t("AI Composer") + '</h1>' +
      '<p class="view__sub">' + t("Craft a post, schedule it, and let AI polish your copy.") + '</p>' +
      '</div>' +
      '<div class="composer-hero__actions">' +
      '<button class="btn btn--outline" type="button" data-link-accounts>' +
      svg('<path d="M10 13a5 5 0 0 0 7.1 0l2.1-2.1a5 5 0 0 0-7.1-7.1L11 4.9" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/><path d="M14 11a5 5 0 0 0-7.1 0l-2.1 2.1a5 5 0 0 0 7.1 7.1L13 19.1" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>', 17) +
      t("Link accounts") + "</button>" +
      '<button class="btn btn--accent" type="button" data-focus-caption>' +
      svg('<path d="M4 20h4l10-10-4-4L4 16v4ZM14 6l4 4" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>', 17) +
      t("Start writing") + "</button>" +
      '</div>' +
      "</div>" +
      '<div class="composer">' +

      /* ---------- Left: form ---------- */
      '<form class="composer__form" data-composer-form onsubmit="return false">' +

      section(t("Post to"), t("Choose where this post goes."),
        '<div class="cmp-chip-row" role="group" aria-label="' + t("Publish to platforms") + '" data-platform-chips></div>' +
        '<div class="cmp-templates" data-templates hidden>' +
        '<span class="cmp-templates__label">' + t("Start from a template") + '</span>' +
        '<div class="cmp-templates__list" data-template-list></div>' +
        "</div>"
      ) +

      section(t("Post details"), t("Write your caption — or let AI start it."),
        '<div class="cmp-editor__head">' +
        '<label class="cmp-editor__label" for="cmp-draft">' + t("Caption") + '</label>' +
        '<span class="cmp-counter" data-counter aria-live="polite">0</span>' +
        "</div>" +
        '<textarea id="cmp-draft" class="cmp-textarea" data-draft rows="6" placeholder="' + esc(t("Write something worth sharing…")) + '"></textarea>' +
        '<p class="cmp-editor__helper">' + t("The preview refreshes instantly for each selected app.") + '</p>'
      ) +

      section(t("Media"), t("Share a photo or a video."),
        '<div class="cmp-media-actions">' +
        mediaButton("data-add-photo", t("Add photo"),
          '<rect x="3" y="5" width="18" height="14" rx="2.5" stroke="currentColor" stroke-width="1.7"/><circle cx="8.5" cy="10" r="1.6" stroke="currentColor" stroke-width="1.7"/><path d="M5 17l4.5-4 3 2.5L16 11l3 3" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>') +
        mediaButton("data-add-video", t("Add video"),
          '<rect x="3" y="6" width="13" height="12" rx="2.5" stroke="currentColor" stroke-width="1.7"/><path d="M16 10l5-3v10l-5-3v-4Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>') +
        "</div>" +
        '<div class="cmp-dropzone" data-dropzone data-add-photo>' +
        '<span class="cmp-dropzone__hint">' + t("Drag, drop, or click to attach media") + '</span>' +
        "</div>" +
        '<div class="cmp-media-slot" data-media-slot hidden></div>'
      ) +

      section(t("Schedule"), null,
        '<label class="cmp-switch">' +
        '<input type="checkbox" data-schedule-toggle />' +
        '<span class="cmp-switch__track" aria-hidden="true"><span class="cmp-switch__thumb"></span></span>' +
        '<span class="cmp-switch__label">' + t("Schedule for later") + '</span>' +
        "</label>" +
        '<div class="cmp-schedule-field" data-schedule-field hidden>' +
        '<label class="cmp-field__label" for="cmp-sched">' + t("Publish date & time") + '</label>' +
        '<input type="datetime-local" id="cmp-sched" class="cmp-input" data-schedule-input />' +
        "</div>"
      ) +

      '<div class="cmp-footer">' +
      '<p class="cmp-status" data-ai-status aria-live="polite"></p>' +
      '<button type="button" class="cmp-revert-btn" data-revert-tone style="display:none">↩ ' + t("Revert to original") + '</button>' +
      '<div class="cmp-footer__actions">' +
      '<button class="btn btn--ghost" type="button" data-schedule disabled>' +
      svg('<rect x="3.5" y="5" width="17" height="16" rx="2.5" stroke="currentColor" stroke-width="1.7"/><path d="M3.5 9.5h17M8 3v4m8-4v4M12 13v3.5l2.2 1.3" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>', 17) +
      t("Schedule") + "</button>" +
      '<button class="btn cmp-publish" type="button" data-publish disabled>' +
      svg('<path d="M5 12l14-7-7 14-2-5-5-2Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>', 17) +
      t("Publish") + "</button>" +
      "</div>" +
      "</div>" +
      "</form>" +

      /* ---------- Middle: AI + feature tools ---------- */
      '<aside class="composer__assist" aria-label="' + t("AI assistant") + '">' +
      '<section class="cmp-ai cmp-ai--dock">' +
      '<div class="cmp-ai__bar">' +
      '<span class="cmp-ai__spark" aria-hidden="true">' +
      svg('<path d="M12 3l1.8 4.7L18.5 9.5 13.8 11.3 12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3Z" fill="currentColor"/><path d="M18.5 14.5l.8 2.1 2.2.8-2.2.8-.8 2.1-.8-2.1-2.2-.8 2.2-.8.8-2.1Z" fill="currentColor"/>', 15) +
      "</span>" +
      '<span class="cmp-ai__title">' + t("AI assistant") + '</span>' +
      "</div>" +
      '<p class="cmp-ai__desc">' + t("Draft, polish, tag, and tune the post without leaving the composer.") + '</p>' +
      '<div class="cmp-ai__actions" data-ai-actions>' +
      aiBtn("caption", t("Generate caption")) +
      aiBtn("hashtags", t("Suggest hashtags")) +
      aiBtn("tones", t("Rewrite in 3 tones")) +
      aiBtn("engagement", t("Boost engagement")) +
      "</div>" +
      '<div class="cmp-tones" data-tones hidden>' +
      '<span class="cmp-tones__label">' + t("Pick a tone to apply") + '</span>' +
      '<div class="cmp-tones__list" data-tone-list></div>' +
      "</div>" +
      '</section>' +
      '<section class="cmp-apps">' +
      '<div class="cmp-apps__head">' +
      '<h2 class="cmp-apps__title">' + t("Apps & features") + '</h2>' +
      '<button class="cmp-apps__link" type="button" data-link-accounts>' + t("Manage") + '</button>' +
      '</div>' +
      featureItem(t("Link social accounts"), t("Connect TikTok, Facebook, YouTube and prepare more channels."), '<path d="M10 13a5 5 0 0 0 7.1 0l2.1-2.1a5 5 0 0 0-7.1-7.1L11 4.9" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/><path d="M14 11a5 5 0 0 0-7.1 0l-2.1 2.1a5 5 0 0 0 7.1 7.1L13 19.1" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>') +
      featureItem(t("Platform-safe limits"), t("The counter follows the tightest selected app limit."), '<path d="M5 12h14M12 5v14" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><circle cx="12" cy="12" r="8" stroke="currentColor" stroke-width="1.6"/>') +
      featureItem(t("Publishing queue"), t("Schedule later or publish now from one clean action row."), '<rect x="4" y="5" width="16" height="15" rx="2.5" stroke="currentColor" stroke-width="1.7"/><path d="M8 3v4m8-4v4M4 10h16M12 14v3l2 1" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>') +
      featureItem(t("Per-app previews"), t("Check the exact channel card before anything goes live."), '<rect x="4" y="4" width="16" height="12" rx="2.5" stroke="currentColor" stroke-width="1.7"/><path d="M8 20h8M12 16v4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>') +
      '</section>' +
      '</aside>' +

      /* ---------- Right: preview ---------- */
      '<aside class="composer__preview" aria-label="' + t("Live preview") + '">' +
      '<div class="cmp-preview-head">' +
      '<h2 class="cmp-preview-title">' + t("Live preview") + '</h2>' +
      '<div class="cmp-device" role="tablist" aria-label="' + t("Preview device") + '" data-device-toggle>' +
      '<button type="button" class="cmp-device__btn is-active" data-device="desktop" aria-selected="true" aria-label="' + t("Desktop preview") + '">' +
      svg('<rect x="3" y="4" width="18" height="12" rx="2" stroke="currentColor" stroke-width="1.7"/><path d="M9 20h6M12 16v4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>', 17) + "</button>" +
      '<button type="button" class="cmp-device__btn" data-device="mobile" aria-selected="false" aria-label="' + t("Mobile preview") + '">' +
      svg('<rect x="7" y="3" width="10" height="18" rx="2.5" stroke="currentColor" stroke-width="1.7"/><path d="M11 18h2" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>', 17) + "</button>" +
      "</div>" +
      "</div>" +
      '<div class="cmp-preview-tabs" role="tablist" aria-label="' + t("Preview platform") + '" data-preview-tabs></div>' +
      '<div class="cmp-preview-stage" data-preview-stage></div>' +
      "</aside>" +
      "</div>"
    );
  }

  function section(title, sub, body) {
    return (
      '<section class="cmp-section">' +
      '<div class="cmp-section__head">' +
      '<h2 class="cmp-section__title">' + esc(title) + "</h2>" +
      (sub ? '<p class="cmp-section__sub">' + esc(sub) + "</p>" : "") +
      "</div>" +
      '<div class="cmp-section__body">' + body + "</div>" +
      "</section>"
    );
  }

  function mediaButton(attr, label, icon) {
    return (
      '<button type="button" class="cmp-media-btn" ' + attr + ">" +
      '<span class="cmp-media-btn__icon" aria-hidden="true">' + svg(icon, 18) + "</span>" +
      esc(label) + "</button>"
    );
  }

  function aiBtn(id, title) {
    var icons = {
      caption:    '<path d="M12 3l2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z" fill="currentColor"/>',
      hashtags:   '<path d="M7 20l1.5-6.5M11.5 20l1.5-6.5M15.5 20L17 13.5M5 13h14M9 7l1-4m6 4l1-4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
      tones:      '<circle cx="12" cy="12" r="3.5" fill="currentColor"/><circle cx="6" cy="6" r="1.8" fill="currentColor" opacity="0.55"/><circle cx="18" cy="18" r="1.8" fill="currentColor" opacity="0.55"/><circle cx="18" cy="6" r="1.4" fill="currentColor" opacity="0.35"/>',
      engagement: '<path d="M13 3L4 14h6l-1 7 9-11h-6l1-7Z" fill="currentColor"/>',
    };
    return (
      '<button class="cmp-ai-btn" type="button" data-ai="' + id + '">' +
      '<span class="cmp-ai-btn__icon cmp-ai-btn__icon--' + id + '" aria-hidden="true">' +
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none">' + (icons[id] || icons.caption) + "</svg></span>" +
      '<span class="cmp-ai-btn__label">' + esc(title) + "</span>" +
      "</button>"
    );
  }

  function featureItem(title, body, icon) {
    return (
      '<article class="cmp-feature">' +
      '<span class="cmp-feature__icon" aria-hidden="true">' + svg(icon, 18) + '</span>' +
      '<span class="cmp-feature__copy">' +
      '<strong>' + esc(title) + '</strong>' +
      '<span>' + esc(body) + '</span>' +
      '</span>' +
      '</article>'
    );
  }

  return { mount: mount };
})();
