import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiClient } from './client';
import { mapRecap, type Recap, type RecapStatus } from './suggestions';
import type { components } from './types.gen';

type WireInboxItem = components['schemas']['InboxItemOut'];
type WireRecap = components['schemas']['RecapOut'];
type WireAdminQuestion = components['schemas']['AdminQuestionOut'];
type QuestionInput = components['schemas']['QuestionIn'];

export const INBOX_ALL = 'all';
export const INBOX_PLAIN = 'plain';

export interface InboxItem {
  id: string;
  body: string;
  questionId: string | null;
  questionText: string | null;
  authorName: string | null;
  createdAt: Date;
}

export interface AdminQuestion {
  id: string;
  text: string;
  closesAt: Date | null;
  isOpen: boolean;
  createdAt: Date;
  suggestionCount: number;
  recap: Recap | null;
}

function mapInboxItem(w: WireInboxItem): InboxItem {
  return {
    id: w.id,
    body: w.body,
    questionId: w.question_id,
    questionText: w.question_text,
    authorName: w.author_name,
    createdAt: new Date(w.created_at),
  };
}

function mapAdminQuestion(w: WireAdminQuestion): AdminQuestion {
  return {
    id: w.id,
    text: w.text,
    closesAt: w.closes_at ? new Date(w.closes_at) : null,
    isOpen: w.is_open,
    createdAt: new Date(w.created_at),
    suggestionCount: w.suggestion_count,
    recap: w.recap ? mapRecap(w.recap) : null,
  };
}

export function useSuggestionInbox(questionId: string) {
  return useQuery({
    queryKey: ['suggestions', 'inbox', questionId],
    queryFn: async () => {
      const { data } = await apiClient.get<WireInboxItem[]>(
        '/api/community/suggestions/admin/inbox/',
        { params: questionId === INBOX_ALL ? {} : { question_id: questionId } },
      );
      return data.map(mapInboxItem);
    },
  });
}

export function useSuggestionQuestions() {
  return useQuery({
    queryKey: ['suggestions', 'questions'],
    queryFn: async () => {
      const { data } = await apiClient.get<WireAdminQuestion[]>(
        '/api/community/suggestions/admin/questions/',
      );
      return data.map(mapAdminQuestion);
    },
  });
}

export function useCloseSuggestionQuestion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      const { data } = await apiClient.post<WireAdminQuestion>(
        `/api/community/suggestions/admin/questions/${id}/close/`,
      );
      return mapAdminQuestion(data);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['suggestions'] }),
  });
}

export function useCreateSuggestionQuestion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: QuestionInput) => {
      const { data } = await apiClient.post<WireAdminQuestion>(
        '/api/community/suggestions/admin/questions/',
        input,
      );
      return mapAdminQuestion(data);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['suggestions'] }),
  });
}

export function useUpdateSuggestionQuestion(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (patch: components['schemas']['QuestionPatchIn']) => {
      const { data } = await apiClient.patch<WireAdminQuestion>(
        `/api/community/suggestions/admin/questions/${id}/`,
        patch,
      );
      return mapAdminQuestion(data);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['suggestions'] }),
  });
}

export interface RecapInput {
  question_id?: string;
  wall_id?: string;
  intro: string;
  items: { text: string; status: RecapStatus }[];
}

export function useSaveRecap() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (input: RecapInput) => {
      const { data } = await apiClient.put<WireRecap>(
        '/api/community/suggestions/admin/recaps/',
        input,
      );
      return mapRecap(data);
    },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['suggestions'] });
      await qc.invalidateQueries({ queryKey: ['ideaWalls'] });
    },
  });
}
