# Extracted from loop-engine/tester.py — the deterministic acceptance gate.
# Origin: this was the orchestrator's objective signal (orchestrator._capture /
# _global_verdict). Reinterpreted here as standalone tooling the pt-builder /
# pt-verifier agents call directly; the surrounding Python orchestrator is gone.
# Controls: per-element horizontal overflow + console/page errors + failed (>=400)
# network responses (capture) and API endpoint health (functional_test).
"""Deterministic capture via the Playwright Python library.

This is the *validator's* objective signal: full-page screenshots at desktop +
mobile viewports plus structured console errors, page errors, and failed
(>=400) network responses. The interactive, agent-driven half lives in
`browser.py` (`@playwright/cli`).

Paths
-----
Beyond the root URL, the capture can visit specific pages (``paths=``) and can
auto-discover internal links from each visited page (``discover=True``).
Screenshots are named ``{viewport}_{path-slug}.png`` (the root ``/`` keeps the
backward-compatible ``{viewport}.png`` name).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

DISCOVER_JS = """() => {
    const links = new Set();
    document.querySelectorAll('a[href]').forEach(a => {
        const href = a.getAttribute('href');
        if (!href) return;
        // Skip external, anchor, javascript, and mailto links
        if (/^(https?:|#|javascript:|mailto:|tel:)/i.test(href)) return;
        // Only keep path portion (drop query / hash for dedup)
        const m = href.match(/^([^?#]*)/);
        if (m) links.add(m[1]);
    });
    return [...links];
}"""

# Reports elements whose right edge spills past the viewport. A page-level
# scrollbar is NOT a reliable signal: an ancestor with `overflow:hidden` can clip
# an overflowing grid so `document.scrollWidth === clientWidth` while cards are
# still cut off. So we measure per element instead. ``tol`` absorbs sub-pixel
# rounding; visible elements only (width/height > 0).
# Sub-pixel tolerance: sub-pixel layout rounding can put an element a fraction
# past clientWidth without being a real defect; 2px clears that noise.
OVERFLOW_TOL_PX = 2

OVERFLOW_JS = """(tol) => {
    const cw = document.documentElement.clientWidth;
    const seen = new Set();
    const out = [];
    for (const el of document.querySelectorAll('body *')) {
        const r = el.getBoundingClientRect();
        if (r.width <= 0 || r.height <= 0) continue;
        if (r.right <= cw + tol) continue;
        const cls = (typeof el.className === 'string' ? el.className : '').trim().split(/\\s+/).slice(0, 3).join('.');
        const key = el.tagName + '|' + cls;
        if (seen.has(key)) continue;
        seen.add(key);
        out.push({ tag: el.tagName.toLowerCase(), cls, right: Math.round(r.right), cw });
        if (out.length >= 8) break;
    }
    return out;
}"""


@dataclass(frozen=True)
class Capture:
    url: str
    screenshots: tuple[str, ...] = ()
    console_errors: tuple[str, ...] = ()
    page_errors: tuple[str, ...] = ()
    failed_resources: tuple[str, ...] = ()
    overflows: tuple[str, ...] = ()
    ok: bool = True
    note: str = ""

    @property
    def has_errors(self) -> bool:
        return bool(
            self.console_errors
            or self.page_errors
            or self.failed_resources
            or self.overflows
        )


def capture(
    url: str,
    out_dir: Path,
    viewports: dict[str, tuple[int, int]],
    *,
    paths: list[str] | None = None,
    discover: bool = True,
    max_pages: int = 20,
) -> Capture:
    """Load *url* at each viewport, screenshot every requested path, and collect error signals.

    Parameters
    ----------
    url:
        Base URL of the running dev server (e.g. ``http://127.0.0.1:8800/``).
    out_dir:
        Directory to write screenshots into (created if missing).
    viewports:
        Mapping of viewport name → ``(width, height)``, e.g.
        ``{"desktop": (1440, 900), "mobile": (390, 844)}``.
    paths:
        Relative URL paths to capture (e.g. ``["/", "/about", "/dashboard"]``).
        Defaults to ``["/"]`` when omitted.
    discover:
        When True, extract every internal ``<a href>`` from each visited page and
        automatically capture those paths too (subject to *max_pages*).
    max_pages:
        Hard ceiling on total unique paths captured (prevents runaway discovery).

    Degrades gracefully: if Playwright (or its browser) isn't installed, returns
    a Capture with ``ok=False`` and a note rather than raising.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return Capture(url=url, ok=False, note="playwright not installed")

    if paths is None:
        paths = ["/"]

    # Deduplicate while preserving order.
    paths = list(dict.fromkeys(p.strip() or "/" for p in paths))

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    screenshots: list[str] = []
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed: list[str] = []
    overflows: list[str] = []

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                # ── Phase 0: authenticate as demo user ─────────────────
                auth_token: str | None = None
                try:
                    import json as _json
                    import urllib.request as _req
                    token_url = _build_url(url, "/api/auth/login")
                    req = _req.Request(
                        token_url,
                        data=_json.dumps({"email": "ava@acme.studio", "password": "demo"}).encode(),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with _req.urlopen(req, timeout=10) as resp:
                        payload = _json.loads(resp.read().decode())
                        if payload.get("success") and payload.get("token"):
                            auth_token = payload["token"]
                except Exception:
                    pass  # degrade gracefully — mock data will be used

                # ── Phase 1: discover all pages (desktop viewport only) ──────
                all_paths: list[str] = list(paths)
                if discover:
                    first_name, (first_w, first_h) = next(iter(viewports.items()))
                    d_ctx = browser.new_context(viewport={"width": first_w, "height": first_h})
                    d_page = d_ctx.new_page()
                    if auth_token:
                        d_page.add_init_script(f"sessionStorage.setItem('auth_token', '{auth_token}');")
                    seen: set[str] = set()
                    queue = list(paths)
                    while queue and len(all_paths) < max_pages:
                        path = queue.pop(0)
                        if path in seen:
                            continue
                        seen.add(path)
                        try:
                            d_page.goto(
                                _build_url(url, path),
                                wait_until="networkidle",
                                timeout=15000,
                            )
                        except Exception:
                            continue
                        try:
                            found = d_page.evaluate(DISCOVER_JS)
                        except Exception:
                            found = []
                        for link in found:
                            link = link.strip() or "/"
                            if link not in seen and link not in queue:
                                queue.append(link)
                                all_paths.append(link)
                    d_ctx.close()

                # ── Phase 2: capture every path at every viewport ────────────
                for name, (width, height) in viewports.items():
                    context = browser.new_context(viewport={"width": width, "height": height})
                    page = context.new_page()
                    page.on(
                        "console",
                        lambda m: m.type == "error" and console_errors.append(m.text),
                    )
                    page.on("pageerror", lambda e: page_errors.append(str(e)))
                    page.on(
                        "response",
                        lambda r: r.status >= 400 and failed.append(f"{r.status} {r.url}"),
                    )

                    # Inject auth token into sessionStorage before the page's
                    # own scripts run, so the frontend api.js sends the Bearer
                    # header on every API call.
                    if auth_token:
                        page.add_init_script(f"sessionStorage.setItem('auth_token', '{auth_token}');")

                    for path in all_paths:
                        full_url = _build_url(url, path)
                        try:
                            page.goto(full_url, wait_until="networkidle", timeout=15000)
                        except Exception as exc:
                            page_errors.append(f"navigation {path}: {exc}")
                            continue

                        slug = _path_slug(path)
                        shot = (
                            out_dir / f"{name}_{slug}.png"
                            if slug != "index"
                            else out_dir / f"{name}.png"
                        )
                        page.screenshot(path=str(shot), full_page=True)
                        screenshots.append(str(shot))

                        try:
                            spills = page.evaluate(OVERFLOW_JS, OVERFLOW_TOL_PX)
                        except Exception:
                            spills = []
                        for s in spills:
                            sel = f"{s['tag']}.{s['cls']}" if s.get("cls") else s["tag"]
                            overflows.append(
                                f"{name} {path}: <{sel}> right={s['right']}>cw={s['cw']}"
                            )

                    context.close()
            finally:
                browser.close()
    except Exception as exc:  # pragma: no cover - environment/browser failures
        return Capture(url=url, ok=False, note=f"capture failed: {exc}")

    return Capture(
        url=url,
        screenshots=tuple(screenshots),
        console_errors=tuple(dict.fromkeys(console_errors)),
        page_errors=tuple(dict.fromkeys(page_errors)),
        failed_resources=tuple(dict.fromkeys(failed)),
        overflows=tuple(dict.fromkeys(overflows)),
        ok=True,
    )


def _build_url(base: str, path: str) -> str:
    """Join a base URL with a relative path, handling trailing slashes.

    >>> _build_url("http://127.0.0.1:8800/", "/about")
    'http://127.0.0.1:8800/about'
    >>> _build_url("http://127.0.0.1:8800", "about")
    'http://127.0.0.1:8800/about'
    """
    base = base.rstrip("/")
    if not path.startswith("/"):
        path = f"/{path}"
    return f"{base}{path}"


# ── Functional API testing ────────────────────────────────────────────


@dataclass(frozen=True)
class FunctionalResult:
    """Result of backend API-level functional tests."""

    passed: bool
    tests: tuple[dict, ...] = ()  # each: {endpoint, method, status, ok, detail}
    url: str = ""


def functional_test(backend_url: str, *, timeout: int = 5) -> FunctionalResult:
    """Hit backend API endpoints and validate responses.

    Authenticates first with the demo user account, then runs
    protected-route checks with the JWT bearer token.
    Returns a FunctionalResult with per-endpoint test results.
    Gracefully degrades — if the backend is not running, all tests
    show as failed with a clear error message.
    """
    import json as _json
    import urllib.request as _req
    import urllib.error as _err

    # ── Step 1: Authenticate as demo user ──────────────────────────────
    auth_token = None
    login_url = f"{backend_url.rstrip('/')}/api/auth/login"
    login_body = _json.dumps({"email": "ava@acme.studio", "password": "demo"}).encode()
    try:
        login_req = _req.Request(
            login_url, data=login_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with _req.urlopen(login_req, timeout=timeout) as resp:
            login_data = _json.loads(resp.read().decode())
            if login_data.get("success") and login_data.get("token"):
                auth_token = login_data["token"]
    except Exception:
        pass  # will fail gracefully per-endpoint

    tests = [
        {"endpoint": "/api/health", "method": "GET", "body": None, "expected_status": 200},
        {"endpoint": "/api/auth/me", "method": "GET", "body": None, "expected_status": 200},
        {"endpoint": "/api/dashboard/stats", "method": "GET", "body": None, "expected_status": 200},
        {"endpoint": "/api/inbox", "method": "GET", "body": None, "expected_status": 200},
        {"endpoint": "/api/settings", "method": "GET", "body": None, "expected_status": 200},
        {"endpoint": "/api/composer/generate", "method": "POST",
         "body": _json.dumps({"context": "test"}).encode(),
         "expected_status": 200},
        {"endpoint": "/api/posts", "method": "GET", "body": None, "expected_status": 200},
    ]

    results: list[dict] = []
    all_passed = True

    for t in tests:
        url = f"{backend_url.rstrip('/')}{t['endpoint']}"
        try:
            data = t.get("body")
            headers = t.get("headers", {})
            # Attach auth token to all requests except login/health
            if auth_token and t["endpoint"] not in ("/api/auth/login", "/api/health"):
                headers["Authorization"] = f"Bearer {auth_token}"
            # Always send Content-Type for POST requests with a body
            if data and "Content-Type" not in headers:
                headers["Content-Type"] = "application/json"
            req = _req.Request(url, data=data, headers=headers, method=t["method"])
            with _req.urlopen(req, timeout=timeout) as resp:
                ok = resp.status == t["expected_status"]
                results.append({
                    "endpoint": t["endpoint"],
                    "method": t["method"],
                    "status": resp.status,
                    "ok": ok,
                    "detail": "OK" if ok else f"Expected {t['expected_status']}, got {resp.status}",
                })
                if not ok:
                    all_passed = False
        except _err.HTTPError as e:
            results.append({
                "endpoint": t["endpoint"], "method": t["method"],
                "status": e.code, "ok": False,
                "detail": f"HTTP {e.code}",
            })
            all_passed = False
        except Exception as e:
            results.append({
                "endpoint": t["endpoint"], "method": t["method"],
                "status": 0, "ok": False,
                "detail": f"Connection failed: {e}",
            })
            all_passed = False

    return FunctionalResult(
        passed=all_passed,
        tests=tuple(results),
        url=backend_url,
    )


def _path_slug(path: str) -> str:
    """Convert a URL path to a filename-safe slug.

    >>> _path_slug("/")
    'index'
    >>> _path_slug("/about-us")
    'about_us'
    >>> _path_slug("/dashboard/analytics")
    'dashboard_analytics'
    >>> _path_slug("/about.html")
    'about_html'
    """
    slug = path.strip("/").replace("/", "_").replace("-", "_").replace(".", "_")
    return slug or "index"
