# Event sign-up

Issue: [#2129](https://github.com/ProteinDeficientsAnonymous/pda/issues/2129)

Who can RSVP, how, and what they see. Statuses are defined in [user-states.md](../../.claude/docs/user-states.md).

The public form only takes RSVPs for official events that are public, active, upcoming and have RSVPs on. "Public events" below means those.

## User stories

| Who | Can RSVP to | How | What they see |
|---|---|---|---|
| Active member | any event they can see | signed in | the public form's phone step sends them to sign in, then back to the event |
| Tentative member | official and club events | signed in | same as an active member; community events look the way a visitor sees them |
| Attendance-paused member | official and club events | signed in | same as tentative |
| New non-member | public events | public form | phone step, then the full form; a confirmation email with a `/my-rsvps` link |
| Returning non-member | public events | link emailed by the phone step | "we recognized your number", then `/my-rsvps` with their details already on file |
| Rejected applicant | nothing until they re-apply | none | the form refuses with a generic "couldn't set up your rsvp"; they can still cancel from `/my-rsvps` |
| Archived ex-member | public events | link emailed by the phone step | same as a returning non-member; they stay archived |
| Guidelines-paused member | nothing | none | sent to sign in, which says the membership is paused after the right password |
| Archived and guidelines-paused (banned) | nothing | none | same as guidelines-paused, with no invitation to rejoin |

Details that apply to more than one row:

- **Email on file.** The server refuses a form submit for that phone (`rsvp_link_emailed`) and emails the link, so skipping the phone step doesn't get around it.
- **No email on file.** A returning non-member or archived person without an email gets the full form instead of a link. The email they type isn't saved to the existing account, since anyone could type their number, so they get no confirmation email. The response shows only what a visitor sees, not their saved name or answers.
- **Known email, new phone.** An archived person's email with a different phone gets the generic refusal. The form never says the email belongs to an archived account.
- **Pausing someone archived.** A guidelines pause cancels their upcoming public RSVPs and their `/my-rsvps` link stops working. An attendance pause changes neither.
- **Rejoining.** Coming back from archived keeps their RSVPs. Their `/my-rsvps` link is revoked because they can sign in.

## Recommended approach

One property, `User.can_use_public_rsvp`, answers the question: no guidelines pause, and either archived or never a member. The phone check, form submit, link resend and `/my-rsvps` tokens all read it, so they can't disagree. Anyone it refuses is told to sign in.

Banned people get the guidelines-paused answer everywhere. A separate "you're banned" answer would tell anyone who types their number.

### Alternatives considered

1. **Fix each check in place.** Smallest change, but separate copies of the rule are how the phone check and submit came to disagree.
2. **Move archived people back to `none`.** The public form would work with no rule change, but it loses the archive history and `status_before_archive`, which is where a ban is kept.
3. **A shorter in-page form for recognized numbers.** Saves the trip to the inbox, but shows that a number is on file and lets anyone RSVP as that person. The emailed link proves who they are.

### Tradeoffs

- Someone archived who lost access to their old email can't use the link. An admin has to update the email.
- The phone step still tells members and non-members apart, as it did before.
