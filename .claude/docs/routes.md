# Routes (React Router)

Source of truth: `frontend/src/router/routes.tsx`. All lazy-loaded screens sit under `AppShell` except auth edge routes.

## Public (no `RequireAuth`)

| Path | Screen |
|------|--------|
| `/` | Landing |
| `/join` | Join request form |
| `/join/success` | Join success |
| `/calendar` | Community calendar (member details gated inline) |
| `/events/:id` | Event detail (member details gated inline) |
| `/events/:id/edit` | Event edit (form handles auth; backend may 401) |
| `/events/:id/manage-rsvps` | Host/co-host guest management (rsvp-enabled events, including after they end) |
| `/events/:id/responses` | Host/co-host rsvp question responses + tallies |
| `/events/:id/speech` | Co-hosts or `manage_events` holders on an official event: fill in the speech blanks + read it aloud (authed; backend 403s others, 404s non-official) |
| `/events/add` | Create event |
| `/surveys/:slug` | Public / members survey |
| `/feedback#<token>` | Public event feedback (anonymous; token in hash) |
| `/donate` | Donate |
| `/install` | Install / PWA |
| `/faq` | FAQ |

## Auth-only (no `AppShell` chrome grouping — still top-level routes)

| Path | Screen |
|------|--------|
| `/login` | Login |
| `/magic-login/:token` | Magic login consume |
| `/onboarding` | First-login onboarding |
| `/new-password` | Password reset completion |

## Authed (`RequireAuth`)

| Path | Screen |
|------|--------|
| `/guidelines` | Guidelines |
| `/settings` | Settings (profile, accessibility, **calendar ICS feed**) |
| `/suggestions` | Suggestion box (members send notes, anonymous by default; answer open questions) |
| `/walls` | Idea walls you're on (invite-only; menu item shows only with `has_idea_walls`) |
| `/walls/:id` | One idea wall: notes, +1s, recap; 404 for anyone not on it |
| `/profile` | Profile |
| `/volunteer` | Volunteer |
| `/day-of` | Day-of guide for official events (members read; `manage_event_planning` edits) |
| `/connect/authorize?request=<id>` | MCP consent screen (allow/deny an AI app); logged-out users return via `/login?redirect=` |
| `/docs` | Docs index (**manage_documents**: folder/doc admin) |
| `/docs/:id` | Doc detail / editor |
| `/events/mine` | My events |

## Admin hub

| Path | Screen |
|------|--------|
| `/admin` | Admin hub (tiles by permission) |

## Permissioned

| Path | Permission |
|------|------------|
| `/members` | `manage_users` |
| `/members/:id` | `manage_users` (member detail, roles, magic link) |
| `/join-requests` | `approve_join_requests` |
| `/events/manage` | `manage_events` |
| `/admin/flagged-events` | `manage_events` |
| `/admin/clubs` | `manage_events` (add/edit/delete clubs) |
| `/admin/whatsapp` | `manage_whatsapp` |
| `/admin/join-form` | `edit_join_questions` |
| `/admin/event-speech` | `edit_speech_template` (speech template + open roles) |
| `/admin/planning` | `view_event_planning` or `manage_event_planning` (availability + my slots; grid and slot editor need `manage_event_planning`) |
| `/admin/surveys` | `manage_surveys` |
| `/admin/surveys/new` | `manage_surveys` |
| `/admin/surveys/:id` | `manage_surveys` |
| `/admin/surveys/:id/responses` | `manage_surveys` (raw responses + **poll tallies / finalize**) |
| `/admin/surveys/:id/preview` | `manage_surveys` (read-only preview — never submits) |
| `/admin/suggestions` | `manage_suggestions` (suggestion box inbox) |

## Catch-all

| Path | Screen |
|------|--------|
| `*` | `NotImplemented` (“coming soon”) — unknown paths only |

## Router errors

Route render errors bubble to `RootRouteError` (`frontend/src/router/RootRouteError.tsx`), which reports to `/api/community/error-report/`.
