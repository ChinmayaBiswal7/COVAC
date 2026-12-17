import React, { useEffect, useState } from 'react';
import { ComparisonTable } from '@/comparison/ComparisonTable';
import { api } from '@/services/api';
import type { ComparisonResult, InsurancePlan } from '@/types/covach';

interface ComparePageProps {
  compareIds: string[];
  onRemovePlan: (planId: string) => void;
  onAddPlan: (plan: InsurancePlan) => void;
  onSavedCallback: () => void;
}

export const ComparePage: React.FC<ComparePageProps> = ({
  compareIds,
  onRemovePlan,
  onAddPlan,
  onSavedCallback,
}) => {
  const [comparison, setComparison] = useState<ComparisonResult | null>(null);
  const [allPlans, setAllPlans] = useState<InsurancePlan[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.listPlans({ classification: 'synthetic_demo' }).then(setAllPlans).catch(() => {});
  }, []);

  useEffect(() => {
    if (compareIds.length === 0) {
      setComparison(null);
      return;
    }
    setLoading(true);
    api
      .comparePlans(compareIds)
      .then(setComparison)
      .finally(() => setLoading(false));
  }, [compareIds]);

  const handleSaveComparison = async (title: string) => {
    await api.saveComparison({
      title,
      plan_ids: compareIds,
      ai_summary: comparison?.ai_explanation || '',
    });
    onSavedCallback();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-6 sm:px-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
          Compare Insurance Plans Side-by-Side
        </h1>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          Inspect premiums, coverage limits, deductibles, waiting periods, and key exclusions in plain language.
        </p>
      </div>

      <ComparisonTable
        comparison={comparison}
        loading={loading}
        onRemovePlan={onRemovePlan}
        availableToAdd={allPlans}
        onAddPlan={onAddPlan}
        onSaveComparison={handleSaveComparison}
      />
    </div>
  );
};
