import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { getApiStatus } from './apiErrors';
import { apiClient } from './client';
import { mapRecap, type Recap } from './suggestions';
import type { components } from './types.gen';

type WireSummary = components['schemas']['WallSummaryOut'];
type WireDetail = components['schemas']['WallDetailOut'];
type WireNote = components['schemas']['WallNoteOut'];
type WireVote = components['schemas']['WallVoteOut'];

export const WALL_NOTE_MAX = 500;
const BASE = '/api/community/suggestions/walls/';

export interface IdeaWallSummary {
  id: string;
  prompt: string;
  closesAt: Date | null;
  isOpen: boolean;
  noteCount: number;
}

export interface WallNote {
  id: string;
  body: string;
  authorName: string | null;
  createdAt: Date;
  voteCount: number;
  votedByMe: boolean;
  hidden: boolean;
}

export interface IdeaWallDetail extends IdeaWallSummary {
  invitedRoleNames: string[];
  invitedPeople: string[];
  canManage: boolean;
  recap: Recap | null;
  notes: WallNote[];
}

export const ideaWallKeys = {
  all: ['ideaWalls'] as const,
  detail: (id: string) => ['ideaWalls', id] as const,
};

function mapSummary(w: WireSummary): IdeaWallSummary {
  return {
    id: w.id,
    prompt: w.prompt,
    closesAt: w.closes_at ? new Date(w.closes_at) : null,
    isOpen: w.is_open,
    noteCount: w.note_count,
  };
}

export function useIdeaWalls() {
  return useQuery({
    queryKey: ideaWallKeys.all,
    queryFn: async () => {
      const { data } = await apiClient.get<WireSummary[]>(BASE);
      return data.map(mapSummary);
    },
  });
}

function mapNote(w: WireNote): WallNote {
  return {
    id: w.id,
    body: w.body,
    authorName: w.author_name,
    createdAt: new Date(w.created_at),
    voteCount: w.vote_count,
    votedByMe: w.voted_by_me,
    hidden: w.hidden,
  };
}

function mapWallDetail(w: WireDetail): IdeaWallDetail {
  return {
    ...mapSummary(w),
    invitedRoleNames: w.invited_role_names,
    invitedPeople: w.invited_people,
    canManage: w.can_manage,
    recap: w.recap ? mapRecap(w.recap) : null,
    notes: w.notes.map(mapNote),
  };
}

export function useIdeaWall(id: string) {
  return useQuery({
    queryKey: ideaWallKeys.detail(id),
    queryFn: async () => {
      const { data } = await apiClient.get<WireDetail>(`${BASE}${encodeURIComponent(id)}/`);
      return mapWallDetail(data);
    },
    retry: (count, err) => getApiStatus(err) !== 404 && count < 3,
  });
}

interface PostNoteInput {
  body: string;
  anonymous: boolean;
}

// error reports are attributed and would time-link an anonymous post
export function usePostWallNote(wallId: string) {
  const qc = useQueryClient();
  return useMutation({
    meta: { skipErrorReport: true },
    mutationFn: async ({ body, anonymous }: PostNoteInput) => {
      await apiClient.post(
        `${BASE}${encodeURIComponent(wallId)}/notes/`,
        { body, anonymous },
        { skipAuthReplay: true },
      );
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ideaWallKeys.all }),
  });
}

interface VoteInput {
  noteId: string;
  voted: boolean;
}

function withVote(wall: IdeaWallDetail, { noteId, voted }: VoteInput): IdeaWallDetail {
  return {
    ...wall,
    notes: wall.notes.map((n) =>
      n.id === noteId && n.votedByMe !== voted
        ? { ...n, votedByMe: voted, voteCount: n.voteCount + (voted ? 1 : -1) }
        : n,
    ),
  };
}

export function useToggleWallVote(wallId: string) {
  const qc = useQueryClient();
  const key = ideaWallKeys.detail(wallId);
  const mutationKey = [...key, 'vote'];
  return useMutation({
    mutationKey,
    meta: { skipErrorReport: true },
    mutationFn: async ({ noteId, voted }: VoteInput) => {
      const url = `${BASE}notes/${encodeURIComponent(noteId)}/vote/`;
      const config = { skipAuthReplay: true };
      const { data } = voted
        ? await apiClient.post<WireVote>(url, undefined, config)
        : await apiClient.delete<WireVote>(url, config);
      return data;
    },
    onMutate: async (input) => {
      await qc.cancelQueries({ queryKey: key });
      const prior = qc.getQueryData<IdeaWallDetail>(key)?.notes.find((n) => n.id === input.noteId);
      qc.setQueryData<IdeaWallDetail>(key, (wall) => wall && withVote(wall, input));
      return { prior };
    },
    // undo just this note so other in-flight +1s keep their optimistic state
    onError: (_err, { noteId }, context) => {
      const voted = context?.prior?.votedByMe;
      if (voted === undefined) return;
      qc.setQueryData<IdeaWallDetail>(key, (wall) => wall && withVote(wall, { noteId, voted }));
    },
    // a refetch while another +1 is in flight would wipe its optimistic state
    onSettled: () =>
      qc.isMutating({ mutationKey }) === 1 ? qc.invalidateQueries({ queryKey: key }) : undefined,
  });
}
