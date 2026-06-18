# Build brief — Project T (AI-first social media management platform)

Build the full-stack **Project T**, an AI-first social media management web
app (think Hootsuite, but with deeper AI built in).

## Architecture

- **Frontend**: Vanilla HTML/CSS/JS — no framework, no build step, no CDN.
  Entry point: `app/frontend/index.html`. Modular structure:
  - `css/base.css` (tokens), `css/layout.css` (shell), `css/components.css`, `css/views.css`
  - `js/utils.js`, `js/api.js` (fetch wrapper), `js/router.js` (hash routing), `js/state.js`
  - `js/views/*.js` (one per view), `js/app.js` (bootstrap)
- **Backend**: Python FastAPI at `app/backend/app/`. Frozen Settings pattern.
  SQLite storage. API routes under `/api/`. Serves frontend as static files.

**Brand & theme:** Light, friendly "Meta Business Suite"-inspired theme. White
cards and a white left nav rail that float on a soft pastel gradient app
background (subtle pink → light blue → pale green). Facebook-blue (`#1877F2`)
primary accent, near-black text (`#1c1e21`) with muted grey secondary, light
borders, generously rounded corners (12–16px) and soft shadows for an airy,
approachable feel. Product name **Project T**.

## Product surface (decompose into parallel tasks)

1. **App shell & navigation** — left sidebar with logo/name and nav to: Dashboard,
   Inbox, Composer, Shorts Maker, Settings. Top bar with workspace switcher,
   "Create post" button, user avatar. Content area swaps views via hash router
   (`#/dashboard`, `#/inbox`, etc.). Active nav item highlighted. Mobile responsive.

2. **Dashboard (home)** — "Welcome back" header; summary stat cards (followers,
   scheduled posts, engagement rate, social score — loaded from API with loading
   skeleton); "Trending topics" panel; "Connected accounts" panel showing Facebook,
   X/Twitter, Instagram, YouTube, TikTok with connection status.

3. **Unified inbox** — merged stream of comments/DMs/mentions loaded from API.
   Filter chips per platform. Like and archive actions persist to backend.
   Empty state when filter yields no results. Error banner on API failure.

4. **AI Composer** — multi-platform draft editor. Platform toggle chips, text area
   with live character counter, media attach, per-platform preview cards. AI
   assistant panel: "Generate caption", "Suggest hashtags", "Rewrite in 3 tones",
   "Improve engagement" — all calling real backend API. Schedule and Publish
   create database records. Loading states on AI actions.

5. **AI Shorts Maker** — YouTube URL input or file upload. "Generate shorts" calls
   backend API to create a shorts job, polls for progress, renders clip cards.
   "Send to Composer" copies caption. Default mock clips shown when empty.

6. **Settings** — workspace name and timezone loaded from API. Save persists to
   database. Flash feedback on save.

7. **Backend API** — FastAPI server with routes for dashboard stats, inbox CRUD,
   composer AI generation, post scheduling/publishing, shorts job management,
   settings, auth, and media upload. SQLite persistence with seeded data.

## Acceptance criteria

### Visual
- Cohesive light, friendly visual language across all views (white cards on a soft
  pastel gradient, Facebook-blue accent); consistent spacing and typography.
- No layout overflow, overlap, or cut-off at desktop (1440×900) and mobile (390×844).
  Verify by measuring: at 390px every element's right edge must stay within the
  viewport (no element wider than `document.documentElement.clientWidth`), not just
  the absence of a page scrollbar — an ancestor with `overflow:hidden` can clip an
  overflowing grid so the page looks fine while cards are cut off.
- **Responsive grid collapse (mobile):** multi-column dashboard/composer grids must
  collapse on narrow viewports — `.stat-grid` 4→2 cols (≤860px) →1 col (≤480px),
  `.dash-split` and `.composer` →1 col (≤860px). **Cascade-order pitfall:** `@media`
  rules add no specificity, so a responsive override only wins if it appears *after*
  the base rule in final source order. Stylesheets load `base → layout → components
  → views`; therefore view-grid breakpoints MUST live at the end of `views.css`
  (last-loaded), NOT in `layout.css` — placing them earlier is silently defeated by
  the equal-specificity base rules in `components.css`/`views.css`.
- Every view renders populated — no empty sections, no TODO/lorem text.

### Functional
- All API endpoints respond with 200 and correct JSON schema.
- Dashboard loads stats from API with loading skeleton, error state on failure.
- Inbox loads messages from API, filters work, like/archive persist.
- Composer AI buttons call real endpoints, counter updates with platform limits.
- Shorts generator creates a job via API, shows real progress.
- Settings load from and save to API, workspace name updates in topbar.

### Data & Error Handling
- Data survives page refresh (persisted in database via API).
- Loading states shown during every async data fetch.
- Error banners with retry buttons on API failure.
- Empty states with helpful messages when data is empty.
- **Zero console errors** and **zero failed (>=400) resource requests** on load.
