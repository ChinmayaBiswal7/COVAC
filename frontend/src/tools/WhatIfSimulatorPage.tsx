import React, { useEffect, useState } from 'react';
import { Info, Sliders } from 'lucide-react';
import { Badge, cn } from '@/components/ui/Primitives';
import { ComparisonTable } from '@/comparison/ComparisonTable';
import { PlanCard } from '@/insurance/PlanCard';
import { api, formatMoney } from '@/services/api';
import type { InsuranceCategory, InsurancePlan, WhatIfSimulateResponse } from '@/types/covach';

interface WhatIfSimulatorPageProps {
  compareIds: string[];
  savedPlanIds: string[];
  onToggleCompare: (plan: InsurancePlan) => void;
  onViewDetails: (plan: InsurancePlan) => void;
  onToggleSave: (plan: InsurancePlan) => void;
}

export const WhatIfSimulatorPage: React.FC<WhatIfSimulatorPageProps> = ({
  compareIds,
  savedPlanIds,
  onToggleCompare,
  onViewDetails,
  onToggleSave,
}) => {
  const [category, setCategory] = useState<InsuranceCategory>('health');
  const [budgetPeriod, setBudgetPeriod] = useState<'annual' | 'monthly'>('annual');
  const [budgetAmount, setBudgetAmount] = useState<number>(20000);
  const [desiredCoverage, setDesiredCoverage] = useState<number>(1000000);
  const [policyDuration, setPolicyDuration] = useState<string>('1 year');
  const [coverageScope, setCoverageScope] = useState<'individual' | 'family'>('family');
  const [age, setAge] = useState<number>(28);

  const [sim, setSim] = useState<WhatIfSimulateResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const runSim = async () => {
    setLoading(true);
    try {
      const res = await api.runSimulation({
        category,
        budget_amount: budgetAmount,
        budget_period: budgetPeriod,
        desired_coverage: desiredCoverage,
        policy_duration: policyDuration,
        coverage_scope: coverageScope,
        age,
      });
      setSim(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(() => {
      runSim();
    }, 180);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [category, budgetPeriod, budgetAmount, desiredCoverage, policyDuration, coverageScope, age]);

  const handlePeriodSwitch = (nextPeriod: 'annual' | 'monthly') => {
    if (nextPeriod === budgetPeriod) return;
    if (nextPeriod === 'monthly') {
      setBudgetAmount(Math.round(budgetAmount / 12));
    } else {
      setBudgetAmount(Math.round(budgetAmount * 12));
    }
    setBudgetPeriod(nextPeriod);
  };

  const budgetMin = budgetPeriod === 'monthly' ? 500 : 3000;
  const budgetMax = budgetPeriod === 'monthly' ? 5000 : 50000;
  const budgetStep = budgetPeriod === 'monthly' ? 100 : 1000;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <div>
        <div className="flex items-center gap-2">
          <Sliders className="h-5 w-5 text-blue-600" />
          <h1 className="text-xl font-semibold tracking-tight">What-If Insurance Simulator</h1>
        </div>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          Adjust budget, desired coverage, policy duration, and individual vs. family scope to see how available plans and comparisons respond.
        </p>
      </div>

      {/* Interactive Controls */}
      <div className="grid gap-5 rounded-2xl border border-zinc-200 bg-white p-5 sm:grid-cols-2 lg:grid-cols-4 dark:border-zinc-800 dark:bg-zinc-900">
        {/* Category & Scope */}
        <div className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-500">Insurance Category</label>
            <select
              value={category}
              onChange={(e) => {
                const c = e.target.value as InsuranceCategory;
                setCategory(c);
                if (c === 'term' || c === 'life') {
                  setDesiredCoverage(10000000);
                  setPolicyDuration('30 years');
                } else {
                  setDesiredCoverage(1000000);
                  setPolicyDuration('1 year');
                }
              }}
              className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
            >
              <option value="health">Health Insurance</option>
              <option value="term">Term Insurance</option>
              <option value="life">Life Insurance</option>
              <option value="vehicle">Vehicle Insurance</option>
              <option value="travel">Travel Insurance</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-500">Coverage Type</label>
            <div className="grid grid-cols-2 gap-1.5 rounded-xl border border-zinc-200 p-1 dark:border-zinc-700">
              {(['individual', 'family'] as const).map((sc) => (
                <button
                  key={sc}
                  onClick={() => setCoverageScope(sc)}
                  className={cn(
                    'rounded-lg py-1.5 text-xs font-medium capitalize transition',
                    coverageScope === sc
                      ? 'bg-blue-600 text-white'
                      : 'text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800'
                  )}
                >
                  {sc}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Budget Slider */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-xs font-medium text-zinc-500">Budget</label>
            <div className="inline-flex rounded-lg border border-zinc-200 p-0.5 text-[11px] dark:border-zinc-700">
              <button
                onClick={() => handlePeriodSwitch('monthly')}
                className={cn('rounded px-2 py-0.5', budgetPeriod === 'monthly' ? 'bg-blue-600 text-white' : '')}
              >
                Monthly
              </button>
              <button
                onClick={() => handlePeriodSwitch('annual')}
                className={cn('rounded px-2 py-0.5', budgetPeriod === 'annual' ? 'bg-blue-600 text-white' : '')}
              >
                Annual
              </button>
            </div>
          </div>
          <p className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">
            {formatMoney(budgetAmount)}/{budgetPeriod === 'monthly' ? 'mo' : 'yr'}
          </p>
          <input
            type="range"
            min={budgetMin}
            max={budgetMax}
            step={budgetStep}
            value={Math.min(budgetMax, Math.max(budgetMin, budgetAmount))}
            onChange={(e) => setBudgetAmount(Number(e.target.value))}
            className="w-full accent-blue-600"
          />
          {sim && (
            <p className="text-[11px] text-zinc-400">
              Illustrative equivalent: {formatMoney(sim.annual_budget_inr)}/yr ({formatMoney(sim.monthly_budget_inr)}/mo)
            </p>
          )}
        </div>

        {/* Coverage Slider */}
        <div className="space-y-2">
          <label className="block text-xs font-medium text-zinc-500">Desired Coverage</label>
          <p className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">
            {formatMoney(desiredCoverage)}
          </p>
          <input
            type="range"
            min={category === 'vehicle' ? 100000 : 500000}
            max={category === 'term' || category === 'life' || category === 'travel' ? 20000000 : 2500000}
            step={category === 'term' || category === 'life' ? 500000 : 100000}
            value={desiredCoverage}
            onChange={(e) => setDesiredCoverage(Number(e.target.value))}
            className="w-full accent-blue-600"
          />
        </div>

        {/* Duration & Age */}
        <div className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-500">Policy Duration</label>
            <select
              value={policyDuration}
              onChange={(e) => setPolicyDuration(e.target.value)}
              className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
            >
              <option value="1 year">1 year</option>
              <option value="2 years">2 years</option>
              <option value="10 years">10 years</option>
              <option value="20 years">20 years</option>
              <option value="30 years">30 years</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-500">Primary Age: {age}</label>
            <input
              type="range"
              min={18}
              max={70}
              value={age}
              onChange={(e) => setAge(Number(e.target.value))}
              className="w-full accent-blue-600"
            />
          </div>
        </div>
      </div>

      {/* Boundary & Illustrative Notes */}
      {sim && (
        <>
          <div className="space-y-2 rounded-2xl border border-blue-200/70 bg-blue-50/50 p-4 text-xs dark:border-blue-900/50 dark:bg-blue-950/20">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="blue">Simulation Impact</Badge>
              <Badge variant="amber">DEMO DATA + Illustrative Math</Badge>
            </div>
            <ul className="space-y-1 text-zinc-700 dark:text-zinc-300">
              {sim.illustrative_impact_notes.map((n, i) => (
                <li key={i}>• {n}</li>
              ))}
            </ul>
            <p className="flex items-start gap-1.5 pt-1 text-[11px] text-zinc-500 dark:text-zinc-400">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              {sim.data_boundary_note}
            </p>
          </div>

          {/* Ranked Recommendations */}
          <div className={cn('space-y-3 transition-opacity', loading && 'opacity-60')}>
            <h2 className="text-sm font-semibold">Simulated Best Fit Options</h2>
            {sim.recommendations.length === 0 ? (
              <p className="rounded-2xl border border-dashed border-zinc-300 p-6 text-center text-xs text-zinc-500">
                No plans in this category match the current catalogue.
              </p>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {sim.recommendations.map((p) => (
                  <PlanCard
                    key={p.plan_id}
                    plan={p}
                    isSelectedForCompare={compareIds.includes(p.plan_id)}
                    isSaved={savedPlanIds.includes(p.plan_id)}
                    onToggleCompare={onToggleCompare}
                    onViewDetails={onViewDetails}
                    onToggleSave={onToggleSave}
                  />
                ))}
              </div>
            )}
          </div>

          {/* Live Comparison Table */}
          {sim.comparison && (
            <div className="space-y-3 pt-2">
              <h2 className="text-sm font-semibold">Updated Side-by-Side Comparison</h2>
              <ComparisonTable
                comparison={sim.comparison}
                loading={loading}
                onRemovePlan={() => {}}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
};
