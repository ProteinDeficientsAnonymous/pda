import { useState } from 'react';

import {
  INBOX_ALL,
  INBOX_PLAIN,
  useSuggestionInbox,
  useSuggestionQuestions,
} from '@/api/suggestionsAdmin';
import { Select } from '@/components/ui/Select';
import { ContentError, ContentLoading } from '@/screens/public/ContentContainer';
import { formatEventTime } from '@/utils/datetime';

export function SuggestionInbox() {
  const [filter, setFilter] = useState(INBOX_ALL);
  const { data: questions = [] } = useSuggestionQuestions();
  const { data: items = [], isPending, isError } = useSuggestionInbox(filter);

  const options = [
    { value: INBOX_ALL, label: 'all' },
    { value: INBOX_PLAIN, label: 'plain box' },
    ...questions.map((q) => ({ value: q.id, label: q.text })),
  ];

  return (
    <div className="flex flex-col gap-4">
      <Select
        label="filter"
        value={filter}
        onChange={(e) => {
          setFilter(e.target.value);
        }}
        options={options}
      />
      {isPending ? (
        <ContentLoading />
      ) : isError ? (
        <ContentError message="couldn't load suggestions — try refreshing" />
      ) : items.length === 0 ? (
        <p className="text-muted text-sm">nothing here yet</p>
      ) : (
        <ul className="flex flex-col gap-3">
          {items.map((item) => (
            <li key={item.id} className="border-border rounded-md border p-4">
              <p className="text-sm whitespace-pre-wrap">{item.body}</p>
              <p className="text-muted mt-2 text-xs">
                {item.questionText ?? 'plain box'} · {item.authorName ?? 'anonymous'} ·{' '}
                {formatEventTime(
                  item.createdAt,
                  item.authorName ? 'MMM d, h:mm a' : 'MMM d',
                ).toLowerCase()}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
