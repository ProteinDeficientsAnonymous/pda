from typing import Any, NamedTuple, NoReturn

from audit.models import AuditTargetType


class Code:
    """Namespaced validation code catalog. Strings are the wire format."""

    class Event:
        NOT_FOUND = "event.not_found"
        START_DATETIME_REQUIRED_UNLESS_TBD = "event.start_datetime_required_unless_tbd"
        MAX_ATTENDEES_MUST_BE_AT_LEAST_ONE = "event.max_attendees_must_be_at_least_one"
        PRICE_INVALID = "event.price_invalid"
        START_DATETIME_MUST_BE_FUTURE = "event.start_datetime_must_be_future"
        END_BEFORE_START = "event.end_before_start"
        DATETIME_OFFSET_REQUIRED = "event.datetime_offset_required"
        OFFICIAL_MUST_BE_PUBLIC = "event.official_must_be_public"
        OFFICIAL_NO_PLUS_ONES = "event.official_no_plus_ones"
        INVALID_CREATE_STATUS = "event.invalid_create_status"
        DATE_LOCKED_BY_POLL = "event.date_locked_by_poll"
        AUTH_REQUIRED = "event.auth_required"
        CANCELLED_CANNOT_BE_EDITED = "event.cancelled_cannot_be_edited"
        PAST_CANNOT_BE_CANCELLED = "event.past_cannot_be_cancelled"
        NO_ATTENDEES_CANNOT_BE_CANCELLED = "event.no_attendees_cannot_be_cancelled"
        HAS_RSVPS = "event.has_rsvps"
        PAST_CANNOT_BE_UNPUBLISHED = "event.past_cannot_be_unpublished"
        INVALID_STATUS_TRANSITION = "event.invalid_status_transition"
        CANCEL_BEFORE_DELETE = "event.cancel_before_delete"
        FLAG_ALREADY_FLAGGED = "event.flag_already_flagged"
        FLAG_INVALID_ACTION = "event.flag_invalid_action"
        RSVPS_NOT_ENABLED = "event.rsvps_not_enabled"
        RSVPS_CLOSED_CANCELLED = "event.rsvps_closed_cancelled"
        RSVPS_CLOSED_PAST = "event.rsvps_closed_past"
        RSVPS_CLOSED_DEADLINE = "event.rsvps_closed_deadline"
        RSVPS_CLOSED_BY_HOST = "event.rsvps_closed_by_host"
        RSVP_DEADLINE_AFTER_START = "event.rsvp_deadline_after_start"
        RSVP_INVALID_STATUS = "event.rsvp_invalid_status"
        NO_PLUS_ONE_SPOTS = "event.no_plus_one_spots"
        RSVP_NOT_FOUND = "event.rsvp_not_found"
        PAYMENT_VERIFY_NOT_GUESTS = "event.payment_verify_not_guests"  # params: { user_ids: str }
        WAITLIST_ORDER_STALE = "event.waitlist_order_stale"
        MEMBER_CONTACT_MUST_SIGN_IN = "event.member_contact_must_sign_in"
        RSVP_COULD_NOT_BE_CREATED = "event.rsvp_could_not_be_created"  # generic, no-oracle
        EMAIL_HAS_ACCOUNT = "event.email_has_account"
        EMAIL_ON_OTHER_RSVP = "event.email_on_other_rsvp"
        RSVP_LINK_EMAILED = "event.rsvp_link_emailed"
        ATTENDANCE_OPENS_LATER = "event.attendance_opens_later"
        NO_PLUS_ONE_TO_CHECK_IN = "event.no_plus_one_to_check_in"
        DIDNT_GO_REQUIRES_GOING = "event.didnt_go_requires_going"
        PERM_DENIED = "event.perm_denied"  # params: { action?: str }
        GUEST_NOT_ELIGIBLE = "event.guest_not_eligible"
        BLAST_INVALID_AUDIENCE = "event.blast_invalid_audience"
        BLAST_NO_RECIPIENTS = "event.blast_no_recipients"
        WOULD_REMOVE_NON_MEMBERS = "event.would_remove_non_members"  # params: { count: int }
        RSVP_QUESTION_NOT_FOUND = "event.rsvp_question_not_found"
        RSVP_QUESTION_DUPLICATE = "event.rsvp_question_duplicate"
        RSVP_QUESTION_CONFLICT = "event.rsvp_question_conflict"
        RSVP_QUESTION_OPTIONS_REQUIRED = "event.rsvp_question_options_required"
        RSVP_ANSWER_REQUIRED = "event.rsvp_answer_required"  # params: { label: str }
        RSVP_ANSWER_INVALID_OPTION = "event.rsvp_answer_invalid_option"  # params: { label: str }
        RSVP_ANSWER_INVALID_FORMAT = "event.rsvp_answer_invalid_format"  # params: { label: str }
        RSVP_ANSWER_TOO_LONG = "event.rsvp_answer_too_long"  # params: { label: str, max: int }
        PAYMENT_CONFIRMATION_REQUIRED = "event.payment_confirmation_required"
        CHECK_IN_REPORT_NOT_YET_AVAILABLE = "event.check_in_report_not_yet_available"
        CHECK_IN_REPORT_INVALID_COLUMN = (
            "event.check_in_report_invalid_column"  # params: { column: str }
        )
        SLUG_INVALID = "event.slug_invalid"
        SLUG_TAKEN = "event.slug_taken"
        INVALID_EVENT_FORMAT = "event.invalid_event_format"
        CLUB_REQUIRED = "event.club_required"
        PAYPAL_OFFICIAL_ONLY = "event.paypal_official_only"

    class Poll:
        NOT_FOUND = "poll.not_found"
        OPTIONS_REQUIRED = "poll.options_required"
        OPTIONS_MUST_BE_FUTURE = "poll.options_must_be_future"
        EVENT_ALREADY_HAS_POLL = "poll.event_already_has_poll"
        OPTION_NOT_FOUND = "poll.option_not_found"
        OPTION_ALREADY_EXISTS = "poll.option_already_exists"
        CANNOT_MODIFY_FINALIZED = "poll.cannot_modify_finalized"
        ALREADY_FINALIZED = "poll.already_finalized"
        WINNING_OPTION_NOT_FOUND = "poll.winning_option_not_found"
        MIN_TWO_OPTIONS = "poll.min_two_options"
        TOO_MANY_OPTIONS = "poll.too_many_options"  # params: { max: int }
        INVALID_AVAILABILITY = "poll.invalid_availability"

    class Tag:
        NOT_FOUND = "tag.not_found"
        NAME_REQUIRED = "tag.name_required"
        NAME_ALREADY_EXISTS = "tag.name_already_exists"

    class Club:
        NOT_FOUND = "club.not_found"
        NAME_REQUIRED = "club.name_required"
        NAME_ALREADY_EXISTS = "club.name_already_exists"
        REP_NOT_ELIGIBLE = "club.rep_not_eligible"

    class Reserve:
        NOT_FOUND = "reserve.not_found"

    class Comment:
        NOT_FOUND = "comment.not_found"
        REPLY_DEPTH_EXCEEDED = "comment.reply_depth_exceeded"
        INVALID_EMOJI = "comment.invalid_emoji"
        RSVP_REQUIRED = "comment.rsvp_required"
        PERM_DENIED = "comment.perm_denied"
        EVENT_MISMATCH = "comment.event_mismatch"

    class Url:
        INVALID = "url.invalid"
        TOO_LONG = "url.too_long"  # params: { max_length: int }
        PATH_REQUIRED = "url.path_required"
        SCHEME_MUST_BE_HTTP_OR_HTTPS = "url.scheme_must_be_http_or_https"
        WHATSAPP_NOT_RECOGNIZED = "url.whatsapp_not_recognized"
        PARTIFUL_NOT_RECOGNIZED = "url.partiful_not_recognized"

    class Phone:
        INVALID = "phone.invalid"
        ALREADY_EXISTS = "phone.already_exists"

    class Email:
        INVALID = "email.invalid"
        ALREADY_EXISTS = "email.already_exists"
        REQUIRED = "email.required"

    class Zelle:
        INVALID = "zelle.invalid"

    class DisplayName:
        REQUIRED = "display_name.required"
        TOO_LONG = "display_name.too_long"  # params: { max_length: int }
        INVALID_CHARS = "display_name.invalid_chars"
        NEEDS_A_LETTER = "display_name.needs_a_letter"

    class Auth:
        INVALID_CREDENTIALS = "auth.invalid_credentials"
        ACCOUNT_ARCHIVED = "auth.account_archived"
        ACCOUNT_GUIDELINES_PAUSED = "auth.account_guidelines_paused"
        ACCOUNT_REJECTED = "auth.account_rejected"
        NOT_A_MEMBER = "auth.not_a_member"
        MAGIC_LINK_INVALID_OR_EXPIRED = "auth.magic_link_invalid_or_expired"
        MAGIC_LINK_ALREADY_USED = "auth.magic_link_already_used"
        MAGIC_LINK_EXPIRED_HAS_PASSWORD = "auth.magic_link_expired_has_password"
        MAGIC_LINK_ALREADY_SIGNED_IN = "auth.magic_link_already_signed_in"
        ALREADY_SIGNED_IN_AS_DIFFERENT_USER = "auth.already_signed_in_as_different_user"
        REFRESH_TOKEN_INVALID = "auth.refresh_token_invalid"
        REFRESH_FAILED = "auth.refresh_failed"
        CURRENT_PASSWORD_INCORRECT = "auth.current_password_incorrect"
        PASSWORD_RESET_REQUIRED = "auth.password_reset_required"
        ONBOARDING_REQUIRED = "auth.onboarding_required"
        GUIDELINES_CONSENT_REQUIRED = "auth.guidelines_consent_required"

    class Password:
        INVALID = "password.invalid"  # params: { reasons: string[] }
        SAME_AS_OLD = "password.same_as_old"

    class Role:
        NOT_FOUND = "role.not_found"
        NAME_ALREADY_EXISTS = "role.name_already_exists"
        PROTECTED_CANNOT_EDIT = "role.protected_cannot_edit"
        PROTECTED_CANNOT_RENAME = "role.protected_cannot_rename"
        PROTECTED_CANNOT_DELETE = "role.protected_cannot_delete"
        CANNOT_REMOVE_OWN_ADMIN = "role.cannot_remove_own_admin"
        CANNOT_REMOVE_LAST_ADMIN = "role.cannot_remove_last_admin"
        CANNOT_GRANT_ADMIN = "role.cannot_grant_admin"
        INVALID_PERMISSION = "role.invalid_permission"  # params: { permission: str }
        MEMBER_ROLE_REQUIRED = "role.member_role_required"

    class Member:
        NOT_FOUND = "member.not_found"

    class User:
        NOT_FOUND = "user.not_found"
        CANNOT_DELETE_SELF = "user.cannot_delete_self"
        CANNOT_DELETE_LAST_ADMIN = "user.cannot_delete_last_admin"
        ALREADY_ARCHIVED = "user.already_archived"
        CANNOT_HARD_DELETE_LOGGED_IN = "user.cannot_hard_delete_logged_in"
        CANNOT_PAUSE_SELF = "user.cannot_pause_self"
        CANNOT_PAUSE_ADMIN = "user.cannot_pause_admin"
        GUIDELINES_PAUSED = "user.guidelines_paused"
        ATTENDANCE_PAUSE_LIFTS_ON_CHECK_IN = "user.attendance_pause_lifts_on_check_in"
        INVALID_STATUS_TRANSITION = "user.invalid_status_transition"
        ROLE_IDS_NOT_FOUND = "user.role_ids_not_found"
        INVALID_BIRTHDAY = "user.invalid_birthday"
        INVALID_VEGANNIVERSARY = "user.invalid_veganniversary"

    class Suggestion:
        QUESTION_NOT_FOUND = "suggestion.question_not_found"
        CLOSES_AT_PAST = "suggestion.closes_at_past"
        QUESTION_CLOSED = "suggestion.question_closed"
        BODY_REQUIRED = "suggestion.body_required"
        BODY_TOO_LONG = "suggestion.body_too_long"
        RECAP_TARGET_OPEN = "suggestion.recap_target_open"

    class IdeaWall:
        NOT_FOUND = "idea_wall.not_found"
        NOTE_NOT_FOUND = "idea_wall.note_not_found"
        CLOSED = "idea_wall.closed"
        NOTE_BODY_REQUIRED = "idea_wall.note_body_required"
        NOTE_BODY_TOO_LONG = "idea_wall.note_body_too_long"
        INVITEE_NOT_ELIGIBLE = "idea_wall.invitee_not_eligible"
        ROLE_NOT_FOUND = "idea_wall.role_not_found"
        RECAP_WALL_OPEN = "idea_wall.recap_wall_open"

    class Survey:
        NOT_FOUND = "survey.not_found"
        CLOSED = "survey.closed"
        SLUG_ALREADY_EXISTS = "survey.slug_already_exists"
        CLOSES_BEFORE_OPENS = "survey.closes_before_opens"
        QUESTION_NOT_FOUND = "survey.question_not_found"
        RESPONSE_NOT_FOUND = "survey.response_not_found"
        ANONYMOUS_LOCKED = "survey.anonymous_locked"
        FEEDBACK_TYPE_TAKEN = "survey.feedback_type_taken"
        FEEDBACK_LINK_INVALID = "survey.feedback_link_invalid"
        FEEDBACK_ALREADY_SUBMITTED = "survey.feedback_already_submitted"
        ANSWER_REQUIRED = "survey.answer_required"  # params: { label }
        ANSWER_INVALID_FORMAT = "survey.answer_invalid_format"  # params: { label }
        ANSWER_INVALID_OPTION = "survey.answer_invalid_option"  # params: { label }
        ANSWER_MUST_BE_NUMBER = "survey.answer_must_be_number"  # params: { label }
        ANSWER_MUST_BE_BOOLEAN = "survey.answer_must_be_boolean"  # params: { label }
        ANSWER_RATING_OUT_OF_RANGE = "survey.answer_rating_out_of_range"  # params: { label }
        ANSWER_INVALID_DATETIME_OPTION = (
            "survey.answer_invalid_datetime_option"  # params: { label }
        )
        ANSWER_INVALID_AVAILABILITY = (
            "survey.answer_invalid_availability"  # params: { label, value }
        )
        CONDITION_QUESTION_NOT_FOUND = "survey.condition_question_not_found"
        CONDITION_QUESTION_NOT_EARLIER = "survey.condition_question_not_earlier"
        CONDITION_TYPE_NOT_SUPPORTED = "survey.condition_type_not_supported"  # params: { label }
        CONDITION_OPERATOR_NOT_SUPPORTED = (
            "survey.condition_operator_not_supported"  # params: { operator }
        )
        CONDITION_VALUE_INVALID = "survey.condition_value_invalid"  # params: { label }
        CONDITION_ORDER_CONFLICT = "survey.condition_order_conflict"  # params: { label }
        CONDITION_SOURCE_IN_USE = "survey.condition_source_in_use"  # params: { label }

    class JoinRequest:
        NOT_FOUND = "join_request.not_found"
        ALREADY_DECIDED = "join_request.already_decided"
        TENTATIVE_CANNOT_BE_REJECTED = "join_request.tentative_cannot_be_rejected"
        APPLICANT_GUIDELINES_PAUSED = "join_request.applicant_guidelines_paused"
        ONLY_REJECTED_CAN_BE_UN_REJECTED = "join_request.only_rejected_can_be_un_rejected"
        ALREADY_MEMBER = "join_request.already_member"
        ALREADY_IN_WHATSAPP = "join_request.already_in_whatsapp"
        NOT_IN_WHATSAPP = "join_request.not_in_whatsapp"
        PHONE_ALREADY_INVITED = "join_request.phone_already_invited"
        PHONE_ALREADY_PENDING = "join_request.phone_already_pending"
        PHONE_ALREADY_TENTATIVE = "join_request.phone_already_tentative"
        OPEN_REQUEST_EXISTS = "join_request.open_request_exists"
        ANSWER_REQUIRED = "join_request.answer_required"  # params: { label: str }
        ANSWER_TOO_LONG = "join_request.answer_too_long"  # params: { label: str, max: int }
        ANSWER_INVALID_OPTION = "join_request.answer_invalid_option"  # params: { label: str }
        ANSWER_INVALID_FORMAT = "join_request.answer_invalid_format"  # params: { label: str }
        INVALID_STATUS = "join_request.invalid_status"  # params: { allowed: [str] }
        NOT_APPROVED = "join_request.not_approved"
        ALREADY_LOGGED_IN = "join_request.already_logged_in"
        SMS_CONSENT_REQUIRED = "join_request.sms_consent_required"
        GUIDELINES_CONSENT_REQUIRED = "join_request.guidelines_consent_required"
        INVALID_REJECTION_REASON = "join_request.invalid_rejection_reason"
        REJECTION_NOTE_REQUIRED = "join_request.rejection_note_required"
        REJECTION_NOTE_TOO_LONG = (
            "join_request.rejection_note_too_long"  # params: { max_length: int }
        )

    class Photo:
        TYPE_NOT_ALLOWED = "photo.type_not_allowed"  # params: { allowed: string[] }
        TOO_LARGE = "photo.too_large"  # params: { max_mb: int }
        UNSAFE = "photo.unsafe"

    class AttendanceImport:
        CSV_EMPTY = "attendance_import.csv_empty"
        CSV_MALFORMED = "attendance_import.csv_malformed"
        EVENT_OR_TITLE_REQUIRED = "attendance_import.event_or_title_required"
        INVALID_EVENT_TYPE = "attendance_import.invalid_event_type"
        AMBIGUOUS_USER_PICK = "attendance_import.ambiguous_user_pick"  # params: { row_index: int }

    class CashAppImport:
        CSV_EMPTY = "cashapp_import.csv_empty"
        CSV_MISSING_COLUMNS = "cashapp_import.csv_missing_columns"  # params: { columns: str }
        CSV_TOO_MANY_ROWS = "cashapp_import.csv_too_many_rows"  # params: { max_rows: int }

    class AttendanceMark:
        EVENT_OR_TITLE_REQUIRED = "attendance_mark.event_or_title_required"
        INVALID_EVENT_TYPE = "attendance_mark.invalid_event_type"
        NO_MEMBERS_SELECTED = "attendance_mark.no_members_selected"

    class Perm:
        DENIED = "perm.denied"  # params: { action?: str }

    class Rate:
        LIMITED = "rate.limited"

    class Page:
        MEMBERS_ONLY = "page.members_only"
        VISIBILITY_INVALID = "page.visibility_invalid"  # params: { allowed: list[str] }

    class DevTools:
        NOT_FOUND = "dev_tools.not_found"  # 404 in prod — route must not confirm it exists

    class Docs:
        FOLDER_NOT_FOUND = "docs.folder_not_found"
        PARENT_FOLDER_NOT_FOUND = "docs.parent_folder_not_found"
        DOCUMENT_NOT_FOUND = "docs.document_not_found"

    class JoinForm:
        QUESTION_NOT_FOUND = "join_form.question_not_found"

    class Feedback:
        NOT_CONFIGURED = "feedback.not_configured"
        CREATION_FAILED = "feedback.creation_failed"

    class Notification:
        NOT_FOUND = "notification.not_found"
        BLAST_NO_RECIPIENTS = "notification.blast_no_recipients"
        BLAST_DUPLICATE = "notification.blast_duplicate"
        BLAST_NO_OWN_EMAIL = "notification.blast_no_own_email"

    class CoHostInvite:
        NOT_FOUND = "cohost_invite.not_found"
        NOT_PENDING = "cohost_invite.not_pending"
        NOT_INVITEE = "cohost_invite.not_invitee"
        NOT_HOST = "cohost_invite.not_host"
        NOT_REMOVABLE = "cohost_invite.not_removable"  # invite is in a terminal state
        WOULD_LEAVE_HOSTLESS = "cohost_invite.would_leave_hostless"
        EVENT_IS_PAST = "cohost_invite.event_is_past"
        NOT_MEMBER = "cohost_invite.not_member"

    class WelcomeTemplate:
        BODY_REQUIRED = "welcome_template.body_required"
        BODY_TOO_LONG = "welcome_template.body_too_long"  # params: { max_length: int }

    class TentativeApprovalMessage:
        BODY_REQUIRED = "tentative_approval_message.body_required"
        BODY_TOO_LONG = "tentative_approval_message.body_too_long"  # params: { max_length: int }

    class MemberPromotionMessage:
        BODY_REQUIRED = "member_promotion_message.body_required"
        BODY_TOO_LONG = "member_promotion_message.body_too_long"  # params: { max_length: int }

    class MemberPromotionEmail:
        BODY_REQUIRED = "member_promotion_email.body_required"
        BODY_TOO_LONG = "member_promotion_email.body_too_long"  # params: { max_length: int }

    class MemberRestoredEmail:
        BODY_REQUIRED = "member_restored_email.body_required"
        BODY_TOO_LONG = "member_restored_email.body_too_long"  # params: { max_length: int }

    class RejectionEmail:
        BODY_REQUIRED = "rejection_email.body_required"
        BODY_TOO_LONG = "rejection_email.body_too_long"  # params: { max_length: int }
        REASON_TEXT_REQUIRED = "rejection_email.reason_text_required"
        REASON_TEXT_TOO_LONG = "rejection_email.reason_text_too_long"  # params: { max_length: int }

    class SpeechTemplate:
        INVALID_DOC = "speech_template.invalid_doc"
        TOO_MANY_ROLES = "speech_template.too_many_roles"  # params: { max: int }
        ROLE_TOO_LONG = "speech_template.role_too_long"  # params: { max: int }

    class Speech:
        FORMAT_REQUIRED = "speech.format_required"
        INVALID_VALUES = "speech.invalid_values"
        HOSTS_ONLY = "speech.hosts_only"
        OFFICIAL_EVENT_REQUIRED = "speech.official_event_required"

    class Connect:
        REQUEST_NOT_FOUND = "connect.request_not_found"
        REQUEST_EXPIRED = "connect.request_expired"
        REQUEST_ALREADY_USED = "connect.request_already_used"
        APP_NOT_FOUND = "connect.app_not_found"

    class Planning:
        YEAR_EXISTS = "planning.year_exists"
        YEAR_NOT_FOUND = "planning.year_not_found"
        SLOT_NOT_FOUND = "planning.slot_not_found"
        SLOT_NOT_IN_YEAR = "planning.slot_not_in_year"
        NOT_A_PLANNER = "planning.not_a_planner"
        ALREADY_ASSIGNED = "planning.already_assigned"
        ASSIGNMENT_NOT_FOUND = "planning.assignment_not_found"
        NOT_PENDING = "planning.not_pending"
        NOT_EVENT_HOST = "planning.not_event_host"
        SLOT_HAS_EVENT = "planning.slot_has_event"
        AVAILABILITY_ALREADY_OPEN = "planning.availability_already_open"
        EVENT_ALREADY_LINKED = "planning.event_already_linked"
        CHECKLIST_ITEM_NOT_FOUND = "planning.checklist_item_not_found"


class ValidationException(Exception):
    """Raised by validators and route handlers to signal a structured error.

    ``field`` is the dotted field name (``"start_datetime"``,
    ``"whatsapp_link"``). ``None`` for model-level or non-field errors
    (auth failures, permission denials, 404s).

    ``params`` lets the frontend interpolate values into the rendered
    message. Must be JSON-serializable.

    ``status_code`` is the HTTP status returned by the global handler.
    Defaults to 422 (appropriate for Pydantic-style validation). Routes
    raising for auth/permission/not-found should override: 401, 403, 404,
    409, 429.

    ``clear_refresh_cookie`` lets auth route handlers signal that the
    error response should clear the refresh cookie. Applied by the global
    handler when building the response (regular raise bypasses the route's
    ``response`` parameter, so side-effects declared here let us keep the
    single-shape wire contract).
    """

    def __init__(
        self,
        code: str,
        field: str | None = None,
        params: dict[str, Any] | None = None,
        status_code: int = 422,
        clear_refresh_cookie: bool = False,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.field = field
        self.params = params or {}
        self.status_code = status_code
        self.clear_refresh_cookie = clear_refresh_cookie


class TransitionFailure(NamedTuple):
    action: str
    target_type: AuditTargetType
    target_id: str
    event: str
    from_status: str
    to_status: str | None = None
    extra: dict[str, Any] | None = None

    def details(self, code: str) -> dict[str, Any]:
        out: dict[str, Any] = {
            "event": self.event,
            "from": self.from_status,
            "to": self.to_status,
            "code": code,
        }
        if self.extra:
            out.update(self.extra)
        return out


class InvalidStateTransition(ValidationException):
    """Domain state machine rejected an illegal event for the current state."""

    def __init__(
        self,
        code: str,
        failure: TransitionFailure,
        *,
        field: str | None = None,
        status_code: int = 400,
        **params: Any,
    ) -> None:
        super().__init__(code, field=field, params=params or None, status_code=status_code)
        self.failure = failure
        self.audited = False


def raise_validation(
    code: str,
    field: str | None = None,
    *,
    status_code: int = 422,
    clear_refresh_cookie: bool = False,
    **params: Any,
) -> NoReturn:
    """Shorthand for ``raise ValidationException(code, field, params, status_code)``.

    Examples:
        ``raise_validation(Code.Role.NOT_FOUND, status_code=404)``
        ``raise_validation(Code.Url.INVALID, field="whatsapp_link")``
        ``raise_validation(Code.Perm.DENIED, status_code=403, action="delete_role")``
    """
    raise ValidationException(
        code,
        field=field,
        params=params or None,
        status_code=status_code,
        clear_refresh_cookie=clear_refresh_cookie,
    )


def validate_template_body(
    body: str | None, *, required_code: str, too_long_code: str, max_length: int
) -> None:
    """Shared required/max-length check for singleton editable-text templates."""
    if body is None or not body.strip():
        raise_validation(required_code, field="body")
    if len(body) > max_length:
        raise_validation(too_long_code, field="body", max_length=max_length)
