import { getApps, initializeApp, type FirebaseApp } from 'firebase/app';
import {
  browserSessionPersistence,
  createUserWithEmailAndPassword,
  getAuth,
  GoogleAuthProvider,
  onIdTokenChanged,
  sendEmailVerification,
  sendPasswordResetEmail,
  setPersistence,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  type Auth,
  type User,
} from 'firebase/auth';

export interface FirebaseSession {
  uid: string;
  email: string;
  emailVerified: boolean;
  displayName?: string;
  idToken: string;
  refreshToken: string;
  expiresAtMs: number;
}

const SESSION_KEY = 'covach_firebase_session_v1';
const APP_CHECK_KEY = 'covach_appcheck_token';

const viteEnv = (import.meta as unknown as { env?: Record<string, string | undefined> }).env;
export const FIREBASE_API_KEY = (viteEnv?.VITE_FIREBASE_API_KEY || '').trim();
export const FIREBASE_AUTH_DOMAIN = (viteEnv?.VITE_FIREBASE_AUTH_DOMAIN || 'covach-ai-app.firebaseapp.com').trim();
export const FIREBASE_PROJECT_ID = (viteEnv?.VITE_FIREBASE_PROJECT_ID || 'covach-ai-app').trim();

let _app: FirebaseApp | null = null;
let _auth: Auth | null = null;

function _getFirebaseAuth(): Auth {
  if (!FIREBASE_API_KEY) {
    throw new Error('Firebase Web API key (VITE_FIREBASE_API_KEY) is not configured yet.');
  }
  if (_auth) return _auth;
  const existing = getApps();
  _app =
    existing.length > 0
      ? existing[0]
      : initializeApp({
          apiKey: FIREBASE_API_KEY,
          authDomain: FIREBASE_AUTH_DOMAIN,
          projectId: FIREBASE_PROJECT_ID,
        });
  _auth = getAuth(_app);
  setPersistence(_auth, browserSessionPersistence).catch(() => {});
  return _auth;
}

export function isFirebaseConfigured(): boolean {
  return Boolean(FIREBASE_API_KEY);
}

export function getStoredSession(): FirebaseSession | null {
  try {
    if (typeof window === 'undefined') return null;
    const raw = window.sessionStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as FirebaseSession;
  } catch {
    return null;
  }
}

export function saveStoredSession(sess: FirebaseSession | null): void {
  try {
    if (typeof window === 'undefined') return;
    if (sess) {
      window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(sess));
    } else {
      window.sessionStorage.removeItem(SESSION_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

export function getAppCheckToken(): string | null {
  try {
    return typeof window !== 'undefined' ? window.sessionStorage.getItem(APP_CHECK_KEY) : null;
  } catch {
    return null;
  }
}

async function _userToSession(user: User, forceRefresh = false): Promise<FirebaseSession> {
  const idToken = await user.getIdToken(forceRefresh);
  const sess: FirebaseSession = {
    uid: user.uid,
    email: user.email || '',
    emailVerified: user.emailVerified,
    displayName: user.displayName || undefined,
    idToken,
    refreshToken: user.refreshToken || '',
    expiresAtMs: Date.now() + 50 * 60 * 1000,
  };
  saveStoredSession(sess);
  return sess;
}

function _friendlyAuthError(err: unknown): Error {
  const msg = err instanceof Error ? err.message : String(err || '');
  if (msg.includes('auth/email-already-in-use')) return new Error('An account with this email already exists.');
  if (msg.includes('auth/invalid-credential') || msg.includes('auth/wrong-password') || msg.includes('auth/user-not-found')) {
    return new Error('Invalid email or password.');
  }
  if (msg.includes('auth/weak-password')) return new Error('Password must be at least 6 characters.');
  if (msg.includes('auth/too-many-requests')) return new Error('Too many attempts. Please wait a few minutes.');
  if (msg.includes('auth/popup-closed-by-user')) return new Error('Google sign-in popup was closed before completing.');
  if (msg.includes('auth/popup-blocked')) return new Error('Browser blocked the Google sign-in popup. Please allow popups and try again.');
  if (msg.includes('auth/unauthorized-domain')) return new Error('This domain is not added under Firebase Authorized Domains.');
  return err instanceof Error ? err : new Error(msg || 'Authentication failed.');
}

export function subscribeFirebaseSession(cb: (sess: FirebaseSession | null) => void): () => void {
  if (!FIREBASE_API_KEY) {
    cb(getStoredSession());
    return () => {};
  }
  try {
    const auth = _getFirebaseAuth();
    return onIdTokenChanged(auth, async (user) => {
      if (!user) {
        saveStoredSession(null);
        cb(null);
        return;
      }
      try {
        const sess = await _userToSession(user, false);
        cb(sess);
      } catch {
        cb(null);
      }
    });
  } catch {
    cb(null);
    return () => {};
  }
}

export async function signUpWithEmail(email: string, password: string): Promise<FirebaseSession> {
  try {
    const auth = _getFirebaseAuth();
    const cred = await createUserWithEmailAndPassword(auth, email, password);
    await sendEmailVerification(cred.user).catch(() => {});
    return _userToSession(cred.user, true);
  } catch (err) {
    throw _friendlyAuthError(err);
  }
}

export async function signInWithEmail(email: string, password: string): Promise<FirebaseSession> {
  try {
    const auth = _getFirebaseAuth();
    const cred = await signInWithEmailAndPassword(auth, email, password);
    return _userToSession(cred.user, true);
  } catch (err) {
    throw _friendlyAuthError(err);
  }
}

export async function signInWithGoogle(): Promise<FirebaseSession> {
  try {
    const auth = _getFirebaseAuth();
    const provider = new GoogleAuthProvider();
    provider.setCustomParameters({ prompt: 'select_account' });
    const cred = await signInWithPopup(auth, provider);
    return _userToSession(cred.user, true);
  } catch (err) {
    throw _friendlyAuthError(err);
  }
}

export async function sendVerificationEmail(): Promise<void> {
  const auth = _getFirebaseAuth();
  if (!auth.currentUser) throw new Error('Please sign in first.');
  try {
    await sendEmailVerification(auth.currentUser);
  } catch (err) {
    throw _friendlyAuthError(err);
  }
}

export async function sendPasswordReset(email: string): Promise<void> {
  try {
    const auth = _getFirebaseAuth();
    await sendPasswordResetEmail(auth, email);
  } catch (err) {
    throw _friendlyAuthError(err);
  }
}

export async function refreshFirebaseSession(prev?: FirebaseSession | null): Promise<FirebaseSession | null> {
  if (!FIREBASE_API_KEY) return prev || null;
  const auth = _getFirebaseAuth();
  if (!auth.currentUser) return null;
  await auth.currentUser.reload();
  return _userToSession(auth.currentUser, true);
}

export function signOutFirebase(): void {
  saveStoredSession(null);
  if (FIREBASE_API_KEY) {
    try {
      const auth = _getFirebaseAuth();
      signOut(auth).catch(() => {});
    } catch {
      // ignore if uninitialized
    }
  }
}
