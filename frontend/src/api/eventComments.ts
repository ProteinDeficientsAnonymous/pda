import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { useAuthStore } from '@/auth/store';
import type {
  CommentReactor,
  EventComment,
  EventCommentList,
  EventCommentReply,
  ReactionEmojiValue,
} from '@/models/eventComment';

import { apiClient } from './client';
import { mapComment, mapCommentList, mapReply, type WireCommentList } from './eventCommentMapper';
import { eventKeys } from './events';

// ---------------------------------------------------------------------------
// Wire types for write responses (not exported by the mapper)
// ---------------------------------------------------------------------------

interface WireReactor {
  user_id: string;
  name: string;
  photo_url: string;
}

interface WireReactionSummary {
  emoji: string;
  count: number;
  reacted_by_me: boolean;
  reactors: WireReactor[];
}

interface WireReplyResponse {
  id: string;
  author_id: string;
  author_display_name: string;
  author_photo_url: string;
  author_has_profile: boolean;
  body: string;
  is_deleted: boolean;
  created_at: string;
  reactions: WireReactionSummary[];
  can_delete: boolean;
}

interface WireCommentResponse extends WireReplyResponse {
  replies: WireReplyResponse[];
}

// ---------------------------------------------------------------------------
// Key factory
// ---------------------------------------------------------------------------

export const eventCommentKeys = {
  all: ['event-comments'] as const,
  list: (eventId: string) => ['event-comments', eventId] as const,
};

// ---------------------------------------------------------------------------
// Fetcher
// ---------------------------------------------------------------------------

function commentsUrl(eventId: string, suffix = ''): string {
  return `/api/community/events/${eventId}/comments/${suffix}`;
}

function tokenConfig(token?: string) {
  return token ? [{ params: { token } }] : [];
}

async function fetchEventComments(eventId: string, token?: string): Promise<EventCommentList> {
  const { data } = await apiClient.get<WireCommentList>(
    commentsUrl(eventId),
    ...tokenConfig(token),
  );
  return mapCommentList(data);
}

// ---------------------------------------------------------------------------
// Read hook
// ---------------------------------------------------------------------------

export function useEventComments(eventId: string, token?: string) {
  return useQuery({
    queryKey: eventCommentKeys.list(eventId),
    queryFn: () => fetchEventComments(eventId, token),
    enabled: Boolean(eventId),
  });
}

// ---------------------------------------------------------------------------
// usePostComment
// ---------------------------------------------------------------------------

interface PostCommentVars {
  body: string;
}

export function usePostComment(eventId: string, token?: string) {
  const qc = useQueryClient();
  const isAuthed = useAuthStore((s) => s.status === 'authed');
  return useMutation({
    mutationFn: async ({ body }: PostCommentVars): Promise<EventComment> => {
      const { data } = await apiClient.post<WireCommentResponse>(
        commentsUrl(eventId),
        { body },
        ...tokenConfig(token),
      );
      return mapComment(data);
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: eventCommentKeys.list(eventId) });
      void qc.invalidateQueries({ queryKey: eventKeys.detail(eventId, isAuthed, token) });
    },
  });
}

// ---------------------------------------------------------------------------
// usePostReply
// ---------------------------------------------------------------------------

interface PostReplyVars {
  parentId: string;
  body: string;
}

export function usePostReply(eventId: string, token?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ parentId, body }: PostReplyVars): Promise<EventCommentReply> => {
      const { data } = await apiClient.post<WireReplyResponse>(
        commentsUrl(eventId, `${parentId}/replies/`),
        { body },
        ...tokenConfig(token),
      );
      return mapReply(data);
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: eventCommentKeys.list(eventId) });
    },
  });
}

// ---------------------------------------------------------------------------
// useDeleteComment — optimistic: mark deleted immediately, rollback on error
// ---------------------------------------------------------------------------

interface DeleteCommentVars {
  commentId: string;
}

export function useDeleteComment(eventId: string, token?: string) {
  const qc = useQueryClient();
  const isAuthed = useAuthStore((s) => s.status === 'authed');
  return useMutation({
    mutationFn: async ({ commentId }: DeleteCommentVars) => {
      await apiClient.delete(commentsUrl(eventId, `${commentId}/`), ...tokenConfig(token));
    },
    onMutate: async ({ commentId }) => {
      await qc.cancelQueries({ queryKey: eventCommentKeys.list(eventId) });
      const prev = qc.getQueryData<EventCommentList>(eventCommentKeys.list(eventId));
      if (prev) {
        const next: EventCommentList = {
          ...prev,
          items: prev.items.map((c) => {
            if (c.id === commentId) {
              return { ...c, isDeleted: true, body: '', reactions: [] };
            }
            return {
              ...c,
              replies: c.replies.map((r) =>
                r.id === commentId ? { ...r, isDeleted: true, body: '', reactions: [] } : r,
              ),
            };
          }),
        };
        qc.setQueryData(eventCommentKeys.list(eventId), next);
      }
      return { prev };
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.prev) {
        qc.setQueryData(eventCommentKeys.list(eventId), ctx.prev);
      }
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: eventCommentKeys.list(eventId) });
      void qc.invalidateQueries({ queryKey: eventKeys.detail(eventId, isAuthed, token) });
    },
  });
}

// ---------------------------------------------------------------------------
// useToggleReaction — optimistic toggle on comment or reply row
// ---------------------------------------------------------------------------

interface ToggleReactionVars {
  commentId: string;
  emoji: ReactionEmojiValue;
}

function toggleOnRow<T extends EventCommentReply>(
  row: T,
  commentId: string,
  emoji: ReactionEmojiValue,
  self: CommentReactor | null,
): T {
  if (row.id !== commentId) return row;
  const existing = row.reactions.find((r) => r.emoji === emoji);
  let next = row.reactions.slice();
  if (existing?.reactedByMe) {
    next = next
      .map((r) =>
        r.emoji === emoji
          ? {
              ...r,
              count: r.count - 1,
              reactedByMe: false,
              reactors: self
                ? r.reactors.filter((reactor) => reactor.userId !== self.userId)
                : r.reactors,
            }
          : r,
      )
      .filter((r) => r.count > 0);
  } else if (existing) {
    next = next.map((r) =>
      r.emoji === emoji
        ? {
            ...r,
            count: r.count + 1,
            reactedByMe: true,
            reactors: self ? [...r.reactors, self] : r.reactors,
          }
        : r,
    );
  } else {
    next = [...next, { emoji, count: 1, reactedByMe: true, reactors: self ? [self] : [] }];
  }
  return { ...row, reactions: next };
}

export function useToggleReaction(eventId: string, token?: string) {
  const qc = useQueryClient();
  const user = useAuthStore((s) => s.user);
  return useMutation({
    mutationFn: async ({ commentId, emoji }: ToggleReactionVars): Promise<EventComment> => {
      const { data } = await apiClient.post<WireCommentResponse>(
        commentsUrl(eventId, `${commentId}/reactions/`),
        { emoji },
        ...tokenConfig(token),
      );
      return mapComment(data);
    },
    onMutate: async ({ commentId, emoji }) => {
      await qc.cancelQueries({ queryKey: eventCommentKeys.list(eventId) });
      const prev = qc.getQueryData<EventCommentList>(eventCommentKeys.list(eventId));
      const self: CommentReactor | null = user
        ? { userId: user.id, name: user.fullName, photoUrl: user.profilePhotoUrl }
        : null;
      if (prev) {
        const nextList: EventCommentList = {
          ...prev,
          items: prev.items.map((c) => {
            const updated = toggleOnRow(c, commentId, emoji, self);
            return {
              ...updated,
              replies: updated.replies.map((r) => toggleOnRow(r, commentId, emoji, self)),
            };
          }),
        };
        qc.setQueryData(eventCommentKeys.list(eventId), nextList);
      }
      return { prev };
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.prev) {
        qc.setQueryData(eventCommentKeys.list(eventId), ctx.prev);
      }
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: eventCommentKeys.list(eventId) });
    },
  });
}
