export const Permission = {
  ManageUsers: 'manage_users',
  ManageRoles: 'manage_roles',
  ViewAuditLog: 'view_audit_log',
  ApproveJoinRequests: 'approve_join_requests',
  ManageEvents: 'manage_events',
  EditGuidelines: 'edit_guidelines',
  EditFaq: 'edit_faq',
  EditInPersonPolicy: 'edit_in_person_policy',
  EditHomepage: 'edit_homepage',
  EditJoinQuestions: 'edit_join_questions',
  EditSpeechTemplate: 'edit_speech_template',
  ManageSurveys: 'manage_surveys',
  ManageSuggestions: 'manage_suggestions',
  ManageEventPlanning: 'manage_event_planning',
  ViewEventPlanning: 'view_event_planning',
  TagOfficialEvent: 'tag_official_event',
  TagClubEvent: 'tag_club_event',
  SendEventUpdates: 'send_event_updates',
  ManageDocuments: 'manage_documents',
  ImportPayments: 'import_payments',
  SendEmailBlast: 'send_email_blast',
} as const;

export type PermissionKey = (typeof Permission)[keyof typeof Permission];

// The built-in admin role is named "admin". When present as default role,
// it grants every permission. Mirrors user.dart:hasPermission.
export const ADMIN_ROLE_NAME = 'admin';

// Admin roll-up: any of these grants access to /admin. Order matches
// user.dart:hasAnyAdminPermission.
const ADMIN_PERMISSIONS: readonly PermissionKey[] = [
  Permission.ManageEvents,
  Permission.ManageUsers,
  Permission.ApproveJoinRequests,
  Permission.EditJoinQuestions,
  Permission.ManageDocuments,
  Permission.ViewEventPlanning,
  Permission.ManageEventPlanning,
];

export interface UserLike {
  roles: readonly {
    name: string;
    isDefault: boolean;
    permissions: readonly string[];
  }[];
}

// defense-in-depth: backend already sends string[], but guard corrupt/missing values so render can't throw
export function normalizePermissions(value: readonly string[] | null | undefined): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((v): v is string => typeof v === 'string');
}

export function isAdmin(user: UserLike | null): boolean {
  if (!user) return false;
  return user.roles.some((r) => r.name === ADMIN_ROLE_NAME && r.isDefault);
}

export function hasPermission(user: UserLike | null, key: PermissionKey): boolean {
  if (!user) return false;
  return isAdmin(user) || user.roles.some((r) => normalizePermissions(r.permissions).includes(key));
}

export type PermissionRule =
  | { perm: PermissionKey; allow?: never }
  | { allow: (user: UserLike | null) => boolean; perm?: never };

export function satisfiesRule(user: UserLike | null, rule: PermissionRule): boolean {
  return rule.allow ? rule.allow(user) : hasPermission(user, rule.perm);
}

export function canViewPlanning(user: UserLike | null): boolean {
  return (
    hasPermission(user, Permission.ViewEventPlanning) ||
    hasPermission(user, Permission.ManageEventPlanning)
  );
}

export function hasAnyAdminPermission(user: UserLike | null): boolean {
  if (!user) return false;
  return ADMIN_PERMISSIONS.some((p) => hasPermission(user, p));
}
