import React from 'react';
import { motion } from 'framer-motion';
import {
  Bookmark,
  Check,
  GitCompare,
  Info,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { Badge, cn } from '@/components/ui/Primitives';
import { formatMoney } from '@/services/api';
import type { InsurancePlan, RecommendedPlanCard } from '@/types/covach';

interface PlanCardProps {
  plan: InsurancePlan | RecommendedPlanCard;
  isSelectedForCompare: boolean;
  isSaved: boolean;
  onToggleCompare: (plan: InsurancePlan) => void;
  onViewDetails: (plan: InsurancePlan) => void;
  onToggleSave?: (plan: InsurancePlan) => void;
  compact?: boolean;
}

function isRecommended(p: InsurancePlan | RecommendedPlanCard): p is RecommendedPlanCard {
  return 'tier' in p;
}

export const PlanCard: React.FC<PlanCardProps> = ({
  plan,
  isSelectedForCompare,
  isSaved,
  onToggleCompare,
  onViewDetails,
  onToggleSave,
}) => {
  const rec = isRecommended(plan) ? plan : null;
  const tierVariant =
    rec?.tier === 'Best Match'
      ? 'blue'
      : rec?.tier === 'Budget Friendly'
      ? 'emerald'
      : 'indigo';

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className={cn(
        'flex w-[min(82vw,290px)] shrink-0 snap-start flex-col justify-between rounded-2xl border bg-white p-4 shadow-sm transition hover:shadow-md sm:w-auto dark:bg-zinc-900',
        isSelectedForCompare
          ? 'border-blue-500 ring-1 ring-blue-500/30 dark:border-blue-500'
          : 'border-zinc-200/90 dark:border-zinc-800'
      )}
    >
      <div>
        {/* Top badges */}
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            {rec && (
              <Badge variant={tierVariant}>
                <Sparkles className="h-3 w-3" />
                {rec.tier}
              </Badge>
            )}
            <Badge variant={plan.is_demo ? 'amber' : 'outline'}>
              {plan.is_demo ? 'DEMO DATA' : 'KAGGLE REF'}
            </Badge>
          </div>
          {onToggleSave && (
            <button
              onClick={() => onToggleSave(plan)}
              title={isSaved ? 'Saved' : 'Save plan'}
              className={cn(
                'rounded-lg p-1.5 transition',
                isSaved
                  ? 'bg-blue-50 text-blue-600 dark:bg-blue-950/60 dark:text-blue-400'
                  : 'text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200'
              )}
            >
              <Bookmark className={cn('h-3.5 w-3.5', isSaved && 'fill-current')} />
            </button>
          )}
        </div>

        {/* Provider & Plan Title */}
        <p className="text-[11px] font-medium uppercase tracking-wider text-zinc-500 dark:text-zinc-400">
          {plan.provider}
        </p>
        <h4 className="mt-0.5 text-[15px] font-semibold leading-snug text-zinc-900 dark:text-zinc-100">
          {plan.plan_name}
        </h4>

        {/* Key Financials */}
        <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl bg-zinc-50 p-2.5 dark:bg-zinc-950/60">
          <div>
            <span className="block text-[10px] font-medium text-zinc-500 dark:text-zinc-400">
              {plan.is_demo ? 'Est. Premium' : 'Listed Premium'}
            </span>
            <span className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              {plan.premium !== null ? `${formatMoney(plan.premium, plan.currency)}/yr` : 'Not in dataset'}
            </span>
          </div>
          <div>
            <span className="block text-[10px] font-medium text-zinc-500 dark:text-zinc-400">
              {plan.data_classification === 'kaggle_reference' ? 'MOOP Limit' : 'Coverage'}
            </span>
            <span className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              {formatMoney(plan.coverage, plan.currency)}
            </span>
          </div>
        </div>

        {/* Duration & Deductible */}
        <div className="mt-2.5 flex items-center justify-between text-xs text-zinc-600 dark:text-zinc-400">
          <span>Duration: {plan.policy_duration}</span>
          <span>
            Deductible:{' '}
            <strong className="font-medium text-zinc-800 dark:text-zinc-200">
              {plan.deductible === null ? 'Not in dataset' : formatMoney(plan.deductible, plan.currency)}
            </strong>
          </span>
        </div>

        {/* Match Explanation */}
        {rec && (
          <div className="mt-2.5 rounded-xl bg-blue-50/60 px-2.5 py-2 text-xs leading-relaxed text-zinc-700 dark:bg-blue-950/25 dark:text-zinc-300">
            <p>{rec.match_explanation}</p>
            {rec.score_breakdown && (
              <p className="mt-1 text-[10px] text-zinc-500 dark:text-zinc-400">
                Score basis: {Object.entries(rec.score_breakdown)
                  .filter(([k]) => k !== 'total')
                  .map(([k, v]) => `${k.replace(/_/g, ' ')} ${v >= 0 ? `+${v}` : v}`)
                  .join(' · ')}
              </p>
            )}
          </div>
        )}

        {/* Main Benefits */}
        <div className="mt-3">
          <p className="text-[11px] font-medium text-zinc-500 dark:text-zinc-400">Main benefits</p>
          <ul className="mt-1 space-y-1">
            {plan.benefits.slice(0, 2).map((b, i) => (
              <li key={i} className="flex items-start gap-1.5 text-xs text-zinc-700 dark:text-zinc-300">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                <span className="line-clamp-2">{b}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Key Exclusion */}
        {plan.exclusions.length > 0 && (
          <div className="mt-2.5">
            <p className="text-[11px] font-medium text-zinc-500 dark:text-zinc-400">Key exclusion</p>
            <div className="mt-1 flex items-start gap-1.5 text-xs text-zinc-500 dark:text-zinc-400">
              <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500" />
              <span className="line-clamp-2">{plan.exclusions[0]}</span>
            </div>
          </div>
        )}
      </div>

      {/* Footer source & actions */}
      <div className="mt-4 border-t border-zinc-100 pt-3 dark:border-zinc-800">
        <p className="mb-2.5 truncate text-[10px] text-zinc-400 dark:text-zinc-500">
          Source: {plan.source}
        </p>
        <div className="flex items-center gap-2">
          <button
            onClick={() => onViewDetails(plan)}
            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-zinc-200 px-2.5 py-1.5 text-xs font-medium text-zinc-700 transition hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            <Info className="h-3.5 w-3.5" />
            View Details
          </button>
          <button
            onClick={() => onToggleCompare(plan)}
            className={cn(
              'inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl px-2.5 py-1.5 text-xs font-medium transition',
              isSelectedForCompare
                ? 'bg-blue-600 text-white hover:bg-blue-700'
                : 'bg-zinc-900 text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-white'
            )}
          >
            {isSelectedForCompare ? (
              <>
                <Check className="h-3.5 w-3.5" />
                Added
              </>
            ) : (
              <>
                <GitCompare className="h-3.5 w-3.5" />
                Add to Compare
              </>
            )}
          </button>
        </div>
      </div>
    </motion.div>
  );
};
