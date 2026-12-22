"""Seed the staging deploy with events, single-permission roles, and matching users."""

import os
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from users.models import MembershipStatus, PublicRsvpToken, User
from users.permissions import PermissionKey
from users.roles import Role

from community.dev_tools.seed_guard import is_seed_allowed
from community.models import Event, EventComment, EventType, JoinRequest, RSVPStatus

from ._seed_clubs import seed_clubs
from ._seed_join_requests import seed_join_form_questions, seed_join_requests
from ._seed_shared import (
    apply_rsvp,
    default_role,
    get_or_create_seed_user,
    questionnaire_snapshot,
    seed_event_rsvp_questions,
    seed_events,
)
from ._seed_staging_data import (
    NON_MEMBER_EVENT_TITLE,
    PASSWORD,
    PRIVACY_SPECS,
    STAGING_EVENTS,
    cond_email,
    cond_phone,
    condition_combinations,
    condition_label,
    nonmember_email,
    nonmember_phone,
    onboarded_member_defaults,
    perm_email,
    perm_phone,
    privacy_email,
    privacy_phone,
    reset_member_email,
    reset_member_phone,
)
from ._seed_staging_feedback import reset_staging_feedback, seed_staging_feedback
from ._seed_staging_rsvps import (
    MEMBER_RSVP_SPECS,
    NON_MEMBER_SPECS,
    STAGING_EVENT_RSVP_QUESTIONS,
    TOKEN_EXPIRED,
    TOKEN_NONE,
)
from ._seed_staging_statuses import seed_status_people

# Block 04 holds users created by approving seeded join requests; reset must clear it too.
SEEDED_PHONE_PREFIXES = tuple(f"+1702555{block:02d}" for block in range(1, 8))


class Command(BaseCommand):
    help = "Seed staging with events, single-permission roles, and matching users."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true", help="Delete staging-scoped rows first."
        )
        parser.add_argument(
            "--force", action="store_true", help="Run even if the environment is not staging."
        )

    def handle(self, *args, **options):
        env_name = os.environ.get("RAILWAY_ENVIRONMENT_NAME")
        self.stdout.write(f"detected environment: {env_name or 'local/unset'}")
        if not is_seed_allowed(env_name, force=options["force"]):
            raise CommandError(
                f"refusing to seed in environment '{env_name}'. pass --force to override."
            )

        with transaction.atomic():
            if options["reset"]:
                self._reset()
            roles = self._seed_perm_roles()
            perm_users = self._seed_perm_users(roles)
            status_people = seed_status_people(self.stdout)
            cond_users = self._seed_condition_users()
            self._seed_privacy_users()
            self._seed_reset_member()
            admin = perm_users[0] if perm_users else None
            events = self._seed_events(admin)
            rsvp_questions = self._seed_event_rsvp_questions(events)
            self._seed_member_rsvps(cond_users, events, rsvp_questions)
            non_members = self._seed_non_members(events, rsvp_questions)
            seed_staging_feedback(
                self.stdout, admin, {e.title: e for e in events}, perm_users + cond_users
            )
            questions = seed_join_form_questions(self.stdout)
            seed_clubs(self.stdout)
            join_requests = seed_join_requests(self.stdout, admin, questions)
        self._print_summary(
            {
                "roles": roles,
                "perm_users": perm_users,
                "cond_users": cond_users,
                "events": events,
                "non_members": non_members,
                "join_requests": join_requests,
                "status_people": status_people,
            }
        )

    def _reset(self) -> None:
        reset_staging_feedback()
        Event.objects.filter(title__startswith="[staging] ").delete()
        Event.objects.filter(title=NON_MEMBER_EVENT_TITLE).delete()
        seeded = Q()
        for prefix in SEEDED_PHONE_PREFIXES:
            seeded |= Q(phone_number__startswith=prefix)
        # EventComment.author is PROTECT: comments left on real events block the user delete.
        EventComment.objects.filter(author__in=User.objects.filter(seeded)).delete()
        User.objects.filter(seeded).delete()
        Role.objects.filter(name__startswith="perm: ").delete()
        JoinRequest.objects.filter(seeded).delete()
        self.stdout.write("  reset: removed staging-scoped rows")

    def _seed_perm_roles(self) -> dict[str, Role]:
        roles: dict[str, Role] = {}
        for key in PermissionKey.values:
            role, created = Role.objects.get_or_create(
                name=f"perm: {key}",
                defaults={"permissions": [key], "is_default": False},
            )
            if not created and (role.permissions != [key] or role.is_default):
                role.permissions = [key]
                role.is_default = False
                role.save(update_fields=["permissions", "is_default"])
            roles[key] = role
            self.stdout.write(f"  {'created' if created else 'exists'} role: {role.name}")
        return roles

    def _seed_perm_users(self, roles: dict[str, Role]) -> list[User]:
        users: list[User] = []
        member_role = default_role("member")
        now = timezone.now()
        for index, key in enumerate(PermissionKey.values):
            user = User.objects.filter(email=perm_email(key)).first()
            created = user is None
            if user is None:
                defaults = onboarded_member_defaults(f"perm: {key}", perm_email(key), now)
                user, _ = get_or_create_seed_user(
                    self._free_perm_phone(index), PASSWORD, defaults, [roles[key]]
                )
            user.roles.add(roles[key], member_role)
            users.append(user)
            self.stdout.write(f"  {'created' if created else 'exists'} user: {user.full_name}")
        return users

    def _free_perm_phone(self, preferred: int) -> str:
        # Keyed by email, not list position: a permission inserted mid-list must not
        # hand an existing seeded user's phone to a different permission.
        taken = set(
            User.objects.filter(phone_number__startswith=perm_phone(0)[:-2]).values_list(
                "phone_number", flat=True
            )
        )
        for index in [preferred, *range(100)]:
            if perm_phone(index) not in taken:
                return perm_phone(index)
        raise CommandError("no free seeded permission phone numbers left")

    def _apply_condition_user_fields(self, user, combo, index, now) -> None:
        guidelines_done, sms_done = combo
        user.email = cond_email(index)
        user.guidelines_consent_at = now if guidelines_done else None
        user.sms_consent_at = now if sms_done else None
        user.needs_onboarding = False
        user.onboarded_at = now
        user.first_name = condition_label(combo)
        user.last_name = ""
        user.save(
            update_fields=[
                "email",
                "guidelines_consent_at",
                "sms_consent_at",
                "needs_onboarding",
                "onboarded_at",
                "first_name",
                "last_name",
            ]
        )

    def _seed_condition_users(self) -> list[User]:
        member_role = default_role("member")
        now = timezone.now()
        users: list[User] = []
        for index, combo in enumerate(condition_combinations()):
            user, created = User.objects.get_or_create(
                phone_number=cond_phone(index),
                defaults={
                    "first_name": condition_label(combo),
                    "email": cond_email(index),
                    "membership_status": MembershipStatus.ACTIVE_MEMBER,
                },
            )
            self._apply_condition_user_fields(user, combo, index, now)
            if created:
                user.set_password(PASSWORD)
                user.save(update_fields=["password"])
            user.roles.set([member_role])
            users.append(user)
            self.stdout.write(f"  {'created' if created else 'exists'} user: {user.full_name}")
        return users

    def _seed_privacy_users(self) -> list[User]:
        member_role = default_role("member")
        now = timezone.now()
        users: list[User] = []
        for index, spec in enumerate(PRIVACY_SPECS):
            user, created = User.objects.get_or_create(
                phone_number=privacy_phone(index),
                defaults={
                    "email": privacy_email(index),
                    "membership_status": MembershipStatus.ACTIVE_MEMBER,
                },
            )
            user.email = privacy_email(index)
            user.first_name = spec.label
            user.last_name = ""
            user.pronouns = spec.pronouns
            user.birthday_month = spec.birthday_month
            user.birthday_day = spec.birthday_day
            user.show_phone = spec.show_phone
            user.show_email = spec.show_email
            user.show_birthday = spec.show_birthday
            user.hide_last_name = spec.hide_last_name
            user.needs_onboarding = False
            user.onboarded_at = now
            user.save()
            if created:
                user.set_password(PASSWORD)
                user.save(update_fields=["password"])
            user.roles.set([member_role])
            users.append(user)
            self.stdout.write(f"  {'created' if created else 'exists'} user: {user.full_name}")
        return users

    def _seed_reset_member(self) -> User:
        defaults = {
            **onboarded_member_defaults(
                "reset: needs password reset", reset_member_email(), timezone.now()
            ),
            "needs_password_reset": True,
        }
        user, created = get_or_create_seed_user(
            reset_member_phone(), PASSWORD, defaults, [default_role("member")]
        )
        if not created and not user.needs_password_reset:
            user.needs_password_reset = True
            user.save(update_fields=["needs_password_reset"])
        self.stdout.write(f"  {'created' if created else 'exists'} user: {user.full_name}")
        return user

    def _seed_events(self, created_by) -> list[Event]:
        return list(seed_events(self.stdout, STAGING_EVENTS, created_by).values())

    def _seed_event_rsvp_questions(self, events: list[Event]) -> dict[str, dict]:
        events_by_title = {e.title: e for e in events}
        by_event: dict[str, dict] = {}
        for title, specs in STAGING_EVENT_RSVP_QUESTIONS.items():
            event = events_by_title.get(title)
            if event is None:
                self.stdout.write(f"  skipped rsvp questions (missing event): {title}")
                continue
            by_event[title] = seed_event_rsvp_questions(self.stdout, event, specs)
        return by_event

    def _apply_rsvps(self, user, rsvps, events_by_title: dict, rsvp_questions: dict) -> None:
        for rsvp in rsvps:
            event = events_by_title.get(rsvp.event_title)
            if event is None:
                continue
            defaults: dict[str, object] = {
                "status": rsvp.status,
                "attendance": rsvp.attendance,
            }
            questions = rsvp_questions.get(rsvp.event_title)
            if questions is not None:
                defaults["questionnaire_responses"] = questionnaire_snapshot(
                    questions, rsvp.answers
                )
            apply_rsvp(event, user, defaults, overwrite=True)

    def _seed_member_rsvps(
        self, cond_users: list[User], events: list[Event], rsvp_questions: dict
    ) -> None:
        events_by_title = {e.title: e for e in events}
        for spec in MEMBER_RSVP_SPECS:
            if spec.cond_index >= len(cond_users):
                continue
            self._apply_rsvps(
                cond_users[spec.cond_index], spec.rsvps, events_by_title, rsvp_questions
            )
        self.stdout.write(f"  seeded member rsvps for {len(MEMBER_RSVP_SPECS)} members")

    def _ensure_non_member(self, index: int, spec) -> User:
        user, created = User.objects.get_or_create(
            phone_number=nonmember_phone(index),
            defaults={
                "first_name": spec.label,
                "email": nonmember_email(index),
                "membership_status": MembershipStatus.NONE,
            },
        )
        user.email = nonmember_email(index)
        user.save(update_fields=["email"])
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        self.stdout.write(f"  {'created' if created else 'exists'} non-member: {spec.label}")
        return user

    def _apply_token_state(self, user, token_state: str) -> None:
        if token_state == TOKEN_NONE:
            return
        if token_state == TOKEN_EXPIRED:
            existing = user.rsvp_tokens.first()
            if existing is not None and existing.is_expired:
                return
            user.rsvp_tokens.all().delete()
            PublicRsvpToken.objects.create(
                user=user,
                token=secrets.token_urlsafe(32),
                expires_at=timezone.now() - timedelta(days=1),
            )
            return
        PublicRsvpToken.issue_or_extend(user)

    def _seed_non_members(self, events: list[Event], rsvp_questions: dict) -> list[User]:
        events_by_title = {e.title: e for e in events}
        users: list[User] = []
        for index, spec in enumerate(NON_MEMBER_SPECS):
            user = self._ensure_non_member(index, spec)
            self._apply_rsvps(user, spec.rsvps, events_by_title, rsvp_questions)
            self._apply_token_state(user, spec.token_state)
            users.append(user)
        return users

    def _print_summary(self, result: dict) -> None:
        self.stdout.write("")
        self.stdout.write(f"password for all seeded users: {PASSWORD}")
        self.stdout.write(
            f"events: {len(result['events'])}  roles: {len(result['roles'])}  "
            f"perm users: {len(result['perm_users'])}  "
            f"condition users: {len(result['cond_users'])}  "
            f"non-member users: {len(result['non_members'])}  "
            f"join requests: {len(result['join_requests'])}"
        )
        self._print_official_events(result["events"])
        self.stdout.write("non-member users (phone -> manage link):")
        for user in result["non_members"]:
            token = PublicRsvpToken.objects.filter(user=user).order_by("-created_at").first()
            if token is None or not token.is_valid:
                state = "expired token" if token is not None else "no token"
                self.stdout.write(f"  {user.phone_number} -> ({state})")
                continue
            url = f"{settings.FRONTEND_BASE_URL}/my-rsvps?token={token.token}"
            self.stdout.write(f"  {user.phone_number} -> {url}")
        self.stdout.write("membership status users (phone -> status):")
        for label, user in result["status_people"]:
            self.stdout.write(f"  {user.phone_number} -> {label}")

    def _print_official_events(self, events: list[Event]) -> None:
        official = [e for e in events if e.event_type == EventType.OFFICIAL and e.rsvp_enabled]
        self.stdout.write("official rsvp events (title -> attending/waitlisted, cap):")
        for event in official:
            rsvps = list(event.rsvps.all())
            attending = sum(1 for r in rsvps if r.status == RSVPStatus.ATTENDING)
            waitlisted = sum(1 for r in rsvps if r.status == RSVPStatus.WAITLISTED)
            cap = event.max_attendees if event.max_attendees is not None else "∞"
            self.stdout.write(f"  '{event.title}' -> {attending}/{waitlisted}, cap {cap}")
