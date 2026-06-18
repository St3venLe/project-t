/* ===== Hash Router =====
 * URL-based routing (#/dashboard, #/inbox, etc.) with mount/unmount lifecycle.
 * Each view module exports mount(container) and unmount().
 */
"use strict";

window.App = window.App || {};

App.router = (function () {
  const routes = {};
  let currentView = null;
  let currentCleanup = null;

  /** Routes that don't require authentication */
  var PUBLIC_ROUTES = ["login", "register", "help"];

  /** @param {string} path @param {{ mount: Function, unmount?: Function }} handlers */
  function register(path, handlers) {
    routes[path] = handlers;
  }

  /**
   * Navigate to a view, updating the URL hash.
   * @param {string} path — e.g. "dashboard", "inbox"
   */
  function navigate(path) {
    window.location.hash = "#/" + path;
  }

  /** @returns {string} current route path (e.g. "dashboard") */
  function current() {
    const hash = window.location.hash.replace("#/", "") || "dashboard";
    return hash;
  }

  /**
   * Activate a route by name. Calls unmount on the previous view,
   * then mount on the new one inside the container element.
   * @param {string} name
   * @param {HTMLElement} container
   */
  async function activate(name, container) {
    // Skip transition if this is the initial load (no currentView)
    var isInitial = !currentView;

    // --- Exit animation on current content ---
    if (!isInitial && container.children.length > 0) {
      // Run cleanup first (event listeners, timers)
      if (currentCleanup && typeof currentCleanup === "function") {
        currentCleanup();
        currentCleanup = null;
      }

      // Add exit class for fade-out
      Array.from(container.children).forEach(function (child) {
        child.classList.add("view-exit");
      });

      // Wait for exit animation before clearing
      await new Promise(function (resolve) { setTimeout(resolve, 100); });
    }

    // --- Cleanup previous view (if not done above) ---
    if (currentCleanup && typeof currentCleanup === "function") {
      currentCleanup();
      currentCleanup = null;
    }

    // Clear container
    container.innerHTML = "";

    var handlers = routes[name];
    if (!handlers) {
      container.innerHTML = '<div class="empty-state"><p class="empty-state__desc">View "' + name + '" not found.</p></div>';
      return;
    }

    // Mount new view inside a wrapper for entrance animation
    var wrapper = document.createElement("div");
    wrapper.className = isInitial ? "" : "view-enter";
    container.appendChild(wrapper);

    try {
      var cleanup = await handlers.mount(wrapper);
      if (typeof cleanup === "function") {
        currentCleanup = cleanup;
      }
      currentView = name;
    } catch (err) {
      var msg = App.utils ? App.utils.escapeHtml(String(err.message)) : String(err.message);
      wrapper.innerHTML = '<div class="error-banner">Failed to load view: ' + msg + "</div>";
    }

    // Show/hide sidebar based on route visibility
    var isPublic = PUBLIC_ROUTES.indexOf(name) !== -1;
    var sidebar = document.querySelector("[data-sidebar]");
    var topbar = document.querySelector("[data-topbar]");
    var shell = document.querySelector(".app-shell");

    if (isPublic) {
      if (sidebar) sidebar.style.display = "none";
      if (topbar) topbar.style.display = "none";
      if (shell) shell.classList.remove("app-shell");
    } else {
      if (sidebar) sidebar.style.display = "";
      if (topbar) topbar.style.display = "";
      if (shell) shell.classList.add("app-shell");
    }

    // Update sidebar nav active state
    document.querySelectorAll(".nav__item[data-view]").forEach(function (item) {
      item.classList.toggle("is-active", item.dataset.view === name);
    });

    // Scroll to top
    var content = document.querySelector("[data-content]");
    if (content) content.scrollTop = 0;
  }

  /**
   * Start the router: listen for hash changes and activate the matching view.
   * @param {HTMLElement} container
   */
  function start(container) {
    var hashChange = function () {
      activate(current(), container);
    };

    window.addEventListener("hashchange", hashChange);

    // Initial activation
    if (window.location.hash) {
      hashChange();
    } else {
      // Default to dashboard
      navigate("dashboard");
    }

    return function stop() {
      window.removeEventListener("hashchange", hashChange);
    };
  }

  return {
    register: register,
    navigate: navigate,
    current: current,
    activate: activate,
    start: start,
  };
})();
