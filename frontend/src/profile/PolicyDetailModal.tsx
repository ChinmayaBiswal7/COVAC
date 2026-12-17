import React, { useRef, useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  Edit3,
  FileUp,
  GitCompare,
  MessageSquare,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { Modal } from '@/components/ui/Primitives';
import { api, formatMoney } from '@/services/api';
import type { UserPolicy } from '@/types/covach';

interface PolicyDetailModalProps {
  policy: UserPolicy | null;
  onClose: () => void;
  onEdit: (pol: UserPolicy) => void;
  onAskCovach: (prompt: string) => void;
  onCompareInChat: (pol: UserPolicy) => void;
  onChanged: () => void;
}

export const PolicyDetailModal: React.FC<PolicyDetailModalProps> = ({
  policy,
  onClose,
  onEdit,
  onAskCovach,
  onCompareInChat,
  onChanged,
}) => {
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  if (!policy) return null;

  const handleUploadDoc = async (file: File) => {
    setBusy(true);
    try {
      const vault = await api.profile.uploadVaultDocument(file, {
        category: 'policy',
        document_kind: 'policy_document',
        policy_id: policy.id,
      });
      await api.profile.updatePolicy(policy.id, {
        ...policy,
        document_id: vault.document_id,
      });
      onChanged();
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async () => {
    setBusy(true);
    try {
      await api.profile.deletePolicy(policy.id);
      setConfirmDelete(false);
      onChanged();
      onClose();
    } finally {
      setBusy(false);
    }
  };

  const provLabel =
    policy.verification_source === 'insurer_verified'
      ? 'Insurer Verified'
      : policy.verification_source === 'extracted_from_document'
        ? 'Extracted from Uploaded Document'
        : 'User-Added Record';

  return (
    <Modal
      open={Boolean(policy)}
      onClose={() => {
        setConfirmDelete(false);
        onClose();
      }}
      title={policy.policy_name}
      subtitle={`${policy.insurer || 'Insurer not specified'} · ${policy.category.replace('_', ' ').toUpperCase()}`}
      maxWidth="max-w-2xl"
    >
      <input
        ref={fileRef}
        type="file"
        accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) handleUploadDoc(f);
          e.target.value = '';
        }}
      />

      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700 dark:bg-blue-950/60 dark:text-blue-300">
            Status: {policy.status.replace('_', ' ')}
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2.5 py-1 text-[11px] font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
            <ShieldCheck className="h-3 w-3 text-teal-600" />
            {provLabel}
          </span>
          <span className="rounded-full bg-zinc-100 px-2.5 py-1 text-[11px] font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
            Scope: {policy.coverage_scope.replace('_', ' ')}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 rounded-2xl border border-zinc-200/80 bg-zinc-50/70 p-4 text-xs sm:grid-cols-3 dark:border-zinc-800 dark:bg-zinc-900/50">
          <div>
            <p className="text-zinc-400">Sum Insured</p>
            <p className="mt-0.5 font-semibold text-zinc-900 dark:text-zinc-100">
              {formatMoney(policy.sum_insured, policy.currency)}
            </p>
          </div>
          <div>
            <p className="text-zinc-400">Premium</p>
            <p className="mt-0.5 font-semibold text-zinc-900 dark:text-zinc-100">
              {policy.premium_amount !== null
                ? `${formatMoney(policy.premium_amount, policy.currency)} / ${policy.payment_frequency}`
                : 'Not entered'}
            </p>
          </div>
          <div>
            <p className="text-zinc-400">Renewal / Expiry</p>
            <p className="mt-0.5 flex items-center gap-1 font-semibold text-zinc-900 dark:text-zinc-100">
              <Calendar className="h-3 w-3 text-blue-600" />
              {policy.renewal_date || policy.expiry_date || 'Not set'}
            </p>
          </div>
          {policy.policy_number && (
            <div>
              <p className="text-zinc-400">Policy Number</p>
              <p className="mt-0.5 font-medium text-zinc-800 dark:text-zinc-200">{policy.policy_number}</p>
            </div>
          )}
          {policy.nominee && (
            <div>
              <p className="text-zinc-400">Nominee</p>
              <p className="mt-0.5 font-medium text-zinc-800 dark:text-zinc-200">{policy.nominee}</p>
            </div>
          )}
          {policy.insured_members.length > 0 && (
            <div>
              <p className="text-zinc-400">Insured Members</p>
              <p className="mt-0.5 font-medium text-zinc-800 dark:text-zinc-200">
                {policy.insured_members.join(', ')}
              </p>
            </div>
          )}
        </div>

        {(policy.waiting_periods || policy.deductible !== null || policy.copayment || policy.sub_limits) && (
          <div className="rounded-2xl border border-zinc-200 p-3.5 text-xs dark:border-zinc-800">
            <p className="font-semibold text-zinc-900 dark:text-zinc-100">Conditions & Cost-Sharing</p>
            <div className="mt-2 grid gap-2 sm:grid-cols-2 text-zinc-600 dark:text-zinc-300">
              {policy.waiting_periods && <p><strong>Waiting Periods:</strong> {policy.waiting_periods}</p>}
              {policy.deductible !== null && (
                <p><strong>Deductible:</strong> {formatMoney(policy.deductible, policy.currency)}</p>
              )}
              {policy.copayment && <p><strong>Co-payment:</strong> {policy.copayment}</p>}
              {policy.sub_limits && <p><strong>Sub-limits:</strong> {policy.sub_limits}</p>}
            </div>
          </div>
        )}

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-2xl border border-zinc-200 p-3.5 text-xs dark:border-zinc-800">
            <p className="font-semibold text-teal-700 dark:text-teal-400">Important Benefits</p>
            {policy.benefits.length === 0 ? (
              <p className="mt-1 text-zinc-400">No benefits listed yet.</p>
            ) : (
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-zinc-700 dark:text-zinc-300">
                {policy.benefits.map((b, i) => (
                  <li key={i}>{b}</li>
                ))}
              </ul>
            )}
          </div>
          <div className="rounded-2xl border border-zinc-200 p-3.5 text-xs dark:border-zinc-800">
            <p className="font-semibold text-amber-700 dark:text-amber-400">Important Exclusions</p>
            {policy.exclusions.length === 0 ? (
              <p className="mt-1 text-zinc-400">No exclusions recorded.</p>
            ) : (
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-zinc-700 dark:text-zinc-300">
                {policy.exclusions.map((ex, i) => (
                  <li key={i}>{ex}</li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Actions Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-zinc-200 pt-3 dark:border-zinc-800">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => {
                onClose();
                onAskCovach(`Explain my ${policy.policy_name} policy in simple language including exclusions and waiting periods.`);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
            >
              <MessageSquare className="h-3.5 w-3.5" />
              Ask COVACH About This Policy
            </button>
            <button
              type="button"
              onClick={() => {
                onClose();
                onCompareInChat(policy);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              <GitCompare className="h-3.5 w-3.5" />
              Compare
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => fileRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              <FileUp className="h-3.5 w-3.5" />
              {policy.document_id ? 'Replace Doc' : 'Upload Doc'}
            </button>
            <button
              type="button"
              onClick={() => {
                onClose();
                onEdit(policy);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              <Edit3 className="h-3.5 w-3.5" />
              Edit
            </button>
          </div>

          {!confirmDelete ? (
            <button
              type="button"
              onClick={() => setConfirmDelete(true)}
              className="inline-flex items-center gap-1 rounded-xl px-2.5 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/30"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete
            </button>
          ) : (
            <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs dark:border-rose-900 dark:bg-rose-950/40">
              <AlertTriangle className="h-3.5 w-3.5 text-rose-600" />
              <span className="text-rose-700 dark:text-rose-300">Delete permanently?</span>
              <button
                type="button"
                disabled={busy}
                onClick={handleDelete}
                className="font-semibold text-rose-700 underline dark:text-rose-300"
              >
                Confirm
              </button>
              <button
                type="button"
                onClick={() => setConfirmDelete(false)}
                className="text-zinc-500"
              >
                Cancel
              </button>
            </div>
          )}
        </div>
      </div>
    </Modal>
  );
};
