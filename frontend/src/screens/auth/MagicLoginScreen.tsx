import { AxiosError } from 'axios';
import { useEffect, useRef, useState } from 'react';
import { Navigate, useNavigate, useParams, useSearchParams } from 'react-router-dom';

import { extractApiError, hasErrorCode } from '@/api/apiErrors';
import { Code } from '@/api/validationCodes.gen';
import { useAuthStore } from '@/auth/store';
import { Button } from '@/components/ui/Button';
import { postAuthRedirect } from '@/models/user';

import { AuthLayout } from './AuthLayout';
import { ExpiredLinkNewLink } from './ExpiredLinkNewLink';
import { ExpiredLinkPhoneForm } from './ExpiredLinkPhoneForm';
import { safeRedirect } from './redirect';
import { RequestToJoinAgain } from './RequestToJoinAgain';

type State =
  | 'pending'
  | 'expired'
  | 'expired_no_password'
  | 'cross_user'
  | 'blocked'
  | 'rejected'
  | 'archived';

export default function MagicLoginScreen() {
  const { token } = useParams();
  const magicLogin = useAuthStore((s) => s.magicLogin);
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [state, setState] = useState<State>('pending');
  const [blockedMessage, setBlockedMessage] = useState('');
  // Magic-login tokens are single-use. Guard against StrictMode double-fire
  // and any re-mount from upstream (e.g. AuthBoot) so we only spend the
  // token once per component lifetime.
  const firedFor = useRef<string | null>(null);

  useEffect(() => {
    if (!token) return;
    if (firedFor.current === token) return;
    firedFor.current = token;
    void magicLogin(token)
      .then(() => {
        // Route based on the fresh user in the store. Doing this here (instead
        // of leaning on OnboardingGate) avoids a race where the target route
        // renders before the gate re-evaluates with the new auth state.
        const user = useAuthStore.getState().user;
        // Same shared decision as OnboardingGate, so the two can't disagree —
        // covers password setup (/onboarding, /new-password) AND consent
        // (/consent) in the same priority order.
        const gateTarget = postAuthRedirect(user);
        if (gateTarget) {
          void navigate(gateTarget, { replace: true });
          return;
        }
        void navigate(safeRedirect(params.get('redirect')), { replace: true });
      })
      .catch((err: unknown) => {
        if (hasErrorCode(err, Code.Auth.MagicLinkAlreadySignedIn)) {
          void navigate(safeRedirect(params.get('redirect')), { replace: true });
          return;
        }
        // the backend sends this code only when the link's account has no password
        if (hasErrorCode(err, Code.Auth.MagicLinkAlreadyUsed)) {
          setState('expired_no_password');
          return;
        }
        if (hasErrorCode(err, Code.Auth.AccountRejected)) {
          setState('rejected');
          return;
        }
        if (hasErrorCode(err, Code.Auth.AccountArchived)) {
          setState('archived');
          return;
        }
        if (
          hasErrorCode(err, Code.Auth.AccountGuidelinesPaused) ||
          hasErrorCode(err, Code.Auth.NotAMember)
        ) {
          setBlockedMessage(extractApiError(err) ?? '');
          setState('blocked');
          return;
        }
        // 403 means the caller is already signed in as a different user. The
        // store preserves that session, so surface a distinct message instead
        // of the generic "link expired" and a "request new link" CTA that
        // would just rotate the victim's own magic token.
        if (err instanceof AxiosError && err.response?.status === 403) {
          setState('cross_user');
          return;
        }
        setState('expired');
      });
  }, [token, magicLogin, navigate, params]);

  if (!token) return <Navigate to="/login" replace />;

  if (state === 'rejected') {
    return (
      <AuthLayout title="not approved" subtitle="your request to join wasn't approved">
        <RequestToJoinAgain />
      </AuthLayout>
    );
  }

  if (state === 'archived') {
    return (
      <AuthLayout title="can't sign in" subtitle="this account is no longer active">
        <RequestToJoinAgain />
      </AuthLayout>
    );
  }

  if (state === 'blocked') {
    return (
      <AuthLayout title="can't sign in" subtitle={blockedMessage}>
        <Button
          fullWidth
          className="mt-4"
          onClick={() => {
            void navigate('/calendar', { replace: true });
          }}
        >
          back to calendar
        </Button>
      </AuthLayout>
    );
  }

  if (state === 'cross_user') {
    return (
      <AuthLayout title="already signed in" subtitle="this link is for a different account">
        <p className="text-foreground-tertiary text-sm">log out first, then open the link again</p>
        <Button
          fullWidth
          className="mt-4"
          onClick={() => {
            void navigate('/calendar', { replace: true });
          }}
        >
          back to calendar
        </Button>
      </AuthLayout>
    );
  }

  if (state === 'expired_no_password') {
    return (
      <AuthLayout title="link expired" subtitle="this login link didn't work">
        <ExpiredLinkNewLink />
      </AuthLayout>
    );
  }

  if (state === 'expired') {
    return (
      <AuthLayout title="link expired" subtitle="pop in your number to sign in">
        <ExpiredLinkPhoneForm />
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="signing you in…">
      <p className="text-muted text-sm">hold tight 🌿</p>
    </AuthLayout>
  );
}
