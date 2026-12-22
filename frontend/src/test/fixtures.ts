import type { EventAttendanceRow } from '@/api/attendanceReport';
import type { JoinRequestSummary } from '@/api/join';
import { JoinRequestStatus } from '@/api/join';
import type { Assignment, PlannerColumn, PlanningGrid, PlanningSlot } from '@/api/planning';
import type { Member } from '@/api/users';
import type { Event, EventGuest } from '@/models/event';
import {
  AttendanceStatus,
  EventStatus,
  EventType,
  EventVisibility,
  InvitePermission,
  RsvpServerStatus,
} from '@/models/event';
import type { AppNotification } from '@/models/notification';
import { NotificationType } from '@/models/notification';
import { MembershipStatus, type User } from '@/models/user';

export function makeGuest(overrides: Partial<EventGuest> = {}): EventGuest {
  return {
    userId: 'user-other',
    name: 'Other',
    status: RsvpServerStatus.Attending,
    phone: null,
    photoUrl: '',
    hasPlusOne: false,
    attendance: AttendanceStatus.Unknown,
    plusOneAttendance: AttendanceStatus.Unknown,
    isMember: true,
    paidConfirmed: false,
    paymentVerified: false,
    questionnaireResponses: {},
    ...overrides,
  };
}

export function makeEvent(overrides: Partial<Event> = {}): Event {
  return {
    id: 'ev1',
    slug: 'test-event',
    title: 'Test Event',
    description: '',
    startDatetime: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000),
    endDatetime: null,
    location: '',
    locationDetail: '',
    latitude: null,
    longitude: null,
    whatsappLink: '',
    partifulLink: '',
    otherLink: '',
    venmoLink: '',
    cashappLink: '',
    zelleInfo: '',
    price: '',
    priceNote: '',
    rsvpEnabled: true,
    allowPlusOnes: false,
    maxAttendees: null,
    rsvpDeadline: null,
    rsvpsClosed: false,
    attendingCount: 1,
    waitlistedCount: 0,
    invitedCount: 0,
    guestRsvpCount: 1,
    datetimeTbd: false,
    hasPoll: false,
    createdById: 'creator',
    createdByName: 'Creator',
    createdByPhotoUrl: '',
    coHostIds: ['creator'],
    coHostNames: [],
    coHostPhotoUrls: [],
    guests: [
      makeGuest({ userId: 'a', name: 'alice', phone: '+15551112222' }),
      makeGuest({
        userId: 'b',
        name: 'bob',
        status: RsvpServerStatus.CantGo,
        phone: '+15553334444',
      }),
    ],
    myRsvp: null,
    myPaidConfirmed: false,
    myQuestionnaireResponses: {},
    rsvpQuestions: [],
    viewerUserId: null,
    invitedUserIds: [],
    invitedUserNames: [],
    invitedUserPhotoUrls: [],
    invitePermission: InvitePermission.AllMembers,
    pendingCohostInvites: [],
    myPendingCohostInviteId: null,
    eventType: EventType.Community,
    eventFormat: null,
    visibility: EventVisibility.Public,
    photoUrl: '',
    photoUpdatedAt: null,
    tags: [],
    club: null,
    isPast: false,
    status: EventStatus.Active,
    isPartifulImport: false,
    isLegacy: false,
    ...overrides,
  };
}

export function makePaidEvent(overrides: Partial<Event> = {}): Event {
  return makeEvent({
    price: '$10',
    priceNote: '',
    venmoLink: 'https://venmo.com/u/host',
    cashappLink: '',
    zelleInfo: '',
    ...overrides,
  });
}

export function makeUser(overrides: Partial<User> = {}): User {
  return {
    id: 'user1',
    phoneNumber: '+12125550001',
    firstName: 'Test',
    lastName: 'User',
    fullName: 'Test User',
    nickname: '',
    email: 'test@example.com',
    bio: '',
    pronouns: '',
    birthday: null,
    veganniversary: null,
    isMember: true,
    membershipStatus: MembershipStatus.ActiveMember,
    isSuperuser: false,
    isStaff: false,
    needsOnboarding: false,
    needsPasswordReset: false,
    needsGuidelinesConsent: false,
    needsSmsConsent: false,
    needsAttendancePolicyConsent: false,
    needsContactPrivacyConsent: false,
    showPhone: false,
    showEmail: false,
    showBirthday: false,
    showVeganniversary: true,
    veganniversaryShoutoutOptIn: true,
    hasSeenVeganniversary: false,
    hideLastName: false,
    weeklyDigestOptOut: false,
    monthlyDigestOptOut: false,
    whatsappReminderOptOut: false,
    attendanceNudgeOptOut: false,
    hostDigestOptOut: false,
    repClubIds: [],
    weekStart: 'sunday',
    calendarFeedScope: 'all',
    calendarFeedExcludedTypes: [],
    profilePhotoUrl: '',
    photoUpdatedAt: null,
    roles: [],
    ...overrides,
  };
}

export function makeUserWithPermissions(
  permissions: string[],
  overrides: Partial<User> = {},
): User {
  return makeUser({
    ...overrides,
    roles: [{ id: 'role-test', name: 'test', isDefault: false, permissions }],
  });
}

export const creator = makeUser({ id: 'user-creator', firstName: 'Alice', fullName: 'Alice' });
export const nonHost = makeUser({ id: 'user-non-host', firstName: 'Casey', fullName: 'Casey' });

export function makeSlot(overrides: Partial<PlanningSlot> = {}): PlanningSlot {
  return {
    id: 's1',
    label: 'march',
    month: 3,
    kind: 'monthly',
    order: 3,
    eventId: null,
    eventSlug: null,
    eventStatus: null,
    ...overrides,
  };
}

export function makePlanner(overrides: Partial<PlannerColumn> = {}): PlannerColumn {
  return {
    userId: 'u1',
    name: 'ada',
    isPlanner: true,
    hasEmail: true,
    submitted: true,
    biannualInterest: null,
    monthlyCount: 1,
    availableSlotIds: [],
    ...overrides,
  };
}

export function makeAssignment(overrides: Partial<Assignment> = {}): Assignment {
  return { id: 'a1', slotId: 's1', userId: 'u1', status: 'draft', ...overrides };
}

export function makePlanningGrid(overrides: Partial<PlanningGrid> = {}): PlanningGrid {
  return {
    year: 2999,
    slots: [makeSlot()],
    planners: [makePlanner()],
    assignments: [],
    ...overrides,
  };
}

export function makeMember(overrides: Partial<Member> = {}): Member {
  return {
    id: 'member-1',
    firstName: 'Ada',
    lastName: '',
    fullName: 'Ada',
    phoneNumber: '+15551230001',
    email: 'member@example.com',
    bio: '',
    profilePhotoUrl: '',
    showPhone: true,
    showEmail: true,
    isMember: true,
    membershipStatus: MembershipStatus.ActiveMember,
    statusBeforeArchive: null,
    isSuperuser: false,
    hasJoinedWhatsapp: false,
    needsOnboarding: false,
    loginLinkRequested: false,
    lastAttendedAt: null,
    attendedCount: 0,
    dateJoined: new Date('2026-01-01T00:00:00Z'),
    roles: [],
    ...overrides,
  };
}

export function makeRequest(overrides: Partial<JoinRequestSummary> = {}): JoinRequestSummary {
  return {
    id: 'jr-1',
    fullName: 'Ada Lovelace',
    phoneNumber: '+16505550001',
    email: 'ada@example.com',
    answers: [],
    submittedAt: '2026-01-01T00:00:00Z',
    status: JoinRequestStatus.PENDING,
    userId: null,
    previouslyArchived: false,
    previousArchive: null,
    emailArchive: null,
    previouslyRejected: false,
    previousRejection: null,
    statusChangedAt: null,
    statusChangedByName: null,
    approvedViaEventId: null,
    approvedViaEventTitle: null,
    rejectionReason: null,
    rejectionNote: '',
    onboardedAt: null,
    userHasJoinedWhatsapp: false,
    alreadyInWhatsapp: false,
    rsvpBreakdown: {
      attendedOfficial: 0,
      attendedClub: 0,
      upcomingOfficial: 0,
      upcomingClub: 0,
    },
    rsvpEvents: [],
    attendedEvents: [],
    ...overrides,
  };
}

export function makeRow(overrides: Partial<EventAttendanceRow> = {}): EventAttendanceRow {
  return {
    eventId: 'e1',
    title: 'Potluck',
    eventType: EventType.Official,
    startDatetime: new Date('2026-03-15T18:00:00Z'),
    attendedCount: 4,
    noShowCount: 1,
    goingCount: 6,
    ...overrides,
  };
}

export function makeNotification(id: string, message: string, isRead = false): AppNotification {
  return {
    id,
    notificationType: NotificationType.EventInvite,
    eventId: 'evt1',
    surveyId: null,
    relatedUserId: null,
    message,
    isRead,
    createdAt: '2024-01-01T00:00:00Z',
  };
}
