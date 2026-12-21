import { describe, expect, it } from 'vitest';

import type { EventFormValues } from '@/api/eventWrites';

import { validateEventForm } from './validateEventForm';

function validValues(overrides: Partial<EventFormValues> = {}): EventFormValues {
  const futureDate = new Date(Date.now() + 60 * 60 * 1000).toISOString(); // 1h from now
  return {
    title: 'Vegan Potluck',
    slug: 'vegan-potluck',
    description: '',
    location: '',
    locationDetail: '',
    latitude: null,
    longitude: null,
    startDatetime: futureDate,
    endDatetime: null,
    datetimeTbd: false,
    eventType: 'community',
    clubId: '',
    visibility: 'public',
    invitePermission: 'all_members',
    rsvpEnabled: false,
    allowPlusOnes: false,
    maxAttendees: null,
    rsvpDeadline: null,
    whatsappLink: '',
    partifulLink: '',
    otherLink: '',
    price: '',
    priceNote: '',
    venmoLink: '',
    cashappLink: '',
    zelleInfo: '',
    coHostIds: [],
    tagIds: [],
    status: 'active',
    eventFormat: 'walk',
    ...overrides,
  };
}

describe('validateEventForm', () => {
  it('returns no errors for valid values', () => {
    expect(validateEventForm(validValues())).toEqual({});
  });

  describe('title', () => {
    it('requires a non-empty title', () => {
      const errors = validateEventForm(validValues({ title: '' }));
      expect(errors.title).toBe('required');
    });

    it('requires a non-whitespace title', () => {
      const errors = validateEventForm(validValues({ title: '   ' }));
      expect(errors.title).toBe('required');
    });

    it('rejects title over 200 characters', () => {
      const errors = validateEventForm(validValues({ title: 'a'.repeat(201) }));
      expect(errors.title).toBe('under 200 chars');
    });

    it('accepts title at exactly 200 characters', () => {
      const errors = validateEventForm(validValues({ title: 'a'.repeat(200) }));
      expect(errors.title).toBeUndefined();
    });
  });

  describe('description', () => {
    it('rejects description over 3000 characters', () => {
      const errors = validateEventForm(validValues({ description: 'a'.repeat(3001) }));
      expect(errors.description).toBe('too long');
    });

    it('accepts description at exactly 3000 characters', () => {
      const errors = validateEventForm(validValues({ description: 'a'.repeat(3000) }));
      expect(errors.description).toBeUndefined();
    });
  });

  describe('location', () => {
    it('rejects location over 300 characters', () => {
      const errors = validateEventForm(validValues({ location: 'a'.repeat(301) }));
      expect(errors.location).toBe('under 300 chars');
    });
  });

  describe('startDatetime', () => {
    it('requires startDatetime on active events when not TBD', () => {
      const errors = validateEventForm(
        validValues({ startDatetime: '', datetimeTbd: false, status: 'active' }),
      );
      expect(errors.startDatetime).toBe('required');
    });

    it('does not require startDatetime on drafts (progress-capture)', () => {
      const errors = validateEventForm(
        validValues({ startDatetime: '', datetimeTbd: false, status: 'draft' }),
      );
      expect(errors.startDatetime).toBeUndefined();
    });

    it('does not require startDatetime when datetimeTbd is true', () => {
      const errors = validateEventForm(validValues({ startDatetime: '', datetimeTbd: true }));
      expect(errors.startDatetime).toBeUndefined();
    });

    it('rejects startDatetime in the past for active events', () => {
      const past = new Date(Date.now() - 5 * 60 * 1000).toISOString(); // 5 min ago
      const errors = validateEventForm(validValues({ startDatetime: past, status: 'active' }));
      expect(errors.startDatetime).toBe('start must be in the future');
    });

    it('rejects startDatetime in the past for drafts too (once a date is picked)', () => {
      const past = new Date(Date.now() - 5 * 60 * 1000).toISOString();
      const errors = validateEventForm(validValues({ startDatetime: past, status: 'draft' }));
      expect(errors.startDatetime).toBe('start must be in the future');
    });

    it('allows an unchanged past startDatetime when editing (ongoing event)', () => {
      const past = new Date(Date.now() - 5 * 60 * 1000).toISOString();
      const errors = validateEventForm(validValues({ startDatetime: past }), past);
      expect(errors.startDatetime).toBeUndefined();
    });

    it('rejects a new past startDatetime when editing, even with an original', () => {
      const originalPast = new Date(Date.now() - 60 * 60 * 1000).toISOString();
      const newPast = new Date(Date.now() - 5 * 60 * 1000).toISOString();
      const errors = validateEventForm(validValues({ startDatetime: newPast }), originalPast);
      expect(errors.startDatetime).toBe('start must be in the future');
    });
  });

  describe('endDatetime', () => {
    it('rejects endDatetime not after startDatetime', () => {
      const start = new Date(Date.now() + 60 * 60 * 1000).toISOString();
      const end = new Date(Date.now() + 30 * 60 * 1000).toISOString(); // before start
      const errors = validateEventForm(validValues({ startDatetime: start, endDatetime: end }));
      expect(errors.endDatetime).toBe('end must be after start');
    });

    it('rejects endDatetime equal to startDatetime', () => {
      const dt = new Date(Date.now() + 60 * 60 * 1000).toISOString();
      const errors = validateEventForm(validValues({ startDatetime: dt, endDatetime: dt }));
      expect(errors.endDatetime).toBe('end must be after start');
    });

    it('accepts null endDatetime', () => {
      const errors = validateEventForm(validValues({ endDatetime: null }));
      expect(errors.endDatetime).toBeUndefined();
    });
  });

  describe('maxAttendees', () => {
    it('rejects zero maxAttendees (see #362 — 0 means "no rsvps possible")', () => {
      const errors = validateEventForm(validValues({ maxAttendees: 0 }));
      expect(errors.maxAttendees).toBe('must be 1 or more (leave blank for unlimited)');
    });

    it('rejects negative maxAttendees', () => {
      const errors = validateEventForm(validValues({ maxAttendees: -1 }));
      expect(errors.maxAttendees).toBe('must be 1 or more (leave blank for unlimited)');
    });

    it('accepts any positive maxAttendees', () => {
      const errors = validateEventForm(validValues({ maxAttendees: 1 }));
      expect(errors.maxAttendees).toBeUndefined();
    });

    it('accepts null maxAttendees (= unlimited, user cleared the field)', () => {
      const errors = validateEventForm(validValues({ maxAttendees: null }));
      expect(errors.maxAttendees).toBeUndefined();
    });
  });

  describe('rsvpDeadline', () => {
    const start = new Date(Date.now() + 48 * 60 * 60 * 1000);
    const at = (hoursFromStart: number) =>
      new Date(start.getTime() + hoursFromStart * 60 * 60 * 1000).toISOString();

    it('accepts a deadline before the start', () => {
      const errors = validateEventForm(
        validValues({ startDatetime: start.toISOString(), rsvpDeadline: at(-24) }),
      );
      expect(errors.rsvpDeadline).toBeUndefined();
    });

    it('rejects a deadline after the start', () => {
      const errors = validateEventForm(
        validValues({ startDatetime: start.toISOString(), rsvpDeadline: at(1) }),
      );
      expect(errors.rsvpDeadline).toBe('must be before the event starts');
    });

    it('skips the check for tbd events', () => {
      const errors = validateEventForm(
        validValues({ datetimeTbd: true, startDatetime: null, rsvpDeadline: at(1) }),
      );
      expect(errors.rsvpDeadline).toBeUndefined();
    });
  });

  describe('slug', () => {
    it('is not validated on create', () => {
      expect(validateEventForm(validValues({ slug: '' })).slug).toBeUndefined();
    });

    it('skips an unchanged legacy slug', () => {
      const legacy = 'old_-slug';
      expect(validateEventForm(validValues({ slug: legacy }), null, legacy).slug).toBeUndefined();
    });

    it('requires a slug on edit', () => {
      expect(validateEventForm(validValues({ slug: '' }), null, 'potluck').slug).toBe('required');
    });

    it.each(['-leading', 'trailing-', '762f5f57-6519-4a67-9b71-226df2e8d89c'])(
      'rejects %s',
      (slug) => {
        expect(validateEventForm(validValues({ slug }), null, 'potluck').slug).toBeDefined();
      },
    );

    it('accepts a valid new slug', () => {
      const errors = validateEventForm(validValues({ slug: 'summer-potluck' }), null, 'potluck');
      expect(errors.slug).toBeUndefined();
    });
  });
});
