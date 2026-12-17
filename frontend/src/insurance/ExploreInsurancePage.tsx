import React, { useEffect, useState } from 'react';
import { Database, RefreshCw, Search } from 'lucide-react';
import { Badge, cn } from '@/components/ui/Primitives';
import { PlanCard } from '@/insurance/PlanCard';
import { api } from '@/services/api';
import type { DatasetStatus, InsurancePlan, MedicalCostInsights } from '@/types/covach';

interface ExploreInsurancePageProps {
  compareIds: string[];
  savedPlanIds: string[];
  onToggleCompare: (plan: InsurancePlan) => void;
  onViewDetails: (plan: InsurancePlan) => void;
  onToggleSave: (plan: InsurancePlan) => void;
}

const CATEGORIES = [
  { id: 'all', label: 'All Categories' },
  { id: 'health', label: 'Health' },
  { id: 'term', label: 'Term' },
  { id: 'life', label: 'Life' },
  { id: 'vehicle', label: 'Vehicle' },
  { id: 'travel', label: 'Travel' },
];

export const ExploreInsurancePage: React.FC<ExploreInsurancePageProps> = ({
  compareIds,
  savedPlanIds,
  onToggleCompare,
  onViewDetails,
  onToggleSave,
}) => {
  const [category, setCategory] = useState('all');
  const [classification, setClassification] = useState<'synthetic_demo' | 'kaggle_reference' | 'all'>('synthetic_demo');
  const [query, setQuery] = useState('');
  const [plans, setPlans] = useState<InsurancePlan[]>([]);
  const [datasets, setDatasets] = useState<DatasetStatus[]>([]);
  const [medical, setMedical] = useState<MedicalCostInsights | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [planList, dsList, medData] = await Promise.all([
        api.listPlans({ category, classification, q: query }),
        api.getDatasetStatus(),
        api.getMedicalInsights(),
      ]);
      setPlans(planList);
      setDatasets(dsList);
      setMedical(medData);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [category, classification]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadData();
  };

  const handleRefreshDatasets = async () => {
    setRefreshing(true);
    try {
      await api.refreshDatasets();
      await loadData();
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
            Explore Insurance &amp; Reference Datasets
          </h1>
          <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
            Browse clearly labeled Indian DEMO DATA plans alongside ingested US Kaggle reference datasets.
          </p>
        </div>

        {/* Source filter toggle */}
        <div className="inline-flex rounded-xl border border-zinc-200 bg-zinc-50 p-1 dark:border-zinc-800 dark:bg-zinc-900">
          {[
            { id: 'synthetic_demo', label: 'Indian Demo (INR)' },
            { id: 'kaggle_reference', label: 'Kaggle US Ref (USD)' },
            { id: 'all', label: 'All Sources' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setClassification(tab.id as typeof classification)}
              className={cn(
                'rounded-lg px-3 py-1.5 text-xs font-medium transition',
                classification === tab.id
                  ? 'bg-white text-zinc-900 shadow-2xs dark:bg-zinc-800 dark:text-zinc-100'
                  : 'text-zinc-500 hover:text-zinc-800 dark:text-zinc-400'
              )}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Category & Search */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((c) => (
            <button
              key={c.id}
              onClick={() => setCategory(c.id)}
              className={cn(
                'rounded-full px-3 py-1.5 text-xs font-medium transition',
                category === c.id
                  ? 'bg-blue-600 text-white'
                  : 'border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300'
              )}
            >
              {c.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleSearch} className="relative w-full sm:w-64">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-zinc-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search plans or benefits..."
            className="w-full rounded-xl border border-zinc-200 bg-white py-2 pl-8 pr-3 text-xs outline-none focus:border-blue-500 dark:border-zinc-800 dark:bg-zinc-900"
          />
        </form>
      </div>

      {/* Plans Grid */}
      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-64 animate-pulse rounded-2xl border border-zinc-200 bg-zinc-100/70 dark:border-zinc-800 dark:bg-zinc-900" />
          ))}
        </div>
      ) : plans.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500 dark:border-zinc-700">
          No plans match the current filters.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {plans.map((p) => (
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

      {/* Kaggle Reference Insights & Ingestion Status */}
      <div className="grid gap-4 pt-4 lg:grid-cols-2">
        {/* Kaggle Medical Cost Benchmark */}
        <div className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Kaggle Medical Cost Reference (US)</h3>
            <Badge variant="blue">mirichoi0218/insurance</Badge>
          </div>
          {medical?.available ? (
            <div className="mt-3 space-y-3">
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Cleaned from <strong>{medical.total_records.toLocaleString()}</strong> US records. Shows risk drivers in USD (never used as Indian quotes).
              </p>
              <div className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
                  <span className="text-zinc-500">Avg. Smoker Charges</span>
                  <p className="mt-0.5 text-sm font-semibold">${medical.avg_charges_smoker_usd?.toLocaleString()}</p>
                </div>
                <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
                  <span className="text-zinc-500">Avg. Non-Smoker Charges</span>
                  <p className="mt-0.5 text-sm font-semibold">${medical.avg_charges_nonsmoker_usd?.toLocaleString()}</p>
                </div>
                <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
                  <span className="text-zinc-500">Age ≤ 30 Avg</span>
                  <p className="mt-0.5 text-sm font-semibold">${medical.avg_charges_age_under_30_usd?.toLocaleString()}</p>
                </div>
                <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
                  <span className="text-zinc-500">Age 50+ Avg</span>
                  <p className="mt-0.5 text-sm font-semibold">${medical.avg_charges_age_50_plus_usd?.toLocaleString()}</p>
                </div>
              </div>
            </div>
          ) : (
            <p className="mt-2 text-xs text-zinc-500">Medical cost dataset not yet loaded.</p>
          )}
        </div>

        {/* Data Sources & Ingestion Pipeline Status */}
        <div className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Database className="h-4 w-4 text-blue-600" />
              <h3 className="text-sm font-semibold">Data Pipeline &amp; Source Classification</h3>
            </div>
            <button
              onClick={handleRefreshDatasets}
              disabled={refreshing}
              className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 px-2.5 py-1 text-[11px] font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
            >
              <RefreshCw className={cn('h-3 w-3', refreshing && 'animate-spin')} />
              Re-ingest
            </button>
          </div>
          <div className="mt-3 space-y-2.5">
            {datasets.map((ds) => (
              <div key={ds.dataset_key} className="rounded-xl border border-zinc-100 p-3 text-xs dark:border-zinc-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-zinc-800 dark:text-zinc-200">{ds.dataset_name}</span>
                  <div className="flex items-center gap-1.5">
                    <Badge variant={ds.status === 'ingested' ? 'emerald' : 'amber'}>
                      {ds.status} ({ds.records_loaded.toLocaleString()})
                    </Badge>
                    <Badge variant="outline">{ds.classification}</Badge>
                  </div>
                </div>
                <p className="mt-1 text-[11px] text-zinc-500 dark:text-zinc-400">{ds.notes}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
