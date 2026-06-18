/* ===== Login View =====
 * Email + password form, social login buttons (placeholder),
 * forgot password link, tab to switch to register.
 */
"use strict";

window.App = window.App || {};
App.views = App.views || {};

App.views.login = (function () {
  var t = App.i18n ? App.i18n.t.bind(App.i18n) : function (k) { return k; };

  function mount(container) {
    container.innerHTML = _render();
    _bindEvents(container);
  }

  function unmount() {
    // No timers to clear
  }

  /* ---- Render ---- */
  function _render() {
    return (
      '<div class="auth-shell">' +
      '<div class="auth-card">' +
      // Brand
      '<div class="auth-card__brand">' +
      '<div class="auth-card__logo">T</div>' +
      '<h1 class="auth-card__title">Project T</h1>' +
      '<p class="auth-card__sub">' + t("Social media, simplified.") + "</p>" +
      "</div>" +
      // Error banner (hidden)
      '<div class="auth-error" data-auth-error style="display:none"></div>' +
      // Form
      '<form class="auth-form" data-auth-form>' +
      '<div class="field">' +
      '<label class="field__label" for="login-email">' + t("Email") + "</label>" +
      '<input class="field__input" type="email" id="login-email" name="email" autocomplete="email" required placeholder="ava@acme.studio">' +
      '<p class="field__error" data-error-email style="display:none"></p>' +
      "</div>" +
      '<div class="field">' +
      '<label class="field__label" for="login-password">' + t("Password") + "</label>" +
      '<input class="field__input" type="password" id="login-password" name="password" autocomplete="current-password" required placeholder="&bull;&bull;&bull;&bull;&bull;&bull;&bull;&bull;">' +
      '<p class="field__error" data-error-password style="display:none"></p>' +
      "</div>" +
      '<button type="submit" class="auth-submit" data-auth-submit>' +
      '<span data-submit-text>' + t("Sign In") + "</span>" +
      '<span data-submit-spinner style="display:none">' + t("Signing in…") + "</span>" +
      "</button>" +
      "</form>" +
      // Divider
      '<div class="auth-divider"><span>' + t("or continue with") + "</span></div>" +
      // Social login (placeholder)
      '<div class="auth-social">' +
      '<button type="button" class="auth-social__btn" data-social="google" disabled>' +
      App.utils.svg('<path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" fill="#4285F4"/><path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/><path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/><path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>', 20) +
      t("Continue with Google") +
      "</button>" +
      "</div>" +
      // Footer
      '<div class="auth-footer">' +
      t("Don't have an account?") + ' <a href="#/register">' + t("Create one") + "</a>" +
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
    var emailInput = container.querySelector("#login-email");
    var passwordInput = container.querySelector("#login-password");

    form.addEventListener("submit", function (e) {
      e.preventDefault();

      // Clear errors
      errorEl.style.display = "none";
      _clearFieldErrors(container);

      // Validate
      var email = emailInput.value.trim();
      var password = passwordInput.value;

      if (!email) {
        _showFieldError(container, "email", t("Email is required"));
        emailInput.focus();
        return;
      }
      if (!password) {
        _showFieldError(container, "password", t("Password is required"));
        passwordInput.focus();
        return;
      }

      // Loading state
      _setLoading(submitBtn, submitText, submitSpinner, true);

      // Login
      App.api.login(email, password).then(function (result) {
        _setLoading(submitBtn, submitText, submitSpinner, false);

        if (result.success) {
          App.notify.success(t("Welcome back!"));
          App.router.navigate("/dashboard");
        } else {
          _showError(errorEl, result.error || t("Invalid email or password"));
        }
      }).catch(function () {
        _setLoading(submitBtn, submitText, submitSpinner, false);
        _showError(errorEl, t("Network error — is the backend running?"));
      });
    });
  }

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
    var input = container.querySelector("#login-" + field);
    if (input) input.classList.add("is-error");
  }

  function _clearFieldErrors(container) {
    container.querySelectorAll(".field__error").forEach(function (el) {
      el.style.display = "none";
    });
    container.querySelectorAll(".field__input.is-error").forEach(function (el) {
      el.classList.remove("is-error");
    });
  }

  return { mount: mount, unmount: unmount };
})();
