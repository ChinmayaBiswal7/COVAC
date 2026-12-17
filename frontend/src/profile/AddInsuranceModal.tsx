import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  FileUp,
  Link2,
  Loader2,
  MessageSquare,
  PenLine,
} from 'lucide-react';
import { Modal } from '@/components/ui/Primitives';
import { api } from '@/services/api';
import type {
  ExtractedPolicyPreview,
  PortfolioCategory,
  PolicyStatusType,
  UserPolicy,
  UserPolicyInput,
} from '@/types/covach';

interface AddInsuranceModalProps {
  open: boolean;
  onClose: () => void;
  editingPolicy?: UserPolicy | null;
  defaultCurrency?: string;
  onSaved: () => void;
  onContinueInChat: (prompt: string) => void;
}

const EMPTY_FORM = (currency = 'INR'): UserPolicyInput => ({
  policy_name: '',
  insurer: '',
  category: 'health',
  policy_number: '',
  policyholder_name: '',
  insured_members: [],
  coverage_scope: 'individual',
  sum_insured: null,
  currency,
  premium_amount: null,
  payment_frequency: 'annual',
  start_date: '',
  expiry_date: '',
  renewal_date: '',
  policy_duration: '1 year',
  payment_status: 'unknown',
  status: 'active',
  verification_source: 'user_added',
  nominee: '',
  document_id: null,
  benefits: [],
  exclusions: [],
  waiting_periods: '',
  deductible: null,
  copayment: '',
  sub_limits: '',
  special_conditions: '',
  reminder_enabled: true,
  notes: '',
});

export const AddInsuranceModal: React.FC<AddInsuranceModalProps> = ({
  open,
  onClose,
  editingPolicy,
  defaultCurrency = 'INR',
  onSaved,
  onContinueInChat,
}) => {
  const [step, setStep] = useState<'choose' | 'form' | 'authorized'>('choose');
  const [form, setForm] = useState<UserPolicyInput>(EMPTY_FORM(defaultCurrency));
  const [membersText, setMembersText] = useState('');
  const [benefitsText, setBenefitsText] = useState('');
  const [exclusionsText, setExclusionsText] = useState('');
  const [extracting, setExtracting] = useState(false);
  const [preview, setPreview] = useState<ExtractedPolicyPreview | null>(null);
  const [confirmedExtracted, setConfirmedExtracted] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    setError('');
    setPreview(null);
    setConfirmedExtracted(false);
    if (editingPolicy) {
      setStep('form');
      setForm({
        policy_name: editingPolicy.policy_name,
        insurer: editingPolicy.insurer,
        category: editingPolicy.category,
        policy_number: editingPolicy.policy_number,
        policyholder_name: editingPolicy.policyholder_name,
        insured_members: editingPolicy.insured_members,
        coverage_scope: editingPolicy.coverage_scope,
        sum_insured: editingPolicy.sum_insured,
        currency: editingPolicy.currency,
        premium_amount: editingPolicy.premium_amount,
        payment_frequency: editingPolicy.payment_frequency,
        start_date: editingPolicy.start_date,
        expiry_date: editingPolicy.expiry_date,
        renewal_date: editingPolicy.renewal_date,
        policy_duration: editingPolicy.policy_duration,
        payment_status: editingPolicy.payment_status,
        status: editingPolicy.status,
        verification_source: editingPolicy.verification_source,
        nominee: editingPolicy.nominee,
        document_id: editingPolicy.document_id,
        benefits: editingPolicy.benefits,
        exclusions: editingPolicy.exclusions,
        waiting_periods: editingPolicy.waiting_periods,
        deductible: editingPolicy.deductible,
        copayment: editingPolicy.copayment,
        sub_limits: editingPolicy.sub_limits,
        special_conditions: editingPolicy.special_conditions,
        reminder_enabled: editingPolicy.reminder_enabled,
        notes: editingPolicy.notes,
      });
      setMembersText(editingPolicy.insured_members.join(', '));
      setBenefitsText(editingPolicy.benefits.join('\n'));
      setExclusionsText(editingPolicy.exclusions.join('\n'));
    } else {
      setStep('choose');
      setForm(EMPTY_FORM(defaultCurrency));
      setMembersText('');
      setBenefitsText('');
      setExclusionsText('');
    }
  }, [open, editingPolicy, defaultCurrency]);

  const handleFileExtract = async (file: File) => {
    setExtracting(true);
    setError('');
    try {
      const res = await api.profile.extractPolicyFromFile(file);
      setPreview(res);
      setForm(res.suggested_policy);
      setMembersText(res.suggested_policy.insured_members.join(', '));
      setBenefitsText(res.suggested_policy.benefits.join('\n'));
      setExclusionsText(res.suggested_policy.exclusions.join('\n'));
      setStep('form');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to process document');
    } finally {
      setExtracting(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.policy_name.trim()) {
      setError('Policy name is required.');
      return;
    }
    if (preview && !confirmedExtracted) {
      setError('Please confirm that you reviewed the extracted policy details before saving.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const payload: UserPolicyInput = {
        ...form,
        insured_members: membersText
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        benefits: benefitsText
          .split('\n')
          .map((s) => s.trim())
          .filter(Boolean),
        exclusions: exclusionsText
          .split('\n')
          .map((s) => s.trim())
          .filter(Boolean),
      };
      if (editingPolicy) {
        await api.profile.updatePolicy(editingPolicy.id, payload);
      } else {
        await api.profile.createPolicy(payload);
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save policy');
    } finally {
      setSaving(false);
    }
  };

  const inputCls =
    'w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs text-zinc-900 placeholder:text-zinc-400 focus:border-blue-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100';
  const labelCls = 'mb-1 block text-[11px] font-medium text-zinc-600 dark:text-zinc-400';

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={editingPolicy ? `Edit Policy: ${editingPolicy.policy_name}` : 'Add Insurance Policy'}
      subtitle={
        step === 'choose'
          ? 'Choose how you want to add your policy to My Insurance'
          : preview
            ? 'Review extracted fields carefully and confirm before saving to your portfolio'
            : 'Enter accurate policy details from your schedule or insurer portal'
      }
      maxWidth="max-w-3xl"
    >
      <input
        ref={fileRef}
        type="file"
        accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) handleFileExtract(f);
          e.target.value = '';
        }}
      />

      {error && (
        <div className="mb-4 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/30 dark:text-rose-300">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {step === 'choose' && (
        <div className="grid gap-3 sm:grid-cols-2">
          <button
            type="button"
            disabled={extracting}
            onClick={() => fileRef.current?.click()}
            className="flex flex-col items-start gap-2 rounded-2xl border border-blue-200 bg-blue-50/50 p-4 text-left transition hover:border-blue-400 hover:bg-blue-50 dark:border-blue-900/60 dark:bg-blue-950/20 dark:hover:border-blue-700"
          >
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white">
              {extracting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />}
            </span>
            <div>
              <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                1. Upload Policy PDF or Image
              </p>
              <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                Extracts insurer, coverage, premiums, waiting periods & exclusions for your confirmation.
              </p>
            </div>
          </button>

          <button
            type="button"
            onClick={() => setStep('form')}
            className="flex flex-col items-start gap-2 rounded-2xl border border-zinc-200 bg-white p-4 text-left transition hover:border-zinc-400 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-600"
          >
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-teal-600 text-white">
              <PenLine className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                2. Enter Policy Details Manually
              </p>
              <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                Fill in your policy number, sum insured, renewal date, nominee & benefits directly.
              </p>
            </div>
          </button>

          <button
            type="button"
            onClick={() => setStep('authorized')}
            className="flex flex-col items-start gap-2 rounded-2xl border border-zinc-200 bg-white p-4 text-left transition hover:border-zinc-400 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-600"
          >
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-700 text-white">
              <Link2 className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                3. Import from Authorized Source
              </p>
              <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                Check insurer repository / Account Aggregator / DigiLocker connection availability.
              </p>
            </div>
          </button>

          <button
            type="button"
            onClick={() => {
              onClose();
              onContinueInChat('Help me record or find the right insurance policy for my portfolio.');
            }}
            className="flex flex-col items-start gap-2 rounded-2xl border border-zinc-200 bg-white p-4 text-left transition hover:border-zinc-400 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-600"
          >
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white">
              <MessageSquare className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                4. Continue Through COVACH AI Chat
              </p>
              <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                Discuss your policy or upload files naturally in the conversational assistant.
              </p>
            </div>
          </button>
        </div>
      )}

      {step === 'authorized' && (
        <div className="space-y-4">
          <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
            <p className="font-semibold">Live Insurer / Repository Connections Not Yet Authorized</p>
            <p className="mt-1 leading-relaxed">
              Direct automated import from IRDAI Insurance Repositories (CAMSRep, Karvy, NSDL), DigiLocker, or live insurer APIs requires user OAuth consent and regulatory/API onboarding credentials, which are not enabled in this prototype.
            </p>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setStep('choose')}
              className="rounded-xl border border-zinc-200 px-3 py-1.5 text-xs font-medium text-zinc-700 dark:border-zinc-700 dark:text-zinc-300"
            >
              Back
            </button>
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              className="rounded-xl bg-blue-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
            >
              Upload Policy PDF Instead
            </button>
          </div>
        </div>
      )}

      {step === 'form' && (
        <form onSubmit={handleSave} className="space-y-4">
          {preview && (
            <div className="rounded-2xl border border-blue-200 bg-blue-50/60 p-3.5 text-xs dark:border-blue-900/50 dark:bg-blue-950/25">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-blue-900 dark:text-blue-200">
                  Extraction Review: {preview.filename}
                </span>
                <span className="rounded-full bg-blue-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-blue-700 dark:bg-blue-900/60 dark:text-blue-300">
                  Detected: {preview.detected_document_kind.replace('_', ' ')}
                </span>
              </div>
              <p className="mt-1 text-zinc-600 dark:text-zinc-300">{preview.confidence_note}</p>
              <label className="mt-2.5 flex cursor-pointer items-center gap-2 font-medium text-zinc-800 dark:text-zinc-200">
                <input
                  type="checkbox"
                  checked={confirmedExtracted}
                  onChange={(e) => setConfirmedExtracted(e.target.checked)}
                  className="h-3.5 w-3.5 rounded border-zinc-300 text-blue-600"
                />
                I reviewed the extracted figures and confirm this is an accurate policy record (not a brochure/quote).
              </label>
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className={labelCls}>Policy Name *</label>
              <input
                required
                className={inputCls}
                value={form.policy_name}
                onChange={(e) => setForm({ ...form, policy_name: e.target.value })}
                placeholder="e.g. Optima Secure Family Health"
              />
            </div>
            <div>
              <label className={labelCls}>Insurance Company</label>
              <input
                className={inputCls}
                value={form.insurer}
                onChange={(e) => setForm({ ...form, insurer: e.target.value })}
                placeholder="e.g. HDFC ERGO / LIC / Star Health"
              />
            </div>
            <div>
              <label className={labelCls}>Category</label>
              <select
                className={inputCls}
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value as PortfolioCategory })}
              >
                <option value="health">Health Insurance</option>
                <option value="life">Life / Term Insurance</option>
                <option value="motor">Motor / Vehicle Insurance</option>
                <option value="travel">Travel Insurance</option>
                <option value="personal_accident">Personal Accident Insurance</option>
                <option value="home">Home Insurance</option>
                <option value="other">Other Insurance</option>
              </select>
            </div>
            <div>
              <label className={labelCls}>Policy Status</label>
              <select
                className={inputCls}
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value as PolicyStatusType })}
              >
                <option value="active">Active</option>
                <option value="pending_verification">Pending Verification</option>
                <option value="expiring_soon">Expiring Soon</option>
                <option value="renewal_due">Renewal Due</option>
                <option value="expired">Expired</option>
                <option value="lapsed">Lapsed</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
            <div>
              <label className={labelCls}>Policy Number</label>
              <input
                className={inputCls}
                value={form.policy_number}
                onChange={(e) => setForm({ ...form, policy_number: e.target.value })}
                placeholder="Optional"
              />
            </div>
            <div>
              <label className={labelCls}>Coverage Scope</label>
              <select
                className={inputCls}
                value={form.coverage_scope}
                onChange={(e) =>
                  setForm({ ...form, coverage_scope: e.target.value as UserPolicyInput['coverage_scope'] })
                }
              >
                <option value="individual">Individual</option>
                <option value="family_floater">Family Floater (Shared Limit)</option>
                <option value="group">Group / Employer</option>
              </select>
            </div>
            <div>
              <label className={labelCls}>Sum Insured / Coverage ({form.currency})</label>
              <input
                type="number"
                min={0}
                className={inputCls}
                value={form.sum_insured ?? ''}
                onChange={(e) => setForm({ ...form, sum_insured: e.target.value ? Number(e.target.value) : null })}
                placeholder="e.g. 1000000"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className={labelCls}>Premium ({form.currency})</label>
                <input
                  type="number"
                  min={0}
                  className={inputCls}
                  value={form.premium_amount ?? ''}
                  onChange={(e) => setForm({ ...form, premium_amount: e.target.value ? Number(e.target.value) : null })}
                  placeholder="e.g. 18000"
                />
              </div>
              <div>
                <label className={labelCls}>Frequency</label>
                <select
                  className={inputCls}
                  value={form.payment_frequency}
                  onChange={(e) =>
                    setForm({ ...form, payment_frequency: e.target.value as UserPolicyInput['payment_frequency'] })
                  }
                >
                  <option value="annual">Annual</option>
                  <option value="monthly">Monthly</option>
                  <option value="quarterly">Quarterly</option>
                  <option value="half_yearly">Half-Yearly</option>
                  <option value="single">Single Pay</option>
                </select>
              </div>
            </div>
            <div>
              <label className={labelCls}>Renewal / Due Date</label>
              <input
                type="date"
                className={inputCls}
                value={form.renewal_date}
                onChange={(e) => setForm({ ...form, renewal_date: e.target.value })}
              />
            </div>
            <div>
              <label className={labelCls}>Expiry Date</label>
              <input
                type="date"
                className={inputCls}
                value={form.expiry_date}
                onChange={(e) => setForm({ ...form, expiry_date: e.target.value })}
              />
            </div>
            <div>
              <label className={labelCls}>Insured Members (comma-separated)</label>
              <input
                className={inputCls}
                value={membersText}
                onChange={(e) => setMembersText(e.target.value)}
                placeholder="e.g. Self, Father, Mother"
              />
            </div>
            <div>
              <label className={labelCls}>Nominee / Beneficiary</label>
              <input
                className={inputCls}
                value={form.nominee}
                onChange={(e) => setForm({ ...form, nominee: e.target.value })}
                placeholder="Optional"
              />
            </div>
            <div>
              <label className={labelCls}>Waiting Periods</label>
              <input
                className={inputCls}
                value={form.waiting_periods}
                onChange={(e) => setForm({ ...form, waiting_periods: e.target.value })}
                placeholder="e.g. 30 days initial, 24 months PED"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className={labelCls}>Deductible ({form.currency})</label>
                <input
                  type="number"
                  min={0}
                  className={inputCls}
                  value={form.deductible ?? ''}
                  onChange={(e) => setForm({ ...form, deductible: e.target.value ? Number(e.target.value) : null })}
                  placeholder="0"
                />
              </div>
              <div>
                <label className={labelCls}>Co-payment</label>
                <input
                  className={inputCls}
                  value={form.copayment}
                  onChange={(e) => setForm({ ...form, copayment: e.target.value })}
                  placeholder="e.g. 10% after age 60"
                />
              </div>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className={labelCls}>Important Benefits (one per line)</label>
              <textarea
                rows={3}
                className={inputCls}
                value={benefitsText}
                onChange={(e) => setBenefitsText(e.target.value)}
                placeholder="Hospitalization, ICU, Restoration benefit..."
              />
            </div>
            <div>
              <label className={labelCls}>Important Exclusions (one per line)</label>
              <textarea
                rows={3}
                className={inputCls}
                value={exclusionsText}
                onChange={(e) => setExclusionsText(e.target.value)}
                placeholder="Cosmetic surgery, non-medical items..."
              />
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            {!editingPolicy ? (
              <button
                type="button"
                onClick={() => setStep('choose')}
                className="text-xs font-medium text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
              >
                ← Other Entry Methods
              </button>
            ) : (
              <span />
            )}
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl border border-zinc-200 px-3.5 py-2 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-blue-700 disabled:opacity-60"
              >
                {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                {editingPolicy ? 'Save Changes' : 'Save Policy to Portfolio'}
              </button>
            </div>
          </div>
        </form>
      )}
    </Modal>
  );
};
