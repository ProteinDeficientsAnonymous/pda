from django.db import models


class PermissionKey(models.TextChoices):
    MANAGE_USERS = "manage_users", "Manage users"
    MANAGE_ROLES = "manage_roles", "Manage roles"
    VIEW_AUDIT_LOG = "view_audit_log", "View audit log"
    APPROVE_JOIN_REQUESTS = "approve_join_requests", "Approve join requests"
    MANAGE_EVENTS = "manage_events", "Manage events"
    EDIT_GUIDELINES = "edit_guidelines", "Edit community guidelines"
    EDIT_FAQ = "edit_faq", "Edit FAQ"
    EDIT_HOMEPAGE = "edit_homepage", "Edit homepage"
    EDIT_JOIN_QUESTIONS = "edit_join_questions", "Edit join form questions"
    EDIT_SPEECH_TEMPLATE = "edit_speech_template", "Edit event speech template"
    MANAGE_SURVEYS = "manage_surveys", "Manage surveys"
    MANAGE_SUGGESTIONS = "manage_suggestions", "Manage suggestions"
    MANAGE_EVENT_PLANNING = "manage_event_planning", "Manage event planning"
    VIEW_EVENT_PLANNING = "view_event_planning", "View event planning"
    TAG_OFFICIAL_EVENT = "tag_official_event", "Tag official event"
    TAG_CLUB_EVENT = "tag_club_event", "Tag club event"
    SEND_EVENT_UPDATES = "send_event_updates", "Send event updates"
    MANAGE_DOCUMENTS = "manage_documents", "Manage documents"
    IMPORT_PAYMENTS = "import_payments", "Import payments"
    SEND_EMAIL_BLAST = "send_email_blast", "Send email blasts to all members"
