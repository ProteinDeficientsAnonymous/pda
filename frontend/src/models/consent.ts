import { ATTENDANCE_RULE, type User } from './user';

export const ConsentType = {
  Guidelines: 'guidelines',
  Sms: 'sms',
  ContactPrivacy: 'contact_privacy',
  AttendancePolicy: 'attendance_policy',
} as const;
export const ConsentScreenEvent = { Viewed: 'viewed', Declined: 'declined' } as const;
export type ConsentScreenEventValue = (typeof ConsentScreenEvent)[keyof typeof ConsentScreenEvent];

export type ConsentTypeValue = (typeof ConsentType)[keyof typeof ConsentType];

export interface ConsentDescriptor {
  type: ConsentTypeValue;
  needsConsent: (user: User) => boolean;
  before: string;
  linkLabel: string;
  linkTo: string;
  after?: string;
}

export const CONSENT_REGISTRY: readonly ConsentDescriptor[] = [
  {
    type: ConsentType.Guidelines,
    needsConsent: (u) => u.needsGuidelinesConsent,
    before: 'i have read and agree to the ',
    linkLabel: 'community guidelines',
    linkTo: '/guidelines',
    after: ' and community agreements',
  },
  {
    type: ConsentType.Sms,
    needsConsent: (u) => u.needsSmsConsent,
    before: 'i agree to the ',
    linkLabel: 'sms policy',
    linkTo: '/sms-policy',
  },
  {
    type: ConsentType.AttendancePolicy,
    needsConsent: (u) => u.needsAttendancePolicyConsent,
    before: 'i understand that to remain a pda member i have to attend at least ',
    linkLabel: `${String(ATTENDANCE_RULE.minEvents)} official events or club meetups a year`,
    linkTo: '/in-person-policy',
  },
];

export function missingConsents(user: User | null): ConsentDescriptor[] {
  if (!user) return [];
  return CONSENT_REGISTRY.filter((c) => c.needsConsent(user));
}
