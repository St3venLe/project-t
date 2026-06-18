/* ===== Content Library View =====
 * Grid of past posts with search, filter, expand, and delete.
 */
"use strict";

var t = App.i18n ? App.i18n.t.bind(App.i18n) : function(k) { return k; };

window.App = window.App || {};
App.views = App.views || {};

App.views.library = (function () {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;

  var LIB_STATUS_FILTERS = [
    { id: "all", label: t("All") },
    { id: "published", label: t("Published") },
    { id: "scheduled", label: t("Scheduled") },
    { id: "draft", label: t("Draft") },
  ];

  function mount(container) {
    container.innerHTML =
      '<div class="view__head">' +
      '<h1 class="view__title">' + t("Content Library") + '</h1>' +
      '<p class="view__sub">' + t("All your posts in one place. Search, filter, reuse.") + '</p>' +
      "</div>" +
      '<div class="lib-bar">' +
      '<div class="lib-bar__filters" data-lib-filters role="group" aria-label="Filter by status"></div>' +
      '<div class="lib-bar__search">' +
      '<span class="lib-bar__search-icon" aria-hidden="true">' +
      svg(
        '<circle cx="10.5" cy="10.5" r="7.5" stroke="currentColor" stroke-width="1.7" fill="none"/><path d="M16 16l5 5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
        15
      ) +
      "</span>" +
      '<input type="search" class="lib-bar__search-input" data-lib-search placeholder="' + t("Search posts…") + '" />' +
      "</div>" +
      '<button type="button" class="btn btn--ghost btn--sm" data-bulk-open>' +
      svg(
        '<path d="M12 5v14M5 12h14" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
        14
      ) +
      t("Bulk schedule") +
      "</button>" +
      "</div>" +
      '<div class="lib-grid" data-lib-grid>' +
      App.components.renderSkeletonLibrary(6) +
      "</div>";

    var filtersEl = container.querySelector("[data-lib-filters]");
    var searchEl = container.querySelector("[data-lib-search]");
    var gridEl = container.querySelector("[data-lib-grid]");
    var bulkBtn = container.querySelector("[data-bulk-open]");

    var posts = [];
    var activeFilter = "all";
    var searchQuery = "";
    var loadLock = false;

    /* ---- Debounced search ---- */
    var debouncedSearch = App.utils.debounce(function () {
      searchQuery = searchEl.value.trim();
      fetchPosts();
    }, 300);

    /* ---- Render status filter chips ---- */
    function renderFilters() {
      filtersEl.innerHTML = LIB_STATUS_FILTERS.map(function (f) {
        var isActive = activeFilter === f.id;
        return (
          '<button type="button" class="filter-chip' +
          (isActive ? " is-active" : "") +
          '" data-lib-filter="' + f.id + '" aria-pressed="' + isActive + '">' +
          esc(f.label) +
          "</button>"
        );
      }).join("");
    }

    /* ---- Render library grid ---- */
    function renderGrid() {
      var filtered = posts.filter(function (p) {
        if (activeFilter !== "all" && p.status !== activeFilter) return false;
        if (searchQuery) {
          var q = searchQuery.toLowerCase();
          if (!(p.caption || "").toLowerCase().includes(q)) return false;
        }
        return true;
      });

      if (filtered.length === 0) {
        gridEl.innerHTML =
          '<div style="grid-column:1/-1;display:flex;align-items:center;justify-content:center;min-height:200px">' +
          App.components.renderEmptyState({
            icon: '<path d="M12 3v6m0 0l-3-3m3 3l3-3M5 13h14M12 21l-7-7V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v9l-7 7Z" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linejoin="round"/>',
            title: t("No posts found."),
            desc: searchQuery || activeFilter !== "all"
              ? t("Try a different filter or search term.")
              : t("Create your first post to see it here."),
          }) +
          "</div>";
        return;
      }

      gridEl.innerHTML = filtered.map(function (p) {
        return App.components.renderLibraryCard(p);
      }).join("");
    }

    /* ---- Fetch posts ---- */
    function fetchPosts() {
      gridEl.innerHTML =
        '<div style="display:flex;align-items:center;justify-content:center;grid-column:1/-1;min-height:160px">' +
        '<span class="skeleton" style="width:80%;height:200px"></span>' +
        "</div>";

      App.api.fetchPosts({ status: activeFilter, search: searchQuery }).then(function (data) {
        posts = data;
        renderGrid();
      }).catch(function () {
        gridEl.innerHTML =
          '<div style="grid-column:1/-1">' +
          '<div class="error-banner">Failed to load posts. <button class="btn btn--ghost btn--sm" data-retry-lib>Retry</button></div>' +
          "</div>";
        var retryBtn = gridEl.querySelector("[data-retry-lib]");
        if (retryBtn) retryBtn.addEventListener("click", fetchPosts);
      });
    }

    /* ---- Delete post ---- */
    function deletePost(postId, cardEl) {
      App.api.deletePost(postId).then(function () {
        posts = posts.filter(function (p) { return p.id !== postId; });
        renderGrid();
      }).catch(function () {
        /* Re-enable button on error */
        var btn = cardEl.querySelector("[data-delete-post]");
        if (btn) btn.disabled = false;
      });
    }

    /* ---- Show detail overlay ---- */
    function showDetail(post) {
      var overlay = document.createElement("div");
      overlay.innerHTML = App.components.renderLibraryDetail(post);
      container.appendChild(overlay.firstElementChild);
      var closeBtn = container.querySelector("[data-close-detail]");
      if (closeBtn) {
        closeBtn.addEventListener("click", function () {
          var overlayEl = container.querySelector(".lib-detail-overlay");
          if (overlayEl) overlayEl.remove();
        });
      }
    }

    /* ---- Bulk scheduling ---- */
    function openBulkModal() {
      var modalWrap = document.createElement("div");
      modalWrap.innerHTML = App.components.renderBulkModal();
      container.appendChild(modalWrap.firstElementChild);

      var textarea = container.querySelector("[data-bulk-textarea]");
      var previewArea = container.querySelector("[data-bulk-preview]");
      var previewList = container.querySelector("[data-bulk-preview-list]");
      var countEl = container.querySelector("[data-bulk-count]");
      var confirmBtn = container.querySelector("[data-bulk-confirm]");

      function parseLines(text) {
        return text.split("\n").map(function (line) { return line.trim(); }).filter(function (l) { return l.length > 0 && l.includes(","); }).map(function (line) {
          var commaIdx = line.indexOf(",");
          return {
            date: line.slice(0, commaIdx).trim(),
            caption: line.slice(commaIdx + 1).trim(),
          };
        });
      }

      function updatePreview() {
        var items = parseLines(textarea.value);
        if (items.length > 0) {
          previewArea.style.display = "block";
          previewList.innerHTML = items.map(function (item, i) {
            return App.components.renderBulkPreviewRow(item, i);
          }).join("");
          countEl.textContent = items.length + " post" + (items.length !== 1 ? "s" : "") + " ready";
          confirmBtn.disabled = false;
        } else {
          previewArea.style.display = "none";
          countEl.textContent = "0 posts ready";
          confirmBtn.disabled = true;
        }
      }

      textarea.addEventListener("input", updatePreview);

      confirmBtn.addEventListener("click", function () {
        var items = parseLines(textarea.value);
        if (items.length === 0) return;
        confirmBtn.disabled = true;
        confirmBtn.textContent = "Scheduling…";

        App.api.bulkSchedulePosts(items.map(function (item) {
          return {
            caption: item.caption,
            platforms: [],
            scheduled_at: item.date || null,
          };
        })).then(function () {
          closeBulkModal();
          fetchPosts();
        }).catch(function () {
          confirmBtn.disabled = false;
          confirmBtn.textContent = "Schedule all";
        });
      });

      /* Close handlers */
      function closeBulkModal() {
        var overlay = container.querySelector("[data-bulk-overlay]");
        if (overlay) overlay.remove();
      }

      Array.from(container.querySelectorAll("[data-close-bulk]")).forEach(function (el) {
        el.addEventListener("click", closeBulkModal);
      });

      container.querySelector("[data-bulk-overlay]").addEventListener("click", function (e) {
        if (e.target === this) closeBulkModal();
      });
    }

    /* ---- Event wiring ---- */

    // Filter clicks
    filtersEl.addEventListener("click", function (e) {
      var chip = e.target.closest("[data-lib-filter]");
      if (!chip) return;
      activeFilter = chip.dataset.libFilter;
      renderFilters();
      fetchPosts();
    });

    // Search with debounce
    searchEl.addEventListener("input", debouncedSearch);

    // Event delegation for grid actions
    gridEl.addEventListener("click", function (e) {
      var card = e.target.closest("[data-post-id]");
      if (!card) return;
      var postId = parseInt(card.dataset.postId, 10);
      var post = null;
      for (var i = 0; i < posts.length; i++) {
        if (posts[i].id === postId) { post = posts[i]; break; }
      }
      if (!post) return;

      // Expand / view details
      if (e.target.closest("[data-expand-post]")) {
        showDetail(post);
        return;
      }

      // Delete
      if (e.target.closest("[data-delete-post]")) {
        e.target.closest("[data-delete-post]").disabled = true;
        if (window.confirm(t("Delete this post? This action cannot be undone."))) {
          deletePost(postId, card);
        } else {
          e.target.closest("[data-delete-post]").disabled = false;
        }
        return;
      }
    });

    // Bulk button
    if (bulkBtn) {
      bulkBtn.addEventListener("click", openBulkModal);
    }

    renderFilters();
    fetchPosts();

    return null;
  }

  return { mount: mount };
})();
