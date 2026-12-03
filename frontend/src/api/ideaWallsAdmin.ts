import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiClient } from './client';
import { ideaWallKeys } from './ideaWalls';
import { mapRecap, type Recap } from './suggestions';
import type { components } from './types.gen';
import type { MemberSearchResult } from './userSearch';

const ADMIN_BASE = '/api/community/suggestions/admin/walls/';
const adminWallsKey = [...ideaWallKeys.all, 'admin'] as const;

export function useSetNoteHidden(wallId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ noteId, hidden }: { noteId: string; hidden: boolean }) => {
      const action = hidden ? 'hide' : 'unhide';
      await apiClient.post(`${ADMIN_BASE}notes/${encodeURIComponent(noteId)}/${action}/`);
    },
    onSettled: async () => {
      await qc.invalidateQueries({ queryKey: ideaWallKeys.detail(wallId) });
      await qc.invalidateQueries({ queryKey: adminWallsKey });
    },
  });
}

type WireAdminWall = components['schemas']['WallAdminOut'];

export interface AdminIdeaWall {
  id: string;
  prompt: string;
  closesAt: Date | null;
  isOpen: boolean;
  noteCount: number;
  hiddenCount: number;
  invitedUsers: MemberSearchResult[];
  invitedRoleIds: string[];
  recap: Recap | null;
}

function mapAdminWall(w: WireAdminWall): AdminIdeaWall {
  return {
    id: w.id,
    prompt: w.prompt,
    closesAt: w.closes_at ? new Date(w.closes_at) : null,
    isOpen: w.is_open,
    noteCount: w.note_count,
    hiddenCount: w.hidden_count,
    invitedUsers: w.invited_users.map((u) => ({
      id: u.id,
      fullName: u.full_name,
      phoneNumber: u.phone_number,
    })),
    invitedRoleIds: w.invited_role_ids,
    recap: w.recap ? mapRecap(w.recap) : null,
  };
}

export function useAdminIdeaWalls() {
  return useQuery({
    queryKey: adminWallsKey,
    queryFn: async () => {
      const { data } = await apiClient.get<WireAdminWall[]>(ADMIN_BASE);
      return data.map(mapAdminWall);
    },
  });
}

export function useCloseIdeaWall() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await apiClient.post(`${ADMIN_BASE}${encodeURIComponent(id)}/close/`);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ideaWallKeys.all }),
  });
}

type WallPatch = components['schemas']['WallPatchIn'];

export function useCreateIdeaWall() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: components['schemas']['WallIn']) => {
      const { data } = await apiClient.post<WireAdminWall>(ADMIN_BASE, input);
      return mapAdminWall(data);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ideaWallKeys.all }),
  });
}

export function useUpdateIdeaWall(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (patch: WallPatch) => {
      const url = `${ADMIN_BASE}${encodeURIComponent(id)}/`;
      const { data } = await apiClient.patch<WireAdminWall>(url, patch);
      return mapAdminWall(data);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ideaWallKeys.all }),
  });
}

interface InvitesInput {
  wallId: string;
  userIds: string[];
  roleIds: string[];
}

export function useSetWallInvites() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ wallId, userIds, roleIds }: InvitesInput) => {
      const url = `${ADMIN_BASE}${encodeURIComponent(wallId)}/invites/`;
      const { data } = await apiClient.put<WireAdminWall>(url, {
        user_ids: userIds,
        role_ids: roleIds,
      });
      return mapAdminWall(data);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ideaWallKeys.all }),
  });
}
