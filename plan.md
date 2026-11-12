# plan.md — The Neoverse (Neo Brightwell)

## 1) Objectives
- Build a living, immersive world (not a portfolio) with narrative navigation and restrained atmospheric motion.
- Deliver a scalable CMS-driven archive: albums (with immersive sub-pages), library writing, symbols/mythology, Roadhouse dispatches (news/events/press/field notes), and visual art.
- Ensure Roadhouse content is fully readable end-to-end: **bulletin board → dedicated detail page per dispatch** with optional external link surfaced *inside* the detail view.
- Implement “The Invocation” as a production-ready email signup flow (email + optional first name) with a literary confirmation state; architected for provider hookup (Resend/Mailchimp/ConvertKit) without UI redesign.
- Provide a non-technical **admin CMS** so Neo can manage the entire living archive without touching code.
- Ensure fast, mobile-friendly, accessible (WCAG-minded), and SEO-ready delivery.
- **P0 (COMPLETED)**: Fix memory/performance degradation introduced by embedding base64 images in MongoDB by:
  - Slimming list endpoints so they never return huge base64 fields.
  - Adding thumbnail base64 fields so grid/list pages retain their high-end cinematic visuals.
  - Preserving the existing immersive UX: no “missing cover art” regressions and no degraded look.

**Current status:** V1 is live with all major public sections + CMS + JWT admin auth. Roadhouse detail routing is implemented and verified. **The P0 memory/performance remediation is now complete and verified** (list payloads reduced from multi‑MB to KB-level, visuals preserved).

---

## 2) Implementation Steps (Phased)

### Phase 1 — Core integration POC (Isolation): Email provider-ready “Invocation” **(COMPLETED; folded into Phase 2)**
**Why**: external email service integration is the most failure-prone dependency; validate signup pipeline + provider adapter pattern.

**User stories (Phase 1)**
1. As a visitor, I can enter my email (and optional first name) and receive an in-world confirmation state.
2. As a visitor, I cannot submit invalid emails and I get gentle, non-corporate error copy.
3. As an admin, I can see captured subscribers in the database.
4. As a developer, I can switch email providers by changing env vars, not UI.
5. As a visitor, I can re-submit safely (dedupe) without confusing errors.

**Delivered**
- `POST /api/invocation` implemented with validation + dedupe + DB persistence.
- Provider adapter architecture in place (`email_provider.py`) with DB-only provider active by default and a stub for future provider wiring.
- Admin endpoint to view subscribers (`GET /api/admin/subscribers`, protected).

---

### Phase 2 — V1 App Development (Public site + CMS backend + admin auth) **(COMPLETED)**
**Goal**: working end-to-end public Neoverse with CMS-driven content types and immersive structure; keep copy structural/atmospheric only where needed; do not invent major lore/lyrics.

**User stories (Phase 2)**
1. As a visitor, I cross a “threshold” homepage that sets tone (dust/stars/grain) without slowing reading.
2. As a visitor, I enter The Archive and each album opens a dedicated immersive “room” with art, tracklist, embedded player, and outbound links.
3. As a visitor, I read poems/essays in a quiet Library experience optimized for long-form reading.
4. As a visitor, I explore Symbols/Mythology entries via a constellation interaction.
5. As a visitor, I can sign up via The Invocation from multiple entry points without leaving the world.
6. As Neo, I can manage all content via a simple admin interface.
7. As a visitor, I can read full Roadhouse dispatches via a dedicated URL per entry.

**Backend (FastAPI + MongoDB)**
- Implemented structured collections + Pydantic schemas for core content types actually shipped:
  - Albums (with Songs, StreamingLinks, RecoveredFragments)
  - Library entries
  - Symbols
  - Roadhouse posts (including Field Notes)
  - Visual art (Observatory)
  - Subscribers (Invocation)
  - Page-level copy overrides (`page_content`)
- Implemented public read endpoints and full admin CRUD endpoints (JWT-protected).
- Ensured DB indexes (unique slugs; unique subscriber email).
- Admin export/import backup endpoints.
- Base64 asset migration completed (all assets now stored as base64 strings in MongoDB), removing external Emergent asset dependencies.

**Frontend (React + Router + Framer Motion + shadcn/ui customized)**
- Global design tokens implemented (palette/typography/texture) per design guidelines.
- Site structure delivered:
  - `/` Threshold homepage
  - `/archive` Archive doors + album rooms (`/archive/:slug`)
  - `/library` + `/library/:slug`
  - `/symbols` constellation interaction + `/symbols/:slug`
  - `/roadhouse` bulletin board
  - `/roadhouse/:slug` Roadhouse dispatch detail pages
  - `/observatory` gallery + modal viewing
  - `/invocation` dedicated landing + embedded Invocation in footer
- Motion system: restrained, atmospheric; Sélune appears briefly on transitions to selected sections.
- Lyric Artifact / Reading Room booklet experience for albums.
- JSON-LD Schema.org and AI crawler optimizations (`llms.txt`, `robots.txt`, `sitemap.xml`).

**Roadhouse detail experience (COMPLETED)**
- Implemented and wired `RoadhousePostPage`:
  - Route: `/roadhouse/:slug`
  - API client: `fetchRoadhousePost(slug)`
  - Bulletin cards route internally; external links appear only on detail page.
- Verified in preview via automation and screenshots.

**Admin CMS + Auth (folded into Phase 2; originally Phase 3) (COMPLETED)**
- Single-admin JWT auth:
  - `POST /api/admin/login` issues token
  - Protected admin routes for CRUD
- Admin UI:
  - `/admin/login` + `/admin`
  - `/admin/:resource` list views, `/admin/:resource/:id` edit/create views
  - `/admin/subscribers` table + CSV export

---

### Phase 3 — Admin Panel + Auth (JWT) + Editorial workflow **(COMPLETED; merged into Phase 2)**
**Note**: This phase was originally planned as a separate step, but admin auth + CMS were implemented during Phase 2 because they were required for V1 to function as a living archive.

---

### Phase 4 — P0 Performance Remediation: base64 payload + memory fixes **(COMPLETED)**
**Problem**: After inlining assets as base64 into MongoDB, list endpoints could return multi-megabyte payloads (albums, symbols, observatory), causing memory bloat in both FastAPI and the React app.

**User-confirmed direction (implemented)**
- Slim list responses, keep detail pages full.
- Generate small thumbnail base64 alongside full image on upload.
- Do not sacrifice UX or high-end look/feel.

#### Phase 4A — Backend thumbnail + projection pipeline (P0) **(COMPLETED)**
**Goal**: List endpoints return *only lightweight fields + thumbnails*; detail endpoints return *full* base64 images and booklets.

**Delivered (Backend)**
1. **Thumbnail fields added (schema)**
   - Albums: `cover_thumbnail`, `hero_thumbnail`
   - Symbols: `image_thumbnail`
   - Observatory (VisualArt): `image_thumbnail`
   - Roadhouse: `image_thumbnail`

2. **Server-side thumbnail generation (transparent to admin UX)**
   - Pillow added to `requirements.txt` (pinned at **12.2.0**)
   - `backend/thumbnail_utils.py` created:
     - Parses `data:image/...;base64,...`
     - Resizes to ~400px long edge
     - Encodes to JPEG when possible; **detects fully-opaque RGBA and flattens to JPEG** for major size wins
     - Preserves PNG for true alpha (important for glyph-style assets)
   - `server.py` now calls `_apply_thumbnails(...)` on **all admin create/update paths** to auto-generate/update thumbnails.

3. **Slim list endpoints via Mongo projections**
   - Projections applied to:
     - `GET /api/albums`
     - `GET /api/symbols`
     - `GET /api/observatory`
     - `GET /api/roadhouse`
     - `GET /api/library`
   - Heavy fields (base64 images, booklets, long markdown) are excluded from lists.
   - Detail endpoints (`GET /api/<resource>/{slug}`) still return full docs.

4. **One-time backfill**
   - `backend/scripts/backfill_thumbnails.py` created and executed.
   - Existing documents now have thumbnails populated where applicable.

#### Phase 4B — Frontend consumption (no UX downgrade) **(COMPLETED)**
**Goal**: Keep covers/glyphs/plates visible and cinematic on list pages using thumbnails; use full images only when needed.

**Delivered (Frontend)**
- Archive list visuals preserved:
  - `ArchiveDoor` prefers `album.cover_thumbnail` (fallback `album.cover_image_url`).
  - Homepage `AlbumStripCard` prefers `album.cover_thumbnail`.
- Symbols:
  - `SymbolsPage` prefers `symbol.image_thumbnail` (fallback `symbol.image_url`) in both constellation and list view.
- Observatory:
  - Grid cards use `image_thumbnail`.
  - On opening a plate dialog, the page **lazy-fetches full artwork by slug** via `fetchArtwork(slug)` and upgrades to full-res `image_url`.
- Admin edit workflow:
  - `AdminContentEdit` now calls `schema.api.get(slug)` after locating an item in the slim list, so edit forms load full-res base64 fields and booklets.

#### Phase 4C — Verification & profiling **(COMPLETED)**
**Network payload verification (prod URL)**
- `/api/albums`: **265.6 KB** (previously ~10MB+)
- `/api/symbols`: **2.8 KB**
- `/api/observatory`: **15.3 KB**
- `/api/roadhouse`: **2.5 KB**
- `/api/library`: **0.7 KB**
- Detail preserved:
  - `/api/albums/burn-bright-stay-free`: **3206 KB** (full base64 cover preserved)

**Testing**
- Backend testing agent: **18/18 tests passed**, **0 critical bugs**.

**Visual regression checks**
- Screenshots captured/verified:
  - Archive (desktop + mobile)
  - Observatory (grid + dialog)
  - Symbols
- Cinematic look and feel preserved.

---

### Phase 5 — Polish: accessibility, performance, SEO, and refinement passes **(OPTIONAL / AFTER P0 FIX)**
**User stories (Phase 5)**
1. As a visitor on mobile, pages load quickly and remain readable with effects reduced if needed.
2. As a visitor using a screen reader, I can navigate landmarks, headings, and forms clearly.
3. As a visitor, I can find albums/poems via site search without breaking immersion.
4. As Neo, I can share any page and it renders with correct social preview metadata.
5. As a returning visitor, I notice subtle, non-intrusive hidden details that reward exploration.

**Steps**
- Accessibility audit (landmarks, headings, link names, labels).
- Performance pass (lazy-loading, effect reduction on low power, bundle audit).
- SEO polish (per-page meta/OG/Twitter cards).
- Optional search + filters (Library and possibly Roadhouse).

---

### Phase 6 — Real email provider integration **(OPTIONAL / WHEN CREDENTIALS AVAILABLE)**
**Goal**: wire The Invocation into Resend / ConvertKit / Mailchimp without redesign.

**Steps**
- Choose provider (Resend recommended for API simplicity unless ConvertKit/Mailchimp is preferred).
- Add env vars and implement provider adapter in `email_provider.py`.
- Confirm success/error handling and opt-in behavior.

---

### Phase 7 — File uploads / object storage **(OPTIONAL)**
**Goal**: if URLs/base64 become limiting long-term, move images/audio previews to S3/R2.

**Steps**
- Add signed upload endpoints.
- Store object URLs in Mongo instead of raw base64.
- Add admin UX for file uploads and asset management.

---

### Phase 8 — Content insertion (Neo’s editorial pass) **(ONGOING / OWNER: NEO)**
- Neo fills in real lore, lyrics, poems, essays, album notes, artwork via admin.
- Pending known content task:
  - Add full tracklist (with times) for **“Burn Bright, Stay Free”** once provided.

---

### Phase 9 — Future immersive expansions (optional)
- Hidden `/signal` page (daily frequency; recovered transmissions)
- Coordinates page / archive accession map
- More “linger-to-reveal” details (strictly optional; keep restraint)
- Additional symbolic interactions (constellation improvements)

---

## 3) Next Actions
1. **Redeploy to production** and confirm:
   - No UI regressions
   - Payload sizes remain reduced
   - Memory usage stabilizes under real traffic
   - Production secrets (`ADMIN_PASSWORD`, `JWT_SECRET`) are set in the hosting provider
2. Provide the tracklist + song durations for **“Burn Bright, Stay Free”** (P1).
3. Decide next focus:
   - **Polish** (Phase 5) or
   - **Real email provider integration** (Phase 6)

---

## 4) Success Criteria
- Visitors experience a coherent threshold-to-rooms journey; nothing reads as a generic portfolio.
- Each album has an immersive page with distinct atmosphere, embedded listening capability (when audio URLs/embeds are added), and outbound streaming links.
- **Roadhouse is fully navigable**: bulletin board cards and homepage strip cards open internal detail pages at `/roadhouse/:slug`, and any external link is available from within the post.
- The Invocation works end-to-end: validation, dedupe, DB persistence; provider hookup requires only env/config changes.
- Neo can manage all content types from a usable admin interface without touching code.
- **Performance/memory is stable (P0 fixed)**:
  - List endpoints return lightweight payloads (no full base64 images/booklets).
  - Thumbnail fields preserve cinematic visuals on grid/list pages.
  - Detail pages still load full-res imagery and booklets without breaking immersion.
  - No browser tab crashes; no backend OOM restarts under normal usage.
