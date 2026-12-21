import { useSuggestionBox } from '@/api/suggestions';
import { ContentContainer, ContentError, ContentLoading } from '@/screens/public/ContentContainer';

import { NoteComposer } from './NoteComposer';
import { QuestionNote } from './QuestionNote';

const PLAIN_PLACEHOLDER = 'a suggestion, a worry, a thank you…';

export default function SuggestionBoxScreen() {
  const { data, isPending, isError } = useSuggestionBox();
  if (isPending) return <ContentLoading />;
  if (isError) return <ContentError message="couldn't load the suggestion box" />;

  return (
    <ContentContainer>
      <h1 className="text-xl font-medium">suggestion box</h1>
      <p className="text-muted mt-1 mb-4 text-sm">your suggestions make us better</p>
      <NoteComposer questionId={null} placeholder={PLAIN_PLACEHOLDER} />
      {data.questions.length > 0 ? (
        <section className="mt-10">
          <h2 className="text-muted mb-2 text-sm">
            we would love specific feedback on these questions
          </h2>
          <ul className="border-border border-t">
            {data.questions.map((q) => (
              <li key={q.id} className="border-border border-b">
                <QuestionNote question={q} />
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </ContentContainer>
  );
}
