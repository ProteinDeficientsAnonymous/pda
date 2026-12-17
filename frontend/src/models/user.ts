import type { EventTypeValue } from './event';

export const CalendarFeedScope = {
  All: 'all',
  Mine: 'mine',
} as const;
export type CalendarFeedScopeValue = (typeof CalendarFeedScope)[keyof typeof CalendarFeedScope];

export const MembershipStatus = {
  None: 'none',
  Tentative: 'tentative',
  ActiveMember: 'active_member',
  AttendancePaused: 'attendance_paused',
  Archived: 'archived',
  GuidelinesPaused: 'guidelines_paused',
} as const;
export type MembershipStatusValue = (typeof MembershipStatus)[keyof typeof MembershipStatus];

// Paused members keep the member role; only active members get full access.
export const MEMBER_STATUSES: readonly MembershipStatusValue[] = [
  MembershipStatus.ActiveMember,
  MembershipStatus.GuidelinesPaused,
  MembershipStatus.AttendancePaused,
];

export function isAttendancePaused(user: { membershipStatus: MembershipStatusValue }): boolean {
  return user.membershipStatus === MembershipStatus.AttendancePaused;
}

// Mirrors backend COMPLIANCE_MIN_COUNT and QUALIFYING_WINDOW_DAYS (365).
export const ATTENDANCE_RULE = { minEvents: 2, windowMonths: 12 } as const;

export interface Role {
  id: string;
  name: string;
  isDefault: boolean;
  permissions: string[];
}

export interface Birthday {
  month: number;
  day: number;
  // null when the person chose not to share their birth year.
  year: number | null;
}

export interface Veganniversary {
  month: number;
  day: number | null;
  year: number;
}

export interface User {
  id: string;
  phoneNumber: string;
  firstName: string;
  lastName: string;
  fullName: string;
  nickname: string;
  email: string;
  bio: string;
  pronouns: string;
  birthday: Birthday | null;
  veganniversary: Veganniversary | null;
  // False for a tentatively-approved applicant: signed in, but limited to
  // official/club events until an in-person check-in promotes them.
  isMember: boolean;
  membershipStatus: MembershipStatusValue;
  isSuperuser: boolean;
  isStaff: boolean;
  needsOnboarding: boolean;
  // Set after consuming a self-service magic login link: the user authenticated
  // without a password and must set a new one (routes to /new-password).
  needsPasswordReset: boolean;
  // True until the user accepts the community guidelines (guidelines_consent_at
  // is null server-side). A hard gate — routes to /consent with no skip. Nobody
  // is grandfathered; existing members and admins must re-consent.
  needsGuidelinesConsent: boolean;
  needsSmsConsent: boolean;
  needsAttendancePolicyConsent: boolean;
  // True once for existing members who haven't hidden any contact info yet — an
  // already-hidden phone/email means they've seen the toggles in settings already.
  needsContactPrivacyConsent: boolean;
  showPhone: boolean;
  showEmail: boolean;
  showBirthday: boolean;
  showVeganniversary: boolean;
  veganniversaryShoutoutOptIn: boolean;
  hasSeenVeganniversary: boolean;
  hideLastName: boolean;
  weeklyDigestOptOut: boolean;
  monthlyDigestOptOut: boolean;
  whatsappReminderOptOut: boolean;
  attendanceNudgeOptOut: boolean;
  hostDigestOptOut: boolean;
  weekStart: 'sunday' | 'monday';
  calendarFeedScope: CalendarFeedScopeValue;
  calendarFeedExcludedTypes: EventTypeValue[];
  profilePhotoUrl: string;
  photoUpdatedAt: string | null;
  roles: Role[];
  repClubIds: string[];
}

/**
 * Where a user must go to finish setting up their account before using the app,
 * or null if nothing is pending. SINGLE source of truth for this decision —
 * both OnboardingGate and MagicLoginScreen call this so they can't drift.
 *
 *   - needsOnboarding (admin-created, first-time) or needsPasswordReset
 *     (consumed a self-service login link) → must set a password.
 *   - /new-password only works when name AND email are already on file (it
 *     collects neither). Anyone missing either goes to /onboarding, which
 *     collects whatever's missing (legacy accounts approved before email was
 *     required land here).
 */
export function passwordSetupRedirect(user: User | null): '/new-password' | '/onboarding' | null {
  if (!user) return null;
  if (!user.needsOnboarding && !user.needsPasswordReset) return null;
  const hasNameAndEmail = user.firstName.length > 0 && !!user.email;
  return hasNameAndEmail ? '/new-password' : '/onboarding';
}

export function consentRedirect(user: User | null): '/consent' | null {
  if (!user) return null;
  const needsConsent =
    user.needsGuidelinesConsent ||
    user.needsSmsConsent ||
    user.needsAttendancePolicyConsent ||
    user.needsContactPrivacyConsent;
  return needsConsent ? '/consent' : null;
}

/**
 * The single gate screen a freshly-authenticated user must be sent to before
 * the app proper, or null if nothing is pending. Combines the password-setup
 * and consent gates in the SAME priority order OnboardingGate uses (password
 * setup first, then consent).
 *
 * Auth screens (LoginScreen, MagicLoginScreen) call this and navigate to the
 * result DIRECTLY rather than navigating to a protected route and leaning on
 * OnboardingGate to bounce. Leaning on the gate races: the target route (often
 * lazy-loaded) can render a blank Suspense fallback before the gate re-evaluates
 * with the new auth state, so a pending user sees a blank screen until refresh.
 * Navigating to the gate target up-front avoids that race entirely; the gate
 * remains the backstop for every later navigation.
 */
export function postAuthRedirect(
  user: User | null,
): '/new-password' | '/onboarding' | '/consent' | null {
  return passwordSetupRedirect(user) ?? consentRedirect(user);
}
