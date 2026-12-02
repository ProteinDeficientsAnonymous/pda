import { useState } from 'react';
import { toast } from 'sonner';

import { extractApiErrorOr } from '@/api/apiErrors';
import {
  type AdminQuestion,
  useCloseSuggestionQuestion,
  useSuggestionQuestions,
} from '@/api/suggestionsAdmin';
import { Button } from '@/components/ui/Button';
import { useConfirm } from '@/components/ui/useConfirm';
import { ContentError, ContentLoading } from '@/screens/public/ContentContainer';
import { formatEventTime } from '@/utils/datetime';

import { SuggestionQuestionDialog } from './SuggestionQuestionDialog';

function Section({
  title,
  questions,
  onClose,
  onEdit,
  busy,
}: {
  title: string;
  questions: AdminQuestion[];
  onClose?: (q: AdminQuestion) => void;
  onEdit: (q: AdminQuestion) => void;
  busy?: boolean;
}) {
  return (
    <section>
      <h2 className="mb-2 text-lg font-medium">{title}</h2>
      {questions.length === 0 ? (
        <p className="text-muted text-sm">none</p>
      ) : (
        <ul className="flex flex-col gap-3">
          {questions.map((q) => (
            <li
              key={q.id}
              className="border-border flex items-start justify-between gap-3 rounded-md border p-4"
            >
              <div>
                <p className="text-sm">{q.text}</p>
                <p className="text-muted mt-1 text-xs">
                  {q.closesAt
                    ? `${q.isOpen ? 'closes' : 'closed'} ${formatEventTime(q.closesAt, 'MMM d, h:mm a').toLowerCase()}`
                    : 'no close date'}{' '}
                  · {q.suggestionCount} {q.suggestionCount === 1 ? 'note' : 'notes'}
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  onClick={() => {
                    onEdit(q);
                  }}
                >
                  edit
                </Button>
                {onClose ? (
                  <Button
                    variant="secondary"
                    disabled={busy}
                    onClick={() => {
                      onClose(q);
                    }}
                  >
                    close now
                  </Button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function SuggestionQuestionList() {
  const { data: questions = [], isPending, isError } = useSuggestionQuestions();
  const close = useCloseSuggestionQuestion();
  const { confirm, element: confirmElement } = useConfirm();
  const [dialog, setDialog] = useState<{ existing?: AdminQuestion } | null>(null);

  async function askClose(q: AdminQuestion) {
    const ok = await confirm({
      title: 'close question',
      message: `close "${q.text}" now? members won't be able to send notes to it.`,
      confirmLabel: 'yes, close',
      destructive: true,
    });
    if (!ok) return;
    try {
      await close.mutateAsync(q.id);
      toast.success('question closed');
    } catch (err) {
      toast.error(extractApiErrorOr(err, "couldn't close — try again"));
    }
  }

  if (isPending) return <ContentLoading />;
  if (isError) return <ContentError message="couldn't load questions — try refreshing" />;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <Button
          onClick={() => {
            setDialog({});
          }}
        >
          add question
        </Button>
      </div>
      <Section
        title="open"
        questions={questions.filter((q) => q.isOpen)}
        busy={close.isPending}
        onClose={(q) => {
          void askClose(q);
        }}
        onEdit={(q) => {
          setDialog({ existing: q });
        }}
      />
      <Section
        title="closed"
        questions={questions.filter((q) => !q.isOpen)}
        onEdit={(q) => {
          setDialog({ existing: q });
        }}
      />
      <SuggestionQuestionDialog
        open={dialog !== null}
        existing={dialog?.existing}
        onClose={() => {
          setDialog(null);
        }}
      />
      {confirmElement}
    </div>
  );
}
