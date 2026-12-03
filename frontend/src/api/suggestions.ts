import { useMutation, useQuery } from '@tanstack/react-query';

import { apiClient } from './client';
import type { components } from './types.gen';

type WireBox = components['schemas']['BoxOut'];
type WireRecap = components['schemas']['RecapOut'];
export type RecapStatus = components['schemas']['RecapItemStatus'];

export const RECAP_STATUS_LABELS: Record<RecapStatus, string> = {
  thinking: 'thinking about it',
  trying: 'trying it',
  done: 'done',
};

export interface BoxQuestion {
  id: string;
  text: string;
  closesAt: Date | null;
}

export interface RecapItem {
  text: string;
  status: RecapStatus;
}

export interface Recap {
  questionId: string | null;
  questionText: string | null;
  wallId: string | null;
  intro: string;
  items: RecapItem[];
  postedAt: Date;
}

export interface Box {
  questions: BoxQuestion[];
  recaps: Recap[];
}

export function mapRecap(w: WireRecap): Recap {
  return {
    questionId: w.question_id,
    questionText: w.question_text,
    wallId: w.wall_id,
    intro: w.intro,
    items: w.items.map((i) => ({ text: i.text, status: i.status })),
    postedAt: new Date(w.posted_at),
  };
}

function mapBox(w: WireBox): Box {
  return {
    questions: w.questions.map((q) => ({
      id: q.id,
      text: q.text,
      closesAt: q.closes_at ? new Date(q.closes_at) : null,
    })),
    recaps: w.recaps.map(mapRecap),
  };
}

export function useSuggestionBox() {
  return useQuery({
    queryKey: ['suggestions', 'box'],
    queryFn: async () => {
      const { data } = await apiClient.get<WireBox>('/api/community/suggestions/box/');
      return mapBox(data);
    },
  });
}

export const SUGGESTION_BODY_MAX = 2000;

interface SubmitInput {
  body: string;
  questionId: string | null;
  anonymous: boolean;
}

// error reports are attributed and would time-link an anonymous submit; skipping the box refetch backs up get_box's anonymization
export function useSubmitSuggestion() {
  return useMutation({
    meta: { skipErrorReport: true },
    mutationFn: async ({ body, questionId, anonymous }: SubmitInput) => {
      await apiClient.post(
        '/api/community/suggestions/box/',
        { body, question_id: questionId, anonymous },
        { skipAuthReplay: true },
      );
    },
  });
}
