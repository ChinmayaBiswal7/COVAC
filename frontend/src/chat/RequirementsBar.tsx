import React from 'react';
import { RotateCcw, SlidersHorizontal } from 'lucide-react';
import { Badge } from '@/components/ui/Primitives';
import { formatMoney } from '@/services/api';
import type { UserRequirements } from '@/types/covach';

interface RequirementsBarProps {
  requirements: UserRequirements;
  onReset: () => void;
}

export const RequirementsBar: React.FC<RequirementsBarProps> = ({ requirements, onReset }) => {
  const chips: string[] = [];
  if (requirements.active_tool) chips.push(`Mode: ${requirements.active_tool.replace(/_/g, ' ')}`);
  if (requirements.category) chips.push(`Type: ${requirements.category.toUpperCase()}`);
  if (requirements.age) chips.push(`Age: ${requirements.age}`);
  if (requirements.member_ages?.length) chips.push(`Members: ${requirements.member_ages.join(', ')} yrs`);
  if (requirements.covered_relationships?.length)
    chips.push(`Covering: ${requirements.covered_relationships.join(', ')}`);
  if (requirements.existing_coverage_amount)
    chips.push(`Existing: ${formatMoney(requirements.existing_coverage_amount)}`);
  if (requirements.annual_income) chips.push(`Income: ${formatMoney(requirements.annual_income)}/yr`);
  if (requirements.budget_annual) chips.push(`Budget: ${formatMoney(requirements.budget_annual)}/yr`);
  if (requirements.desired_coverage) chips.push(`Target cover: ${formatMoney(requirements.desired_coverage)}`);
  if (requirements.vehicle_type) chips.push(`Vehicle: ${requirements.vehicle_type}`);
  if (requirements.travel_destination) chips.push(`Trip: ${requirements.travel_destination}`);
  if (requirements.document_ids?.length) chips.push(`PDFs: ${requirements.document_ids.length}`);

  if (chips.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-1.5 border-b border-zinc-100 bg-zinc-50/70 px-4 py-2 dark:border-zinc-800/80 dark:bg-zinc-900/50">
      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-zinc-500 dark:text-zinc-400">
        <SlidersHorizontal className="h-3 w-3" />
        Understood:
      </span>
      {chips.map((c) => (
        <Badge key={c} variant="blue">
          {c}
        </Badge>
      ))}
      <button
        onClick={onReset}
        title="Reset extracted requirements"
        className="ml-auto inline-flex items-center gap-1 rounded-lg px-2 py-0.5 text-[11px] text-zinc-500 transition hover:bg-zinc-200/70 hover:text-zinc-800 dark:text-zinc-400 dark:hover:bg-zinc-800"
      >
        <RotateCcw className="h-3 w-3" />
        Clear
      </button>
    </div>
  );
};
