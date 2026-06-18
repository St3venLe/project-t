/* ===== Reactive State =====
 * Simple pub/sub state container. Views subscribe to paths
 * and re-render when data changes. No framework needed.
 */
"use strict";

window.App = window.App || {};

App.state = (function () {
  var data = {
    user: null,
    dashData: null,
    inboxItems: [],
    settings: null,
    loading: {},
    errors: {},
  };

  var listeners = {};

  /**
   * Get a value by dot-path.
   * @param {string} path — e.g. "user.name", "dashData"
   * @returns {*}
   */
  function get(path) {
    var keys = path.split(".");
    var val = data;
    for (var i = 0; i < keys.length; i++) {
      if (val == null) return undefined;
      val = val[keys[i]];
    }
    return val;
  }

  /**
   * Set a value by dot-path. Notifies subscribers.
   * @param {string} path
   * @param {*} value
   */
  function set(path, value) {
    var keys = path.split(".");
    var target = data;
    for (var i = 0; i < keys.length - 1; i++) {
      if (!target[keys[i]]) target[keys[i]] = {};
      target = target[keys[i]];
    }
    target[keys[keys.length - 1]] = value;

    // Notify listeners for this path and parent paths
    notify(path, value);
  }

  /**
   * Subscribe to changes on a path.
   * @param {string} path
   * @param {Function} fn — called with (newValue, oldValue)
   * @returns {Function} unsubscribe
   */
  function on(path, fn) {
    if (!listeners[path]) listeners[path] = [];
    listeners[path].push(fn);
    return function () {
      listeners[path] = listeners[path].filter(function (f) { return f !== fn; });
    };
  }

  /** @param {string} path @param {*} value */
  function notify(path, value) {
    // Notify exact path
    var exact = listeners[path];
    if (exact) {
      exact.forEach(function (fn) { fn(value); });
    }
    // Notify wildcard listeners
    var wild = listeners["*"];
    if (wild) {
      wild.forEach(function (fn) { fn(path, value); });
    }
  }

  /**
   * Set loading state for a key.
   * @param {string} key
   * @param {boolean} isLoading
   */
  function setLoading(key, isLoading) {
    var loading = Object.assign({}, data.loading);
    loading[key] = isLoading;
    set("loading", loading);
  }

  /**
   * Set error state for a key.
   * @param {string} key
   * @param {string|null} message
   */
  function setError(key, message) {
    var errors = Object.assign({}, data.errors);
    if (message) errors[key] = message;
    else delete errors[key];
    set("errors", errors);
  }

  /** @returns {boolean} */
  function isLoading(key) {
    return !!data.loading[key];
  }

  /** @returns {string|null} */
  function getError(key) {
    return data.errors[key] || null;
  }

  /** Reset all state. */
  function reset() {
    data = {
      user: null,
      dashData: null,
      inboxItems: [],
      settings: null,
      loading: {},
      errors: {},
    };
  }

  return {
    get: get,
    set: set,
    on: on,
    setLoading: setLoading,
    setError: setError,
    isLoading: isLoading,
    getError: getError,
    reset: reset,
  };
})();
