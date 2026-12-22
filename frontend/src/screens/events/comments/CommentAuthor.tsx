import { Link } from 'react-router-dom';

import { useAuthStore } from '@/auth/store';
import type { EventCommentReply } from '@/models/eventComment';
import { cn } from '@/utils/cn';

interface Props {
  comment: EventCommentReply;
  avatarClassName: string;
}

export function CommentAuthor({ comment, avatarClassName }: Props) {
  const authed = useAuthStore((s) => s.status === 'authed');
  const className = 'inline-flex items-center gap-2 text-sm font-medium lowercase';
  const content = (
    <>
      {comment.authorPhotoUrl ? (
        <img
          src={comment.authorPhotoUrl}
          alt=""
          className={cn('rounded-full object-cover', avatarClassName)}
        />
      ) : null}
      <span>{comment.authorDisplayName}</span>
    </>
  );

  if (!authed || !comment.authorHasProfile) return <span className={className}>{content}</span>;
  return (
    <Link to={`/members/${comment.authorId}`} className={cn(className, 'hover:underline')}>
      {content}
    </Link>
  );
}
