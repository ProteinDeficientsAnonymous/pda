import { useSuggestionBox } from '@/api/suggestions';
import { ContentContainer, ContentError, ContentLoading } from '@/screens/public/ContentContainer';

import { NoteComposer } from './NoteComposer';
import { QuestionNote } from './QuestionNote';
import { RecapList } from './RecapList';
import { TapedNote } from './TapedNote';

const PLAIN_PLACEHOLDER = 'a suggestion, a worry, a thank you…';

export default function SuggestionBoxScreen() {
  const { data, isPending, isError } = useSuggestionBox();
  if (isPending) return <ContentLoading />;
  if (isError) return <ContentError message="couldn't load the suggestion box" />;

  const hasQuestions = data.questions.length > 0;
  return (
    <ContentContainer>
      {hasQuestions ? (
        <>
          <h1 className="mb-6 text-xl font-medium">we have a couple questions for you</h1>
          <div className="flex flex-col gap-6">
            {data.questions.map((q) => (
              <QuestionNote key={q.id} question={q} />
            ))}
          </div>
          <p className="border-border-strong text-muted my-6 border-t border-dashed pt-4 text-center text-sm">
            or tell us anything
          </p>
        </>
      ) : (
        <h1 className="mb-6 text-xl font-medium">what's on your mind?</h1>
      )}
      <TapedNote>
        <NoteComposer questionId={null} placeholder={PLAIN_PLACEHOLDER} />
      </TapedNote>
      <RecapList recaps={data.recaps} />
    </ContentContainer>
  );
}
