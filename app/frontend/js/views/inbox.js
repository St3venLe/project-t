/* ===== Inbox View =====
 * Unified stream of comments, DMs, and mentions.
 * Filter by platform, like/archive actions.
 */
"use strict";

window.App = window.App || {};
App.views = App.views || {};

App.views.inbox = (function () {
  var t = App.i18n ? App.i18n.t.bind(App.i18n) : function (k) { return k; };
  var svg = App.utils.svg;

  var INBOX_PLATFORMS = {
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
  };

  var INBOX_ALL_MARK =
    '<circle cx="7" cy="7" r="2.3" fill="currentColor"/><circle cx="17" cy="7" r="2.3" fill="currentColor"/><circle cx="7" cy="17" r="2.3" fill="currentColor"/><circle cx="17" cy="17" r="2.3" fill="currentColor"/>';

  var KIND_LABEL = { comment: "Comment", dm: "DM", mention: "Mention" };

  function mount(container) {
    // Initial static shell — the feed and filters are rendered inside
    container.innerHTML =
      '<div class="view__head">' +
      '<h1 class="view__title">' + t("Unified Inbox") + '</h1>' +
      '<p class="view__sub">' + t("All messages from your connected platforms in one place.") + '</p>' +
      "</div>" +
      '<div class="inbox">' +
      '<div class="inbox__bar" role="toolbar" aria-label="Filter by platform"></div>' +
      '<div class="inbox__feed" style="display:flex;align-items:center;justify-content:center;min-height:200px">' +
      App.components.renderSkeletonInbox(5) +
      "</div>" +
      "</div>";

    var filtersEl = container.querySelector(".inbox__bar");
    var feedEl = container.querySelector(".inbox__feed");

    var items = [];
    var activeFilter = "all";

    // Per-item interaction state
    var states = [];

    function renderChips() {
      var chip = function (id, label, iconInner, bg) {
        var isActive = activeFilter === id;
        var iconStyle = bg ? ' style="background:' + bg + '"' : "";
        var iconClass = bg
          ? "filter-chip__icon"
          : "filter-chip__icon filter-chip__icon--all";
        return (
          '<button type="button" class="filter-chip' +
          (isActive ? " is-active" : "") +
          '" data-filter="' + id + '" aria-pressed="' + isActive + '">' +
          '<span class="' + iconClass + '"' + iconStyle + ">" + svg(iconInner, 13) + "</span>" +
          "<span>" + App.utils.escapeHtml(label) + "</span>" +
          "</button>"
        );
      };

      var platformChips = Object.keys(INBOX_PLATFORMS)
        .map(function (id) {
          var p = INBOX_PLATFORMS[id];
          return chip(id, p.label, p.mark, p.bg);
        })
        .join("");
      filtersEl.innerHTML = chip("all", t("All"), INBOX_ALL_MARK, null) + platformChips;
    }

    function renderFeed() {
      // Drop the transient loading-state inline style (display:flex centering set
      // on the shell) so populated items follow the stylesheet's vertical column
      // layout instead of laying out in a horizontally-overflowing flex row.
      feedEl.removeAttribute("style");
      var visible = states.filter(function (item) {
        return activeFilter === "all" || item.platform === activeFilter;
      });

      if (visible.length === 0) {
        feedEl.innerHTML = App.components.renderEmptyState({
          icon: '<path d="M3 7.5L12 3l9 4.5v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7.5Z" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linejoin="round"/><path d="M3 7.5l9 5.5 9-5.5" stroke="currentColor" stroke-width="1.6" fill="none" stroke-linejoin="round"/>',
          title: t("No messages match this filter."),
          desc: ""
        });
        return;
      }
      feedEl.innerHTML = visible.map(function (item, idx) {
        return App.components.renderFeedItem(item, idx, INBOX_PLATFORMS, KIND_LABEL);
      }).join("");
    }

    // Fetch data
    function loadInbox() {
      App.api
        .fetchInbox()
        .then(function (data) {
          items = data;
          states = items.map(function (item) {
            return Object.assign({}, item, { liked: false, archived: false });
          });
          renderChips();
          renderFeed();
        })
        .catch(function () {
          feedEl.removeAttribute("style");
          feedEl.innerHTML = '<div class="error-banner">' + t("Could not load messages.") + ' <button class="btn btn--ghost btn--sm" data-retry-inbox>' + t("Retry") + '</button></div>';
          var retryBtn = feedEl.querySelector("[data-retry-inbox]");
          if (retryBtn) retryBtn.addEventListener("click", loadInbox);
        });
    }

    loadInbox();

    /* ---- Poll for new messages ---- */
    var _pollTimer = null;
    var _lastMessageId = null;
    var _newCount = 0;

    function startPolling() {
      stopPolling();
      _pollTimer = setInterval(function () {
        App.api.fetchInbox().then(function (data) {
          if (!data || !data.length) return;
          // Count new messages
          var newMsgs = [];
          for (var i = 0; i < data.length; i++) {
            var exists = false;
            for (var j = 0; j < states.length; j++) {
              if (states[j].id === data[i].id) { exists = true; break; }
            }
            if (!exists) newMsgs.push(data[i]);
          }
          if (newMsgs.length > 0) {
            _newCount += newMsgs.length;
            // Add new messages to state
            states = newMsgs.concat(states);
            items = data;
            _showNewBanner(_newCount);
          }
        }).catch(function () { /* silent poll failure */ });
      }, 30000); // 30 seconds
    }

    function stopPolling() {
      if (_pollTimer) { clearInterval(_pollTimer); _pollTimer = null; }
    }

    function _showNewBanner(count) {
      var existing = feedEl.parentNode.querySelector("[data-new-msgs]");
      if (existing) existing.remove();

      var banner = document.createElement("div");
      banner.className = "inbox-new-banner";
      banner.setAttribute("data-new-msgs", "");
      banner.textContent = count + " " + t("new message") + (count !== 1 ? "s" : "");
      banner.setAttribute("role", "status");
      banner.addEventListener("click", function () {
        _newCount = 0;
        renderFeed();
        banner.remove();
        if (feedEl.parentNode) feedEl.parentNode.scrollTop = 0;
      });
      feedEl.parentNode.insertBefore(banner, feedEl);
    }

    startPolling();

    // Filter clicks
    filtersEl.addEventListener("click", function (event) {
      var chip = event.target.closest("[data-filter]");
      if (!chip) return;
      activeFilter = chip.dataset.filter;
      renderChips();
      renderFeed();
    });

    // Event delegation: feed action buttons (like, archive, reply)
    feedEl.addEventListener("click", function (e) {
      var actionBtn = e.target.closest("[data-feed-action]");
      if (!actionBtn) return;
      var type = actionBtn.dataset.feedAction;
      var article = actionBtn.closest("[data-feed-item-id]");
      if (!article) return;
      var msgId = article.dataset.feedItemId;
      // Find the item in states by ID
      var found = null;
      for (var si = 0; si < states.length; si++) {
        if (states[si].id === msgId) { found = states[si]; break; }
      }
      if (!found) return;

      if (type === "like") {
        found.liked = !found.liked;
        App.api.updateInboxItem(found.id, { liked: found.liked }).catch(function () {
          // Revert optimistic update on failure
          found.liked = !found.liked;
        });
      }
      if (type === "archive") {
        found.archived = !found.archived;
        App.api.updateInboxItem(found.id, { archived: found.archived }).catch(function () {
          // Revert optimistic update on failure
          found.archived = !found.archived;
        });
      }
      // Reply is no-op placeholder
      if (type !== "reply") renderFeed();
    });

    return null;
  }

  function unmount() {
    stopPolling();
  }

  return { mount: mount, unmount: unmount };
})();
