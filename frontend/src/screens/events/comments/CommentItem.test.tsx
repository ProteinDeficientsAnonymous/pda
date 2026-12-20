import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import type { EventComment } from '@/models/eventComment';
import { renderWithProviders } from '@/test/render';

import { CommentItem } from './CommentItem';

const { mockPost } = vi.hoisted(() => ({ mockPost: vi.fn().mockResolvedValue({ data: {} }) }));

vi.mock('@/api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: mockPost,
    delete: vi.fn(),
  },
}));

vi.mock('@/auth/store', () => ({
  useAuthStore: (selector: (s: { status: string }) => unknown) => selector({ status: 'authed' }),
}));

const baseComment: EventComment = {
  id: 'c1',
  authorId: 'u1',
  authorDisplayName: 'Alice',
  authorPhotoUrl: '',
  body: 'hello',
  isDeleted: false,
  createdAt: '2026-01-01T00:00:00Z',
  reactions: [],
  canDelete: false,
  replies: [],
};

describe('CommentItem', () => {
  it('renders the body and author', () => {
    renderWithProviders(<CommentItem comment={baseComment} eventId="evt" />);
    expect(screen.getByText('hello')).toBeInTheDocument();
    // Rendered lowercase via CSS text-transform, not string mutation — the DOM
    // text content stays the real display name.
    expect(screen.getByText('Alice')).toBeInTheDocument();
  });

  it('wraps a long unbroken body so it cannot overflow the viewport', () => {
    const longToken = `https://example.com/${'x'.repeat(200)}`;
    renderWithProviders(
      <CommentItem comment={{ ...baseComment, body: longToken }} eventId="evt" />,
    );
    expect(screen.getByText(longToken).closest('p')).toHaveClass(
      'break-words',
      '[overflow-wrap:anywhere]',
    );
  });

  it('renders urls in the body as links that open in a new tab', () => {
    renderWithProviders(
      <CommentItem
        comment={{
          ...baseComment,
          body: 'tickets at https://example.com/tix. <img src=x onerror=alert(1)>',
        }}
        eventId="evt"
      />,
    );
    const link = screen.getByRole('link', { name: 'https://example.com/tix' });
    expect(link).toHaveAttribute('href', 'https://example.com/tix');
    expect(link).toHaveAttribute('target', '_blank');
    expect(link).toHaveAttribute('rel', 'noopener noreferrer');
    expect(document.querySelector('img[src="x"]')).toBeNull();
  });

  it('renders urls in replies as links', () => {
    const reply = { ...baseComment, id: 'r1', body: 'see www.example.org' };
    renderWithProviders(
      <CommentItem comment={{ ...baseComment, replies: [reply] }} eventId="evt" />,
    );
    expect(screen.getByRole('link', { name: 'www.example.org' })).toHaveAttribute(
      'href',
      'https://www.example.org',
    );
  });

  it('renders [deleted] placeholder when isDeleted', () => {
    renderWithProviders(
      <CommentItem comment={{ ...baseComment, isDeleted: true, body: '' }} eventId="evt" />,
    );
    expect(screen.getByText('[deleted]')).toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'reactions' })).not.toBeInTheDocument();
  });

  it('shows delete only when canDelete is true', () => {
    renderWithProviders(
      <CommentItem comment={{ ...baseComment, canDelete: false }} eventId="evt" />,
    );
    expect(screen.queryByRole('button', { name: /delete/i })).not.toBeInTheDocument();
  });

  it('includes the rsvp token when a non-member posts a reply', async () => {
    mockPost.mockClear();
    const user = userEvent.setup();
    renderWithProviders(<CommentItem comment={baseComment} eventId="evt" token="rsvp-token" />);
    await user.click(screen.getByRole('button', { name: 'reply' }));
    await user.type(screen.getByPlaceholderText('reply…'), 'hi there');
    await user.click(screen.getByRole('button', { name: 'post' }));

    expect(mockPost).toHaveBeenCalledWith(
      '/api/community/events/evt/comments/c1/replies/',
      { body: 'hi there' },
      { params: { token: 'rsvp-token' } },
    );
  });
});
