/* ===== Settings View =====
 * Workspace name and timezone management.
 * Loads from API on mount, saves on submit.
 */
"use strict";

var t = App.i18n ? App.i18n.t.bind(App.i18n) : function(k) { return k; };

window.App = window.App || {};
App.views = App.views || {};

App.views.settings = (function () {
  function mount(container) {
    container.innerHTML =
      '<div class="view__head">' +
      '<h1 class="view__title">' + t("Workspace Settings") + '</h1>' +
      '<p class="view__sub">' + t("Manage your workspace and account preferences.") + '</p>' +
      "</div>" +
      '<article class="card panel">' +
      '<label class="field">' +
      '<span class="field__label">' + t("Workspace name") + '</span>' +
      '<div class="skeleton" data-sk-setting-name style="height:42px;width:100%;border-radius:12px"></div>' +
      '<input class="field__input" type="text" data-setting-name value="" hidden />' +
      "</label>" +
      '<label class="field">' +
      '<span class="field__label">' + t("Timezone") + '</span>' +
      '<div class="skeleton" data-sk-setting-tz style="height:42px;width:100%;border-radius:12px"></div>' +
      '<input class="field__input" type="text" data-setting-tz value="" hidden />' +
      "</label>" +
      '<label class="field">' +
      '<span class="field__label">' + t("Language") + '</span>' +
      '<select class="field__input" data-setting-lang>' +
      '<option value="en">' + t("English") + '</option>' +
      '<option value="vi">' + t("Tiếng Việt") + '</option>' +
      "</select>" +
      "</label>" +
      '<div class="composer__actions">' +
      '<button class="btn btn--accent" type="button" data-save-settings disabled>' + t("Save") + '</button>' +
      "</div>" +
      "</article>";

    var nameInput = container.querySelector("[data-setting-name]");
    var tzInput = container.querySelector("[data-setting-tz]");
    var langSelect = container.querySelector("[data-setting-lang]");
    var saveBtn = container.querySelector("[data-save-settings]");
    var skName = container.querySelector("[data-sk-setting-name]");
    var skTz = container.querySelector("[data-sk-setting-tz]");

    // Load settings
    App.api.fetchSettings().then(function (settings) {
      nameInput.value = settings.workspaceName;
      nameInput.hidden = false;
      tzInput.value = settings.timezone;
      tzInput.hidden = false;
      if (langSelect && settings.language) langSelect.value = settings.language;
      saveBtn.disabled = false;
      if (skName) skName.hidden = true;
      if (skTz) skTz.hidden = true;
    }).catch(function () {
      nameInput.hidden = false;
      tzInput.hidden = false;
      saveBtn.disabled = false;
      if (skName) skName.hidden = true;
      if (skTz) skTz.hidden = true;
      var flash = document.createElement("p");
      flash.className = "flash flash--error";
      flash.textContent = "Failed to load settings";
      flash.style.marginTop = "12px";
      var panel = container.querySelector(".panel");
      panel.appendChild(flash);
      window.setTimeout(function () {
        if (flash.parentNode) flash.parentNode.removeChild(flash);
      }, 3000);
    });

    // Save
    saveBtn.addEventListener("click", function () {
      App.api
        .saveSettings({
          workspaceName: nameInput.value,
          timezone: tzInput.value,
          language: langSelect ? langSelect.value : undefined,
        })
        .then(function () {
          // Update workspace switcher display
          var wsName = document.querySelector("[data-workspace-name]");
          if (wsName) wsName.textContent = nameInput.value;

          // Reload if language changed
          if (langSelect && langSelect.value !== App.i18n.current) {
            App.i18n.setLanguage(langSelect.value);
            return;
          }

          // Flash feedback
          var flash = document.createElement("p");
          flash.className = "flash flash--success";
          flash.textContent = "✓ " + t("Settings saved.");
          flash.style.marginTop = "12px";
          var panel = container.querySelector(".panel");
          panel.appendChild(flash);
          window.setTimeout(function () {
            if (flash.parentNode) flash.parentNode.removeChild(flash);
          }, 2000);
        })
        .catch(function () {
          var flash = document.createElement("p");
          flash.className = "flash flash--error";
          flash.textContent = t("Could not save settings.");
          flash.style.marginTop = "12px";
          var panel = container.querySelector(".panel");
          panel.appendChild(flash);
          window.setTimeout(function () {
            if (flash.parentNode) flash.parentNode.removeChild(flash);
          }, 3000);
        });
    });

    return null;
  }

  return { mount: mount };
})();
