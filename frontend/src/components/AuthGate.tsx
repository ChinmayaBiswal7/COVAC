import React, { useEffect, useState } from 'react';
import { CheckCircle2, Eye, EyeOff, Loader2, Mail, RefreshCw, ShieldCheck } from 'lucide-react';
import { CovachLogo } from '@/components/ui/CovachLogo';
import {
  FIREBASE_API_KEY,
  refreshFirebaseSession,
  sendPasswordReset,
  sendVerificationEmail,
  signInWithEmail,
  signInWithGoogle,
  signOutFirebase,
  signUpWithEmail,
  subscribeFirebaseSession,
  type FirebaseSession,
} from '@/services/firebaseAuth';

interface AuthGateProps {
  children: (onSignOut: () => void) => React.ReactNode;
}

type AuthMode = 'signin' | 'signup' | 'reset';

export const AuthGate: React.FC<AuthGateProps> = ({ children }) => {
  const [checking, setChecking] = useState(true);
  const [session, setSession] = useState<FirebaseSession | null>(null);
  const [mode, setMode] = useState<AuthMode>('signin');

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPwd, setShowPwd] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    const unsub = subscribeFirebaseSession((sess) => {
      setSession(sess);
      setChecking(false);
    });
    const handleExpired = () => {
      signOutFirebase();
      setSession(null);
      setError('Your session expired. Please sign in again.');
    };
    window.addEventListener('covach-auth-expired', handleExpired);
    return () => {
      unsub();
      window.removeEventListener('covach-auth-expired', handleExpired);
    };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim() || submitting) return;
    setSubmitting(true);
    setError('');
    setNotice('');
    try {
      if (mode === 'reset') {
        await sendPasswordReset(email.trim());
        setNotice('Password reset link sent to your email.');
        setMode('signin');
      } else if (mode === 'signup') {
        const sess = await signUpWithEmail(email.trim(), password);
        setSession(sess);
        setNotice('Account created! Please check your inbox and verify your email.');
      } else {
        const sess = await signInWithEmail(email.trim(), password);
        setSession(sess);
      }
      setPassword('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleGoogleSignIn = async () => {
    if (submitting) return;
    setSubmitting(true);
    setError('');
    setNotice('');
    try {
      const sess = await signInWithGoogle();
      setSession(sess);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Google sign-in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleResendVerification = async () => {
    if (!session) return;
    setSubmitting(true);
    setError('');
    setNotice('');
    try {
      await sendVerificationEmail();
      setNotice(`Verification email resent to ${session.email}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resend verification email.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleCheckVerified = async () => {
    if (!session) return;
    setSubmitting(true);
    setError('');
    try {
      const refreshed = await refreshFirebaseSession(session);
      setSession(refreshed);
      if (!refreshed?.emailVerified) {
        setError('Email is still unverified. Click the link in your inbox, then tap Check Again.');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification check failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleSignOut = () => {
    signOutFirebase();
    setSession(null);
    setPassword('');
    setError('');
    setNotice('');
  };

  if (checking) {
    return (
      <div className="flex min-h-[100dvh] items-center justify-center bg-zinc-50 dark:bg-zinc-950">
        <div className="flex items-center gap-2.5 text-sm text-zinc-500">
          <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
          <span>Verifying your COVACH session...</span>
        </div>
      </div>
    );
  }

  if (session && !session.emailVerified) {
    return (
      <div className="flex min-h-[100dvh] items-center justify-center bg-zinc-50 px-3 py-6 sm:px-4 dark:bg-zinc-950">
        <div className="w-full max-w-sm rounded-3xl border border-zinc-200 bg-white p-5 shadow-xl sm:p-7 dark:border-zinc-800 dark:bg-zinc-900">
          <div className="flex flex-col items-center text-center">
            <Mail className="h-10 w-10 text-blue-600" />
            <h1 className="mt-3 text-lg font-semibold text-zinc-900 dark:text-zinc-100">Verify Your Email</h1>
            <p className="mt-1.5 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
              We sent a verification link to <strong>{session.email}</strong>. Verify your email before accessing personal policies and AI chat.
            </p>
          </div>
          {error && <p className="mt-3 text-center text-xs text-red-500">{error}</p>}
          {notice && <p className="mt-3 text-center text-xs text-emerald-600 dark:text-emerald-400">{notice}</p>}
          <div className="mt-5 space-y-2.5">
            <button
              type="button"
              disabled={submitting}
              onClick={handleCheckVerified}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <CheckCircle2 className="h-4 w-4" />
              I&apos;ve Verified — Continue
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={handleResendVerification}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-zinc-200 py-2 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Resend Verification Email
            </button>
            <button
              type="button"
              onClick={handleSignOut}
              className="w-full py-1.5 text-xs text-zinc-500 hover:text-zinc-700 dark:hover:text-zinc-300"
            >
              Use a different account
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!session) {
    return (
      <div className="flex min-h-[100dvh] items-center justify-center bg-zinc-50 px-3 py-6 sm:px-4 dark:bg-zinc-950">
        <div className="w-full max-w-sm rounded-3xl border border-zinc-200 bg-white p-5 shadow-xl sm:p-7 dark:border-zinc-800 dark:bg-zinc-900">
          <div className="flex flex-col items-center text-center">
            <CovachLogo size={42} showWordmark={false} />
            <h1 className="mt-4 text-lg font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
              {mode === 'signin'
                ? 'Sign in to COVACH'
                : mode === 'signup'
                ? 'Create your COVACH account'
                : 'Reset your password'}
            </h1>
            <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
              Covering you, not confusing you. Private, user-isolated insurance & financial guidance.
            </p>
          </div>

          {!FIREBASE_API_KEY && (
            <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-[11px] text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-200">
              Firebase Web API Key (<code>VITE_FIREBASE_API_KEY</code>) is not configured in frontend env yet.
            </div>
          )}

          {FIREBASE_API_KEY && mode !== 'reset' && (
            <div className="mt-5">
              <button
                type="button"
                disabled={submitting}
                onClick={handleGoogleSignIn}
                className="flex w-full items-center justify-center gap-2.5 rounded-xl border border-zinc-200 bg-white py-2.5 text-sm font-medium text-zinc-800 shadow-xs transition hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100 dark:hover:bg-zinc-800"
              >
                <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                  <path
                    fill="#4285F4"
                    d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
                  />
                  <path
                    fill="#34A853"
                    d="M12 24c3.3 0 6.08-1.09 8.1-2.96l-3.88-3.05c-1.1.74-2.52 1.18-4.22 1.18-3.24 0-5.98-2.19-6.96-5.14H1.04v3.14C3.05 21.17 7.21 24 12 24Z"
                  />
                  <path
                    fill="#FBBC05"
                    d="M5.04 14.03a7.17 7.17 0 0 1 0-4.06V6.83H1.04a11.98 11.98 0 0 0 0 10.34l4-3.14Z"
                  />
                  <path
                    fill="#EA4335"
                    d="M12 4.75c1.79 0 3.4.62 4.67 1.82l3.5-3.5C18.07 1.19 15.3 0 12 0 7.21 0 3.05 2.83 1.04 6.83l4 3.14c.98-2.95 3.72-5.22 6.96-5.22Z"
                  />
                </svg>
                Continue with Google
              </button>

              <div className="my-4 flex items-center gap-2 text-[11px] text-zinc-400">
                <div className="h-px flex-1 bg-zinc-200 dark:bg-zinc-800" />
                <span>or with email</span>
                <div className="h-px flex-1 bg-zinc-200 dark:bg-zinc-800" />
              </div>
            </div>
          )}

          <form onSubmit={handleSubmit} className={mode === 'reset' ? 'mt-5 space-y-3' : 'space-y-3'}>
            <input
              type="email"
              required
              autoFocus
              autoComplete="email"
              aria-label="Email address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Email address"
              className="w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3.5 py-2.5 text-sm text-zinc-900 outline-none focus:border-blue-500 focus:bg-white dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
            />
            {mode !== 'reset' && (
              <div className="relative">
                <input
                  type={showPwd ? 'text' : 'password'}
                  required
                  minLength={6}
                  autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
                  aria-label="Password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Password (min 6 characters)"
                  className="w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3.5 py-2.5 pr-10 text-sm text-zinc-900 outline-none focus:border-blue-500 focus:bg-white dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
                />
                <button
                  type="button"
                  onClick={() => setShowPwd((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-600"
                  aria-label={showPwd ? 'Hide password' : 'Show password'}
                >
                  {showPwd ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            )}

            {error && <p className="text-center text-xs text-red-500">{error}</p>}
            {notice && <p className="text-center text-xs text-emerald-600 dark:text-emerald-400">{notice}</p>}

            <button
              type="submit"
              disabled={submitting || !email.trim()}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 py-2.5 text-sm font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
              {mode === 'signin' ? 'Sign In' : mode === 'signup' ? 'Create Account' : 'Send Reset Email'}
            </button>
          </form>

          <div className="mt-4 flex items-center justify-between text-xs text-zinc-500">
            {mode === 'signin' ? (
              <>
                <button type="button" onClick={() => { setMode('signup'); setError(''); }} className="hover:text-blue-600">
                  Create account
                </button>
                <button type="button" onClick={() => { setMode('reset'); setError(''); }} className="hover:text-blue-600">
                  Forgot password?
                </button>
              </>
            ) : (
              <button type="button" onClick={() => { setMode('signin'); setError(''); }} className="mx-auto hover:text-blue-600">
                Back to Sign In
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }

  return <>{children(handleSignOut)}</>;
};
