import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Bell,
  Calendar,
  CheckCircle2,
  CreditCard,
  Download,
  Edit3,
  Eye,
  FileText,
  FolderLock,
  HeartPulse,
  LayoutDashboard,
  Loader2,
  MessageSquare,
  Plus,
  Search,
  Shield,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Upload,
  User,
  Users,
} from 'lucide-react';
import { Modal } from '@/components/ui/Primitives';
import { api, formatMoney } from '@/services/api';
import { AddInsuranceModal } from '@/profile/AddInsuranceModal';
import { PolicyDetailModal } from '@/profile/PolicyDetailModal';
import type {
  ClaimStatusType,
  PortfolioCategory,
  PremiumPayment,
  PremiumPaymentInput,
  ProfileOverview,
  UserClaim,
  UserClaimInput,
  UserFamilyMember,
  UserFamilyMemberInput,
  UserPolicy,
  UserPreferenceData,
  UserProfileData,
  VaultDocument,
} from '@/types/covach';

export type ProfileTab =
  | 'overview'
  | 'personal'
  | 'policies'
  | 'family'
  | 'claims'
  | 'payments'
  | 'documents'
  | 'insights'
  | 'preferences';

interface ProfileDashboardPageProps {
  initialTab?: ProfileTab;
  onAskInChat: (prompt: string) => void;
  onStartClaimAssist: (prompt: string) => void;
  onProfileSummaryChange?: (summary: { full_name: string; email: string; avatar_url: string; policy_count: number }) => void;
}

const NAV_TABS: { id: ProfileTab; label: string; icon: React.ReactNode }[] = [
  { id: 'overview', label: 'Overview', icon: <LayoutDashboard className="h-4 w-4" /> },
  { id: 'personal', label: 'Personal Info', icon: <User className="h-4 w-4" /> },
  { id: 'policies', label: 'My Insurance', icon: <Shield className="h-4 w-4" /> },
  { id: 'family', label: 'Family', icon: <Users className="h-4 w-4" /> },
  { id: 'claims', label: 'Claims', icon: <HeartPulse className="h-4 w-4" /> },
  { id: 'payments', label: 'Payments', icon: <CreditCard className="h-4 w-4" /> },
  { id: 'documents', label: 'Documents', icon: <FolderLock className="h-4 w-4" /> },
  { id: 'insights', label: 'Protection Insights', icon: <Sparkles className="h-4 w-4" /> },
  { id: 'preferences', label: 'Preferences', icon: <SlidersHorizontal className="h-4 w-4" /> },
];

const CATEGORY_LABELS: Record<PortfolioCategory, string> = {
  health: 'Health Insurance',
  life: 'Life Insurance',
  motor: 'Motor Insurance',
  travel: 'Travel Insurance',
  personal_accident: 'Personal Accident',
  home: 'Home Insurance',
  other: 'Other Insurance',
};

export const ProfileDashboardPage: React.FC<ProfileDashboardPageProps> = ({
  initialTab = 'overview',
  onAskInChat,
  onStartClaimAssist,
  onProfileSummaryChange,
}) => {
  const [tab, setTab] = useState<ProfileTab>(initialTab);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);
  const [loading, setLoading] = useState(true);
  const [overview, setOverview] = useState<ProfileOverview | null>(null);
  const [policies, setPolicies] = useState<UserPolicy[]>([]);
  const [family, setFamily] = useState<UserFamilyMember[]>([]);
  const [claims, setClaims] = useState<UserClaim[]>([]);
  const [payments, setPayments] = useState<PremiumPayment[]>([]);
  const [vaultDocs, setVaultDocs] = useState<VaultDocument[]>([]);
  const [personalForm, setPersonalForm] = useState<UserProfileData | null>(null);
  const [prefForm, setPrefForm] = useState<UserPreferenceData | null>(null);

  const [addModalOpen, setAddModalOpen] = useState(false);
  const [editingPolicy, setEditingPolicy] = useState<UserPolicy | null>(null);
  const [selectedPolicy, setSelectedPolicy] = useState<UserPolicy | null>(null);

  const [policySearch, setPolicySearch] = useState('');
  const [policyCatFilter, setPolicyCatFilter] = useState('all');
  const [policyStatusFilter, setPolicyStatusFilter] = useState('all');

  const [toast, setToast] = useState<string | null>(null);
  const [savingPersonal, setSavingPersonal] = useState(false);
  const [savingPrefs, setSavingPrefs] = useState(false);

  // Family modal & member drawer
  const [famModalOpen, setFamModalOpen] = useState(false);
  const [selectedMember, setSelectedMember] = useState<UserFamilyMember | null>(null);
  const [famForm, setFamForm] = useState<UserFamilyMemberInput>({
    name: '',
    relationship: 'spouse',
    date_of_birth: '',
    age: null,
    contact_info: '',
    is_nominee: false,
    notes: '',
  });

  // Claim modal
  const [claimModalOpen, setClaimModalOpen] = useState(false);
  const [claimForm, setClaimForm] = useState<UserClaimInput>({
    policy_id: '',
    policy_name_snapshot: '',
    insurer: '',
    claim_reference_number: '',
    claim_type: 'reimbursement',
    claim_amount: null,
    currency: 'INR',
    submission_date: '',
    status: 'submitted',
    documents_submitted: [],
    insurer_communication: '',
    settlement_amount: null,
    rejection_reason: '',
    closure_date: '',
    notes: '',
  });
  const [claimDocsText, setClaimDocsText] = useState('');

  // Payment modal & filters
  const [payModalOpen, setPayModalOpen] = useState(false);
  const [payCatFilter, setPayCatFilter] = useState('all');
  const [payYearFilter, setPayYearFilter] = useState('all');
  const [payForm, setPayForm] = useState<PremiumPaymentInput>({
    policy_id: '',
    policy_name_snapshot: '',
    insurer: '',
    category: 'health',
    amount: 0,
    currency: 'INR',
    payment_date: '',
    due_date: '',
    status: 'paid',
    is_estimated: false,
    notes: '',
  });

  // Vault upload & preview
  const vaultFileRef = useRef<HTMLInputElement>(null);
  const [vaultCategoryFilter, setVaultCategoryFilter] = useState('all');
  const [vaultUploadCat, setVaultUploadCat] = useState<VaultDocument['category']>('policy');
  const [previewDoc, setPreviewDoc] = useState<VaultDocument | null>(null);
  const [renameDoc, setRenameDoc] = useState<VaultDocument | null>(null);
  const [renameText, setRenameText] = useState('');
  const [deleteVaultTarget, setDeleteVaultTarget] = useState<VaultDocument | null>(null);

  const flash = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  };

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [ov, pols, fam, clms, pays, docs] = await Promise.all([
        api.profile.getOverview(),
        api.profile.listPolicies(),
        api.profile.listFamily(),
        api.profile.listClaims(),
        api.profile.listPayments(),
        api.profile.listVaultDocuments(),
      ]);
      setOverview(ov);
      setPersonalForm(ov.profile);
      setPrefForm(ov.preferences);
      setPolicies(pols);
      setFamily(fam);
      setClaims(clms);
      setPayments(pays);
      setVaultDocs(docs);
      onProfileSummaryChange?.({
        full_name: ov.profile.full_name,
        email: ov.profile.email,
        avatar_url: ov.profile.avatar_url,
        policy_count: pols.length,
      });
    } catch (err) {
      flash(err instanceof Error ? err.message : 'Unable to load profile data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const filteredPolicies = useMemo(() => {
    return policies.filter((p) => {
      if (policyCatFilter !== 'all' && p.category !== policyCatFilter) return false;
      if (policyStatusFilter !== 'all' && p.status !== policyStatusFilter) return false;
      if (policySearch.trim()) {
        const q = policySearch.trim().toLowerCase();
        return (
          p.policy_name.toLowerCase().includes(q) ||
          p.insurer.toLowerCase().includes(q) ||
          p.policy_number.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [policies, policyCatFilter, policyStatusFilter, policySearch]);

  const filteredPayments = useMemo(() => {
    return payments.filter((p) => {
      if (payCatFilter !== 'all' && p.category !== payCatFilter) return false;
      if (payYearFilter !== 'all' && !(p.payment_date || p.due_date).startsWith(payYearFilter)) return false;
      return true;
    });
  }, [payments, payCatFilter, payYearFilter]);

  const spendByCategory = useMemo(() => {
    const map: Record<string, number> = {};
    for (const p of policies) {
      if (['expired', 'lapsed', 'inactive'].includes(p.status)) continue;
      const ann = p.annualized_premium ?? p.premium_amount ?? 0;
      map[p.category] = (map[p.category] || 0) + ann;
    }
    const entries = Object.entries(map).filter(([, v]) => v > 0);
    const maxVal = Math.max(1, ...entries.map(([, v]) => v));
    return entries.map(([cat, total]) => ({
      category: cat as PortfolioCategory,
      total,
      pct: Math.round((total / maxVal) * 100),
    }));
  }, [policies]);

  const cur = overview?.metrics.currency || 'INR';

  const handleSavePersonal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!personalForm) return;
    setSavingPersonal(true);
    try {
      const updated = await api.profile.updatePersonal(personalForm);
      setPersonalForm(updated);
      flash('Personal profile saved.');
      loadAll();
    } catch (err) {
      flash(err instanceof Error ? err.message : 'Save failed');
    } finally {
      setSavingPersonal(false);
    }
  };

  const handleSavePrefs = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prefForm) return;
    setSavingPrefs(true);
    try {
      const updated = await api.profile.updatePreferences(prefForm);
      setPrefForm(updated);
      flash('Preferences saved & synced to COVACH recommendations.');
      loadAll();
    } catch (err) {
      flash(err instanceof Error ? err.message : 'Save failed');
    } finally {
      setSavingPrefs(false);
    }
  };

  const handleToggleReminder = async (pol: UserPolicy) => {
    try {
      await api.profile.updatePolicy(pol.id, { ...pol, reminder_enabled: !pol.reminder_enabled });
      flash(`Reminder ${!pol.reminder_enabled ? 'enabled' : 'paused'} for ${pol.policy_name}.`);
      loadAll();
    } catch {
      flash('Could not update reminder.');
    }
  };

  const cardCls =
    'rounded-2xl border border-zinc-200/80 bg-white p-5 shadow-2xs dark:border-zinc-800 dark:bg-zinc-900/70';
  const inputCls =
    'w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs text-zinc-900 placeholder:text-zinc-400 focus:border-blue-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100';
  const labelCls = 'mb-1 block text-[11px] font-medium text-zinc-600 dark:text-zinc-400';

  if (loading && !overview) {
    return (
      <div className="flex h-full items-center justify-center p-12 text-sm text-zinc-500">
        <Loader2 className="mr-2 h-4 w-4 animate-spin text-blue-600" />
        Loading My Profile & Insurance Dashboard...
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
      {/* Top Action Header */}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-zinc-100">
            My Profile & Insurance
          </h1>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            Personal protection overview, policies, family cover, claims, documents & AI context
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onAskInChat('Summarize all my saved insurance policies, premiums, and renewals.')}
            className="inline-flex items-center gap-1.5 rounded-xl border border-blue-200 bg-blue-50/80 px-3 py-2 text-xs font-medium text-blue-700 transition hover:bg-blue-100 dark:border-blue-900 dark:bg-blue-950/50 dark:text-blue-300"
          >
            <MessageSquare className="h-3.5 w-3.5" />
            Ask AI About My Portfolio
          </button>
          <button
            type="button"
            onClick={() => {
              setEditingPolicy(null);
              setAddModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" />
            Add Insurance
          </button>
        </div>
      </div>

      {toast && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-teal-200 bg-teal-50 px-3.5 py-2 text-xs font-medium text-teal-800 dark:border-teal-900 dark:bg-teal-950/40 dark:text-teal-200">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{toast}</span>
        </div>
      )}

      {/* Horizontal Scrollable Mobile / Desktop Tab Navigation + Body */}
      <div className="flex flex-col gap-6 lg:flex-row">
        <nav className="no-scrollbar flex snap-x gap-1 overflow-x-auto pb-1 lg:w-56 lg:shrink-0 lg:flex-col lg:overflow-visible">
          {NAV_TABS.map((t) => {
            const badge =
              t.id === 'policies'
                ? policies.length
                : t.id === 'insights'
                  ? overview?.insights.length
                  : undefined;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`flex shrink-0 items-center justify-between gap-2 rounded-xl px-3 py-2 text-xs font-medium transition ${
                  tab === t.id
                    ? 'bg-slate-900 text-white shadow-xs dark:bg-blue-600'
                    : 'text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-900 dark:hover:text-zinc-100'
                }`}
              >
                <span className="flex items-center gap-2">
                  {t.icon}
                  {t.label}
                </span>
                {badge !== undefined && badge > 0 && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                      tab === t.id ? 'bg-white/20 text-white' : 'bg-zinc-200 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300'
                    }`}
                  >
                    {badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="min-w-0 flex-1 space-y-5">
          {/* ---------------- 1. OVERVIEW TAB ---------------- */}
          {tab === 'overview' && overview && (
            <>
              {/* Profile Header Card */}
              <div className={`${cardCls} flex flex-col justify-between gap-4 sm:flex-row sm:items-center`}>
                <div className="flex items-center gap-4">
                  {overview.profile.avatar_url ? (
                    <img
                      src={overview.profile.avatar_url}
                      alt={overview.profile.full_name || 'Profile'}
                      className="h-14 w-14 shrink-0 rounded-2xl object-cover ring-2 ring-blue-100 dark:ring-blue-900"
                    />
                  ) : (
                    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-slate-900 to-blue-700 text-lg font-semibold text-white">
                      {(overview.profile.full_name || 'CO').slice(0, 2).toUpperCase()}
                    </div>
                  )}
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                        {overview.profile.full_name || 'Welcome to Your COVACH Profile'}
                      </h2>
                      {overview.profile.email_verified ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-semibold text-teal-700 dark:bg-teal-950/60 dark:text-teal-300">
                          <ShieldCheck className="h-3 w-3" /> Verified Email
                        </span>
                      ) : (
                        <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-[10px] font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
                          Unverified Account
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                      {[overview.profile.email, overview.profile.phone, overview.profile.city || overview.profile.country]
                        .filter(Boolean)
                        .join(' · ') || 'Complete your personal details for tailored AI insights.'}
                    </p>
                    <div className="mt-2 flex items-center gap-2.5">
                      <div className="h-1.5 w-36 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-blue-600 to-teal-500 transition-all"
                          style={{ width: `${overview.profile.completion_percentage}%` }}
                        />
                      </div>
                      <span className="text-[11px] font-medium text-zinc-500">
                        {overview.profile.completion_percentage}% complete
                      </span>
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setTab('personal')}
                  className="inline-flex items-center gap-1.5 self-start rounded-xl border border-zinc-200 px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 sm:self-center dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
                >
                  <Edit3 className="h-3.5 w-3.5" />
                  Edit Profile
                </button>
              </div>

              {/* 6 Real Metrics Cards */}
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <div className={cardCls}>
                  <p className="text-[11px] font-medium text-zinc-500">Total Active Policies</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-zinc-100">
                    {overview.metrics.total_policies === 0 ? '0' : overview.metrics.total_active_policies}
                  </p>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    {overview.metrics.total_policies === 0
                      ? 'No policies added yet.'
                      : `${overview.metrics.total_policies} total saved in portfolio`}
                  </p>
                </div>

                <div className={cardCls}>
                  <p className="text-[11px] font-medium text-zinc-500">Health Insurance Coverage</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-zinc-100">
                    {overview.metrics.health_individual_coverage + overview.metrics.health_floater_coverage > 0
                      ? formatMoney(
                          overview.metrics.health_individual_coverage + overview.metrics.health_floater_coverage,
                          cur
                        )
                      : 'None'}
                  </p>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    Indiv: {formatMoney(overview.metrics.health_individual_coverage, cur)} · Floater:{' '}
                    {formatMoney(overview.metrics.health_floater_coverage, cur)}
                  </p>
                </div>

                <div className={cardCls}>
                  <p className="text-[11px] font-medium text-zinc-500">Total Life Insurance Cover</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-zinc-100">
                    {overview.metrics.total_life_coverage > 0
                      ? formatMoney(overview.metrics.total_life_coverage, cur)
                      : 'None'}
                  </p>
                  <p className="mt-1 text-[11px] text-zinc-400">Kept separate from health indemnity cover</p>
                </div>

                <div className={cardCls}>
                  <p className="text-[11px] font-medium text-zinc-500">Total Annual Premium</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-zinc-100">
                    {overview.metrics.total_annual_premium > 0
                      ? `${formatMoney(overview.metrics.total_annual_premium, cur)}/yr`
                      : '₹0'}
                  </p>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    ~{formatMoney(overview.metrics.monthly_equivalent_premium, cur)}/mo annualized
                  </p>
                </div>

                <div className={cardCls}>
                  <p className="text-[11px] font-medium text-zinc-500">Upcoming Renewals (60d)</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-zinc-100">
                    {overview.metrics.upcoming_renewals_count}
                  </p>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    {overview.upcoming_renewals[0]
                      ? `Next: ${overview.upcoming_renewals[0].policy_name} (${overview.upcoming_renewals[0].countdown_label})`
                      : 'No renewal dates saved yet'}
                  </p>
                </div>

                <div className={cardCls}>
                  <p className="text-[11px] font-medium text-zinc-500">Ongoing Claims</p>
                  <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-zinc-100">
                    {overview.metrics.ongoing_claims_count}
                  </p>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    {claims.length} total recorded claim(s)
                  </p>
                </div>
              </div>

              {overview.metrics.total_policies === 0 ? (
                <div className="flex flex-col items-center rounded-2xl border border-dashed border-zinc-300 bg-zinc-50/70 px-6 py-10 text-center dark:border-zinc-700 dark:bg-zinc-900/40">
                  <Shield className="h-9 w-9 text-blue-600" />
                  <h3 className="mt-3 text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                    No policies added yet
                  </h3>
                  <p className="mt-1 max-w-md text-xs text-zinc-500 dark:text-zinc-400">
                    Add your existing Health, Life, Motor, or Travel policies by uploading a PDF/image or entering details manually to unlock renewals tracking, family gap checks, and personalized COVACH AI chat answers.
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingPolicy(null);
                      setAddModalOpen(true);
                    }}
                    className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    <Plus className="h-4 w-4" />
                    Add Your First Policy
                  </button>
                </div>
              ) : (
                <div className="grid gap-4 lg:grid-cols-2">
                  {/* Category Breakdown */}
                  <div className={cardCls}>
                    <div className="mb-3 flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">
                        Portfolio Summary by Category
                      </h3>
                      <button
                        type="button"
                        onClick={() => setTab('policies')}
                        className="text-xs font-medium text-blue-600 hover:underline"
                      >
                        Manage Policies →
                      </button>
                    </div>
                    <div className="space-y-2.5 text-xs">
                      {overview.category_summary
                        .filter((c) => c.policy_count > 0)
                        .map((c) => (
                          <div
                            key={c.category}
                            className="flex items-center justify-between rounded-xl border border-zinc-100 bg-zinc-50/70 px-3 py-2 dark:border-zinc-800 dark:bg-zinc-950/50"
                          >
                            <div>
                              <p className="font-medium text-zinc-900 dark:text-zinc-100">
                                {CATEGORY_LABELS[c.category]} ({c.policy_count})
                              </p>
                              <p className="text-[11px] text-zinc-500">
                                Indiv: {formatMoney(c.individual_coverage, cur)} · Floater:{' '}
                                {formatMoney(c.floater_coverage, cur)}
                              </p>
                            </div>
                            <span className="font-semibold text-slate-800 dark:text-zinc-200">
                              {formatMoney(c.annual_premium, cur)}/yr
                            </span>
                          </div>
                        ))}
                    </div>
                  </div>

                  {/* Upcoming Renewals Timeline */}
                  <div className={cardCls}>
                    <div className="mb-3 flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">
                        Renewals & Reminders
                      </h3>
                      <button
                        type="button"
                        onClick={() => onAskInChat('What renewals are coming up and how do continuity rules work?')}
                        className="text-xs font-medium text-blue-600 hover:underline"
                      >
                        Ask AI →
                      </button>
                    </div>
                    {overview.upcoming_renewals.length === 0 ? (
                      <p className="text-xs text-zinc-400">Add renewal dates to policies to track upcoming deadlines.</p>
                    ) : (
                      <div className="space-y-2">
                        {overview.upcoming_renewals.slice(0, 5).map((r) => {
                          const polObj = policies.find((p) => p.id === r.policy_id);
                          return (
                            <div
                              key={r.policy_id}
                              className="flex items-center justify-between rounded-xl border border-zinc-100 bg-zinc-50/70 px-3 py-2 text-xs dark:border-zinc-800 dark:bg-zinc-950/50"
                            >
                              <div>
                                <p className="font-medium text-zinc-900 dark:text-zinc-100">{r.policy_name}</p>
                                <p className="text-[11px] text-blue-600 dark:text-blue-400">
                                  <Calendar className="mr-1 inline h-3 w-3" />
                                  {r.renewal_date} · {r.countdown_label}
                                </p>
                              </div>
                              {polObj && (
                                <button
                                  type="button"
                                  onClick={() => handleToggleReminder(polObj)}
                                  title="Toggle renewal reminder"
                                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                    r.reminder_enabled
                                      ? 'bg-teal-50 text-teal-700 dark:bg-teal-950/60 dark:text-teal-300'
                                      : 'bg-zinc-200 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400'
                                  }`}
                                >
                                  <Bell className="h-3 w-3" />
                                  {r.reminder_enabled ? 'On' : 'Off'}
                                </button>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}
                    <p className="mt-3 text-[11px] text-zinc-400">
                      Reminder status is saved per policy; push/email notifications require external messaging setup.
                    </p>
                  </div>
                </div>
              )}

              {/* Contextual Chat Shortcut Pills */}
              <div className={cardCls}>
                <p className="mb-2.5 text-xs font-semibold text-slate-900 dark:text-zinc-100">
                  Quick COVACH AI Profile Actions
                </p>
                <div className="flex flex-wrap gap-2">
                  {[
                    'What insurance policies do I have?',
                    'How much money am I spending annually on insurance?',
                    'Check my family coverage',
                    'Find gaps in my coverage',
                    'Compare my saved policies',
                  ].map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => onAskInChat(q)}
                      className="inline-flex items-center gap-1.5 rounded-full border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs text-zinc-700 transition hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-300 dark:hover:border-blue-600"
                    >
                      <MessageSquare className="h-3 w-3 text-blue-600" />
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            </>
          )}

          {/* ---------------- 2. PERSONAL INFO TAB ---------------- */}
          {tab === 'personal' && personalForm && (
            <form onSubmit={handleSavePersonal} className={`${cardCls} space-y-6`}>
              <div className="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
                <div>
                  <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">Personal Information</h2>
                  <p className="text-xs text-zinc-500">
                    Optional fields are clearly marked — sharing basic age, city & budget improves COVACH AI recommendations.
                  </p>
                </div>
                {personalForm.computed_age !== null && (
                  <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700 dark:bg-blue-950/60 dark:text-blue-300">
                    Age: {personalForm.computed_age} yrs
                  </span>
                )}
              </div>

              <div>
                <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-400">Basic Information</h3>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <div>
                    <label className={labelCls}>Full Name</label>
                    <input
                      className={inputCls}
                      value={personalForm.full_name}
                      onChange={(e) => setPersonalForm({ ...personalForm, full_name: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className={labelCls}>Date of Birth (Age auto-calculated)</label>
                    <input
                      type="date"
                      className={inputCls}
                      value={personalForm.date_of_birth}
                      onChange={(e) => setPersonalForm({ ...personalForm, date_of_birth: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className={labelCls}>Gender (Optional)</label>
                    <select
                      className={inputCls}
                      value={personalForm.gender}
                      onChange={(e) => setPersonalForm({ ...personalForm, gender: e.target.value })}
                    >
                      <option value="">Prefer not to say</option>
                      <option value="Female">Female</option>
                      <option value="Male">Male</option>
                      <option value="Non-binary">Non-binary</option>
                    </select>
                  </div>
                  <div>
                    <label className={labelCls}>Email Address</label>
                    <input
                      type="email"
                      className={inputCls}
                      value={personalForm.email}
                      onChange={(e) => setPersonalForm({ ...personalForm, email: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className={labelCls}>Mobile Number (Optional)</label>
                    <input
                      className={inputCls}
                      value={personalForm.phone}
                      onChange={(e) => setPersonalForm({ ...personalForm, phone: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className={labelCls}>Avatar Image URL (Optional)</label>
                    <input
                      className={inputCls}
                      value={personalForm.avatar_url}
                      onChange={(e) => setPersonalForm({ ...personalForm, avatar_url: e.target.value })}
                      placeholder="https://..."
                    />
                  </div>
                  <div>
                    <label className={labelCls}>City</label>
                    <input
                      className={inputCls}
                      value={personalForm.city}
                      onChange={(e) => setPersonalForm({ ...personalForm, city: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className={labelCls}>State / Region</label>
                    <input
                      className={inputCls}
                      value={personalForm.state}
                      onChange={(e) => setPersonalForm({ ...personalForm, state: e.target.value })}
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className={labelCls}>Country</label>
                      <input
                        className={inputCls}
                        value={personalForm.country}
                        onChange={(e) => setPersonalForm({ ...personalForm, country: e.target.value })}
                      />
                    </div>
                    <div>
                      <label className={labelCls}>Currency</label>
                      <select
                        className={inputCls}
                        value={personalForm.preferred_currency}
                        onChange={(e) => setPersonalForm({ ...personalForm, preferred_currency: e.target.value })}
                      >
                        <option value="INR">INR (₹)</option>
                        <option value="USD">USD ($)</option>
                        <option value="GBP">GBP (£)</option>
                        <option value="EUR">EUR (€)</option>
                        <option value="SGD">SGD (S$)</option>
                        <option value="AED">AED</option>
                      </select>
                    </div>
                  </div>
                </div>
              </div>

              <div>
                <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Professional & Financial (Optional — helps gauge Human Life Value)
                </h3>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <div>
                    <label className={labelCls}>Occupation</label>
                    <input
                      className={inputCls}
                      value={personalForm.occupation}
                      onChange={(e) => setPersonalForm({ ...personalForm, occupation: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className={labelCls}>Employment Type</label>
                    <select
                      className={inputCls}
                      value={personalForm.employment_type}
                      onChange={(e) => setPersonalForm({ ...personalForm, employment_type: e.target.value })}
                    >
                      <option value="">Select</option>
                      <option value="Salaried">Salaried</option>
                      <option value="Self-Employed">Self-Employed / Business</option>
                      <option value="Student">Student</option>
                      <option value="Retired">Retired</option>
                    </select>
                  </div>
                  <div>
                    <label className={labelCls}>Annual Income Range</label>
                    <input
                      className={inputCls}
                      value={personalForm.annual_income_range}
                      onChange={(e) => setPersonalForm({ ...personalForm, annual_income_range: e.target.value })}
                      placeholder="e.g. ₹8L - ₹12L"
                    />
                  </div>
                  <div>
                    <label className={labelCls}>Monthly Income Range (Optional)</label>
                    <input
                      className={inputCls}
                      value={personalForm.monthly_income_range}
                      onChange={(e) => setPersonalForm({ ...personalForm, monthly_income_range: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className={labelCls}>Existing Financial Liabilities ({personalForm.preferred_currency})</label>
                    <input
                      type="number"
                      min={0}
                      className={inputCls}
                      value={personalForm.existing_liabilities ?? ''}
                      onChange={(e) =>
                        setPersonalForm({
                          ...personalForm,
                          existing_liabilities: e.target.value ? Number(e.target.value) : null,
                        })
                      }
                      placeholder="Home / Education loans"
                    />
                  </div>
                  <div>
                    <label className={labelCls}>Preferred Annual Budget ({personalForm.preferred_currency})</label>
                    <input
                      type="number"
                      min={0}
                      className={inputCls}
                      value={personalForm.preferred_budget ?? ''}
                      onChange={(e) =>
                        setPersonalForm({
                          ...personalForm,
                          preferred_budget: e.target.value ? Number(e.target.value) : null,
                        })
                      }
                    />
                  </div>
                </div>
              </div>

              <div>
                <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Voluntary Health & Insurance Disclosures (Optional)
                </h3>
                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className={labelCls}>Smoking / Tobacco Status (Optional)</label>
                    <select
                      className={inputCls}
                      value={personalForm.smoking_status}
                      onChange={(e) => setPersonalForm({ ...personalForm, smoking_status: e.target.value })}
                    >
                      <option value="">Prefer not to disclose</option>
                      <option value="Non-smoker">Non-smoker</option>
                      <option value="Occasional">Occasional</option>
                      <option value="Smoker">Smoker</option>
                    </select>
                  </div>
                  <div>
                    <label className={labelCls}>Pre-existing Conditions (Optional)</label>
                    <input
                      className={inputCls}
                      value={personalForm.pre_existing_conditions}
                      onChange={(e) => setPersonalForm({ ...personalForm, pre_existing_conditions: e.target.value })}
                      placeholder="Only if voluntarily shared"
                    />
                  </div>
                  <div>
                    <label className={labelCls}>Lifestyle Notes (Optional)</label>
                    <input
                      className={inputCls}
                      value={personalForm.lifestyle_info}
                      onChange={(e) => setPersonalForm({ ...personalForm, lifestyle_info: e.target.value })}
                      placeholder="e.g. Frequent flyer, marathon runner"
                    />
                  </div>
                </div>
              </div>

              {/* Privacy Toggles */}
              <div className="rounded-2xl border border-zinc-200 bg-zinc-50/70 p-4 text-xs space-y-2.5 dark:border-zinc-800 dark:bg-zinc-950/60">
                <p className="font-semibold text-zinc-900 dark:text-zinc-100">AI Privacy Controls</p>
                <label className="flex items-center gap-2 cursor-pointer text-zinc-700 dark:text-zinc-300">
                  <input
                    type="checkbox"
                    checked={personalForm.share_with_ai}
                    onChange={(e) => setPersonalForm({ ...personalForm, share_with_ai: e.target.checked })}
                  />
                  Allow COVACH AI Chat to read my saved policies, coverage & renewals when I ask in chat.
                </label>
                <label className="flex items-center gap-2 cursor-pointer text-zinc-700 dark:text-zinc-300">
                  <input
                    type="checkbox"
                    checked={personalForm.share_sensitive_with_external_llm}
                    onChange={(e) =>
                      setPersonalForm({ ...personalForm, share_sensitive_with_external_llm: e.target.checked })
                    }
                  />
                  Include sensitive medical/smoking disclosures when phrasing replies via external LLM providers (Off by default).
                </label>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <button
                  type="button"
                  onClick={async () => {
                    if (
                      window.confirm(
                        'Permanently delete ALL your saved personal info, policies, family records, claims, payments, and vault documents?'
                      )
                    ) {
                      try {
                        await api.profile.deleteAccount();
                        flash('All saved profile and insurance data deleted.');
                        loadAll();
                      } catch {
                        flash('Could not delete account data right now. Please try again.');
                      }
                    }
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 px-3 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:border-rose-900/60 dark:hover:bg-rose-950/30"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete All Profile Data
                </button>
                <button
                  type="submit"
                  disabled={savingPersonal}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
                >
                  {savingPersonal && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Save Personal Profile
                </button>
              </div>
            </form>
          )}

          {/* ---------------- 3. MY INSURANCE TAB ---------------- */}
          {tab === 'policies' && (
            <div className={cardCls}>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                  My Insurance Portfolio ({filteredPolicies.length})
                </h2>
                <div className="flex flex-wrap items-center gap-2">
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
                    <input
                      className="rounded-xl border border-zinc-200 bg-white py-1.5 pl-8 pr-3 text-xs dark:border-zinc-700 dark:bg-zinc-950"
                      placeholder="Search policy or insurer..."
                      value={policySearch}
                      onChange={(e) => setPolicySearch(e.target.value)}
                    />
                  </div>
                  <select
                    className="rounded-xl border border-zinc-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950"
                    value={policyCatFilter}
                    onChange={(e) => setPolicyCatFilter(e.target.value)}
                  >
                    <option value="all">All Categories</option>
                    {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                  <select
                    className="rounded-xl border border-zinc-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950"
                    value={policyStatusFilter}
                    onChange={(e) => setPolicyStatusFilter(e.target.value)}
                  >
                    <option value="all">All Statuses</option>
                    <option value="active">Active</option>
                    <option value="pending_verification">Pending Verification</option>
                    <option value="expiring_soon">Expiring Soon</option>
                    <option value="renewal_due">Renewal Due</option>
                    <option value="expired">Expired</option>
                    <option value="lapsed">Lapsed</option>
                    <option value="inactive">Inactive</option>
                  </select>
                </div>
              </div>

              {filteredPolicies.length === 0 ? (
                <div className="py-10 text-center text-xs text-zinc-500">
                  <p>No matching policies found.</p>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingPolicy(null);
                      setAddModalOpen(true);
                    }}
                    className="mt-3 rounded-xl bg-blue-600 px-3.5 py-1.5 font-semibold text-white hover:bg-blue-700"
                  >
                    + Add Insurance
                  </button>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-zinc-200 text-[11px] uppercase tracking-wider text-zinc-400 dark:border-zinc-800">
                        <th className="py-2.5 pr-3">Policy & Insurer</th>
                        <th className="py-2.5 pr-3">Category</th>
                        <th className="py-2.5 pr-3">Cover</th>
                        <th className="py-2.5 pr-3">Premium</th>
                        <th className="py-2.5 pr-3">Renewal</th>
                        <th className="py-2.5 pr-3">Status & Provenance</th>
                        <th className="py-2.5 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
                      {filteredPolicies.map((p) => (
                        <tr key={p.id} className="hover:bg-zinc-50/80 dark:hover:bg-zinc-900/50">
                          <td className="py-3 pr-3">
                            <p className="font-semibold text-zinc-900 dark:text-zinc-100">{p.policy_name}</p>
                            <p className="text-[11px] text-zinc-500">
                              {p.insurer || 'Insurer N/A'} {p.policy_number ? `· #${p.policy_number}` : ''}
                            </p>
                          </td>
                          <td className="py-3 pr-3">
                            <span className="rounded-md bg-zinc-100 px-2 py-0.5 text-[11px] dark:bg-zinc-800">
                              {CATEGORY_LABELS[p.category]}
                            </span>
                            <p className="mt-0.5 text-[10px] text-zinc-400">{p.coverage_scope.replace('_', ' ')}</p>
                          </td>
                          <td className="py-3 pr-3 font-medium text-zinc-900 dark:text-zinc-100">
                            {formatMoney(p.sum_insured, p.currency)}
                          </td>
                          <td className="py-3 pr-3">
                            {p.premium_amount !== null
                              ? `${formatMoney(p.premium_amount, p.currency)}/${p.payment_frequency}`
                              : 'N/A'}
                          </td>
                          <td className="py-3 pr-3 text-zinc-600 dark:text-zinc-300">
                            {p.renewal_date || p.expiry_date || '—'}
                          </td>
                          <td className="py-3 pr-3">
                            <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700 dark:bg-blue-950/60 dark:text-blue-300">
                              {p.status.replace('_', ' ')}
                            </span>
                            <p className="mt-0.5 text-[10px] text-zinc-400">{p.verification_source.replace(/_/g, ' ')}</p>
                          </td>
                          <td className="py-3 text-right">
                            <button
                              type="button"
                              onClick={() => setSelectedPolicy(p)}
                              className="rounded-lg border border-zinc-200 px-2.5 py-1 text-[11px] font-medium text-zinc-700 hover:bg-zinc-100 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
                            >
                              View Details
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* ---------------- 4. FAMILY TAB ---------------- */}
          {tab === 'family' && overview && (
            <div className="space-y-4">
              <div className={cardCls}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                      Family & Dependants ({overview.family_overview.total_members})
                    </h2>
                    <p className="mt-0.5 text-xs text-zinc-500">
                      Covered with Health Cover: <strong>{overview.family_overview.covered_health_count}</strong> ·
                      Without Identified Cover: <strong>{overview.family_overview.uncovered_count}</strong> · Floater Policies:{' '}
                      <strong>{overview.family_overview.floater_policies_count}</strong> · Individual Policies:{' '}
                      <strong>{overview.family_overview.individual_policies_count}</strong>
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setFamModalOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    <Plus className="h-3.5 w-3.5" /> Add Family Member
                  </button>
                </div>
                <p className="mt-2.5 rounded-xl bg-blue-50/70 px-3 py-2 text-[11px] text-blue-800 dark:bg-blue-950/30 dark:text-blue-200">
                  {overview.family_overview.shared_limit_note}
                </p>
              </div>

              {family.length === 0 ? (
                <div className={`${cardCls} py-10 text-center text-xs text-zinc-500`}>
                  No family members added yet. Add parents, spouse, or children to track who is covered.
                </div>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2">
                  {family.map((m) => (
                    <div
                      key={m.id}
                      onClick={() => setSelectedMember(m)}
                      className={`${cardCls} cursor-pointer transition hover:border-blue-400`}
                    >
                      <div className="flex items-start justify-between">
                        <div>
                          <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">{m.name}</p>
                          <p className="text-xs capitalize text-zinc-500">
                            {m.relationship} {m.computed_age ? `· ${m.computed_age} yrs` : ''}
                            {m.is_nominee ? ' · Nominee' : ''}
                          </p>
                        </div>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                            m.has_identified_health_cover
                              ? 'bg-teal-50 text-teal-700 dark:bg-teal-950/60 dark:text-teal-300'
                              : 'bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
                          }`}
                        >
                          {m.has_identified_health_cover ? 'Health Covered' : 'No Identified Cover'}
                        </span>
                      </div>
                      <p className="mt-2 text-[11px] text-zinc-500">
                        {m.linked_policies.length > 0
                          ? `Listed on: ${m.linked_policies.map((lp) => lp.policy_name).join(', ')}`
                          : 'Click to inspect or link them under a policy’s Insured Members list.'}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* ---------------- 5. CLAIMS TAB ---------------- */}
          {tab === 'claims' && (
            <div className={cardCls}>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                    Claims & Insurance History ({claims.length})
                  </h2>
                  <p className="text-xs text-zinc-500">
                    Track submitted claims, settlement figures, or open COVACH Claim Assistant for guidance.
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => onStartClaimAssist('Help me understand my insurance claim steps and required documents.')}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
                  >
                    <MessageSquare className="h-3.5 w-3.5 text-blue-600" /> AI Claim Assistant
                  </button>
                  <button
                    type="button"
                    onClick={() => setClaimModalOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    <Plus className="h-3.5 w-3.5" /> Add Claim Record
                  </button>
                </div>
              </div>

              {claims.length === 0 ? (
                <p className="py-8 text-center text-xs text-zinc-500">
                  No claim records saved yet. Use Claim Assistant for guidance or record a claim here.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {claims.map((c) => (
                    <div
                      key={c.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-200/80 p-3.5 text-xs dark:border-zinc-800"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-zinc-900 dark:text-zinc-100">
                            {c.policy_name_snapshot || 'Policy Claim'}
                          </span>
                          <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700 dark:bg-blue-950/60 dark:text-blue-300">
                            {c.status.replace(/_/g, ' ')}
                          </span>
                        </div>
                        <p className="mt-0.5 text-[11px] text-zinc-500">
                          {c.insurer || 'Insurer N/A'} · Ref: {c.claim_reference_number || 'N/A'} · Claimed:{' '}
                          {formatMoney(c.claim_amount, c.currency)}
                          {c.settlement_amount !== null ? ` · Settled: ${formatMoney(c.settlement_amount, c.currency)}` : ''}
                        </p>
                        {c.rejection_reason && (
                          <p className="mt-1 text-[11px] text-rose-600 dark:text-rose-400">Reason: {c.rejection_reason}</p>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={async () => {
                          await api.profile.deleteClaim(c.id);
                          loadAll();
                        }}
                        className="rounded-lg p-1.5 text-zinc-400 hover:bg-rose-50 hover:text-rose-600"
                        title="Delete claim record"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* ---------------- 6. PAYMENTS TAB ---------------- */}
          {tab === 'payments' && overview && (
            <div className="space-y-4">
              <div className={cardCls}>
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                      Premiums & Payment History
                    </h2>
                    <p className="text-xs text-zinc-500">
                      Annualized Active Cost: <strong>{formatMoney(overview.metrics.total_annual_premium, cur)}/yr</strong> ·
                      Confirmed Paid Logged: <strong>{formatMoney(overview.metrics.confirmed_paid_total, cur)}</strong>
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setPayModalOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    <Plus className="h-3.5 w-3.5" /> Record Payment
                  </button>
                </div>

                {/* Expenditure Bar Chart */}
                {spendByCategory.length > 0 && (
                  <div className="mt-3 space-y-2 rounded-xl border border-zinc-100 bg-zinc-50/70 p-3.5 dark:border-zinc-800 dark:bg-zinc-950/40">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                      Annualized Expenditure by Category (Estimated from Saved Policies)
                    </p>
                    {spendByCategory.map((row) => (
                      <div key={row.category} className="space-y-1 text-xs">
                        <div className="flex justify-between">
                          <span>{CATEGORY_LABELS[row.category]}</span>
                          <span className="font-semibold">{formatMoney(row.total, cur)}/yr</span>
                        </div>
                        <div className="h-2 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-blue-600 to-teal-500"
                            style={{ width: `${row.pct}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <div className="mt-4 flex flex-wrap gap-2">
                  <select
                    className="rounded-xl border border-zinc-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950"
                    value={payCatFilter}
                    onChange={(e) => setPayCatFilter(e.target.value)}
                  >
                    <option value="all">All Categories</option>
                    {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                  <input
                    className="w-28 rounded-xl border border-zinc-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950"
                    placeholder="Year (2026)"
                    value={payYearFilter === 'all' ? '' : payYearFilter}
                    onChange={(e) => setPayYearFilter(e.target.value.trim() || 'all')}
                  />
                </div>

                <div className="mt-3 space-y-2">
                  {filteredPayments.length === 0 ? (
                    <p className="py-6 text-center text-xs text-zinc-500">No recorded payment entries matching filters.</p>
                  ) : (
                    filteredPayments.map((pay) => (
                      <div
                        key={pay.id}
                        className="flex items-center justify-between rounded-xl border border-zinc-200/80 px-3 py-2 text-xs dark:border-zinc-800"
                      >
                        <div>
                          <p className="font-medium text-zinc-900 dark:text-zinc-100">
                            {pay.policy_name_snapshot || CATEGORY_LABELS[pay.category]}
                          </p>
                          <p className="text-[11px] text-zinc-500">
                            {pay.status.toUpperCase()} · {pay.is_estimated ? 'Estimated Schedule' : 'Confirmed Entry'} ·{' '}
                            {pay.payment_date || pay.due_date || 'Date N/A'}
                          </p>
                        </div>
                        <div className="flex items-center gap-3">
                          <span className="font-semibold text-slate-900 dark:text-zinc-100">
                            {formatMoney(pay.amount, pay.currency)}
                          </span>
                          <button
                            type="button"
                            onClick={async () => {
                              await api.profile.deletePayment(pay.id);
                              loadAll();
                            }}
                            className="text-zinc-400 hover:text-rose-600"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}

          {/* ---------------- 7. DOCUMENTS VAULT TAB ---------------- */}
          {tab === 'documents' && overview && (
            <div className={cardCls}>
              <input
                ref={vaultFileRef}
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md"
                className="hidden"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (f) {
                    await api.profile.uploadVaultDocument(f, { category: vaultUploadCat });
                    flash(`Uploaded ${f.name} to private vault.`);
                    loadAll();
                  }
                  e.target.value = '';
                }}
              />
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                    My Documents Vault ({vaultDocs.length})
                  </h2>
                  <p className="text-[11px] text-zinc-500">{overview.storage_note}</p>
                </div>
                <div className="flex items-center gap-2">
                  <select
                    className="rounded-xl border border-zinc-200 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950"
                    value={vaultUploadCat}
                    onChange={(e) => setVaultUploadCat(e.target.value as VaultDocument['category'])}
                  >
                    <option value="policy">Insurance Policy</option>
                    <option value="receipt">Premium Receipt</option>
                    <option value="claim">Claim Document</option>
                    <option value="medical">Medical Report</option>
                    <option value="identity">Identity Document</option>
                    <option value="other">Other</option>
                  </select>
                  <button
                    type="button"
                    onClick={() => vaultFileRef.current?.click()}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    <Upload className="h-3.5 w-3.5" /> Upload Document
                  </button>
                </div>
              </div>

              <div className="mb-3 flex flex-wrap gap-1.5">
                {['all', 'policy', 'receipt', 'claim', 'medical', 'identity', 'other'].map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => setVaultCategoryFilter(c)}
                    className={`rounded-full px-2.5 py-1 text-[11px] font-medium capitalize ${
                      vaultCategoryFilter === c
                        ? 'bg-slate-900 text-white dark:bg-blue-600'
                        : 'bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400'
                    }`}
                  >
                    {c}
                  </button>
                ))}
              </div>

              <div className="space-y-2">
                {vaultDocs
                  .filter((d) => vaultCategoryFilter === 'all' || d.category === vaultCategoryFilter)
                  .map((d) => (
                    <div
                      key={d.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-200/80 p-3 text-xs dark:border-zinc-800"
                    >
                      <div className="flex items-center gap-2.5">
                        <FileText className="h-4 w-4 text-blue-600" />
                        <div>
                          <p className="font-semibold text-zinc-900 dark:text-zinc-100">{d.filename}</p>
                          <p className="text-[11px] text-zinc-500">
                            {d.category} · {d.extraction_status}
                            {d.policy_name ? ` · Linked: ${d.policy_name}` : ''}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setPreviewDoc(d)}
                          className="rounded-lg border border-zinc-200 px-2 py-1 text-[11px] hover:bg-zinc-50 dark:border-zinc-700"
                          title="Preview extracted details"
                        >
                          <Eye className="inline h-3 w-3 mr-1" />Preview
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              await api.profile.downloadVaultDocument(d.id, d.filename);
                            } catch (err) {
                              flash(err instanceof Error ? err.message : 'File unavailable');
                            }
                          }}
                          className="rounded-lg border border-zinc-200 px-2 py-1 text-[11px] hover:bg-zinc-50 dark:border-zinc-700"
                        >
                          <Download className="inline h-3 w-3 mr-1" />Download
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setRenameDoc(d);
                            setRenameText(d.filename);
                          }}
                          className="rounded-lg border border-zinc-200 px-2 py-1 text-[11px] hover:bg-zinc-50 dark:border-zinc-700"
                        >
                          Rename
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteVaultTarget(d)}
                          className="rounded-lg p-1 text-zinc-400 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                {vaultDocs.length === 0 && (
                  <p className="py-8 text-center text-xs text-zinc-500">No documents in vault yet.</p>
                )}
              </div>
            </div>
          )}

          {/* ---------------- 8. PROTECTION INSIGHTS TAB ---------------- */}
          {tab === 'insights' && overview && (
            <div className="space-y-3">
              <div className={cardCls}>
                <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">Your Protection Overview</h2>
                <p className="mt-0.5 text-xs text-zinc-500">
                  Evidence-based observations clearly labeled as Confirmed, Potential Risk, Missing Info, or AI Estimate.
                </p>
              </div>
              {overview.insights.map((ins) => (
                <div key={ins.id} className={cardCls}>
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <ShieldAlert className="h-4 w-4 text-blue-600" />
                      <h3 className="text-sm font-semibold text-slate-900 dark:text-zinc-100">{ins.title}</h3>
                    </div>
                    <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-[10px] font-semibold uppercase text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
                      {ins.classification.replace('_', ' ')}
                    </span>
                  </div>
                  <div className="mt-2.5 space-y-1 text-xs text-zinc-600 dark:text-zinc-300">
                    <p><strong>What was identified:</strong> {ins.what_identified}</p>
                    <p><strong>Why it matters:</strong> {ins.why_it_matters}</p>
                    <p className="text-[11px] text-zinc-400">
                      Related: {ins.related_policy} · Source: {ins.supporting_source}
                    </p>
                  </div>
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-zinc-100 pt-2.5 text-xs dark:border-zinc-800">
                    <span className="text-teal-700 dark:text-teal-400">Next step: {ins.recommended_action}</span>
                    <button
                      type="button"
                      onClick={() => onAskInChat(ins.chat_prompt)}
                      className="inline-flex items-center gap-1 rounded-xl bg-blue-600 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-blue-700"
                    >
                      <MessageSquare className="h-3 w-3" /> Discuss with COVACH AI
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* ---------------- 9. PREFERENCES TAB ---------------- */}
          {tab === 'preferences' && prefForm && (
            <form onSubmit={handleSavePrefs} className={`${cardCls} space-y-4`}>
              <div>
                <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                  Financial & Insurance Preferences
                </h2>
                <p className="text-xs text-zinc-500">
                  Connected to COVACH AI recommendations (you can always override these in chat).
                </p>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className={labelCls}>Preferred Annual Budget ({cur})</label>
                  <input
                    type="number"
                    min={0}
                    className={inputCls}
                    value={prefForm.preferred_budget_annual ?? ''}
                    onChange={(e) =>
                      setPrefForm({
                        ...prefForm,
                        preferred_budget_annual: e.target.value ? Number(e.target.value) : null,
                      })
                    }
                  />
                </div>
                <div>
                  <label className={labelCls}>Preferred Coverage Range</label>
                  <input
                    className={inputCls}
                    value={prefForm.preferred_coverage_range}
                    onChange={(e) => setPrefForm({ ...prefForm, preferred_coverage_range: e.target.value })}
                    placeholder="e.g. ₹10 Lakh - ₹25 Lakh"
                  />
                </div>
                <div>
                  <label className={labelCls}>Preferred Payment Frequency</label>
                  <select
                    className={inputCls}
                    value={prefForm.preferred_payment_frequency}
                    onChange={(e) =>
                      setPrefForm({
                        ...prefForm,
                        preferred_payment_frequency: e.target.value as UserPreferenceData['preferred_payment_frequency'],
                      })
                    }
                  >
                    <option value="annual">Annual</option>
                    <option value="monthly">Monthly</option>
                    <option value="quarterly">Quarterly</option>
                    <option value="half_yearly">Half-Yearly</option>
                  </select>
                </div>
                <div>
                  <label className={labelCls}>Communication Language</label>
                  <select
                    className={inputCls}
                    value={prefForm.preferred_language}
                    onChange={(e) => setPrefForm({ ...prefForm, preferred_language: e.target.value })}
                  >
                    <option value="en">English</option>
                    <option value="hi">Hindi (हिन्दी)</option>
                  </select>
                </div>
                <div>
                  <label className={labelCls}>Risk & Deductible Stance</label>
                  <select
                    className={inputCls}
                    value={prefForm.risk_preference}
                    onChange={(e) =>
                      setPrefForm({
                        ...prefForm,
                        risk_preference: e.target.value as UserPreferenceData['risk_preference'],
                      })
                    }
                  >
                    <option value="conservative">Conservative (Low deductible, broader protection)</option>
                    <option value="balanced">Balanced</option>
                    <option value="comprehensive">Comprehensive / Super Top-Up friendly</option>
                  </select>
                </div>
                <div>
                  <label className={labelCls}>Preferred Insurer (Optional)</label>
                  <input
                    className={inputCls}
                    value={prefForm.preferred_insurer}
                    onChange={(e) => setPrefForm({ ...prefForm, preferred_insurer: e.target.value })}
                  />
                </div>
              </div>
              <div className="space-y-2 text-xs">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={prefForm.notify_renewals}
                    onChange={(e) => setPrefForm({ ...prefForm, notify_renewals: e.target.checked })}
                  />
                  Highlight upcoming renewal countdowns inside dashboard & AI summaries
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={prefForm.notify_insights}
                    onChange={(e) => setPrefForm({ ...prefForm, notify_insights: e.target.checked })}
                  />
                  Generate Protection Overview gap & waiting-period insights
                </label>
              </div>
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={savingPrefs}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
                >
                  {savingPrefs && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Save Preferences
                </button>
              </div>
            </form>
          )}
        </div>
      </div>

      {/* Add / Edit Policy Modal */}
      <AddInsuranceModal
        open={addModalOpen}
        onClose={() => {
          setAddModalOpen(false);
          setEditingPolicy(null);
        }}
        editingPolicy={editingPolicy}
        defaultCurrency={cur}
        onSaved={() => {
          flash(editingPolicy ? 'Policy updated.' : 'Policy saved to My Insurance.');
          loadAll();
        }}
        onContinueInChat={onAskInChat}
      />

      {/* Policy Detail Modal */}
      <PolicyDetailModal
        policy={selectedPolicy}
        onClose={() => setSelectedPolicy(null)}
        onEdit={(p) => {
          setEditingPolicy(p);
          setAddModalOpen(true);
        }}
        onAskCovach={onAskInChat}
        onCompareInChat={(p) => onAskInChat(`Compare my ${p.policy_name} policy with suitable alternatives.`)}
        onChanged={loadAll}
      />

      {/* Add Family Member Modal */}
      <Modal open={famModalOpen} onClose={() => setFamModalOpen(false)} title="Add Family Member">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            await api.profile.addFamilyMember(famForm);
            setFamModalOpen(false);
            setFamForm({ name: '', relationship: 'spouse', date_of_birth: '', age: null, contact_info: '', is_nominee: false, notes: '' });
            flash('Family member added.');
            loadAll();
          }}
          className="space-y-3 text-xs"
        >
          <div>
            <label className={labelCls}>Full Name *</label>
            <input required className={inputCls} value={famForm.name} onChange={(e) => setFamForm({ ...famForm, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={labelCls}>Relationship</label>
              <select
                className={inputCls}
                value={famForm.relationship}
                onChange={(e) => setFamForm({ ...famForm, relationship: e.target.value as UserFamilyMemberInput['relationship'] })}
              >
                <option value="spouse">Spouse</option>
                <option value="father">Father</option>
                <option value="mother">Mother</option>
                <option value="son">Son</option>
                <option value="daughter">Daughter</option>
                <option value="other">Other Dependant</option>
              </select>
            </div>
            <div>
              <label className={labelCls}>Age (Optional)</label>
              <input
                type="number"
                className={inputCls}
                value={famForm.age ?? ''}
                onChange={(e) => setFamForm({ ...famForm, age: e.target.value ? Number(e.target.value) : null })}
              />
            </div>
          </div>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={famForm.is_nominee} onChange={(e) => setFamForm({ ...famForm, is_nominee: e.target.checked })} />
            Designated Nominee / Beneficiary
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setFamModalOpen(false)} className="rounded-xl border border-zinc-200 px-3 py-1.5">
              Cancel
            </button>
            <button type="submit" className="rounded-xl bg-blue-600 px-4 py-1.5 font-semibold text-white">
              Save Member
            </button>
          </div>
        </form>
      </Modal>

      {/* Family Member Details Drawer Modal */}
      <Modal
        open={Boolean(selectedMember)}
        onClose={() => setSelectedMember(null)}
        title={selectedMember?.name || ''}
        subtitle={selectedMember ? `${selectedMember.relationship} · Linked Policies & Coverage` : ''}
      >
        {selectedMember && (
          <div className="space-y-3 text-xs">
            <p>
              <strong>Identified Health Coverage:</strong>{' '}
              {selectedMember.has_identified_health_cover ? 'Yes' : 'Not explicitly linked to a saved health policy'}
            </p>
            {selectedMember.linked_policies.length > 0 ? (
              <div className="space-y-2">
                {selectedMember.linked_policies.map((lp) => (
                  <div key={lp.policy_id} className="rounded-xl border border-zinc-200 p-2.5 dark:border-zinc-800">
                    <p className="font-semibold">{lp.policy_name}</p>
                    <p className="text-zinc-500">
                      {lp.insurer} · {lp.coverage_scope.replace('_', ' ')} · {formatMoney(lp.sum_insured, lp.currency)}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-zinc-500">
                To link {selectedMember.name} to an existing policy, edit the policy and include their name or relationship in Insured Members.
              </p>
            )}
            <div className="flex justify-between pt-2">
              <button
                type="button"
                onClick={async () => {
                  await api.profile.deleteFamilyMember(selectedMember.id);
                  setSelectedMember(null);
                  loadAll();
                }}
                className="text-rose-600 hover:underline"
              >
                Remove Member
              </button>
              <button
                type="button"
                onClick={() => {
                  const n = selectedMember.name;
                  setSelectedMember(null);
                  onAskInChat(`Is ${n} adequately covered under my saved insurance policies?`);
                }}
                className="rounded-xl bg-blue-600 px-3 py-1.5 font-semibold text-white"
              >
                Ask AI About {selectedMember.name}
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Add Claim Modal */}
      <Modal open={claimModalOpen} onClose={() => setClaimModalOpen(false)} title="Record Insurance Claim">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            await api.profile.addClaim({
              ...claimForm,
              documents_submitted: claimDocsText.split(',').map((s) => s.trim()).filter(Boolean),
            });
            setClaimModalOpen(false);
            flash('Claim saved.');
            loadAll();
          }}
          className="space-y-3 text-xs"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={labelCls}>Policy</label>
              <select
                className={inputCls}
                value={claimForm.policy_id || ''}
                onChange={(e) => {
                  const p = policies.find((x) => x.id === e.target.value);
                  setClaimForm({
                    ...claimForm,
                    policy_id: e.target.value || null,
                    policy_name_snapshot: p?.policy_name || claimForm.policy_name_snapshot,
                    insurer: p?.insurer || claimForm.insurer,
                  });
                }}
              >
                <option value="">Other / Manual</option>
                {policies.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.policy_name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls}>Policy Name (if manual)</label>
              <input
                className={inputCls}
                value={claimForm.policy_name_snapshot}
                onChange={(e) => setClaimForm({ ...claimForm, policy_name_snapshot: e.target.value })}
              />
            </div>
            <div>
              <label className={labelCls}>Claim Ref #</label>
              <input
                className={inputCls}
                value={claimForm.claim_reference_number}
                onChange={(e) => setClaimForm({ ...claimForm, claim_reference_number: e.target.value })}
              />
            </div>
            <div>
              <label className={labelCls}>Status</label>
              <select
                className={inputCls}
                value={claimForm.status}
                onChange={(e) => setClaimForm({ ...claimForm, status: e.target.value as ClaimStatusType })}
              >
                <option value="draft">Draft</option>
                <option value="submitted">Submitted</option>
                <option value="under_review">Under Review</option>
                <option value="additional_docs_required">Additional Docs Required</option>
                <option value="approved">Approved</option>
                <option value="partially_approved">Partially Approved</option>
                <option value="rejected">Rejected</option>
                <option value="settled">Settled</option>
                <option value="closed">Closed</option>
              </select>
            </div>
            <div>
              <label className={labelCls}>Claim Amount ({cur})</label>
              <input
                type="number"
                className={inputCls}
                value={claimForm.claim_amount ?? ''}
                onChange={(e) => setClaimForm({ ...claimForm, claim_amount: e.target.value ? Number(e.target.value) : null })}
              />
            </div>
            <div>
              <label className={labelCls}>Submission Date</label>
              <input
                type="date"
                className={inputCls}
                value={claimForm.submission_date}
                onChange={(e) => setClaimForm({ ...claimForm, submission_date: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className={labelCls}>Documents Submitted (comma-separated)</label>
            <input
              className={inputCls}
              value={claimDocsText}
              onChange={(e) => setClaimDocsText(e.target.value)}
              placeholder="Discharge summary, Final bill, Diagnostic reports"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setClaimModalOpen(false)} className="rounded-xl border border-zinc-200 px-3 py-1.5">
              Cancel
            </button>
            <button type="submit" className="rounded-xl bg-blue-600 px-4 py-1.5 font-semibold text-white">
              Save Claim
            </button>
          </div>
        </form>
      </Modal>

      {/* Record Payment Modal */}
      <Modal open={payModalOpen} onClose={() => setPayModalOpen(false)} title="Record Premium Payment">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await api.profile.addPayment(payForm);
              setPayModalOpen(false);
              flash('Payment entry recorded.');
              loadAll();
            } catch (err) {
              flash(err instanceof Error ? err.message : 'Invalid entry');
            }
          }}
          className="space-y-3 text-xs"
        >
          <div className="rounded-xl bg-amber-50/70 p-2.5 text-[11px] text-amber-800 dark:bg-amber-950/30 dark:text-amber-200">
            Security notice: Never enter card numbers, CVVs, UPI PINs, OTPs, or banking passwords.
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={labelCls}>Policy</label>
              <select
                className={inputCls}
                value={payForm.policy_id || ''}
                onChange={(e) => {
                  const p = policies.find((x) => x.id === e.target.value);
                  setPayForm({
                    ...payForm,
                    policy_id: e.target.value || null,
                    policy_name_snapshot: p?.policy_name || payForm.policy_name_snapshot,
                    insurer: p?.insurer || payForm.insurer,
                    category: p?.category || payForm.category,
                    amount: p?.premium_amount || payForm.amount,
                  });
                }}
              >
                <option value="">Select or Custom</option>
                {policies.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.policy_name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls}>Amount ({cur}) *</label>
              <input
                type="number"
                required
                min={0}
                className={inputCls}
                value={payForm.amount || ''}
                onChange={(e) => setPayForm({ ...payForm, amount: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className={labelCls}>Payment Status</label>
              <select
                className={inputCls}
                value={payForm.status}
                onChange={(e) => setPayForm({ ...payForm, status: e.target.value as PremiumPaymentInput['status'] })}
              >
                <option value="paid">Paid (Confirmed)</option>
                <option value="due">Due</option>
                <option value="upcoming">Upcoming</option>
                <option value="overdue">Overdue</option>
              </select>
            </div>
            <div>
              <label className={labelCls}>Payment / Due Date</label>
              <input
                type="date"
                className={inputCls}
                value={payForm.payment_date}
                onChange={(e) => setPayForm({ ...payForm, payment_date: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setPayModalOpen(false)} className="rounded-xl border border-zinc-200 px-3 py-1.5">
              Cancel
            </button>
            <button type="submit" className="rounded-xl bg-blue-600 px-4 py-1.5 font-semibold text-white">
              Save Payment
            </button>
          </div>
        </form>
      </Modal>

      {/* Vault Preview, Rename & Delete Modals */}
      <Modal open={Boolean(previewDoc)} onClose={() => setPreviewDoc(null)} title={previewDoc?.filename || 'Document'}>
        {previewDoc && (
          <div className="space-y-3 text-xs">
            <p><strong>Category:</strong> {previewDoc.category} · <strong>Status:</strong> {previewDoc.extraction_status}</p>
            <p className="text-zinc-500">{String(previewDoc.summary?.note || previewDoc.notes || 'Processed for private vault access.')}</p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={async () => {
                  await api.profile.downloadVaultDocument(previewDoc.id, previewDoc.filename);
                }}
                className="rounded-xl bg-blue-600 px-3 py-1.5 font-semibold text-white"
              >
                Download File
              </button>
            </div>
          </div>
        )}
      </Modal>

      <Modal open={Boolean(renameDoc)} onClose={() => setRenameDoc(null)} title="Rename Document">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!renameDoc) return;
            await api.profile.updateVaultDocument(renameDoc.id, { filename: renameText });
            setRenameDoc(null);
            loadAll();
          }}
          className="space-y-3 text-xs"
        >
          <input required className={inputCls} value={renameText} onChange={(e) => setRenameText(e.target.value)} />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setRenameDoc(null)} className="rounded-xl border border-zinc-200 px-3 py-1.5">
              Cancel
            </button>
            <button type="submit" className="rounded-xl bg-blue-600 px-3 py-1.5 font-semibold text-white">
              Save Name
            </button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(deleteVaultTarget)} onClose={() => setDeleteVaultTarget(null)} title="Delete Document">
        <div className="space-y-3 text-xs">
          <div className="flex items-center gap-2 text-rose-600">
            <AlertTriangle className="h-4 w-4" />
            <span>Permanently delete <strong>{deleteVaultTarget?.filename}</strong> from your vault?</span>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setDeleteVaultTarget(null)} className="rounded-xl border border-zinc-200 px-3 py-1.5">
              Cancel
            </button>
            <button
              type="button"
              onClick={async () => {
                if (!deleteVaultTarget) return;
                await api.profile.deleteVaultDocument(deleteVaultTarget.id);
                setDeleteVaultTarget(null);
                loadAll();
              }}
              className="rounded-xl bg-rose-600 px-3 py-1.5 font-semibold text-white"
            >
              Confirm Delete
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
