import { useState } from 'react';

import { SegmentedControl } from '@/components/ui/SegmentedControl';
import { ContentContainer } from '@/screens/public/ContentContainer';

import { SuggestionInbox } from './SuggestionInbox';
import { SuggestionQuestionList } from './SuggestionQuestionList';

type Tab = 'inbox' | 'questions';

export default function SuggestionsAdminScreen() {
  const [tab, setTab] = useState<Tab>('inbox');
  return (
    <ContentContainer>
      <h1 className="mb-6 text-2xl font-medium tracking-tight">suggestions</h1>
      <SegmentedControl
        name="suggestions-tab"
        ariaLabel="suggestions view"
        className="mb-6"
        options={[
          { value: 'inbox', label: 'inbox' },
          { value: 'questions', label: 'questions' },
        ]}
        value={tab}
        onChange={setTab}
      />
      {tab === 'inbox' ? <SuggestionInbox /> : <SuggestionQuestionList />}
    </ContentContainer>
  );
}
