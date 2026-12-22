import type {
  ChatMessage,
  ClaimAssistResponse,
  ComparisonResult,
  ConversationDetail,
  ConversationSummary,
  DatasetStatus,
  ExtractedPolicyPreview,
  FamilyProfile,
  HealthCheckResponse,
  InsuranceCategory,
  InsurancePlan,
  LLMSettings,
  MedicalCostInsights,
  PolicyDiffResponse,
  PolicyDocument,
  PremiumPayment,
  PremiumPaymentInput,
  ProfileOverview,
  ProtectionInsight,
  RedFlagResponse,
  SavedComparison,
  SavedPlan,
  UserClaim,
  UserClaimInput,
  UserFamilyMember,
  UserFamilyMemberInput,
  UserPolicy,
  UserPolicyInput,
  UserPreferenceData,
  UserProfileData,
  UserRequirements,
  VaultDocument,
  WhatIfSimulateResponse,
} from '@/types/covach';

import { getAppCheckToken, getStoredSession } from '@/services/firebaseAuth';

const viteEnv = (import.meta as unknown as { env?: Record<string, string | undefined> }).env;
export const API_BASE = viteEnv?.VITE_API_BASE || '/api';

export const BRAND_BASE =
  typeof window !== 'undefined' && window.location.hostname.endsWith('.vercel.app')
    ? 'https://covach-ai-app.web.app'
    : '';

export function getAccessToken(): string | null {
  return getStoredSession()?.idToken || null;
}

export function authHeaders(): Record<string, string> {
  const token = getAccessToken();
  const appCheck = getAppCheckToken();
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(appCheck ? { 'X-Firebase-AppCheck': appCheck } : {}),
  };
}

function checkAuthExpired(res: Response): void {
  if (res.status === 401 && typeof window !== 'undefined') {
    window.dispatchEvent(new Event('covach-auth-expired'));
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const { headers: initHeaders, ...rest } = init || {};
  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: {
      'Content-Type': 'application/json',
      ...authHeaders(),
      ...(initHeaders as Record<string, string> | undefined),
    },
  });
  checkAuthExpired(res);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export function formatMoney(amount: number | null | undefined, currency = 'INR'): string {
  if (amount === null || amount === undefined) return 'Not listed';
  const cur = currency.toUpperCase();
  if (cur === 'USD') {
    return amount >= 1_000_000 ? `$${(amount / 1_000_000).toFixed(2).replace(/\.00$/, '')}M` : `$${Math.round(amount).toLocaleString('en-US')}`;
  }
  if (cur === 'GBP') return `£${Math.round(amount).toLocaleString('en-GB')}`;
  if (cur === 'EUR') return `€${Math.round(amount).toLocaleString('en-IE')}`;
  if (cur === 'SGD') return `S$${Math.round(amount).toLocaleString('en-SG')}`;
  if (cur === 'AED') return `AED ${Math.round(amount).toLocaleString('en-US')}`;
  if (amount >= 10_000_000) {
    const cr = (amount / 10_000_000).toFixed(2).replace(/\.00$/, '');
    return `₹${cr} Cr`;
  }
  if (amount >= 100_000) {
    const lakh = (amount / 100_000).toFixed(2).replace(/\.00$/, '');
    return `₹${lakh} Lakh`;
  }
  return `₹${Math.round(amount).toLocaleString('en-IN')}`;
}

export const api = {
  getAuthStatus: () => request<{ auth_provider: string; authenticated: boolean; user?: { uid: string; email: string } }>('/auth/status'),
  getAuthSession: () => request<{ authenticated: boolean; user: { uid: string; email: string; email_verified: boolean; is_admin: boolean } }>('/auth/session'),
  // Conversations & Chat
  listConversations: (q?: string) =>
    request<ConversationSummary[]>(`/conversations${q ? `?q=${encodeURIComponent(q)}` : ''}`),
  createConversation: () => request<ConversationSummary>('/conversations', { method: 'POST' }),
  getConversation: (id: string) => request<ConversationDetail>(`/conversations/${id}`),
  deleteConversation: (id: string) => request<{ deleted: boolean }>(`/conversations/${id}`, { method: 'DELETE' }),
  updateRequirements: (id: string, requirements: UserRequirements) =>
    request<ConversationSummary>(`/conversations/${id}/requirements`, {
      method: 'PATCH',
      body: JSON.stringify({ requirements }),
    }),

  async streamChat(
    payload: {
      conversation_id?: string | null;
      message: string;
      document_id?: string | null;
      document_ids?: string[];
      tool?: string | null;
      regenerate?: boolean;
    },
    handlers: {
      onMeta?: (data: { conversation: ConversationSummary; user_message?: ChatMessage | null }) => void;
      onToken: (delta: string) => void;
      onDone: (data: { conversation: ConversationSummary; message: ChatMessage }) => void;
    },
    signal?: AbortSignal
  ): Promise<void> {
    const res = await fetch(`${API_BASE}/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(payload),
      signal,
    });
    checkAuthExpired(res);
    if (!res.ok || !res.body) {
      throw new Error(`Stream error: ${res.status}`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split('\n\n');
      buffer = frames.pop() || '';

      for (const frame of frames) {
        const lines = frame.split('\n');
        let eventName = 'message';
        let dataStr = '';
        for (const line of lines) {
          if (line.startsWith('event:')) eventName = line.slice(6).trim();
          if (line.startsWith('data:')) dataStr += line.slice(5).trimStart();
        }
        if (!dataStr) continue;
        let parsed: any;
        try {
          parsed = JSON.parse(dataStr);
        } catch {
          continue;
        }
        if (eventName === 'meta' && handlers.onMeta) handlers.onMeta(parsed);
        if (eventName === 'token') handlers.onToken(parsed.delta || '');
        if (eventName === 'done') handlers.onDone(parsed);
      }
    }
  },

  submitFeedback: (payload: {
    conversation_id?: string | null;
    message_id?: string | null;
    plan_id?: string | null;
    rating: 1 | -1;
    comment?: string;
  }) => request<{ id: string; saved: boolean }>('/feedback', { method: 'POST', body: JSON.stringify(payload) }),

  // Plans & Kaggle datasets
  listPlans: (params?: { category?: string; classification?: string; q?: string }) => {
    const sp = new URLSearchParams();
    if (params?.category && params.category !== 'all') sp.set('category', params.category);
    if (params?.classification && params.classification !== 'all') sp.set('classification', params.classification);
    if (params?.q) sp.set('q', params.q);
    const qs = sp.toString();
    return request<InsurancePlan[]>(`/plans${qs ? `?${qs}` : ''}`);
  },
  getDatasetStatus: () => request<DatasetStatus[]>('/datasets/status'),
  refreshDatasets: () => request<{ refreshed: boolean }>('/datasets/refresh', { method: 'POST' }),
  getMedicalInsights: () => request<MedicalCostInsights>('/kaggle/medical-insights'),

  // Comparison & Saved
  comparePlans: (plan_ids: string[]) =>
    request<ComparisonResult>('/compare', { method: 'POST', body: JSON.stringify({ plan_ids }) }),
  listSavedPlans: () => request<SavedPlan[]>('/saved/plans'),
  savePlan: (plan_id: string, notes = '') =>
    request<{ id: string; saved: boolean }>('/saved/plans', { method: 'POST', body: JSON.stringify({ plan_id, notes }) }),
  removeSavedPlan: (plan_id: string) =>
    request<{ deleted: boolean }>(`/saved/plans/${plan_id}`, { method: 'DELETE' }),
  listSavedComparisons: () => request<SavedComparison[]>('/saved/comparisons'),
  saveComparison: (payload: { title: string; plan_ids: string[]; notes?: string; ai_summary?: string }) =>
    request<{ id: string; saved: boolean }>('/saved/comparisons', { method: 'POST', body: JSON.stringify(payload) }),
  deleteSavedComparison: (id: string) =>
    request<{ deleted: boolean }>(`/saved/comparisons/${id}`, { method: 'DELETE' }),

  // Documents
  async uploadDocument(file: File, conversationId?: string | null): Promise<PolicyDocument> {
    const fd = new FormData();
    fd.append('file', file);
    if (conversationId) fd.append('conversation_id', conversationId);
    const res = await fetch(`${API_BASE}/documents/upload`, {
      method: 'POST',
      headers: authHeaders(),
      body: fd,
    });
    checkAuthExpired(res);
    if (!res.ok) {
      const t = await res.text();
      throw new Error(t || 'Upload failed');
    }
    return res.json() as Promise<PolicyDocument>;
  },
  listDocuments: () => request<PolicyDocument[]>('/documents'),
  deleteDocument: (id: string) => request<{ deleted: boolean }>(`/documents/${id}`, { method: 'DELETE' }),

  // Settings
  getLLMSettings: () => request<LLMSettings>('/settings/llm'),
  updateLLMSettings: (payload: {
    provider?: string;
    gemini_api_key?: string;
    groq_api_key?: string;
    openai_api_key?: string;
    model?: string;
  }) => request<LLMSettings>('/settings/llm', { method: 'POST', body: JSON.stringify(payload) }),

  // Policy Tools (5 new features)
  getFamilyProfile: () => request<FamilyProfile>('/tools/family-profile'),
  runHealthCheck: (profile: FamilyProfile, document_ids: string[]) =>
    request<HealthCheckResponse>('/tools/health-check', {
      method: 'POST',
      body: JSON.stringify({ profile, document_ids }),
    }),
  runPolicyDiff: (document_a_id: string, document_b_id: string) =>
    request<PolicyDiffResponse>('/tools/policy-diff', {
      method: 'POST',
      body: JSON.stringify({ document_a_id, document_b_id }),
    }),
  runSimulation: (payload: {
    category: InsuranceCategory;
    budget_amount: number;
    budget_period: 'monthly' | 'annual';
    desired_coverage: number;
    policy_duration: string;
    coverage_scope: 'individual' | 'family';
    age?: number | null;
  }) =>
    request<WhatIfSimulateResponse>('/tools/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  runClaimAssist: (question: string, document_ids: string[]) =>
    request<ClaimAssistResponse>('/tools/claim-assist', {
      method: 'POST',
      body: JSON.stringify({ question, document_ids }),
    }),
  runRedFlags: (document_id: string) =>
    request<RedFlagResponse>('/tools/red-flags', {
      method: 'POST',
      body: JSON.stringify({ document_id }),
    }),

  // Personal Profile & My Insurance Portfolio
  profile: {
    getOverview: () => request<ProfileOverview>('/profile/overview'),
    getInsights: () => request<ProtectionInsight[]>('/profile/insights'),
    getPersonal: () => request<UserProfileData>('/profile/personal'),
    updatePersonal: (payload: UserProfileData) =>
      request<UserProfileData>('/profile/personal', {
        method: 'PUT',
        body: JSON.stringify(payload),
      }),

    listPolicies: (params?: { category?: string; status?: string; q?: string }) => {
      const sp = new URLSearchParams();
      if (params?.category && params.category !== 'all') sp.set('category', params.category);
      if (params?.status && params.status !== 'all') sp.set('status', params.status);
      if (params?.q) sp.set('q', params.q);
      const qs = sp.toString();
      return request<UserPolicy[]>(`/profile/policies${qs ? `?${qs}` : ''}`);
    },
    createPolicy: (payload: UserPolicyInput) =>
      request<UserPolicy>('/profile/policies', { method: 'POST', body: JSON.stringify(payload) }),
    updatePolicy: (id: string, payload: UserPolicyInput) =>
      request<UserPolicy>(`/profile/policies/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
    deletePolicy: (id: string) =>
      request<{ deleted: boolean }>(`/profile/policies/${id}`, { method: 'DELETE' }),

    async extractPolicyFromFile(file: File): Promise<ExtractedPolicyPreview> {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch(`${API_BASE}/profile/policies/extract-from-document`, {
        method: 'POST',
        headers: authHeaders(),
        body: fd,
      });
      checkAuthExpired(res);
      if (!res.ok) throw new Error((await res.text()) || 'Extraction failed');
      return res.json() as Promise<ExtractedPolicyPreview>;
    },

    listFamily: () => request<UserFamilyMember[]>('/profile/family'),
    addFamilyMember: (payload: UserFamilyMemberInput) =>
      request<UserFamilyMember>('/profile/family', { method: 'POST', body: JSON.stringify(payload) }),
    updateFamilyMember: (id: string, payload: UserFamilyMemberInput) =>
      request<UserFamilyMember>(`/profile/family/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
    deleteFamilyMember: (id: string) =>
      request<{ deleted: boolean }>(`/profile/family/${id}`, { method: 'DELETE' }),

    listClaims: () => request<UserClaim[]>('/profile/claims'),
    addClaim: (payload: UserClaimInput) =>
      request<UserClaim>('/profile/claims', { method: 'POST', body: JSON.stringify(payload) }),
    updateClaim: (id: string, payload: UserClaimInput) =>
      request<UserClaim>(`/profile/claims/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
    deleteClaim: (id: string) =>
      request<{ deleted: boolean }>(`/profile/claims/${id}`, { method: 'DELETE' }),

    listPayments: (params?: { category?: string; insurer?: string; year?: string; month?: string }) => {
      const sp = new URLSearchParams();
      if (params?.category && params.category !== 'all') sp.set('category', params.category);
      if (params?.insurer && params.insurer !== 'all') sp.set('insurer', params.insurer);
      if (params?.year && params.year !== 'all') sp.set('year', params.year);
      if (params?.month && params.month !== 'all') sp.set('month', params.month);
      const qs = sp.toString();
      return request<PremiumPayment[]>(`/profile/payments${qs ? `?${qs}` : ''}`);
    },
    addPayment: (payload: PremiumPaymentInput) =>
      request<PremiumPayment>('/profile/payments', { method: 'POST', body: JSON.stringify(payload) }),
    deletePayment: (id: string) =>
      request<{ deleted: boolean }>(`/profile/payments/${id}`, { method: 'DELETE' }),

    listVaultDocuments: (category?: string) =>
      request<VaultDocument[]>(`/profile/documents${category && category !== 'all' ? `?category=${category}` : ''}`),
    async uploadVaultDocument(
      file: File,
      opts?: { category?: string; document_kind?: string; policy_id?: string | null; notes?: string }
    ): Promise<VaultDocument> {
      const fd = new FormData();
      fd.append('file', file);
      if (opts?.category) fd.append('category', opts.category);
      if (opts?.document_kind) fd.append('document_kind', opts.document_kind);
      if (opts?.policy_id) fd.append('policy_id', opts.policy_id);
      if (opts?.notes) fd.append('notes', opts.notes);
      const res = await fetch(`${API_BASE}/profile/documents/upload`, {
        method: 'POST',
        headers: authHeaders(),
        body: fd,
      });
      checkAuthExpired(res);
      if (!res.ok) throw new Error((await res.text()) || 'Vault upload failed');
      return res.json() as Promise<VaultDocument>;
    },
    updateVaultDocument: (
      id: string,
      payload: { filename?: string; category?: string; document_kind?: string; policy_id?: string | null; notes?: string }
    ) => request<VaultDocument>(`/profile/documents/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
    async downloadVaultDocument(id: string, filename: string): Promise<void> {
      const res = await fetch(`${API_BASE}/profile/documents/${id}/download`, {
        headers: authHeaders(),
      });
      checkAuthExpired(res);
      if (!res.ok) throw new Error((await res.text()) || 'Download unavailable');
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1500);
    },
    deleteVaultDocument: (id: string) =>
      request<{ deleted: boolean }>(`/profile/documents/${id}`, { method: 'DELETE' }),

    getPreferences: () => request<UserPreferenceData>('/profile/preferences'),
    updatePreferences: (payload: UserPreferenceData) =>
      request<UserPreferenceData>('/profile/preferences', { method: 'PUT', body: JSON.stringify(payload) }),
    exportData: () => request<Record<string, unknown>>('/profile/export'),
    async deleteAccount(): Promise<{ deleted: boolean }> {
      return request<{ deleted: boolean }>('/profile/account', { method: 'DELETE' });
    },
  },
};
