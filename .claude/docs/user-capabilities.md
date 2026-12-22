# User capabilities

What each user type can do, as the backend enforces it. For how people move between types, see [user-states.md](user-states.md).

- **visitor** — not signed in.
- **public rsvper** — `membership_status=none`; RSVP'd through the public form, uses a `/my-rsvps` token link, never signs in. Archived people without a guidelines pause RSVP the same way and stay archived. A token link resolves only while `User.can_use_public_rsvp` holds (`none` or archived, and no guidelines pause); RSVP emails to anyone who can sign in carry no link.
- **limited** — signed in without full access: tentative or attendance-paused. Both get the same access, though attendance-paused users still hold membership (`is_member`) and the member role.
- **member** — `membership_status=active_member`. Elevated roles add the permissions further down.

Guidelines-paused, archived and `none` users can't sign in. They can still browse as a visitor. A member, limited or guidelines-paused number, archived or not, is sent to login from the public RSVP form and gets no `/my-rsvps` manage link; a guidelines-paused number that isn't archived is told "already a member" by the join form; login only says they're paused after the right password, so nobody learns it from a phone number alone. A new number with an email already on file gets `email_has_account` when that account can sign in, or `email_on_other_rsvp` when it's a public rsvper, both asking them to make sure the phone number is right; nothing is emailed; past three of these an hour per account, and for archived accounts, the form falls back to the generic `rsvp_could_not_be_created`.

A rejected applicant can't sign in or public-RSVP (the form and `/my-rsvps` both refuse with the generic `rsvp_could_not_be_created`) until they submit a new join request. From `/my-rsvps` they can still mark can't go or cancel. Who can RSVP and what they see, state by state: [event-signup.md](../../docs/specs/event-signup.md). An archived user, including a tentative person an admin archived, can submit the join form again; marking that request tentative or approving it restores the account. A guidelines pause on the archived account survives a new join request, so they still can't sign in: that is how to [ban someone](user-states.md#banning-someone).

## Events

| | visitor | public rsvper | limited | member |
|---|---|---|---|---|
| see public events | ✅ | ✅ | ✅ | ✅ |
| see members-only events | ❌ | ❌ | official/club only | ✅ |
| see invite-only events | ❌ | ❌ | if invited | if invited, or hosting |
| see location, whatsapp/partiful links | ❌ | official events open to public RSVP, via token link | official/club only | ✅ |
| RSVP | official public events, via public form (becomes a public rsvper); not after a rejected join request | same, managed at `/my-rsvps` | official/club only | ✅ |
| see guest list | ❌ | events they RSVP'd to | events they RSVP'd to | events they RSVP'd to |
| comment | ❌ | events they RSVP'd to | official/club events they RSVP'd to | events they RSVP'd to |
| create events | ❌ | ❌ | ❌ | community + drafts; official/club need a tag permission |
| co-host | ❌ | ❌ | ❌ | ✅ |
| invite members | ❌ | ❌ | ❌ | hosts and `manage_events`; RSVP'd guests if the event allows all members |
| download one event's `.ics` | public fields | public fields | full, even for community events (see open questions) | full |

On a community event, a limited user sees exactly what a visitor sees and can't act on it (`community/events/limited_access.py`). Hosts, co-hosts and `manage_events` holders can always see guests and comment. They can only add or invite people who could see the event: never archived, guidelines-paused or `none` users (a public rsvper already on the list stays manageable, and so does an archived person who RSVP'd since archiving), and limited users only on official/club events (`can_be_guest`).

A pause drafts the events someone hosts alone and drops their host spot, leaving the draft hostless. As creator they can still open a hostless draft, while paused and after a restore, but can't edit, publish or rsvp to it: a restore doesn't return the host spot. A creator a host removed can't open the draft. A `manage_events` holder can publish it or invite them back as co-host. The drafts list and the detail page share one rule (`community/events/_hosts.py`).

## People

| | visitor | public rsvper | limited | member |
|---|---|---|---|---|
| member directory | ❌ | ❌ | ❌ | ✅ |
| member profiles | ❌ | ❌ | ❌ | ✅ |
| member search (co-host / invite picker) | ❌ | ❌ | ❌ | ✅ |

Directory and search both respect each member's `show_phone`, `show_email`, `show_birthday` and `hide_last_name`.

## Content and account

| | visitor | public rsvper | limited | member |
|---|---|---|---|---|
| public pages, FAQ, public surveys | ✅ | ✅ | ✅ | ✅ |
| members-only pages and surveys | ❌ | ❌ | ✅ | ✅ |
| event feedback survey | per-attendee token link | per-attendee token link | per-attendee token link | per-attendee token link |
| calendar subscription feed | ❌ | ❌ | ✅ | ✅ |
| weekly / monthly digest emails | ❌ | ❌ | ✅ | ✅ |
| suggestion box (`/suggestions`): send notes, answer open questions, read recaps | ❌ | ❌ | ✅ | ✅ |
| hold roles | ❌ | ❌ | attendance-paused keep the member role | ✅ |

"Members-only" pages and surveys only check that someone is signed in, so limited users see them too. The suggestion box is the same: any signed-in member or limited user can use it.

## Elevated permissions

Granted through roles; only members can hold roles. The admin role has every permission.

| Permission | Unlocks |
|---|---|
| `manage_users` | edit, pause, attendance-pause, archive and hard-delete members; ban an ex-member by guidelines-pausing their archived account from the archived tab; archive tentative people, which closes their join request; assign roles |
| `manage_roles` | create, edit and delete roles |
| `view_audit_log` | read the audit log (`GET /api/audit/`) |
| `approve_join_requests` | vet join requests: tentative, approve, reject, un-reject |
| `manage_events` | edit any event, see every guest list and questionnaire response, comment anywhere |
| `tag_official_event` / `tag_club_event` | create or retag official / club events |
| `edit_guidelines`, `edit_faq`, `edit_in_person_policy`, `edit_homepage`, `edit_join_questions`, `edit_speech_template` | edit that content |
| `manage_surveys` | create and edit surveys |
| `manage_suggestions` | read the suggestion box inbox, add and close box questions, publish recaps |
| `manage_event_planning` | set up planning years and slots, see the planning grid, propose and withdraw planners; includes `view_event_planning` |
| `view_event_planning` | fill in planning availability, commit to or decline proposed slots, see own slots and teammates, see the schedule grid read-only (minus drafts), commit to a proposed slot from their own grid row |
| `manage_documents` | read and edit internal docs |
| `import_payments` | import and verify cash app payments |

Club reps (assigned on `/admin/clubs`) can create and retag club events for their own clubs without `tag_club_event`, and get monthly reminder emails.

Source of truth: `backend/users/permissions.py` (`PermissionKey`), mirrored in `frontend/src/models/permissions.ts`.

## Open questions

- The calendar feed doesn't apply the limited-user filter. A limited user can mint a feed token, and the feed then includes every active event (except invite-only events they aren't on) with full location and links (`community/events/calendar.py`) ([#2246](https://github.com/ProteinDeficientsAnonymous/pda/issues/2246)).
- `/events/{id}/ics/` checks visibility but skips `event_viewer_for`, so a limited user gets location and links for a members-only community event by id — the event page itself hides them ([#2247](https://github.com/ProteinDeficientsAnonymous/pda/issues/2247)).
