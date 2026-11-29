# HeartGuard AI — Design Product Requirements Document

**Document:** `design.prd`  
**Status:** Proposed implementation specification  
**Product:** HeartGuard AI  
**Scope:** Existing frontend redesign, interaction design, accessibility, responsive behavior, and frontend quality  
**Primary implementation environment:** Existing React/Vite application  
**Source basis:** User-provided design brief and the supplied read-only frontend architecture/design audit  
**Important:** This document specifies requirements. It does not authorize replacing working product behavior or inventing backend capabilities.

---

## 1. Product overview

HeartGuard AI is an AI-enabled cardiovascular health information and risk-assessment application. Its interface must help users understand the product, complete a cardiovascular assessment, interpret the returned result responsibly, access AI-powered health information, discover nearby emergency/hospital resources, and manage their account.

The redesign must make the existing product feel coherent, premium, scientifically credible, accessible, and straightforward to use.

This is a redesign of an existing application, not a greenfield rebuild. The implementation agent must inspect the live repository before editing, preserve established routes and service contracts, and improve the actual product rather than producing a disconnected prototype.

### 1.1 Product design objective

Create a unified healthcare technology experience combining:

- Premium editorial visual design.
- Clinical clarity and responsible communication.
- Consistent navigation and interaction patterns.
- Clear data presentation.
- Fast, responsive workflows.
- Accessible and predictable behavior.
- Restrained, purposeful motion.

### 1.2 Design principles

1. **Clarity before decoration:** Every visual element must have a functional or communicative purpose.
2. **Trust before persuasion:** Do not fabricate statistics, model performance, patient outcomes, hospital information, or medical claims.
3. **Consistency before novelty:** Shared components must look and behave consistently.
4. **Progressive disclosure:** Present essential information first and advanced detail when needed.
5. **Preserve the product:** Visual changes must not break authentication, assessment, prediction, history, PDF export, AI chat, maps, or user preferences.
6. **Responsive by design:** Mobile is a distinct layout and interaction context, not merely a narrower desktop page.
7. **Motion with intent:** Animation must communicate state, hierarchy, or feedback—not distract.
8. **Accessible by default:** Color, motion, keyboard, focus, and assistive-technology needs must be considered from the start.

---

## 2. Existing application baseline

The following baseline is taken from the supplied read-only frontend audit. It must be revalidated against the current working tree before implementation because repository state may have changed since the audit.

### 2.1 Reported frontend stack

- React 19
- Vite
- React Router
- Tailwind CSS 4 packages present
- Lucide React
- Leaflet and React Leaflet
- React Markdown and remark-gfm

The audit reported that Tailwind packages and the Vite plugin were installed, but `@import "tailwindcss";` was missing from `src/index.css`. The existing app also contains a substantial legacy CSS footprint (reported as 23 stylesheets and approximately 17,959 lines). Any Tailwind activation or CSS consolidation must be staged carefully to avoid Preflight/reset regressions.

### 2.2 Reported route inventory

| Route | Page/component | Access and current behavior reported by audit |
|---|---|---|
| `/` | `Pages/Home.jsx` | Public landing page; currently static marketing content |
| `/login` | `Pages/Login.jsx` | Public; live `POST /api/v1/auth/login` |
| `/register` | `Pages/Registration.jsx` | Public; live `POST /api/v1/auth/register` |
| `/forgot-password` | `Pages/ForgotPassword.jsx` | Public; live `POST /api/v1/auth/forgot-password` |
| `/reset-password` | `Pages/ResetPassword.jsx` | Public; live `POST /api/v1/auth/reset-password` |
| `/dashboard` | `Pages/PDashboard.jsx` | Auth-guarded; user and CVD history data |
| `/assessment` | `Pages/HeartAssessment.jsx` | Guest and authenticated assessment paths |
| `/result` | `Pages/AssessmentResult.jsx` | Guest/auth result; supports `?id=` reload, AI simplification, PDF |
| `/history` | `Pages/History.jsx` | Auth-guarded; paginated current CVD history and read-only legacy history |
| `/profile` | `Pages/Profile.jsx` | Auth-guarded; patient profile read/update |
| `/emergency` | `Emergency.jsx` | Public; OpenStreetMap Nominatim/Overpass, Leaflet, emergency dialers |
| `/heart-assistant` | `HeartAssistant.jsx` | Public/auth; Gemini chat through `/api/v1/ai/chat` |
| `/health-awareness` | `Pages/HealthAwareness.jsx` | Public; educational content and HeartExplorer |
| `/find-doctors` | `FindDoctors.jsx` | Auth-guarded frontend demo with hardcoded sample doctors and localStorage booking |
| `/heart-resources` | `HeartResources.jsx` | Auth-guarded frontend demo with sample resource entries |
| `/live-health` | `Pages/LiveHealthMonitoring.jsx` | Simulated wearable stream and SVG ECG; not a verified live medical device feed |
| `/doctor-dashboard` | `DoctorDashboard.jsx` | Unlinked frontend demo using localStorage appointment data |
| `/gemini-test` | `GeminiTest.jsx` | Unlinked debug page; audit reports it calls a removed localhost endpoint |
| `*` | Inline fallback in `App.jsx` | Unstyled 404 fallback |

The audit also identified orphaned source files: a stub `Pages/Dashboard.jsx`, a backup assessment page that calls a localhost endpoint, and a root `ThemeToggle.jsx` wrapper. Do not delete or prune files automatically. First verify imports, route references, Git state, and whether any developer workflow depends on them. Remove only when confirmed safe.

### 2.3 Existing shared infrastructure reported by audit

- `DashboardSidebar.jsx` and CSS: desktop drawer and mobile drawer; groups labelled MAIN, SERVICES, ACCOUNT.
- Theme context/provider and toggle: theme, language (English, Hindi, Bengali), and font-size preferences.
- `SettingsPanel.jsx` and CSS: accessibility preferences including high contrast and reduced motion, notifications, reminders, localStorage persistence, and notification events.
- `cvdClient.js`: API client, bearer token handling, 401 session cleanup, current CVD and legacy endpoint support.
- `generateMedicalPdf.js`: medical PDF report generator with prior compatibility fixes.
- `HeartExplorer.jsx` and CSS: heart anatomy widget.

The audit found no comprehensive shared `src/components/ui/` layer for buttons, badges, form controls, dialogs, toasts, skeletons, charts, and page headers. The redesign should establish reusable primitives without duplicating existing working components unnecessarily.

### 2.4 Reported current design problems

The audit identified:

- Large legacy CSS surface area and overlapping styles.
- Incomplete Tailwind CSS v4 wiring.
- Inconsistent light/dark theme treatment.
- Missing spacing, radius, semantic risk, and tabular-number tokens.
- Duplicate font imports and duplicated accessibility font-size rules.
- Excessive blurred hero/background orbs.
- Decorative sparkle pills and floating cards.
- Cream/warm banners and unnecessary purple accents.
- Continuous pulsing status dots.
- Raw emoji and Unicode symbols mixed into UI controls.
- A roughly 7.93 MB heart image loaded in the landing experience, plus another unused large image asset.
- Eager loading of all routes rather than route-level lazy loading.
- Missing dynamic page titles and social metadata.
- Missing `<main>` landmarks and skip links on several pages.
- Inconsistent focus states and form labels.
- Blocking browser `alert()` usage in a demo page.
- Mobile collision risk for fixed floating controls.
- Full-screen spinners and light-only skeleton shimmer.
- A visually unstyled 404 fallback.

These are audit findings, not permission to blindly rewrite every affected file. Confirm each issue before modifying it.

---

## 3. Scope

### 3.1 In scope

- Global visual design system and tokens.
- Shared frontend UI primitives.
- Public homepage and marketing content.
- Authentication and password recovery pages.
- Dashboard and navigation shell.
- Cardiovascular assessment workflow.
- Prediction result presentation.
- Assessment history and profile.
- Emergency/hospital discovery interface.
- AI assistant interface.
- Health awareness and HeartExplorer presentation.
- Existing demo pages, clearly identified as demos where applicable.
- Responsive layouts and mobile navigation.
- Loading, empty, success, and error states.
- SEO metadata, favicon, and 404 page.
- Accessibility and reduced-motion support.
- Performance improvements and image optimization.
- Frontend lint/build and functional regression checks.

### 3.2 Out of scope unless a verified product requirement requires it

- Replacing the backend framework.
- Replacing the database.
- Rebuilding or retraining the ML model.
- Changing model feature definitions or preprocessing.
- Changing prediction semantics.
- Replacing Gemini integration.
- Replacing map/location providers.
- Inventing live wearable integrations.
- Inventing doctor booking or hospital verification capabilities.
- Adding unverified medical recommendations.
- Adding new backend APIs merely to support decorative UI.

Any required backend change must be explicitly justified, isolated, documented, and made compatible with existing clients where possible.

---

## 4. Target users and key journeys

### 4.1 Public visitor

Needs to understand what HeartGuard AI does, what it does not do, and how to begin an assessment or access relevant information.

**Journey:** Homepage → product explanation → assessment or sign-in → relevant next step.

### 4.2 Assessment user (guest or authenticated)

Needs a clear, understandable assessment form, helpful validation, confidence that their input is retained, and a responsible explanation of the returned result.

**Journey:** Assessment → grouped input steps → review/submit → loading state → result → optional PDF/history flow.

### 4.3 Authenticated user

Needs to review their dashboard, assessment history, profile, and available services without navigating a cluttered interface.

**Journey:** Login → dashboard → assessment/history/profile/assistant.

### 4.4 AI assistant user

Needs a readable conversational interface, understandable loading and error feedback, language support where already implemented, and safe expectations about medical advice.

**Journey:** Assistant → enter question → receive response → follow-up or retry.

### 4.5 Emergency/hospital discovery user

Needs to locate nearby facilities, understand what the displayed data can and cannot verify, and access directions or emergency phone actions.

**Journey:** Emergency page → location/search → initial nearby results → map/list selection → directions or call.

---

## 5. Visual identity and design system

### 5.1 Chosen visual direction

Editorial design + clinical minimalism + premium technology.

The application should feel:

- Sophisticated but approachable.
- Scientific but understandable.
- Minimal but not empty.
- Modern but not trend-dependent.
- Calm and focused without relying on generic “quiet” marketing language.
- Credible without implying clinical certification or diagnostic authority.

### 5.2 Theme strategy

Support both dark and light themes with equivalent usability and contrast.

The supplied audit recommends evaluating a dark-first default with full light-theme parity. Treat this as a proposed direction, not an unconditional migration: preserve saved user preferences and the existing theme toggle. Verify every page, chart, map, dialog, and third-party control before changing the default.

Suggested palette direction:

- Dark surfaces: deep navy, midnight blue, graphite.
- Light surfaces: white and cool neutral gray.
- Accent: restrained healthcare blue or teal.
- Semantic: accessible success, caution, error, and neutral colors.

Do not use purple gradients as a generic premium effect. Avoid cream backgrounds and random gradients.

Risk colors must always be paired with text labels and meaningful context. Do not imply that a color itself is a medical diagnosis.

### 5.3 Typography

Use a consistent, legible sans-serif family. Suitable candidates include Inter, Manrope, Geist, or DM Sans; inspect currently loaded fonts and select one primary family.

Requirements:

- Do not use Instrument Serif.
- Avoid isolated italic words in headings.
- Use large/monumental typography selectively.
- Use responsive font sizes and balanced headline wrapping.
- Maintain readable line lengths and line heights.
- Use tabular numerals for measurements, probabilities, dates, and scores.
- Remove duplicate font imports.

### 5.4 Spacing, grid, and surfaces

Create centralized tokens for:

- Spacing scale.
- Container widths.
- Responsive breakpoints.
- Border radii.
- Elevation/shadows.
- Typography.
- Surface and semantic colors.
- Focus rings.
- Motion durations/easing.

Use Swiss-grid principles: precise alignment, consistent columns, deliberate asymmetry, and generous whitespace. A roughly 60% negative-space idea may guide editorial/hero layouts, but must not be applied literally to dense clinical screens.

Do not place every item inside a card. Use cards only when they clarify grouping or hierarchy. Flatten unnecessary nested cards.

### 5.5 Imagery and depth

Use image-over-text composition, controlled Z-axis layering, and directional studio-light-inspired shadows where they improve the composition.

- Optimize image assets.
- Use responsive dimensions and modern formats where practical.
- Lazy-load non-critical imagery.
- Prevent layout shifts.
- Avoid dithered photography.
- Avoid blurred glow/orb backgrounds.
- Avoid excessive glassmorphism.

Use frosted/liquid-glass surfaces only for a small number of appropriate overlays or floating controls. Preserve text contrast.

### 5.6 Iconography

Use the installed Lucide React icon set consistently.

- Consistent size and stroke weight.
- Icons must communicate a recognizable action or concept.
- Avoid random emoji/Unicode symbols in navigation, headers, buttons, and data displays.
- Decorative icons should be hidden from assistive technology.
- Icon-only buttons require accessible names and sufficiently large hit targets.

---

## 6. Global design restrictions

The following patterns should be removed or avoided across the application:

1. Decorative arrows in ordinary buttons.
2. Decorative dots between words.
3. Excessive eyebrow text.
4. Cream backgrounds.
5. Isolated italic words in headings.
6. Sparkle icons used as decoration.
7. Putting every element inside a card.
8. Generic use of the word “quiet” in marketing copy.
9. Decorative numbered sections.
10. Pulsing green status dots.
11. Blurry glows behind hero sections.
12. Instrument Serif.
13. Unnecessary colored left borders.
14. Repetitive three-icon-card rows.
15. Pills above headlines without functional meaning.
16. Generic, unnecessary use of the word “real” in marketing copy.
17. Fabricated statistics or unsupported claims.
18. Fragmented two-word marketing sentences.
19. Scroll-based section fading as a default effect.
20. Dithered photography.

These are design restrictions, not prohibitions on functional UI. Arrows may be used for directional navigation; badges may communicate meaningful states; numbered steps may clarify a workflow; cards may separate logically independent content; and emphasis styling may be used when it improves comprehension.

---

## 7. Page and feature requirements

### 7.1 Homepage (`/`)

**Goal:** Explain HeartGuard AI immediately and guide visitors to a relevant action.

Requirements:

- Clear, descriptive headline and supporting copy.
- One primary call to action and, if useful, one secondary action.
- One distinctive “living hero moment”.
- A clear explanation of the product and its limits.
- Product feature explanations based on actual functionality.
- Use actual UI/screenshots or truthful product visuals where useful.
- Clear links to assessment, assistant, education, and relevant services.
- Responsive navigation and footer.
- Accurate copy matching the current backend and model.

Remove generic sparkle pills, floating decorative cards, blurred orbs, repetitive card grids, orbiting decoration, and simulated functionality presented as live capability.

Audit finding to resolve: existing landing copy reportedly says the backend chat service is inactive despite a live Gemini chat route, and refers to a Random Forest model despite the audit identifying the current 70K CVD model as `HistGradientBoostingClassifier`. Verify current model metadata and backend truth before editing copy. Do not hardcode model claims without verification.

Audit finding: the landing hero reportedly loads a ~7.93 MB `heart.png`. Optimize or replace it with an appropriately sized asset. Verify the asset is used before deleting it.

### 7.2 Authentication (`/login`, `/register`, `/forgot-password`, `/reset-password`)

Requirements:

- Consistent layout across all four routes.
- Clear labels and validation.
- Correct `htmlFor`/`id` associations.
- Accessible password visibility controls.
- Functional checkbox behavior (or remove the control if it has no supported behavior).
- Clear loading, success, and error states.
- Keyboard-friendly form submission.
- Mobile-friendly layout.
- No decorative blurred shapes or unnecessary badges.
- Preserve existing authentication API contracts.

Audit findings to verify and resolve:
- Login “Remember Me” reportedly has no functional behavior.
- Login password visibility control reportedly lacks an accessible label.
- Registration reportedly rejects valid hyphenated, apostrophe, or Unicode names despite backend accepting a broader 2–100 character range.
- Registration labels reportedly lack proper input associations.
- Auth pages have inconsistent layouts and decorative background treatments.

Validation must align with backend rules. Do not invent stricter client-side validation than the server contract.

### 7.3 Dashboard (`/dashboard`)

**Goal:** Provide a useful, calm overview of the authenticated user's available information.

Requirements:

- Clear hierarchy and grouped information.
- Latest assessment and history entry points.
- Relevant measurements only when backed by actual data.
- Meaningful charts only when supported by data.
- Tabular numbers for metrics.
- Skeleton loading states matching the page layout.
- Clear empty and error states.
- Responsive sidebar/navigation.
- Remove unnecessary nested cards and generic service-card rows.
- Distinguish verified product capabilities from demos.

Do not invent risk trends, patient counts, or historical data. Do not use simulated data as if it were a real user's medical record.

Audit findings to verify:
- Blurred hero orbs, emoji greeting, pulsing status dots.
- Three repetitive service cards, including demo pages alongside core clinical workflows.
- Lack of risk trend visualization.
- Unaligned numerals and full-screen spinners.

### 7.4 Cardiovascular assessment (`/assessment`)

**Goal:** Make the existing assessment easier to complete without changing the backend input contract.

The audit reports an 11-field CVD assessment with these keys:

`age`, `gender`, `height`, `weight`, `ap_hi`, `ap_lo`, `cholesterol`, `gluc`, `smoke`, `alco`, `active`.

Requirements:

- Keep systolic (`ap_hi`) and diastolic (`ap_lo`) blood pressure separate.
- Group related inputs into clear sections.
- Consider true progressive steps if they reduce cognitive load.
- Provide clear progress and back/continue controls.
- Provide understandable units and field descriptions.
- Validate values without changing the backend's accepted semantics.
- Preserve user input when navigating between steps.
- Display inline validation errors.
- Provide a review step if useful.
- Show derived values only when calculated correctly and clearly labelled.
- Show loading and submission states.
- Prevent accidental duplicate submissions.
- Support guest and authenticated flows.

Critical payload contract:

- Preserve exact backend keys.
- Preserve the existing optional-field behavior.
- Empty optional inputs must continue to be sent as JSON `null` where required.
- Preserve `quality_flags`, `derived_metrics` (`bmi`, `pulse_pressure`, `map`), model version/hash, disclaimer, and other returned fields.
- Do not alter model preprocessing or expected formats.

The audit notes the current UI shows a three-step header but all 11 fields in one long stacked form. If redesigned into actual steps, keep the exact payload contract and ensure no data is lost.

### 7.5 Assessment result (`/result`)

**Goal:** Present the returned prediction clearly, accurately, and responsibly.

Requirements:

- Clear result classification and explanation.
- Explain the distinction between model output, probability/confidence, and medical risk.
- Use accessible labels and supporting text.
- Show relevant input/derived metrics only when present.
- Explain model metadata only when verified.
- Provide next steps and appropriate medical disclaimer.
- Preserve direct reload via `?id=`.
- Preserve AI Simplify behavior and PDF export.
- Include clear loading and error states.
- Do not fabricate a result when the API fails.

A radial/threshold gauge may replace the basic horizontal probability bar only if the underlying value and threshold semantics are verified. Do not visually imply precision that the model does not provide.

**Explainability constraint:** The supplied audit reports no per-patient SHAP endpoint. It reports offline cohort-level permutation/SHAP metrics in `BATCH3B_EXPLAINABILITY_METRICS.json`, including features such as `ap_hi`, `age`, `cholesterol`, `map`, and `bmi`. Any such visualization must be explicitly labelled as global/cohort-level model information. Do not present it as an explanation of an individual user's prediction unless the backend later supplies a validated per-patient explanation.

The audit reports a model metadata endpoint `GET /api/v1/cvd/metadata` and a `HistGradientBoostingClassifier` version `v1.0.0` with `roc_auc 0.79721`. Re-fetch current metadata before displaying these values; do not treat audit-copied values as permanently current.

### 7.6 History (`/history`)

Requirements:

- Preserve paginated current CVD history.
- Preserve the read-only legacy Cleveland history tab if currently supported.
- Preserve Summary and Developer JSON inspection modes.
- Make dates and numerical values easy to scan.
- Provide loading, empty, and error states.
- Provide responsive table/list behavior.
- Do not merge legacy and current model records in a way that misrepresents their meaning.
- Keep result detail links functional.

### 7.7 Profile (`/profile`)

Requirements:

- Preserve existing patient profile read/update behavior.
- Group related fields.
- Use clear labels and validation.
- Provide save success/error feedback.
- Avoid unnecessary cards and badges.
- Respect language, theme, and font-size preferences where applicable.
- Support keyboard and mobile use.

### 7.8 Emergency and hospital discovery (`/emergency`)

The audit reports OpenStreetMap Nominatim + Overpass + Leaflet, `tel:112`/`tel:102`, and external Google Maps directions.

Requirements:

- Make emergency calling actions prominent and accessible.
- Preserve `tel:112` and `tel:102` behavior.
- Support location permission denial and unavailable location.
- Show nearest available results promptly; target an initial five-result experience where supported by the existing query/data source.
- Load further results progressively where supported.
- Provide search and filters.
- Synchronize selected result and map marker.
- Use Leaflet `flyTo`/equivalent map movement carefully.
- Keep list and map usable on mobile.
- Provide clear directions actions.
- Handle empty, loading, stale, and error states.
- Respect map tile contrast and controls in both themes.

**Data integrity limitation:** The audit notes that Overpass `amenity=hospital` records may provide names and coordinates without verified cardiac treatment capabilities. Do not present inferred categories as confirmed specialties. If categorization is inferred from facility names or OSM tags, label it as an estimate and advise users to call the facility to verify services. Never fabricate ratings, prices, distances, opening status, or clinical capability.

### 7.9 AI assistant (`/heart-assistant`)

Requirements:

- Preserve `POST /api/v1/ai/chat`.
- Preserve English, Hindi, and Bengali language support if currently available.
- Preserve AI Simplify fallback where implemented.
- Clear message hierarchy and readable typography.
- Appropriate streaming/loading feedback if supported.
- Retry and error recovery.
- Accessible input and send controls.
- Keyboard support.
- Mobile-friendly composer and message list.
- Avoid excessive cards, sparkle icons, and decorative gradients.
- Do not present the assistant as a substitute for a qualified clinician.

### 7.10 Health awareness and HeartExplorer (`/health-awareness`)

Requirements:

- Improve readability and content hierarchy.
- Preserve multilingual content if available.
- Keep interactive anatomy content understandable and accessible.
- Use appropriate imagery and captions.
- Avoid decorative card repetition and inconsistent warm backgrounds.
- Do not invent clinical facts.

### 7.11 Demo pages and doctor dashboard

The audit identifies `/find-doctors`, `/heart-resources`, `/live-health`, and `/doctor-dashboard` as demo-oriented or locally simulated features.

Requirements:

- Make demo/sample/simulated status clear wherever users could mistake it for live clinical data.
- Do not present hardcoded sample doctors as verified doctors.
- Do not present simulated wearable readings as actual device telemetry.
- Do not present localStorage demo bookings as confirmed appointments.
- Replace blocking `alert()` calls with accessible in-app feedback.
- Keep these features visually consistent with the main application.
- Do not promote demo pages as verified clinical services without a product/backend change.

### 7.12 404 and debug routes

- Replace the inline unstyled fallback with a proper accessible 404 page.
- Provide a clear route back to a useful destination.
- Audit `/gemini-test` and other debug routes. Do not expose broken debug functionality in normal navigation.
- Verify all route references before removing a route or source file.

---

## 8. Navigation and application shell

### 8.1 Public navigation

- Logo links to `/`.
- Navigation is concise and relevant.
- Mobile menu is accessible and keyboard-operable.
- Avoid unused links.
- Active states are clear.
- No decorative pills or status dots.

### 8.2 Authenticated navigation

The existing sidebar reportedly has MAIN, SERVICES, and ACCOUNT groups. Reorganize based on user tasks and distinguish core/verified workflows from demo features.

- Preserve all useful routes.
- Do not silently remove accessible functionality.
- Use consistent Lucide icons.
- Provide active-route state.
- Support mobile drawer behavior.
- Ensure fixed/floating controls do not collide with chat composer, map, or mobile bottom actions.

### 8.3 Global controls and settings

Preserve existing theme, language, font size, high contrast, reduced motion, notification, and reminder preferences where implemented. Consolidate duplicate styling/logic carefully rather than removing persisted settings.

Add a skip-to-content link and ensure primary page content has a `<main>` landmark.

---

## 9. Interaction and motion requirements

### 9.1 Motion philosophy

Motion must support feedback, hierarchy, transitions, and comprehension. Do not animate everything.

Potential tools:
- CSS transitions for simple interactions.
- React state-driven transitions.
- `IntersectionObserver` for limited, nonessential reveals.
- GSAP only if a complex timeline materially improves a specific experience.
- Lenis only if smooth scrolling improves the public site without harming accessibility or browser behavior.
- React Bits only for selected components that fit the established design system.

The supplied audit reports GSAP, Lenis, and Recharts are not installed. Prefer existing CSS and SVG capabilities where sufficient. Do not add dependencies without justification. The audit specifically suggests React SVG gauges/charts and CSS/IntersectionObserver motion as a lower-dependency option.

### 9.2 Animation principles

Use these selectively:

- Squash and stretch: subtle compression/extension for expressive interactions.
- Anticipation: small preparatory movement before a major transition.
- Staging: one dominant focal point at a time.
- Pose to pose: explicit, understandable start/end states.
- Follow through: secondary details settle after the main movement.
- Slow in/slow out: natural easing.
- Arcs: curved paths where they feel natural.
- Secondary action: supporting movement that does not compete.
- Snappy timing: routine interaction feedback generally under 300 ms.
- Exaggerated feedback: important state changes should register without becoming disruptive.
- Solid drawing/3D: controlled depth and dimensionality.
- Overall appeal: consistency and polish across the whole product.

### 9.3 Motion timing guidance

| Interaction | Suggested duration |
|---|---:|
| Hover/focus | 100–150 ms |
| Button feedback | 120–180 ms |
| Dropdown | 150–220 ms |
| Modal | 180–250 ms |
| Page transition | 200–300 ms |
| Hero sequence | 400–800 ms |

Use consistent easing, such as the audit's suggested `cubic-bezier(0.22, 1, 0.36, 1)` for appropriate entrance transitions.

### 9.4 Motion restrictions

- Remove continuous ambient orb drift.
- Remove infinite decorative pulsing loops.
- Do not fade every section on scroll.
- Do not use scroll-jacking.
- Do not block interaction while an animation runs.
- Make animations interruptible.
- Honor `prefers-reduced-motion` and the existing persisted reduced-motion preference (`html[data-hc-reduced-motion="true"]` per audit).
- Frequently used actions should have less motion than one-time hero storytelling.

### 9.5 Page-specific motion

- Assessment: subtle step transition.
- Result: calibrated SVG gauge motion and restrained numerical reveal.
- Dashboard/history: chart reveal only when it improves comprehension.
- Emergency: map `flyTo` and selected result synchronization.
- Sidebar/settings: crisp drawer transitions.
- Homepage: one distinctive hero animation, not many simultaneous effects.

---

## 10. UX laws and behavioral principles

Apply these as decision-making heuristics, not as a checklist to force into every page.

### Interaction and response

- **Fitts's Law:** Important targets should be easy to reach and large enough to activate.
- **Hick's Law:** Reduce unnecessary choices.
- **Doherty Threshold:** Provide immediate feedback; aim for perceived response under roughly 400 ms where possible.
- **Postel's Law:** Accept reasonable input variation while returning validated, consistent output.
- **Jakob's Law:** Follow familiar conventions.
- **Frequency of Use:** Frequently used actions should be efficient and minimally animated.
- **Amazon Safe Triangle:** Preserve predictable pointer movement for nested menus.

### Cognitive load and grouping

- **Miller's Law:** Group related information into manageable chunks.
- **Law of Proximity:** Keep related items close.
- **Law of Similarity:** Similar components should look and behave similarly.
- **Law of Common Region:** Use containers when they clarify relationships.
- **Uniform Connectedness:** Use visual connection where it clarifies grouping.
- **Law of Prägnanz:** Prefer simple, understandable forms.
- **Tesler's Law:** Let the application carry complexity where possible.
- **Progressive Disclosure:** Reveal advanced options when needed.
- **Recognition over Recall:** Show choices and context rather than requiring memorization.
- **Cognitive Load:** Remove elements that add effort without value.
- **Occam's Razor:** Prefer the simpler effective solution.
- **Pareto Principle:** Prioritize the small set of features users use most.

### Attention, memory, and motivation

- **Von Restorff Effect:** Make genuinely important actions distinguishable.
- **Serial Position Effect:** Place critical items thoughtfully, especially at the beginning/end of sequences.
- **Aesthetic-Usability Effect:** Visual quality matters but cannot replace usability.
- **Peak-End Rule:** Make key moments and task completion clear and reassuring.
- **Zeigarnik Effect:** Show unfinished task progress without creating anxiety.
- **Goal-Gradient Effect:** Make progress visible.
- **Parkinson's Law:** Avoid unnecessary workflow length.
- **Paradox of the Active User:** Teach in context rather than relying on manuals.
- **Default Effect:** Use sensible defaults, but never assume unknown medical values.
- **Frequency of Use:** Keep repeated workflows efficient.

If principles conflict, prioritize user comprehension, accessibility, and safety.

---

## 11. Advanced interaction requirements

Implement only where the feature and architecture justify it.

### 11.1 Loading and performance

- Skeleton loaders that match final content geometry.
- Stale-while-revalidate for suitable cached information.
- Pre-render/static generation only where compatible with the current Vite architecture and useful for public pages.
- BlurHash or lightweight placeholders only where image loading benefits.

### 11.2 Navigation and controls

- Command menu, preferably `Cmd/Ctrl + K`, if it provides meaningful shortcuts.
- Contextual shortcut hints.
- Swipe-to-dismiss sheets on mobile where gesture conflicts are avoided.
- Predictable back navigation.
- Larger effective hit areas for small controls.
- Amazon Safe Triangle for nested pointer menus.

### 11.3 Feedback and data integrity

- Optimistic updates only for safe, reversible operations.
- Roll back optimistic UI when the server rejects an operation.
- Undo toasts for reversible destructive actions.
- Idempotency keys for important server mutations where backend support exists.
- Do not claim assessment success before the server confirms it.
- Do not implement frontend-only idempotency and assume it guarantees server-side deduplication.

### 11.4 Transitions and numbers

- View transitions only where supported and appropriate, with fallback.
- Interruptible animations.
- Consistent corner geometry.
- Tabular numerals for data.

### 11.5 Mobile and authentication

- Safe-area insets for notches and system bars.
- OTP autofill only if the current authentication flow uses one-time codes.
- Dialogs/sheets sized for mobile.
- Swipe gestures must not block scroll, form input, or essential actions.

---

## 12. Responsive design requirements

Every route must be usable on:

- Large desktop.
- Standard desktop.
- Laptop.
- Tablet.
- Mobile.
- Small mobile.

Test at minimum:
- 1440 px desktop.
- 1024 px tablet/small desktop.
- 768 px tablet.
- 390 px mobile.
- 375 px mobile.

Requirements:

- No horizontal page overflow.
- No clipped text or controls.
- No overlapping floating controls.
- Navigation adapts to screen size.
- Forms are comfortable to complete.
- Tables have a mobile strategy (responsive columns, scroll container scoped to the table, or list presentation).
- Charts remain legible.
- Modals and drawers fit the viewport.
- Map controls and emergency actions remain reachable.
- Touch targets are sufficiently large.
- Use safe-area insets where needed.

Do not simply scale down the desktop design. Reconsider hierarchy and interaction for mobile.

---

## 13. Accessibility requirements

Target WCAG 2.2 AA where applicable.

Requirements:

- Semantic HTML.
- `<main>` landmark on pages.
- Skip-to-content link.
- Correct heading hierarchy.
- Associated labels and inputs.
- Accessible names for icon-only controls.
- Keyboard navigation.
- Visible `:focus-visible` indicators.
- Dialog focus management.
- Screen-reader-friendly status/error announcements.
- Sufficient color contrast in both themes.
- Do not rely on color alone.
- Accessible charts/tables with textual context.
- Reduced-motion support.
- High-contrast preference support.
- Correct button/link semantics.
- No blocking `alert()` for ordinary application feedback.

---

## 14. SEO, metadata, assets, and performance

### 14.1 Metadata

- Dynamic document title per route.
- Route-appropriate meta descriptions.
- Open Graph and Twitter metadata where appropriate.
- Favicon.
- Meaningful page headings.
- Correct canonical/robots behavior where relevant and supported.
- Custom 404 page.

Do not duplicate the same title/description across every page.

### 14.2 Asset optimization

- Audit image usage before removal.
- Compress oversized assets.
- Use responsive image sizes.
- Prefer modern image formats where practical.
- Lazy-load noncritical images.
- Provide width/height or aspect ratio to avoid layout shifts.
- Avoid downloading a multi-megabyte image for a small visual.
- Do not use unverified external image URLs.

### 14.3 Routing and bundle performance

The audit reports all pages are eagerly imported and no route-level `React.lazy`/`Suspense` code splitting exists. Consider lazy loading route-level pages, with a consistent loading fallback. Verify route behavior and chunk sizes after implementation.

### 14.4 CSS migration safety

The existing CSS surface is large. Do not enable Tailwind Preflight or reorganize all styles in one uncontrolled change. Plan CSS layers and migrate incrementally. Compare all pages before/after. Preserve existing behavior while introducing tokens and shared primitives.

---

## 15. Backend, API, model, and data preservation

This redesign is primarily frontend work. Preserve all existing contracts.

### 15.1 API routing

Maintain relative `/api/v1/...` calls so the Vite development proxy and production deployment rewrites continue to work. Do not hardcode localhost production endpoints.

### 15.2 Authentication

Preserve:
- Login and registration.
- Current-user lookup.
- Password recovery/reset.
- Bearer token behavior.
- Existing 401 cleanup/session handling.

### 15.3 CVD prediction

Preserve:
- Guest `POST /api/v1/cvd/predict`.
- Authenticated `POST /api/v1/cvd/assessments`.
- Exact 11 feature keys.
- Nullable optional input behavior.
- Quality flags.
- Derived metrics.
- Model version and SHA-256 metadata.
- Full disclaimer.
- Existing response parsing.

### 15.4 History and legacy compatibility

Preserve:
- `?id=` result deep-link/reload.
- Current CVD history pagination.
- Legacy Cleveland read-only history compatibility.
- Summary and Developer JSON views.
- PDF export compatibility.

### 15.5 PDF export

Do not break `generateMedicalPdf.js` or its previously fixed report layout. Preserve disclaimer, model name/version, full SHA-256, quality flags, and legacy compatibility.

### 15.6 Gemini chat

Preserve `/api/v1/ai/chat`, language behavior, and existing AI Simplify fallback.

### 15.7 Maps and emergency

Preserve Nominatim, Overpass, Leaflet, emergency `tel:` links, and external directions behavior unless a verified issue requires a carefully documented change.

### 15.8 User preferences

Preserve persisted:
- Theme.
- Language.
- Font size.
- High contrast.
- Reduced motion.
- Notifications.
- Daily reminders.

Do not overwrite user preferences during a theme redesign.

---

## 16. Known regression risks and required safeguards

1. **Tailwind Preflight vs legacy CSS:** Introducing `@import "tailwindcss";` may reset margins, headings, buttons, and form defaults while thousands of legacy CSS rules remain. Migrate incrementally and verify.
2. **CVD schema drift:** Progressive assessment UI must preserve exact keys and null handling.
3. **Auth/guest and PDF compatibility:** Keep guest/auth endpoints, 401 cleanup, legacy support, and PDF layout.
4. **Theme rollout:** Dark-first changes must preserve saved preferences and light theme; verify charts and Leaflet controls in both themes.
5. **Relative API proxy:** Keep relative `/api/v1/...` calls.
6. **Demo vs production confusion:** Label sample/simulated data clearly.
7. **Explainability overclaim:** No per-patient SHAP UI unless a validated endpoint exists.
8. **Hospital capability overclaim:** OSM facility categories are not proof of specialist services.
9. **Floating controls:** Check collision with chat footer, maps, and mobile bottom bars.
10. **Asset deletion:** Confirm assets are unused before removing them.
11. **Route cleanup:** Confirm no imports/deep links depend on a route before removal.
12. **CSS consolidation:** Avoid a one-shot rewrite that breaks unrelated pages.

---

## 17. Implementation plan and acceptance gates

### Phase 0 — Confirm current baseline

- Re-run repository and route inventory.
- Confirm current working tree and Git status.
- Confirm current API contracts.
- Confirm current model metadata and available explainability.
- Confirm demo vs production features.
- Identify existing tests and build scripts.
- Record current screenshots at key viewport sizes.

**Gate:** No code changes until the implementation agent understands the current project and identifies regression risks.

### Phase 1 — Design foundation

- Define theme and semantic color tokens.
- Define typography, spacing, radius, shadow, and motion tokens.
- Establish shared buttons, inputs, badges, cards/surfaces, dialogs, toasts, skeletons, and page headers.
- Fix Tailwind v4 integration only with a safe CSS migration plan.
- Consolidate duplicate font and accessibility styles.
- Add metadata helper and route-level loading shell.
- Implement accessible 404 page.
- Add skip link and page landmarks.

**Gate:** Tokens and shared primitives work in both themes without breaking legacy pages.

### Phase 2 — Navigation and application shell

- Refine public navigation and mobile menu.
- Refine authenticated sidebar groups.
- Separate verified clinical workflows from demos.
- Fix floating control positioning.
- Consolidate theme/settings controls.
- Preserve persisted preferences.

**Gate:** All intended routes remain reachable and navigation is keyboard/mobile usable.

### Phase 3 — Homepage and authentication

- Redesign homepage.
- Correct inaccurate copy based on current backend/model truth.
- Optimize hero imagery.
- Unify login/register/forgot/reset.
- Fix labels, validation, password controls, and nonfunctional controls.

**Gate:** Public and auth journeys work on desktop/mobile and preserve API behavior.

### Phase 4 — Core clinical workflows

- Dashboard.
- Assessment.
- Result.
- History.
- Profile.
- Charts and loading states.
- PDF export and deep-link checks.
- Metadata/explainability truthfulness.

**Gate:** Guest and authenticated assessment flows, result reload, history, profile, and PDF all work.

### Phase 5 — Emergency, assistant, education, and demo modules

- Emergency/hospital search.
- Map/list synchronization.
- AI assistant.
- Health awareness and HeartExplorer.
- Doctor/resource/live-monitoring demos.
- Replace browser alerts with accessible feedback.
- Clearly label simulated data.

**Gate:** Existing integrations still work and demo functionality is not misrepresented.

### Phase 6 — Final QA

- Responsive review.
- Accessibility review.
- Theme parity.
- Functional regression.
- Lint/build/test.
- Bundle/performance check.
- Final report.

**Gate:** No known critical regressions; unresolved limitations documented.

---

## 18. Acceptance criteria

The redesign is acceptable only when the following are true.

### Visual consistency
- [ ] Shared color, typography, spacing, radius, shadow, and motion tokens exist.
- [ ] All pages use a coherent design language.
- [ ] Cream backgrounds, decorative glow orbs, sparkle pills, and unnecessary pulsing dots are removed.
- [ ] Instrument Serif is not used.
- [ ] Excessive cards and repetitive three-icon layouts are removed.
- [ ] Icons use consistent Lucide React iconography.
- [ ] Both themes are legible and complete.

### Navigation and page structure
- [ ] Logo is clickable.
- [ ] Mobile menu works.
- [ ] No unused navigation is presented.
- [ ] Footer links work.
- [ ] Custom 404 page exists.
- [ ] Page titles and descriptions are route-specific.
- [ ] Favicon is present.
- [ ] Main landmarks and skip link exist.

### Functional integrity
- [ ] Login/register/password recovery still work.
- [ ] Guest and authenticated assessment still work.
- [ ] Exact assessment payload contract is preserved.
- [ ] Result deep-link reload works.
- [ ] History pagination and legacy view still work.
- [ ] PDF export still works.
- [ ] Gemini chat still works.
- [ ] Emergency dial links and maps still work.
- [ ] Profile update and preferences still work.
- [ ] Every visible button performs its stated action.
- [ ] Success, loading, empty, and error states are present where relevant.

### Medical truthfulness
- [ ] No fabricated metrics or claims.
- [ ] Prediction is not described as a diagnosis.
- [ ] Probability/confidence is not conflated with clinical risk.
- [ ] Global feature importance is not presented as per-patient explanation.
- [ ] Demo/simulated data is labelled.
- [ ] OSM-inferred hospital specialties are not presented as verified.

### Responsive and accessible
- [ ] No horizontal page overflow at required widths.
- [ ] No mobile control collisions.
- [ ] Forms and tables work on mobile.
- [ ] Keyboard navigation works.
- [ ] Focus states are visible.
- [ ] Labels and accessible names are present.
- [ ] Reduced-motion preference is honored.
- [ ] Color is not the sole carrier of status.

### Engineering
- [ ] `npm run lint` passes, or remaining failures are explicitly documented.
- [ ] `npm run build` passes.
- [ ] Relevant existing tests pass.
- [ ] No secrets are added to frontend code.
- [ ] No unintended backend/database/model changes.
- [ ] New dependencies are justified.
- [ ] No destructive Git operations were performed.

---

## 19. Implementation-agent operating instructions

The coding agent must:

1. Inspect the repository before editing.
2. Work in the existing project structure.
3. Use the current implementation as the source of truth.
4. Preserve working functionality and API contracts.
5. Avoid unnecessary rewrites and dependencies.
6. Avoid deleting files/routes until references are verified.
7. Avoid fabricated data and placeholder interactions.
8. Keep backend/model/database changes out of scope unless necessary and justified.
9. Implement, not merely describe, the approved work.
10. Test after each meaningful phase.
11. Report actual test results; never claim unverified success.
12. Keep changes reviewable and phase-oriented.
13. Stop and explain if a requested change would compromise data integrity, medical truthfulness, or a working integration.

### Final deliverable from the implementation agent

Provide a concise implementation report containing:

- Pages and components changed.
- Design tokens and shared primitives introduced.
- Functional behavior preserved.
- Bugs fixed.
- Accessibility and responsive improvements.
- Dependencies added/removed and reasons.
- Commands/tests executed and their actual results.
- Remaining issues and known limitations.
- Any backend coordination required.

---

## 20. Final product quality bar

HeartGuard AI must feel like one cohesive product—not a collection of unrelated templates, cards, gradients, and animations.

The visual experience should be premium, but its most important qualities are clarity, accessibility, reliability, and responsible health communication.

**Build a cohesive healthcare product, not merely a beautiful interface.**
