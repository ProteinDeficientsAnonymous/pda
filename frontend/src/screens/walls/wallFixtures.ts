import type { components } from '@/api/types.gen';

type WireDetail = components['schemas']['WallDetailOut'];
type WireNote = components['schemas']['WallNoteOut'];

export function wireNote(overrides: Partial<WireNote> = {}): WireNote {
  return {
    id: 'n1',
    body: 'move it to saturdays',
    author_name: 'Sam Lee',
    created_at: '2026-11-30T05:00:00Z',
    vote_count: 0,
    voted_by_me: false,
    hidden: false,
    ...overrides,
  };
}

export function wireWall(overrides: Partial<WireDetail> = {}): WireDetail {
  return {
    id: 'w1',
    prompt: 'how should we plan the potluck?',
    closes_at: '2027-01-04T17:00:00Z',
    is_open: true,
    note_count: 1,
    invited_role_names: ['event planners'],
    invited_people: ['Jamie Okafor'],
    can_manage: false,
    recap: null,
    notes: [wireNote()],
    ...overrides,
  };
}
