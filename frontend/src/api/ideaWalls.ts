import { useQuery } from '@tanstack/react-query';

import { apiClient } from './client';
import type { components } from './types.gen';

type WireSummary = components['schemas']['WallSummaryOut'];

const BASE = '/api/community/suggestions/walls/';

export interface IdeaWallSummary {
  id: string;
  prompt: string;
  closesAt: Date | null;
  isOpen: boolean;
  noteCount: number;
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
