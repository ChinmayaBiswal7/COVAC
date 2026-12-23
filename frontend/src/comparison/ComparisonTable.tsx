import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { BookmarkCheck, Info, Plus, Trash2 } from 'lucide-react';
import { Badge } from '@/components/ui/Primitives';
import type { ComparisonResult, InsurancePlan } from '@/types/covach';

interface ComparisonTableProps {
  comparison: ComparisonResult | null;
  loading?: boolean;
  onRemovePlan: (planId: string) => void;
  onSaveComparison?: (title: string) => Promise<void>;
  availableToAdd?: InsurancePlan[];
  onAddPlan?: (plan: InsurancePlan) => void;
}

export const ComparisonTable: React.FC<ComparisonTableProps> = ({
  comparison,
  loading,
  onRemovePlan,
  onSaveComparison,
  availableToAdd = [],
  onAddPlan,
}) => {
  const [saveTitle, setSaveTitle] = useState('');
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);

  if (loading) {
    return (
      <div className="rounded-2xl border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-500 dark:border-zinc-800 dark:bg-zinc-900">
        Building side-by-side comparison...
      </div>
    );
  }

  if (!comparison || comparison.plans.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-zinc-300 bg-zinc-50/70 p-8 text-center dark:border-zinc-700 dark:bg-zinc-900/40">
        <p className="text-sm font-medium text-zinc-700 dark:text-zinc-200">
          No plans selected for comparison yet.
        </p>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          Click <strong>Add to Compare</strong> on any plan in chat or in Explore Insurance.
        </p>
      </div>
    );
  }

  const handleSave = async () => {
    if (!onSaveComparison) return;
    setSaving(true);
    try {
      const title =
        saveTitle.trim() ||
        comparison.plans.map((p) => p.plan_name).slice(0, 2).join(' vs ');
      await onSaveComparison(title);
      setSaveTitle('');
      setSavedNotice(true);
      setTimeout(() => setSavedNotice(false), 3000);
    } finally {
      setSaving(false);
    }
  };

  const unselected = availableToAdd.filter(
    (p) => !comparison.plans.some((cp) => cp.plan_id === p.plan_id)
  );

  return (
    <div className="space-y-5">
      {/* AI Plain-English Summary */}
      <div className="rounded-2xl border border-blue-200/70 bg-blue-50/50 p-4 dark:border-blue-900/50 dark:bg-blue-950/20">
        <div className="mb-1.5 flex items-center gap-2">
          <Badge variant="blue">Covach Plain-Language Summary</Badge>
        </div>
        <div className="covach-prose text-sm">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{comparison.ai_explanation}</ReactMarkdown>
        </div>
      </div>

      {/* Side-by-Side Table */}
      <div className="no-scrollbar overflow-x-auto rounded-2xl border border-zinc-200 bg-white shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
        <table className="w-full min-w-[540px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-zinc-200 bg-zinc-50/80 dark:border-zinc-800 dark:bg-zinc-950/60">
              <th className="w-44 px-4 py-3.5 text-xs font-semibold uppercase tracking-wider text-zinc-500">
                Comparison Factor
              </th>
              {comparison.plans.map((plan) => (
                <th key={plan.plan_id} className="min-w-[210px] px-4 py-3.5 align-top">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <Badge variant={plan.is_demo ? 'amber' : 'outline'} className="mb-1.5">
                        {plan.is_demo ? 'DEMO DATA' : 'KAGGLE REF'}
                      </Badge>
                      <div className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                        {plan.plan_name}
                      </div>
                      <div className="text-xs font-normal text-zinc-500">{plan.provider}</div>
                    </div>
                    <button
                      onClick={() => onRemovePlan(plan.plan_id)}
                      title="Remove from comparison"
                      className="rounded-lg p-1 text-zinc-400 transition hover:bg-zinc-200/60 hover:text-red-600 dark:hover:bg-zinc-800"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
            {comparison.differences.map((row) => (
              <tr key={row.attribute} className="hover:bg-zinc-50/50 dark:hover:bg-zinc-800/30">
                <td className="px-4 py-3 align-top">
                  <div className="font-medium text-zinc-800 dark:text-zinc-200">{row.attribute}</div>
                  {row.highlight && (
                    <div className="mt-0.5 text-[11px] text-blue-600 dark:text-blue-400">
                      {row.highlight}
                    </div>
                  )}
                </td>
                {comparison.plans.map((p) => (
                  <td key={p.plan_id} className="px-4 py-3 align-top text-xs leading-relaxed text-zinc-700 dark:text-zinc-300">
                    {row.values[p.plan_id] || '—'}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Add another plan + Save comparison bar */}
      <div className="flex flex-col gap-3 rounded-2xl border border-zinc-200 bg-zinc-50/60 p-4 sm:flex-row sm:items-center sm:justify-between dark:border-zinc-800 dark:bg-zinc-900/50">
        {onAddPlan && unselected.length > 0 && (
          <div className="flex items-center gap-2">
            <Plus className="h-4 w-4 text-zinc-400" />
            <select
              defaultValue=""
              onChange={(e) => {
                const chosen = unselected.find((p) => p.plan_id === e.target.value);
                if (chosen) onAddPlan(chosen);
                e.target.value = '';
              }}
              className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs text-zinc-700 outline-none focus:border-blue-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
            >
              <option value="" disabled>
                Add another plan to compare...
              </option>
              {unselected.map((p) => (
                <option key={p.plan_id} value={p.plan_id}>
                  {p.plan_name} ({p.category})
                </option>
              ))}
            </select>
          </div>
        )}

        {onSaveComparison && comparison.plans.length >= 2 && (
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={saveTitle}
              onChange={(e) => setSaveTitle(e.target.value)}
              placeholder="Name this comparison (optional)"
              className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs outline-none focus:border-blue-500 dark:border-zinc-700 dark:bg-zinc-900"
            />
            <button
              onClick={handleSave}
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-1.5 text-xs font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
            >
              <BookmarkCheck className="h-3.5 w-3.5" />
              {savedNotice ? 'Saved!' : saving ? 'Saving...' : 'Save Comparison'}
            </button>
          </div>
        )}
      </div>

      {/* Data disclosure */}
      <div className="flex items-start gap-2 text-xs text-zinc-500 dark:text-zinc-400">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
        <p>{comparison.data_disclosure}</p>
      </div>
    </div>
  );
};
