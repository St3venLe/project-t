/* ===== Project T — App Bootstrap =====
 * Initializes the router, state, and global UI (sidebar, topbar).
 * Each view module is loaded via a separate <script> tag and
 * registers itself with App.router before App.router.start() runs.
 */
"use strict";

(function () {
  // Ensure namespace
  window.App = window.App || {};

  document.addEventListener("DOMContentLoaded", function () {
    var appShell = document.querySelector("[data-app-shell]");
    var sidebar = document.querySelector("[data-sidebar]");
    var backdrop = document.querySelector("[data-backdrop]");
    var menuToggle = document.querySelector("[data-menu-toggle]");
    var collapseBtn = document.querySelector("[data-sidebar-collapse]");
    var content = document.querySelector("[data-content]");
    var navItems = Array.from(document.querySelectorAll(".nav__item[data-view]"));

    var MOBILE_QUERY = window.matchMedia("(max-width: 860px)");
    var SIDEBAR_KEY = "project-t-sidebar-collapsed";

    /* ---- Mobile sidebar ---- */
    function openSidebar() {
      sidebar.classList.add("is-open");
      backdrop.hidden = false;
    }
    function closeSidebar() {
      sidebar.classList.remove("is-open");
      backdrop.hidden = true;
    }

    if (menuToggle) {
      menuToggle.addEventListener("click", function () {
        if (sidebar.classList.contains("is-open")) closeSidebar();
        else openSidebar();
      });
    }
    if (backdrop) backdrop.addEventListener("click", closeSidebar);

    MOBILE_QUERY.addEventListener("change", function (e) {
      if (!e.matches) closeSidebar();
    });

    /* ---- Sidebar collapse (desktop) ---- */
    var sidebarCollapsed =
      localStorage.getItem(SIDEBAR_KEY) === "true";

    function applyCollapsed() {
      if (sidebarCollapsed) {
        appShell.setAttribute("data-sidebar-collapsed", "");
      } else {
        appShell.removeAttribute("data-sidebar-collapsed");
      }
    }
    applyCollapsed();

    if (collapseBtn) {
      collapseBtn.addEventListener("click", function () {
        sidebarCollapsed = !sidebarCollapsed;
        localStorage.setItem(SIDEBAR_KEY, String(sidebarCollapsed));
        applyCollapsed();
      });
    }

    /* ---- Sidebar nav clicks → router.navigate ---- */
    navItems.forEach(function (item) {
      item.addEventListener("click", function () {
        var view = item.dataset.view;
        App.router.navigate(view);
        if (MOBILE_QUERY.matches) closeSidebar();
      });
    });

    /* ---- "Create post" buttons → Composer ---- */
    Array.from(
      document.querySelectorAll("[data-create-post], [data-create-draft]")
    ).forEach(function (trigger) {
      trigger.addEventListener("click", function () {
        App.router.navigate("composer");
        if (MOBILE_QUERY.matches) closeSidebar();
      });
    });

    /* ---- Workspace switcher ---- */
    var wsToggle = document.querySelector("[data-workspace-toggle]");
    var wsMenu = document.querySelector("[data-workspace-menu]");
    var wsName = document.querySelector("[data-workspace-name]");
    var wsOptions = Array.from(
      document.querySelectorAll("[data-workspace-option]")
    );

    function closeWsMenu() {
      wsMenu.hidden = true;
      wsToggle.setAttribute("aria-expanded", "false");
    }
    function openWsMenu() {
      wsMenu.hidden = false;
      wsToggle.setAttribute("aria-expanded", "true");
    }

    if (wsToggle && wsMenu) {
      wsToggle.addEventListener("click", function (e) {
        e.stopPropagation();
        if (wsMenu.hidden) openWsMenu();
        else closeWsMenu();
      });
      wsOptions.forEach(function (opt) {
        opt.addEventListener("click", function () {
          wsOptions.forEach(function (o) {
            o.classList.remove("is-selected");
          });
          opt.classList.add("is-selected");
          wsName.textContent = opt.textContent;
          closeWsMenu();
        });
      });
      document.addEventListener("click", function (e) {
        if (!wsMenu.hidden && !e.target.closest("[data-workspace]")) {
          closeWsMenu();
        }
      });
    }

    /* ---- User dropdown ---- */
    var userMenu = document.querySelector("[data-user-menu]");
    var userToggle = document.querySelector("[data-user-toggle]");
    var userDropdown = document.querySelector("[data-user-dropdown]");

    if (userToggle && userDropdown) {
      userToggle.addEventListener("click", function (e) {
        e.stopPropagation();
        var isOpen = !userDropdown.hidden;
        userDropdown.hidden = isOpen;
        userToggle.setAttribute("aria-expanded", String(!isOpen));
      });
      document.addEventListener("click", function (e) {
        if (
          !userDropdown.hidden &&
          !e.target.closest("[data-user-menu]")
        ) {
          userDropdown.hidden = true;
          userToggle.setAttribute("aria-expanded", "false");
        }
      });
    }

    /* ---- Notification bell ---- */
    var notifToggle = document.querySelector("[data-notification-toggle]");
    if (notifToggle) {
      notifToggle.addEventListener("click", function () {
        // Placeholder — will be connected to notification panel in Phase 5
        notifToggle.classList.toggle("is-active");
      });
    }

    /* ---- Theme toggle ---- */
    var themeToggle = document.querySelector("[data-theme-toggle]");
    if (themeToggle) {
      themeToggle.addEventListener("click", function () {
        document.documentElement.classList.toggle("dark");
        localStorage.setItem(
          "project-t-theme",
          document.documentElement.classList.contains("dark") ? "dark" : "light"
        );
        userDropdown.hidden = true;
      });
      // Restore saved theme
      if (localStorage.getItem("project-t-theme") === "dark") {
        document.documentElement.classList.add("dark");
      }
    }

    /* ---- Search ---- */
    var searchInput = document.querySelector("[data-search-input]");
    if (searchInput) {
      searchInput.addEventListener("keydown", function (e) {
        if (e.key === "Escape") {
          searchInput.value = "";
          searchInput.blur();
        }
      });
      // ⌘K / Ctrl+K to focus search
      document.addEventListener("keydown", function (e) {
        if ((e.metaKey || e.ctrlKey) && e.key === "k") {
          e.preventDefault();
          searchInput.focus();
        }
      });
      // Ctrl+B to toggle sidebar
      document.addEventListener("keydown", function (e) {
        if ((e.metaKey || e.ctrlKey) && e.key === "b") {
          e.preventDefault();
          if (collapseBtn) collapseBtn.click();
        }
      });
    }

    /* ---- Global keyboard shortcuts ---- */
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        closeWsMenu();
        if (userDropdown && !userDropdown.hidden) {
          userDropdown.hidden = true;
          userToggle.setAttribute("aria-expanded", "false");
        }
        if (MOBILE_QUERY.matches) closeSidebar();
      }
    });

    /* ---- Register view routes ---- */
    if (App.views.login) {
      App.router.register("login", { mount: App.views.login.mount });
    }
    if (App.views.register) {
      App.router.register("register", { mount: App.views.register.mount });
    }
    App.router.register("dashboard", {
      mount: App.views.dashboard.mount,
    });
    App.router.register("inbox", { mount: App.views.inbox.mount });
    App.router.register("composer", { mount: App.views.composer.mount });
    App.router.register("calendar", { mount: App.views.calendar.mount });
    App.router.register("shorts", { mount: App.views.shorts.mount });
    App.router.register("library", { mount: App.views.library.mount });
    App.router.register("accounts", { mount: App.views.accounts.mount });
    App.router.register("settings", { mount: App.views.settings.mount });
    App.router.register("help", {
      mount: function (container) {
        container.innerHTML =
          '<div class="view__head">' +
          '<h1 class="view__title">Trợ giúp &amp; hỗ trợ</h1>' +
          '<p class="view__sub">Hướng dẫn, phím tắt, và cách liên hệ với chúng tôi.</p>' +
          "</div>" +
          '<article class="card panel">' +
          '<ul class="list">' +
          '<li class="list__row"><span class="list__main">Hướng dẫn bắt đầu</span></li>' +
          '<li class="list__row"><span class="list__main">Phím tắt</span></li>' +
          '<li class="list__row"><span class="list__main">Liên hệ hỗ trợ</span></li>' +
          "</ul>" +
          "</article>";
        return null;
      },
    });

    /* ---- Start the router ---- */
    if (content) {
      App.router.start(content);
    }
  });
})();
