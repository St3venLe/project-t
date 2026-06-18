/* ===== Register View =====
 * Name, email, password, confirm password.
 * On success logs in and redirects to dashboard.
 */
"use strict";

window.App = window.App || {};
App.views = App.views || {};

App.views.register = (function () {
  var t = App.i18n ? App.i18n.t.bind(App.i18n) : function (k) { return k; };

  function mount(container) {
    container.innerHTML = _render();
    _bindEvents(container);
  }

  function unmount() {}

  /* ---- Render ---- */
  function _render() {
    return (
      '<div class="auth-shell">' +
      '<div class="auth-card">' +
      // Brand
      '<div class="auth-card__brand">' +
      '<div class="auth-card__logo">T</div>' +
      '<h1 class="auth-card__title">' + t("Create your account") + "</h1>" +
      '<p class="auth-card__sub">' + t("Start managing your social media in minutes.") + "</p>" +
      "</div>" +
      // Error banner (hidden)
      '<div class="auth-error" data-auth-error style="display:none"></div>' +
      // Form
      '<form class="auth-form" data-auth-form>' +
      // Name
      '<div class="field">' +
      '<label class="field__label" for="reg-name">' + t("Full Name") + "</label>" +
      '<input class="field__input" type="text" id="reg-name" name="name" autocomplete="name" required placeholder="Ava Lin">' +
      '<p class="field__error" data-error-name style="display:none"></p>' +
      "</div>" +
      // Email
      '<div class="field">' +
      '<label class="field__label" for="reg-email">' + t("Email") + "</label>" +
      '<input class="field__input" type="email" id="reg-email" name="email" autocomplete="email" required placeholder="you@example.com">' +
      '<p class="field__error" data-error-email style="display:none"></p>' +
      "</div>" +
      // Password
      '<div class="field">' +
      '<label class="field__label" for="reg-password">' + t("Password") + "</label>" +
      '<input class="field__input" type="password" id="reg-password" name="password" autocomplete="new-password" required placeholder="&bull;&bull;&bull;&bull;&bull;&bull;&bull;&bull;">' +
      '<div class="pw-strength" data-pw-strength>' +
      '<span class="pw-strength__bar"></span><span class="pw-strength__bar"></span><span class="pw-strength__bar"></span><span class="pw-strength__bar"></span>' +
      "</div>" +
      '<p class="field__error" data-error-password style="display:none"></p>' +
      "</div>" +
      // Confirm password
      '<div class="field">' +
      '<label class="field__label" for="reg-confirm">' + t("Confirm Password") + "</label>" +
      '<input class="field__input" type="password" id="reg-confirm" name="confirm_password" autocomplete="new-password" required placeholder="&bull;&bull;&bull;&bull;&bull;&bull;&bull;&bull;">' +
      '<p class="field__error" data-error-confirm style="display:none"></p>' +
      "</div>" +
      // Submit
      '<button type="submit" class="auth-submit" data-auth-submit>' +
      '<span data-submit-text>' + t("Create Account") + "</span>" +
      '<span data-submit-spinner style="display:none">' + t("Creating account…") + "</span>" +
      "</button>" +
      "</form>" +
      // Footer
      '<div class="auth-footer">' +
      t("Already have an account?") + ' <a href="#/login">' + t("Sign in") + "</a>" +
      "</div>" +
      "</div>" +
      "</div>"
    );
  }

  /* ---- Events ---- */
  function _bindEvents(container) {
    var form = container.querySelector("[data-auth-form]");
    var errorEl = container.querySelector("[data-auth-error]");
    var submitBtn = container.querySelector("[data-auth-submit]");
    var submitText = container.querySelector("[data-submit-text]");
    var submitSpinner = container.querySelector("[data-submit-spinner]");
    var passwordInput = container.querySelector("#reg-password");

    // Live password strength indicator
    if (passwordInput) {
      passwordInput.addEventListener("input", function () {
        _updatePasswordStrength(container, passwordInput.value);
      });
    }

    form.addEventListener("submit", function (e) {
      e.preventDefault();

      // Reset
      errorEl.style.display = "none";
      _clearFieldErrors(container);

      var name = container.querySelector("#reg-name").value.trim();
      var email = container.querySelector("#reg-email").value.trim();
      var password = passwordInput.value;
      var confirm = container.querySelector("#reg-confirm").value;

      // Validate
      if (!name) { _showFieldError(container, "name", t("Name is required")); return; }
      if (!email) { _showFieldError(container, "email", t("Email is required")); return; }
      if (password.length < 6) { _showFieldError(container, "password", t("Password must be at least 6 characters")); return; }
      if (password !== confirm) { _showFieldError(container, "confirm", t("Passwords do not match")); return; }

      // Loading
      _setLoading(submitBtn, submitText, submitSpinner, true);

      App.api.register(name, email, password, confirm).then(function (result) {
        _setLoading(submitBtn, submitText, submitSpinner, false);

        if (result.success) {
          App.notify.success(t("Account created! Welcome to Project T."));
          App.router.navigate("/dashboard");
        } else {
          _showError(errorEl, result.error || t("Registration failed. Please try again."));
        }
      }).catch(function () {
        _setLoading(submitBtn, submitText, submitSpinner, false);
        _showError(errorEl, t("Network error — is the backend running?"));
      });
    });
  }

  /* ---- Helpers ---- */
  function _setLoading(btn, text, spinner, isLoading) {
    btn.disabled = isLoading;
    btn.classList.toggle("auth-submit--loading", isLoading);
    text.style.display = isLoading ? "none" : "";
    spinner.style.display = isLoading ? "" : "none";
  }

  function _showError(el, msg) {
    el.textContent = msg;
    el.style.display = "";
  }

  function _showFieldError(container, field, msg) {
    var el = container.querySelector("[data-error-" + field + "]");
    if (el) { el.textContent = msg; el.style.display = ""; }
    var input = container.querySelector("#reg-" + field);
    if (input) input.classList.add("is-error");
  }

  function _clearFieldErrors(container) {
    container.querySelectorAll(".field__error").forEach(function (el) { el.style.display = "none"; });
    container.querySelectorAll(".field__input.is-error").forEach(function (el) { el.classList.remove("is-error"); });
  }

  function _updatePasswordStrength(container, pw) {
    var bars = container.querySelectorAll(".pw-strength__bar");
    if (!bars.length) return;

    // Simple strength: length-based
    var score = 0;
    if (pw.length >= 6) score = 1;
    if (pw.length >= 8) score = 2;
    if (pw.length >= 10 && /[A-Z]/.test(pw) && /[0-9]/.test(pw)) score = 3;
    if (pw.length >= 12 && /[A-Z]/.test(pw) && /[0-9]/.test(pw) && /[^A-Za-z0-9]/.test(pw)) score = 4;

    bars.forEach(function (bar, i) {
      bar.className = "pw-strength__bar";
      if (i < score) {
        if (score <= 1) bar.classList.add("pw-strength__bar--weak");
        else if (score <= 2) bar.classList.add("pw-strength__bar--medium");
        else bar.classList.add("pw-strength__bar--strong");
      }
    });
  }

  return { mount: mount, unmount: unmount };
})();
