/* ===== Accounts View =====
 * Link social apps, review connection status, and surface enabled features.
 */
"use strict";

window.App = window.App || {};
App.views = App.views || {};

App.views.accounts = (function () {
  var svg = App.utils.svg;
  var esc = App.utils.escapeHtml;
  var t = App.i18n ? App.i18n.t.bind(App.i18n) : function (k) { return k; };

  var PLATFORM_META = {
    facebook: {
      label: "Facebook",
      tone: "#1877f2",
      mark: '<path fill="#fff" d="M15 8.2h-2.1c-.6 0-.9.3-.9 1v1.6h3l-.4 3H12V22H8.8v-8.2H6.2v-3h2.6V8.6C8.8 6 10.4 4 13 4c1.2 0 2.2.1 2.5.1v2.9Z"/>',
    },
    instagram: {
      label: "Instagram",
      tone: "linear-gradient(45deg, #f9ce34, #ee2a7b 50%, #6228d7)",
      mark: '<rect x="3" y="3" width="18" height="18" rx="5" stroke="#fff" stroke-width="2"/><circle cx="12" cy="12" r="4" stroke="#fff" stroke-width="2"/><circle cx="17.5" cy="6.5" r="1.3" fill="#fff"/>',
    },
    tiktok: {
      label: "TikTok",
      tone: "#111",
      mark: '<path fill="#fff" d="M16.5 2c.3 2.1 1.6 3.8 3.5 4.2v2.6c-1.3.1-2.5-.2-3.6-.8v5.7c0 3.3-2.5 5.6-5.6 5.6-2.9 0-5.3-2.1-5.3-5 0-3 2.4-5 5.2-5 .3 0 .6 0 .9.1v2.8c-.3-.1-.6-.2-.9-.2-1.2 0-2.2.9-2.2 2.3 0 1.3 1 2.2 2.2 2.2 1.3 0 2.4-1 2.4-2.6V2h3.4Z"/>',
    },
    x: {
      label: "X / Twitter",
      tone: "#111",
      mark: '<path fill="#fff" d="M18.2 2h3.3l-7.2 8.3L23 22h-6.6l-5.2-6.8L5.3 22H2l7.7-8.8L1.7 2h6.8l4.7 6.2L18.2 2Zm-1.2 18h1.8L7.1 3.9H5.2L17 20Z"/>',
    },
    linkedin: {
      label: "LinkedIn",
      tone: "#0a66c2",
      mark: '<path fill="#fff" d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5ZM3 9h4v12H3V9Zm6 0h3.8v1.7h.05c.53-1 1.83-2.05 3.76-2.05 4 0 4.74 2.64 4.74 6.07V21h-4v-5.4c0-1.29-.02-2.95-1.8-2.95-1.8 0-2.07 1.4-2.07 2.85V21H9V9Z"/>',
    },
    youtube: {
      label: "YouTube",
      tone: "#ff0033",
      mark: '<path fill="#fff" d="M21.6 7.2s-.2-1.5-.8-2.1c-.8-.8-1.7-.8-2.1-.9C15.8 4 12 4 12 4s-3.8 0-6.7.2c-.4.1-1.3.1-2.1.9-.6.6-.8 2.1-.8 2.1S2.2 9 2.2 10.8v1.7c0 1.8.2 3.6.2 3.6s.2 1.5.8 2.1c.8.8 1.8.8 2.3.9 1.7.2 6.5.2 6.5.2s3.8 0 6.7-.2c.4-.1 1.3-.1 2.1-.9.6-.6.8-2.1.8-2.1s.2-1.8.2-3.6v-1.7c0-1.8-.2-3.6-.2-3.6ZM10.1 14.5v-6l5.5 3-5.5 3Z"/>',
    },
  };

  function mount(container) {
    container.innerHTML =
      '<div class="view__head accounts-hero">' +
      '<div>' +
      '<h1 class="view__title">' + t("Apps & accounts") + '</h1>' +
      '<p class="view__sub">' + t("Link social accounts, then use AI tools across the composer, inbox, calendar, and shorts workflow.") + '</p>' +
      '</div>' +
      '<button class="btn btn--accent" type="button" data-back-composer>' +
      svg('<path d="M4 20h4l10-10-4-4L4 16v4ZM14 6l4 4" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>', 17) +
      t("Open Composer") + '</button>' +
      '</div>' +
      '<div class="accounts-page">' +
      '<section class="accounts-panel">' +
      '<div class="accounts-panel__head">' +
      '<h2>' + t("Link account") + '</h2>' +
      '<p data-account-summary>' + t("Checking connected apps…") + '</p>' +
      '</div>' +
      '<div class="accounts-grid" data-account-grid>' + loadingCards() + '</div>' +
      '<p class="accounts-status" data-account-status aria-live="polite"></p>' +
      '</section>' +
      '<aside class="features-panel">' +
      '<div class="features-panel__head">' +
      '<h2>' + t("Apps & features") + '</h2>' +
      '<p>' + t("What becomes available once accounts are connected.") + '</p>' +
      '</div>' +
      feature("Unified publishing", "Post once, tailor captions per app, and send it to every linked channel.", '<path d="M5 12l14-7-7 14-2-5-5-2Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>') +
      feature("AI inbox triage", "Merge comments, DMs, and mentions into one response queue.", '<path d="M3 13h4l2 3h6l2-3h4M3 13l3-8h12l3 8M3 13v5a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-5" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>') +
      feature("Shorts handoff", "Send generated clips and captions straight into Composer.", '<rect x="5" y="3" width="14" height="18" rx="3" stroke="currentColor" stroke-width="1.7"/><path d="M10 8.5v7l5-3.5-5-3.5Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>') +
      feature("Calendar sync", "Schedule posts with channel status visible before publishing.", '<rect x="4" y="5" width="16" height="15" rx="2.5" stroke="currentColor" stroke-width="1.7"/><path d="M8 3v4m8-4v4M4 10h16" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>') +
      '</aside>' +
      '</div>';

    var grid = container.querySelector("[data-account-grid]");
    var summary = container.querySelector("[data-account-summary]");
    var status = container.querySelector("[data-account-status]");
    var accounts = [];

    container.querySelector("[data-back-composer]").addEventListener("click", function () {
      App.router.navigate("composer");
    });

    function flash(message, kind) {
      status.textContent = message;
      status.dataset.kind = kind || "info";
      window.setTimeout(function () {
        status.textContent = "";
        status.removeAttribute("data-kind");
      }, 3200);
    }

    function render() {
      var connected = accounts.filter(function (a) { return a.connected; }).length;
      summary.textContent = connected + " / " + accounts.length + " " + t("apps connected");
      grid.innerHTML = accounts.map(accountCard).join("");
    }

    App.api.fetchPlatforms().then(function (rows) {
      accounts = rows;
      render();
    }).catch(function () {
      grid.innerHTML = '<div class="empty-state"><p class="empty-state__desc">' + t("Could not load connected accounts.") + '</p></div>';
      summary.textContent = t("Connection status unavailable");
    });

    grid.addEventListener("click", function (e) {
      var connect = e.target.closest("[data-connect-platform]");
      var disconnect = e.target.closest("[data-disconnect-platform]");
      if (!connect && !disconnect) return;

      if (connect) {
        var platform = connect.dataset.connectPlatform;
        setBusy(connect, true);
        App.api.connectPlatform(platform).then(function (payload) {
          if (payload && payload.url && payload.url !== "#/accounts" && !payload.fallback) {
            window.location.href = payload.url;
          } else {
            flash(t("OAuth setup is not configured for this workspace yet."), "info");
          }
        }).catch(function () {
          flash(t("Could not start account linking."), "error");
        }).then(function () {
          setBusy(connect, false);
        });
      }

      if (disconnect) {
        var id = disconnect.dataset.disconnectPlatform;
        setBusy(disconnect, true);
        App.api.disconnectPlatform(id).then(function () {
          accounts = accounts.map(function (acct) {
            if (acct.platform !== id) return acct;
            return Object.assign({}, acct, { connected: false, accountName: null });
          });
          render();
          flash(t("Account disconnected."), "success");
        }).catch(function () {
          flash(t("Could not disconnect account."), "error");
        }).then(function () {
          setBusy(disconnect, false);
        });
      }
    });

    return null;
  }

  function accountCard(account) {
    var meta = PLATFORM_META[account.platform] || { label: account.name, tone: "var(--accent)", mark: '<circle cx="12" cy="12" r="8" fill="#fff"/>' };
    var isOn = !!account.connected;
    var available = account.available !== false;
    var statusText = isOn ? t("Connected") : available ? t("Not connected") : t("Coming soon");
    var action = isOn
      ? '<button class="btn btn--outline btn--sm" type="button" data-disconnect-platform="' + esc(account.platform) + '">' + t("Disconnect") + '</button>'
      : available
        ? '<button class="btn btn--accent btn--sm" type="button" data-connect-platform="' + esc(account.platform) + '">' + t("Connect") + '</button>'
        : '<button class="btn btn--secondary btn--sm" type="button" disabled>' + t("Coming soon") + '</button>';

    return (
      '<article class="account-card' + (isOn ? ' is-connected' : '') + '">' +
      '<div class="account-card__top">' +
      '<span class="account-card__icon" style="background:' + meta.tone + '">' + svg(meta.mark, 20) + '</span>' +
      '<span class="account-card__meta">' +
      '<strong>' + esc(account.name || meta.label) + '</strong>' +
      '<span>' + esc(account.accountName || statusText) + '</span>' +
      '</span>' +
      '</div>' +
      '<div class="account-card__foot">' +
      '<span class="account-card__status' + (isOn ? ' is-on' : '') + '">' + statusText + '</span>' +
      action +
      '</div>' +
      '</article>'
    );
  }

  function feature(title, body, icon) {
    return (
      '<article class="feature-row">' +
      '<span class="feature-row__icon" aria-hidden="true">' + svg(icon, 18) + '</span>' +
      '<span>' +
      '<strong>' + esc(t(title)) + '</strong>' +
      '<small>' + esc(t(body)) + '</small>' +
      '</span>' +
      '</article>'
    );
  }

  function loadingCards() {
    var out = "";
    for (var i = 0; i < 6; i++) {
      out += '<div class="account-card account-card--loading"><div class="skeleton"></div><div class="skeleton"></div></div>';
    }
    return out;
  }

  function setBusy(btn, busy) {
    if (!btn) return;
    if (busy) {
      btn.dataset.label = btn.textContent;
      btn.disabled = true;
      btn.textContent = t("Working…");
    } else {
      btn.disabled = false;
      btn.textContent = btn.dataset.label || btn.textContent;
      delete btn.dataset.label;
    }
  }

  return { mount: mount };
})();
