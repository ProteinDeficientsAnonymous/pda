import { useParams } from 'react-router-dom';

import { getApiStatus } from '@/api/apiErrors';
import { type IdeaWallDetail, useIdeaWall } from '@/api/ideaWalls';
import { ContentContainer, ContentError, ContentLoading } from '@/screens/public/ContentContainer';
import { RecapList } from '@/screens/suggestions/RecapList';
import { TapedNote } from '@/screens/suggestions/TapedNote';

import { wallMetaLine } from './wallMeta';
import { WallNoteActions } from './WallNoteActions';
import { WallNoteCard } from './WallNoteCard';
import { WallNoteForm } from './WallNoteForm';

function whoIsOn(wall: IdeaWallDetail): string | null {
  const names = [...wall.invitedRoleNames, ...wall.invitedPeople];
  return names.length > 0 ? `who's on this wall: ${names.join(', ')}` : null;
}

export default function WallScreen() {
  const { id = '' } = useParams();
  const { data: wall, isPending, isError, error } = useIdeaWall(id);
  if (isPending) return <ContentLoading />;
  if (isError) {
    // same screen for a missing wall and one you're not on
    if (getApiStatus(error) === 404) {
      return (
        <ContentContainer>
          <p className="text-muted text-sm">there's nothing here</p>
        </ContentContainer>
      );
    }
    return <ContentError message="couldn't load this wall" />;
  }

  const who = whoIsOn(wall);
  return (
    <ContentContainer>
      <TapedNote className="mb-4">
        <h1 className="text-lg font-medium">{wall.prompt}</h1>
        <p className="text-muted mt-1 text-xs">{wallMetaLine(wall)}</p>
      </TapedNote>
      {who ? <p className="text-muted mb-6 text-xs">{who}</p> : null}
      {wall.recap ? (
        <div className="mb-8">
          <RecapList recaps={[wall.recap]} />
        </div>
      ) : null}
      <div className="grid grid-cols-2 gap-4">
        {wall.notes.map((note) => (
          <WallNoteCard
            key={note.id}
            note={note}
            actions={<WallNoteActions wall={wall} note={note} />}
          />
        ))}
      </div>
      {wall.isOpen ? <WallNoteForm wallId={wall.id} /> : null}
    </ContentContainer>
  );
}
