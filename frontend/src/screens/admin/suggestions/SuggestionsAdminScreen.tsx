import { ContentContainer } from '@/screens/public/ContentContainer';

import { SuggestionInbox } from './SuggestionInbox';

export default function SuggestionsAdminScreen() {
  return (
    <ContentContainer>
      <h1 className="mb-6 text-2xl font-medium tracking-tight">suggestions</h1>
      <SuggestionInbox />
    </ContentContainer>
  );
}
