import React from 'react';
import { AlertTriangle, Bookmark, CheckCircle2, GitCompare, ShieldAlert } from 'lucide-react';
import { Badge, Modal } from '@/components/ui/Primitives';
import { formatMoney } from '@/services/api';
import type { InsurancePlan } from '@/types/covach';

interface PlanDetailsModalProps {
  plan: InsurancePlan | null;
  onClose: () => void;
  isSelectedForCompare: boolean;
  isSaved: boolean;
  onToggleCompare: (plan: InsurancePlan) => void;
  onToggleSave: (plan: InsurancePlan) => void;
}

export const PlanDetailsModal: React.FC<PlanDetailsModalProps> = ({
  plan,
  onClose,
  isSelectedForCompare,
  isSaved,
  onToggleCompare,
  onToggleSave,
}) => {
  if (!plan) return null;

  return (
    <Modal
      open={Boolean(plan)}
      onClose={onClose}
      title={plan.plan_name}
      subtitle={`${plan.provider} • Category: ${plan.category.toUpperCase()}`}
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={plan.is_demo ? 'amber' : 'blue'}>
            {plan.is_demo ? 'DEMO DATA — Synthetic Indian Prototype' : 'KAGGLE REFERENCE DATA'}
          </Badge>
          <Badge variant="outline">Region: {plan.region}</Badge>
          <Badge variant="outline">Source: {plan.source}</Badge>
        </div>

        {/* Key numbers */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-zinc-200 p-3 dark:border-zinc-800">
            <span className="text-[11px] text-zinc-500">Annual Premium</span>
            <p className="mt-1 text-base font-semibold">
              {plan.premium !== null ? `${formatMoney(plan.premium, plan.currency)}/yr` : 'Not in dataset'}
            </p>
          </div>
          <div className="rounded-xl border border-zinc-200 p-3 dark:border-zinc-800">
            <span className="text-[11px] text-zinc-500">Coverage Limit</span>
            <p className="mt-1 text-base font-semibold">{formatMoney(plan.coverage, plan.currency)}</p>
          </div>
          <div className="rounded-xl border border-zinc-200 p-3 dark:border-zinc-800">
            <span className="text-[11px] text-zinc-500">Deductible</span>
            <p className="mt-1 text-base font-semibold">
              {plan.deductible === 0 ? `${formatMoney(0, plan.currency)} (None)` : formatMoney(plan.deductible, plan.currency)}
            </p>
          </div>
          <div className="rounded-xl border border-zinc-200 p-3 dark:border-zinc-800">
            <span className="text-[11px] text-zinc-500">Duration</span>
            <p className="mt-1 text-sm font-semibold">{plan.policy_duration}</p>
          </div>
        </div>

        {/* Waiting period */}
        <div className="rounded-xl bg-zinc-50 p-3.5 dark:bg-zinc-950/60">
          <p className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">Waiting Period</p>
          <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">{plan.waiting_period}</p>
        </div>

        {/* Benefits */}
        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-zinc-500">
            What is covered (Benefits)
          </h4>
          <ul className="space-y-2">
            {plan.benefits.map((b, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-zinc-700 dark:text-zinc-300">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                <span>{b}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Exclusions */}
        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-zinc-500">
            Important Exclusions & Watch-outs
          </h4>
          <ul className="space-y-2">
            {plan.exclusions.map((ex, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-zinc-700 dark:text-zinc-300">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                <span>{ex}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Safety disclosure */}
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200/80 bg-amber-50/70 p-3.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <p>
            {plan.is_demo
              ? 'DEMO DATA: This is a fictional Indian prototype plan for comparison and education. COVACH is not an insurance provider or licensed broker.'
              : 'KAGGLE REFERENCE: Historical US ACA reference attribute record. Do not treat as an Indian quotation.'}{' '}
            Always verify actual premiums, underwriting rules, and official policy wording with the insurer.
          </p>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2.5 pt-2">
          <button
            onClick={() => onToggleSave(plan)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 px-3.5 py-2 text-xs font-medium text-zinc-700 transition hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            <Bookmark className={`h-3.5 w-3.5 ${isSaved ? 'fill-current text-blue-600' : ''}`} />
            {isSaved ? 'Saved' : 'Save Plan'}
          </button>
          <button
            onClick={() => onToggleCompare(plan)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-blue-700"
          >
            <GitCompare className="h-3.5 w-3.5" />
            {isSelectedForCompare ? 'Remove from Compare' : 'Add to Compare'}
          </button>
        </div>
      </div>
    </Modal>
  );
};
