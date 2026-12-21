import { Link } from 'react-router-dom';

export function RequestToJoinAgain() {
  return (
    <p className="text-foreground-tertiary text-sm">
      you're welcome to{' '}
      <Link to="/join" className="text-brand-700 hover:text-brand-900">
        request to join again
      </Link>
    </p>
  );
}
