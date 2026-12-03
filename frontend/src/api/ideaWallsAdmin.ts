import { useMutation, useQueryClient } from '@tanstack/react-query';

import { apiClient } from './client';
import { ideaWallKeys } from './ideaWalls';

const ADMIN_BASE = '/api/community/suggestions/admin/walls/';

export function useSetNoteHidden(wallId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ noteId, hidden }: { noteId: string; hidden: boolean }) => {
      const action = hidden ? 'hide' : 'unhide';
      await apiClient.post(`${ADMIN_BASE}notes/${encodeURIComponent(noteId)}/${action}/`);
    },
    onSettled: () => qc.invalidateQueries({ queryKey: ideaWallKeys.detail(wallId) }),
  });
}
