import { describe, expect, it, beforeEach } from 'vitest';
import { authHeaders, getAccessToken } from '@/services/api';
import { saveStoredSession, signOutFirebase } from '@/services/firebaseAuth';

// Provide minimal browser sessionStorage mock in Vitest Node environment
const mem = new Map<string, string>();
(globalThis as unknown as { window: unknown }).window = {
  sessionStorage: {
    getItem: (k: string) => mem.get(k) ?? null,
    setItem: (k: string, v: string) => { mem.set(k, v); },
    removeItem: (k: string) => { mem.delete(k); },
  },
};

describe('COVACH Auth & Header Security', () => {
  beforeEach(() => {
    mem.clear();
    signOutFirebase();
  });

  it('sends no Bearer token or spoofable profile header when signed out', () => {
    expect(getAccessToken()).toBeNull();
    const hdrs = authHeaders();
    expect(hdrs.Authorization).toBeUndefined();
    expect((hdrs as Record<string, string>)['X-Covach-Profile']).toBeUndefined();
  });

  it('attaches verified Firebase ID token in Authorization header when signed in', () => {
    saveStoredSession({
      uid: 'uid_test_1',
      email: 'user@example.com',
      emailVerified: true,
      idToken: 'firebase-jwt-token',
      refreshToken: 'ref-1',
      expiresAtMs: Date.now() + 3600_000,
    });
    const hdrs = authHeaders();
    expect(hdrs.Authorization).toBe('Bearer firebase-jwt-token');
  });
});
