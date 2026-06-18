/* ===== Shorts Maker View =====
 * Video-to-shorts job management. YouTube URL input or file upload.
 * Calls API to start jobs, polls for progress, renders clip cards.
 */
"use strict";

var t = App.i18n ? App.i18n.t.bind(App.i18n) : function(k) { return k; };

window.App = window.App || {};
App.views = App.views || {};

App.views.shorts = (function () {
  var svg = App.utils.svg;

  var SHORTS_THUMBS = [
    "linear-gradient(160deg, #6366f1, #312e81)",
    "linear-gradient(160deg, #ec4899, #6d28d9)",
    "linear-gradient(160deg, #f59e0b, #b45309)",
    "linear-gradient(160deg, #10b981, #064e3b)",
    "linear-gradient(160deg, #0ea5e9, #1e3a8a)",
    "linear-gradient(160deg, #f43f5e, #7f1d1d)",
    "linear-gradient(160deg, #8b5cf6, #1e1b4b)",
    "linear-gradient(160deg, #14b8a6, #134e4a)",
  ];

  var SHORTS_CLIPS = [
    { title: "Mở đầu cực mạnh", caption: "3 giây đầu tiên quyết định tất cả — đây là cách giữ chân người xem ngay lập tức.", duration: "0:18" },
    { title: "Khoảnh khắc cao trào", caption: "Bí quyết dựng video ngắn giúp tăng lượt tương tác gấp đôi chỉ trong một tuần.", duration: "0:42" },
    { title: "Lời khuyên thực chiến", caption: "Đừng bỏ lỡ mẹo nhỏ này nếu bạn muốn nội dung lên xu hướng nhanh hơn.", duration: "0:27" },
    { title: "Câu chuyện hậu trường", caption: "Hành trình từ con số 0 đến 100K người theo dõi và những gì mình học được.", duration: "0:36" },
    { title: "Hỏi & đáp nhanh", caption: "Trả lời câu hỏi được hỏi nhiều nhất: làm sao để đều đặn ra video mỗi ngày?", duration: "0:21" },
    { title: "Kêu gọi hành động", caption: "Lưu lại ngay công thức này và thử áp dụng cho video tiếp theo của bạn nhé.", duration: "0:15" },
    { title: "Khoảnh khắc bất ngờ", caption: "Cái kết không ai đoán được khiến hàng nghìn người phải xem lại lần hai.", duration: "0:48" },
    { title: "Mẹo chỉnh sửa", caption: "Một thủ thuật chuyển cảnh đơn giản nhưng làm video trông chuyên nghiệp hơn hẳn.", duration: "0:30" },
  ];

  var SHORTS_STEPS = [t("Transcribing"), t("Finding highlights"), t("Rendering 9:16")];
  var SHORTS_STEP_MS = 900;

  function mount(container) {
    container.innerHTML = buildShell();

    var segBtns = Array.from(container.querySelectorAll("[data-source]"));
    var sourcePanels = Array.from(container.querySelectorAll("[data-source-panel]"));
    var urlField = container.querySelector("[data-shorts-url]");
    var uploadBtn = container.querySelector("[data-shorts-upload]");
    var dropTitle = container.querySelector("[data-shorts-drop-title]");
    var generateBtn = container.querySelector("[data-shorts-generate]");
    var actionRow = container.querySelector("[data-shorts-action]");
    var progress = container.querySelector("[data-shorts-progress]");
    var stepsEl = container.querySelector("[data-shorts-steps]");
    var statusEl = container.querySelector("[data-shorts-status]");
    var percentEl = container.querySelector("[data-shorts-percent]");
    var barEl = container.querySelector("[data-shorts-bar]");
    var barWrap = container.querySelector("[data-shorts-barwrap]");
    var alertEl = container.querySelector("[data-shorts-alert]");
    var alertTitle = container.querySelector("[data-shorts-alert-title]");
    var alertBody = container.querySelector("[data-shorts-alert-body]");
    var grid = container.querySelector("[data-shorts-grid]");
    var heading = container.querySelector("[data-shorts-heading]");
    var countEl = container.querySelector("[data-shorts-count]");
    var statusLabel = container.querySelector("[data-shorts-status-label]");
    var statusPct = container.querySelector("[data-shorts-status-pct]");

    var EXPECTED_CLIPS = 6;

    var source = "url";
    var running = false;
    var timers = [];
    var selectedFile = null;

    // Source toggle
    segBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        source = btn.dataset.source;
        segBtns.forEach(function (b) {
          var on = b === btn;
          b.classList.toggle("is-active", on);
          b.setAttribute("aria-selected", String(on));
        });
        sourcePanels.forEach(function (p) {
          p.hidden = p.dataset.sourcePanel !== source;
        });
        if (!running) clearAlert();
      });
    });

    if (urlField) {
      urlField.addEventListener("input", function () {
        if (!running) clearAlert();
      });
    }

    // Upload — real file picker
    if (uploadBtn && dropTitle) {
      var fileInput = document.createElement("input");
      fileInput.type = "file";
      fileInput.accept = "video/mp4,video/quicktime,video/*";
      fileInput.hidden = true;
      uploadBtn.parentNode.appendChild(fileInput);

      uploadBtn.addEventListener("click", function () {
        fileInput.click();
      });

      fileInput.addEventListener("change", function () {
        var file = fileInput.files && fileInput.files[0];
        if (!file) return;
        selectedFile = file;
        var sizeMB = (file.size / 1024 / 1024).toFixed(1);
        dropTitle.textContent = file.name + " · " + sizeMB + " MB";
        uploadBtn.classList.add("has-file");
        clearAlert();
      });
    }

    function renderGrid(clips, fresh) {
      grid.innerHTML = clips.map(function (clip) {
        return App.components.renderClipCard(clip, fresh);
      }).join("");
      countEl.textContent = clips.length + " clip" + (clips.length === 1 ? "" : "s");
    }

    function renderSkeletons() {
      var cells = [];
      for (var i = 0; i < EXPECTED_CLIPS; i++) cells.push(App.components.renderClipSkeleton());
      grid.innerHTML = cells.join("");
      countEl.textContent = "";
    }

    function setStatus(label, pct) {
      if (statusLabel && label != null) statusLabel.textContent = label;
      if (statusPct) statusPct.textContent = pct != null && pct > 0 ? pct + "%" : "";
    }

    // Event delegation: Send to Composer buttons
    grid.addEventListener("click", function (e) {
      var sendBtn = e.target.closest(".clip-card__send");
      if (!sendBtn) return;
      sendToComposer({ caption: sendBtn.dataset.caption });
    });

    function sendToComposer(clip) {
      var draftEl = document.querySelector("[data-draft]");
      if (draftEl) {
        draftEl.value = clip.caption;
        draftEl.dispatchEvent(new Event("input", { bubbles: true }));
      }
      App.router.navigate("composer");
    }

    // Progress simulation (Phase 4: replaced with real API polling)
    function clearTimers() {
      while (timers.length) window.clearTimeout(timers.pop());
    }

    function progressStepFromPercent(percent) {
      var safePercent = Math.max(0, Math.min(100, Number(percent) || 0));
      if (safePercent >= 100) return SHORTS_STEPS.length;
      return Math.min(
        Math.floor((safePercent / 100) * SHORTS_STEPS.length),
        SHORTS_STEPS.length - 1
      );
    }

    function renderSteps(activeIndex) {
      stepsEl.innerHTML = SHORTS_STEPS.map(function (label, i) {
        var state = "is-upcoming";
        if (i < activeIndex) state = "is-done";
        else if (i === activeIndex) state = "is-active";
        var dot =
          i < activeIndex
            ? svg(
                '<path d="M5 12l5 5 9-10" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
                14
              )
            : String(i + 1);
        return (
          '<li class="shorts-step ' + state + '">' +
          '<span class="shorts-step__dot">' + dot + "</span>" +
          '<span class="shorts-step__label">' + label + "</span>" +
          "</li>"
        );
      }).join("");
    }

    function setProgressRunning(isRunning) {
      actionRow.hidden = isRunning;
      progress.hidden = !isRunning;
    }

    function resetRunning() {
      running = false;
      generateBtn.disabled = false;
      setProgressRunning(false);
      barEl.style.width = "0%";
    }

    function finishJob(clips) {
      resetRunning();

      if (clips && clips.length > 0) {
        heading.textContent = t("Generated shorts");
        renderGrid(clips, true);
        showAlert("success", "Shorts ready", clips.length + " clips generated from this video.");
      } else {
        // No clips from the API. This happens when the backend is unreachable
        // (offline/demo) or a job produced no highlights — fall back to the
        // sample clips so the page never goes blank.
        var picks = App.utils
          .shuffle(
            SHORTS_CLIPS.map(function (c, i) {
              return Object.assign({}, c, { thumb: SHORTS_THUMBS[i % SHORTS_THUMBS.length] });
            })
          )
          .slice(0, 6);
        heading.textContent = t("Generated shorts");
        renderGrid(picks, true);
        if (alertEl.hidden) {
          showAlert("info", "Preview clips ready", "The generator did not return clips, so preview clips are shown here.");
        }
      }
    }

    // Real pipeline failed (download/transcription/render error). Be honest:
    // show an error state with guidance instead of silently faking clips.
    function failJob() {
      clearTimers();
      resetRunning();
      heading.textContent = t("Couldn't generate shorts");
      grid.innerHTML = App.components.renderEmptyState({
        icon: '<path d="M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M12 9v4M12 16.5h.01" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
        title: t("Couldn't generate shorts"),
        desc: t("The video couldn't be processed. Check the link or try uploading the file directly."),
      });
      countEl.textContent = "";
      App.notify.error(t("Couldn't generate shorts"));
    }

    // Real job is still rendering past our wait budget (very long video). Keep
    // it honest: the backend job keeps running, so invite a re-check.
    function timeoutJob() {
      clearTimers();
      resetRunning();
      heading.textContent = t("Still working on your video");
      grid.innerHTML = App.components.renderEmptyState({
        icon: '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.7"/><path d="M12 7.5V12l3 2" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
        title: t("Still working on your video"),
        desc: t("This long video is taking a while. Generate again in a moment to see the finished clips."),
      });
      countEl.textContent = "";
      App.notify.info(t("Still working on your video"));
    }

    function runJob() {
      if (running) return;
      if (source === "url" && !urlField.value.trim()) {
        urlField.classList.add("is-invalid");
        showAlert("error", "YouTube URL required", "Paste a valid YouTube link before generating shorts.");
        urlField.focus();
        window.setTimeout(function () { urlField.classList.remove("is-invalid"); }, 1200);
        return;
      }
      if (source === "upload" && !selectedFile) {
        showAlert("error", "Video file required", "Choose an MP4 or MOV file before generating shorts.");
        if (uploadBtn) uploadBtn.focus();
        return;
      }

      clearTimers();
      clearAlert();
      running = true;
      generateBtn.disabled = true;
      setProgressRunning(true);
      heading.textContent = t("Generating shorts");
      renderSkeletons();
      renderSteps(0);
      setStatus(SHORTS_STEPS[0], 0);

      // Start the job via real API
      var jobInput = { source: source };
      if (source === "url") jobInput.url = urlField.value.trim();

      App.api.startShortsJob(jobInput).then(function (result) {
        if (result.mocked) {
          showAlert(
            "error",
            "Shorts service unavailable",
            (result.error || "The job could not be created.") + ". Showing preview clips while the issue is fixed."
          );
          runSimulatedProgress("Generating preview clips");
          return;
        }

        var jobId = result.jobId;
        // Real renders take minutes (download + Whisper transcription + ffmpeg
        // 9:16 render with burned captions), and long videos take longer still.
        // Wait generously instead of abandoning a healthy job after ~90s.
        var startedAt = Date.now();
        var MAX_WAIT_MS = 20 * 60 * 1000; // 20 minutes

        function poll() {
          App.api.getShortsJobStatus(jobId).then(function (status) {
            // Update progress UI
            var stepIndex = Math.min(
              Math.floor((status.progress / 100) * SHORTS_STEPS.length),
              SHORTS_STEPS.length - 1
            );
            if (status.progress > 0) renderSteps(stepIndex);
            setStatus(SHORTS_STEPS[stepIndex], status.progress);
            barEl.style.width = status.progress + "%";
            barWrap.setAttribute("aria-valuenow", String(status.progress));

            if (status.status === "completed") {
              // Real clips carry a videoUrl and play inline; an empty result
              // falls back to sample clips via finishJob(null).
              finishJob(status.clips && status.clips.length ? status.clips : null);
            } else if (status.status === "failed") {
              failJob();
            } else if (Date.now() - startedAt > MAX_WAIT_MS) {
              timeoutJob();
            } else {
              // running / queued / unknown — keep polling
              timers.push(window.setTimeout(poll, 1800));
            }
          }).catch(function () {
            // Transient status error — keep polling within the wait budget.
            if (Date.now() - startedAt > MAX_WAIT_MS) { timeoutJob(); return; }
            timers.push(window.setTimeout(poll, 2500));
          });
        }

        // Initial poll after a short delay
        timers.push(window.setTimeout(poll, 1000));
      }).catch(function () {
        // startShortsJob failed — fall back to simulated progress
        SHORTS_STEPS.forEach(function (_, i) {
          timers.push(
            window.setTimeout(function () {
              var pct = Math.round(((i + 1) / SHORTS_STEPS.length) * 100);
              renderSteps(i);
              setStatus(SHORTS_STEPS[i], pct);
              barEl.style.width = pct + "%";
              barWrap.setAttribute("aria-valuenow", String(pct));
            }, i * SHORTS_STEP_MS)
          );
        });
        timers.push(window.setTimeout(function () { finishJob(null); }, SHORTS_STEPS.length * SHORTS_STEP_MS + 350));
      });
    }

    if (generateBtn) generateBtn.addEventListener("click", runJob);

    // Default paint
    var initial = SHORTS_CLIPS.slice(0, 6).map(function (c, i) {
      return Object.assign({}, c, { thumb: SHORTS_THUMBS[i % SHORTS_THUMBS.length] });
    });
    renderGrid(initial, false);

    return function cleanup() {
      clearTimers();
    };
  }

  function buildShell() {
    return (
      '<div class="view__head">' +
      '<h1 class="view__title">' + t("AI Shorts Maker") + '</h1>' +
      '<p class="view__sub">' + t("Drop in a long video and let AI cut scroll-stopping 9:16 shorts.") + "</p>" +
      "</div>" +
      '<div class="shorts">' +
      '<article class="card shorts-input">' +
      '<div class="seg" role="tablist" aria-label="Video source" data-shorts-seg>' +
      '<button class="seg__btn is-active" type="button" role="tab" aria-selected="true" data-source="url">YouTube URL</button>' +
      '<button class="seg__btn" type="button" role="tab" aria-selected="false" data-source="upload">Upload</button>' +
      "</div>" +
      '<div class="shorts-source" data-source-panel="url">' +
      '<div class="shorts-url">' +
      '<span class="shorts-url__icon" aria-hidden="true">' +
      svg(
        '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.7"/><path d="M10 8.5v7l5.5-3.5L10 8.5Z" fill="currentColor"/>',
        18
      ) +
      "</span>" +
      '<input class="shorts-url__field" type="url" inputmode="url" placeholder="https://youtube.com/watch?v=…" data-shorts-url aria-label="' + t("YouTube video URL") + '" />' +
      "</div>" +
      "</div>" +
      '<div class="shorts-source" data-source-panel="upload" hidden>' +
      '<button class="shorts-drop" type="button" data-shorts-upload>' +
      '<span class="shorts-drop__icon" aria-hidden="true">' +
      svg(
        '<path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
        26
      ) +
      "</span>" +
      '<span class="shorts-drop__text">' +
      '<span class="shorts-drop__title" data-shorts-drop-title>' + t("or drop a video file here") + '</span>' +
      '<span class="shorts-drop__hint">or click to browse — MP4, MOV up to 2 GB</span>' +
      "</span>" +
      "</button>" +
      "</div>" +
      '<div class="shorts-action" data-shorts-action>' +
      '<p class="shorts-action__note">Tip: 3–20 min videos give the best highlights.</p>' +
      '<button class="btn btn--accent shorts-generate" type="button" data-shorts-generate>' +
      svg(
        '<path d="M12 3l1.8 4.7L18.5 9.5 13.8 11.3 12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3Z" fill="currentColor"/>',
        18
      ) +
      t("Generate shorts") +
      "</button>" +
      "</div>" +
      '<div class="shorts-progress" data-shorts-progress hidden aria-live="polite">' +
      '<p class="shorts-status" data-shorts-status>' +
      '<span class="shorts-status__spinner" aria-hidden="true"></span>' +
      '<span data-shorts-status-label>' + t("Preparing…") + "</span>" +
      '<span class="shorts-status__pct" data-shorts-status-pct></span>' +
      "</p>" +
      '<ol class="shorts-steps" data-shorts-steps></ol>' +
      '<div class="shorts-bar" role="progressbar" aria-label="' + t("Generating…") + '" aria-valuemin="0" aria-valuemax="100" data-shorts-barwrap>' +
      '<span class="shorts-bar__fill" data-shorts-bar></span>' +
      "</div>" +
      "</div>" +
      '<div class="shorts-alert" data-shorts-alert role="status" hidden>' +
      '<strong class="shorts-alert__title" data-shorts-alert-title></strong>' +
      '<span class="shorts-alert__body" data-shorts-alert-body></span>' +
      "</div>" +
      "</article>" +
      '<div class="shorts-results">' +
      '<div class="shorts-results__head">' +
      '<h2 class="shorts-results__title" data-shorts-heading>' + t("Suggested shorts") + '</h2>' +
      '<span class="shorts-results__count" data-shorts-count></span>' +
      "</div>" +
      '<div class="shorts-grid" data-shorts-grid></div>' +
      "</div>" +
      "</div>"
    );
  }

  return { mount: mount };
})();
