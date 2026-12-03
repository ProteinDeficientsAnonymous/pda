import { Link } from 'react-router-dom';

import { useIdeaWalls } from '@/api/ideaWalls';
import { ContentContainer, ContentError, ContentLoading } from '@/screens/public/ContentContainer';
import { TapedNote } from '@/screens/suggestions/TapedNote';

import { wallMetaLine } from './wallMeta';

export default function WallsScreen() {
  const { data, isPending, isError } = useIdeaWalls();
  if (isPending) return <ContentLoading />;
  if (isError) return <ContentError message="couldn't load your idea walls" />;

  return (
    <ContentContainer>
      <h1 className="mb-6 text-xl font-medium">idea walls</h1>
      {data.length === 0 ? (
        <p className="text-muted text-sm">you're not on any idea walls yet</p>
      ) : (
        <ul className="flex flex-col gap-6">
          {data.map((wall, i) => (
            <li key={wall.id}>
              <TapedNote rotate={i % 2 ? 'rotate-1' : '-rotate-1'}>
                <Link to={`/walls/${wall.id}`} className="block">
                  <span className="block text-base font-medium">{wall.prompt}</span>
                  <span className="text-muted mt-1 block text-xs">{wallMetaLine(wall)}</span>
                </Link>
              </TapedNote>
            </li>
          ))}
        </ul>
      )}
    </ContentContainer>
  );
}
