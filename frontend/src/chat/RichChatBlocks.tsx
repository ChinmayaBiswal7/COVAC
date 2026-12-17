import React, { useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowLeftRight,
  BadgeCheck,
  Calculator,
  CalendarClock,
  Check,
  CheckCircle2,
  CheckSquare,
  ChevronDown,
  ChevronUp,
  Copy,
  ExternalLink,
  FileText,
  HelpCircle,
  Layers,
  Loader2,
  Scale,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  TrendingUp,
  Upload,
  Users,
} from 'lucide-react';
import { Badge, cn } from '@/components/ui/Primitives';
import { formatMoney } from '@/services/api';
import type {
  ClaimAssistResponse,
  ExtractedPolicyOverview,
  FinancialTermCard,
  HealthCheckResponse,
  PolicyDiffResponse,
  RedFlagResponse,
  RichBlock,
  WhatIfSimulateResponse,
} from '@/types/covach';

interface RichChatBlocksProps {
  blocks: RichBlock[];
  onUploadFiles: (files: File[]) => Promise<void>;
  onSendQuickMessage: (text: string) => void;
  uploading?: boolean;
}

export const RichChatBlocks: React.FC<RichChatBlocksProps> = ({
  blocks,
  onUploadFiles,
  onSendQuickMessage,
  uploading = false,
}) => {
  if (!blocks || blocks.length === 0) return null;

  return (
    <div className="space-y-3 pt-1">
      {blocks.map((block, idx) => {
        if (block.type === 'upload_prompt') {
          return (
            <InlineUploadCard
              key={idx}
              label={block.label || 'Upload insurance policy PDF'}
              multiple={Boolean(block.multiple)}
              uploading={uploading}
              onUpload={onUploadFiles}
            />
          );
        }
        if (block.type === 'health_report' && block.data) {
          return <InlineHealthReport key={idx} report={block.data as HealthCheckResponse} />;
        }
        if (block.type === 'policy_diff' && block.data) {
          return <InlinePolicyDiff key={idx} diff={block.data as PolicyDiffResponse} />;
        }
        if (block.type === 'policy_overview' && block.data) {
          return <InlinePolicyOverview key={idx} overview={block.data as ExtractedPolicyOverview} />;
        }
        if (block.type === 'claim_guide' && block.data) {
          return <InlineClaimGuide key={idx} guide={block.data as ClaimAssistResponse} />;
        }
        if (block.type === 'red_flags' && block.data) {
          return <InlineRedFlags key={idx} scan={block.data as RedFlagResponse} />;
        }
        if (block.type === 'what_if_simulator' && block.data) {
          return (
            <InlineSimulatorControls
              key={idx}
              sim={block.data as WhatIfSimulateResponse}
              onApply={onSendQuickMessage}
            />
          );
        }
        if (block.type === 'financial_term' && block.data) {
          return (
            <InlineFinancialTermCard
              key={idx}
              card={block.data as FinancialTermCard}
              onExplainTerm={(t) => onSendQuickMessage(`Explain ${t}`)}
            />
          );
        }
        if (block.type === 'financial_terms' && Array.isArray(block.data)) {
          return (
            <div key={idx} className="grid gap-2.5 sm:grid-cols-2">
              {(block.data as FinancialTermCard[]).map((c) => (
                <InlineFinancialTermCard
                  key={c.slug}
                  card={c}
                  onExplainTerm={(t) => onSendQuickMessage(`Explain ${t}`)}
                />
              ))}
            </div>
          );
        }
        if (block.type === 'financial_comparison' && block.data) {
          return <InlineFinancialComparison key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'value_created' && block.data) {
          return <InlineValueCreated key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'verified_discovery' && block.data) {
          return <InlineVerifiedDiscovery key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'family_intelligence' && block.data) {
          return <InlineFamilyIntelligence key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'risk_analysis' && block.data) {
          return <InlineRiskAnalysis key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'purchase_guide' && block.data) {
          return <InlinePurchaseGuide key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'post_purchase_vault' && block.data) {
          return <InlinePostPurchaseVault key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'renewal_intelligence' && block.data) {
          return <InlineRenewalIntelligence key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'grievance_assistant' && block.data) {
          return <InlineGrievanceAssistant key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'financial_scenario' && block.data) {
          return <InlineFinancialScenario key={idx} data={block.data as Record<string, any>} />;
        }
        if (block.type === 'profile_portfolio' && block.data) {
          return <InlineProfilePortfolio key={idx} data={block.data as Record<string, any>} />;
        }
        return null;
      })}
    </div>
  );
};

const InlineUploadCard: React.FC<{
  label: string;
  multiple: boolean;
  uploading: boolean;
  onUpload: (files: File[]) => Promise<void>;
}> = ({ label, multiple, uploading, onUpload }) => {
  const inputRef = useRef<HTMLInputElement>(null);
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-dashed border-blue-300 bg-blue-50/40 px-4 py-3 dark:border-blue-800/70 dark:bg-blue-950/20">
      <div className="flex items-center gap-2.5 text-xs text-zinc-700 dark:text-zinc-300">
        <FileText className="h-4 w-4 text-blue-600" />
        <span>{label} (.pdf, .png, .jpg, .webp, .txt)</span>
      </div>
      <div>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md,application/pdf,image/png,image/jpeg,image/webp,text/plain"
          multiple={multiple}
          className="hidden"
          onChange={async (e) => {
            const files = Array.from(e.target.files || []);
            e.target.value = '';
            if (files.length) await onUpload(files);
          }}
        />
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
          className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-1.5 text-xs font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
        >
          {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
          {uploading ? 'Uploading...' : multiple ? 'Choose File(s)' : 'Upload File'}
        </button>
      </div>
    </div>
  );
};

const InlineHealthReport: React.FC<{ report: HealthCheckResponse }> = ({ report }) => {
  return (
    <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-1.5 text-sm font-semibold">
          <Activity className="h-4 w-4 text-blue-600" />
          Insurance Health Check Report
        </span>
        <Badge variant="outline">Educational Review</Badge>
      </div>

      {report.uncertainty_note && (
        <div className="flex items-start gap-2 rounded-xl bg-amber-50/70 px-3 py-2 text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>{report.uncertainty_note}</span>
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
          <p className="mb-1.5 font-semibold text-zinc-700 dark:text-zinc-200">Potential Gaps &amp; Reviews</p>
          <ul className="space-y-1.5">
            {report.potential_gaps.map((g, i) => (
              <li key={i} className="text-zinc-600 dark:text-zinc-400">
                <strong className="text-zinc-800 dark:text-zinc-200">{g.title}:</strong> {g.reason}
              </li>
            ))}
          </ul>
        </div>

        <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
          <p className="mb-1.5 flex items-center gap-1 font-semibold text-zinc-700 dark:text-zinc-200">
            <Layers className="h-3.5 w-3.5 text-blue-600" />
            Overlapping Benefits
          </p>
          {report.overlapping_benefits.length === 0 ? (
            <p className="text-zinc-500">No overlapping policy categories detected across uploaded PDFs.</p>
          ) : (
            <ul className="space-y-1.5">
              {report.overlapping_benefits.map((ov, i) => (
                <li key={i} className="text-zinc-600 dark:text-zinc-400">
                  <strong className="text-zinc-800 dark:text-zinc-200">{ov.title}:</strong> {ov.reason}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div>
        <p className="mb-1.5 font-semibold text-zinc-700 dark:text-zinc-200">Suggested Next Steps</p>
        <ul className="space-y-1">
          {report.suggested_next_steps.map((s, i) => (
            <li key={i} className="flex items-start gap-1.5 text-zinc-600 dark:text-zinc-300">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
              <span>{s}</span>
            </li>
          ))}
        </ul>
      </div>
      <p className="text-[11px] text-zinc-400">{report.disclaimer}</p>
    </div>
  );
};

const InlinePolicyDiff: React.FC<{ diff: PolicyDiffResponse }> = ({ diff }) => {
  return (
    <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-center gap-1.5 text-sm font-semibold">
        <ArrowLeftRight className="h-4 w-4 text-blue-600" />
        Policy Comparison: {diff.policy_a_name} vs {diff.policy_b_name}
      </div>

      <div className="grid gap-2.5 sm:grid-cols-3">
        <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
          <p className="mb-1 font-semibold text-blue-600">Only in {diff.policy_a_name}</p>
          {diff.only_in_a.length === 0 ? (
            <p className="text-zinc-500">None exclusively</p>
          ) : (
            diff.only_in_a.slice(0, 3).map((x, i) => <p key={i} className="text-zinc-600 dark:text-zinc-300">• {x}</p>)
          )}
        </div>
        <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
          <p className="mb-1 font-semibold text-emerald-600">Only in {diff.policy_b_name}</p>
          {diff.only_in_b.length === 0 ? (
            <p className="text-zinc-500">None exclusively</p>
          ) : (
            diff.only_in_b.slice(0, 3).map((x, i) => <p key={i} className="text-zinc-600 dark:text-zinc-300">• {x}</p>)
          )}
        </div>
        <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
          <p className="mb-1 font-semibold">Favorable vs. Restrictive</p>
          {diff.favorable_vs_restrictive.slice(0, 3).map((x, i) => (
            <p key={i} className="text-zinc-600 dark:text-zinc-300">• {x}</p>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-zinc-200 dark:border-zinc-800">
        <table className="w-full min-w-[560px] border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-950">
              <th className="px-3 py-2 font-semibold text-zinc-500">Factor</th>
              <th className="px-3 py-2 font-semibold">{diff.policy_a_name}</th>
              <th className="px-3 py-2 font-semibold">{diff.policy_b_name}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
            {diff.rows.map((r) => (
              <tr key={r.dimension} className="align-top">
                <td className="px-3 py-2">
                  <span className="font-medium text-zinc-900 dark:text-zinc-100">{r.dimension}</span>
                  <span className="mt-0.5 block text-[10px] text-blue-600 dark:text-blue-400">{r.assessment}</span>
                </td>
                <td className="px-3 py-2 text-zinc-600 dark:text-zinc-300">
                  {r.policy_a_value}{' '}
                  <Badge variant="outline" className="ml-1">
                    {r.policy_a_ref}
                  </Badge>
                </td>
                <td className="px-3 py-2 text-zinc-600 dark:text-zinc-300">
                  {r.policy_b_value}{' '}
                  <Badge variant="outline" className="ml-1">
                    {r.policy_b_ref}
                  </Badge>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-[11px] text-zinc-400">{diff.disclaimer}</p>
    </div>
  );
};

const InlinePolicyOverview: React.FC<{ overview: ExtractedPolicyOverview }> = ({ overview }) => {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="space-y-2.5 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-center justify-between gap-2">
        <span className="font-semibold text-sm">{overview.filename}</span>
        <div className="flex items-center gap-1.5">
          <Badge variant="blue">{overview.detected_category}</Badge>
          <Badge variant="outline">{overview.page_count}p</Badge>
        </div>
      </div>

      <div className="grid gap-2 sm:grid-cols-2">
        <p><strong className="text-zinc-500">Coverage:</strong> {overview.sum_insured_text}</p>
        <p><strong className="text-zinc-500">Premium:</strong> {overview.premium_text}</p>
        <p><strong className="text-zinc-500">Deductible / Co-pay:</strong> {overview.deductible_text}</p>
        <p><strong className="text-zinc-500">Waiting Period:</strong> {overview.waiting_period_text}</p>
      </div>

      {overview.exclusions_snippets.length > 0 && (
        <div>
          <button
            type="button"
            onClick={() => setExpanded((p) => !p)}
            className="inline-flex items-center gap-1 text-[11px] font-medium text-blue-600 hover:underline"
          >
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            {expanded ? 'Hide extracted exclusions' : `Show extracted exclusions (${overview.exclusions_snippets.length})`}
          </button>
          {expanded && (
            <ul className="mt-2 space-y-1 text-zinc-600 dark:text-zinc-300">
              {overview.exclusions_snippets.map((ex, i) => (
                <li key={i} className="rounded-lg bg-zinc-50 px-2.5 py-1.5 dark:bg-zinc-950/60">
                  {ex}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
};

const InlineClaimGuide: React.FC<{ guide: ClaimAssistResponse }> = ({ guide }) => {
  return (
    <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <p className="mb-1.5 flex items-center gap-1.5 font-semibold">
            <CheckSquare className="h-3.5 w-3.5 text-emerald-600" />
            Required Documents Checklist
          </p>
          <ul className="space-y-1.5">
            {guide.required_documents_checklist.map((item, i) => (
              <li key={i} className="rounded-lg bg-zinc-50 p-2 dark:bg-zinc-950/60">
                <p className="font-medium">{item.item}</p>
                <p className="text-[10px] text-zinc-500">{item.source}</p>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <p className="mb-1.5 font-semibold">Next Steps</p>
          <ol className="list-decimal space-y-1.5 pl-4 text-zinc-600 dark:text-zinc-300">
            {guide.claim_steps.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ol>
        </div>
      </div>

      {guide.extracted_policy_clauses.length > 0 && (
        <div className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
          <p className="mb-1 font-semibold">Relevant Policy Excerpts</p>
          {guide.extracted_policy_clauses.slice(0, 2).map((c, i) => (
            <p key={i} className="mt-1 text-zinc-600 dark:text-zinc-400">
              {c}
            </p>
          ))}
        </div>
      )}

      <p className="text-[11px] text-amber-700 dark:text-amber-300">{guide.uncertainty_or_limits}</p>
    </div>
  );
};

const InlineRedFlags: React.FC<{ scan: RedFlagResponse }> = ({ scan }) => {
  return (
    <div className="space-y-2.5">
      {scan.flags.map((f, i) => (
        <div
          key={i}
          className="space-y-2 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900"
        >
          <div className="flex flex-wrap items-center gap-2">
            <ShieldAlert className="h-3.5 w-3.5 text-amber-500" />
            <Badge variant={f.attention_level === 'restrictive' ? 'amber' : 'blue'}>{f.category}</Badge>
            <Badge variant="outline">{f.page_reference}</Badge>
          </div>
          <div>
            <p className="text-[10px] font-semibold uppercase text-zinc-400">Original Policy Wording</p>
            <blockquote className="mt-0.5 rounded-lg border-l-2 border-amber-500 bg-zinc-50 px-3 py-2 italic text-zinc-700 dark:bg-zinc-950/70 dark:text-zinc-300">
              &ldquo;{f.original_wording}&rdquo;
            </blockquote>
          </div>
          <p><strong>Simple explanation:</strong> {f.simple_explanation}</p>
          <p><strong>Why it matters:</strong> {f.why_it_matters}</p>
          <div className="rounded-xl bg-blue-50/50 p-2.5 dark:bg-blue-950/20">
            <p className="mb-1 flex items-center gap-1 font-semibold text-blue-700 dark:text-blue-300">
              <HelpCircle className="h-3 w-3" />
              Questions to ask insurer
            </p>
            {f.questions_for_insurer.map((q, qi) => (
              <p key={qi} className="text-zinc-600 dark:text-zinc-300">• {q}</p>
            ))}
          </div>
        </div>
      ))}
      <p className="text-[11px] text-zinc-400">{scan.disclaimer}</p>
    </div>
  );
};

const InlineSimulatorControls: React.FC<{
  sim: WhatIfSimulateResponse;
  onApply: (text: string) => void;
}> = ({ sim, onApply }) => {
  const [budget, setBudget] = useState(sim.annual_budget_inr);
  const [coverage, setCoverage] = useState(sim.desired_coverage);
  const [scope, setScope] = useState<'individual' | 'family'>(
    sim.coverage_scope === 'individual' ? 'individual' : 'family'
  );

  return (
    <div className="space-y-3 rounded-2xl border border-blue-200/80 bg-blue-50/40 p-4 text-xs dark:border-blue-900/50 dark:bg-blue-950/20">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-1.5 font-semibold">
          <Sliders className="h-3.5 w-3.5 text-blue-600" />
          What-If Simulator Controls
        </span>
        <Badge variant="amber">DEMO DATA + Illustrative Math</Badge>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <label className="block text-[11px] text-zinc-500">
            Annual Budget: <strong className="text-zinc-900 dark:text-zinc-100">{formatMoney(budget)}/yr</strong>
          </label>
          <input
            type="range"
            min={5000}
            max={40000}
            step={1000}
            value={Math.min(40000, Math.max(5000, budget))}
            onChange={(e) => setBudget(Number(e.target.value))}
            className="mt-1 w-full accent-blue-600"
          />
        </div>
        <div>
          <label className="block text-[11px] text-zinc-500">
            Desired Cover: <strong className="text-zinc-900 dark:text-zinc-100">{formatMoney(coverage)}</strong>
          </label>
          <input
            type="range"
            min={500000}
            max={2500000}
            step={100000}
            value={Math.min(2500000, Math.max(500000, coverage))}
            onChange={(e) => setCoverage(Number(e.target.value))}
            className="mt-1 w-full accent-blue-600"
          />
        </div>
        <div className="flex items-end justify-between gap-2">
          <div className="inline-flex rounded-lg border border-zinc-200 bg-white p-0.5 dark:border-zinc-700 dark:bg-zinc-900">
            {(['individual', 'family'] as const).map((sc) => (
              <button
                key={sc}
                type="button"
                onClick={() => setScope(sc)}
                className={cn(
                  'rounded-md px-2.5 py-1 capitalize',
                  scope === sc ? 'bg-blue-600 text-white' : 'text-zinc-500'
                )}
              >
                {sc}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() =>
              onApply(
                `What if my budget is ₹${budget.toLocaleString('en-IN')} per year for ${formatMoney(coverage)} ${scope} coverage?`
              )
            }
            className="rounded-xl bg-blue-600 px-3 py-1.5 font-medium text-white hover:bg-blue-700"
          >
            Simulate
          </button>
        </div>
      </div>

      <ul className="space-y-0.5 text-[11px] text-zinc-600 dark:text-zinc-300">
        {sim.illustrative_impact_notes.map((n, i) => (
          <li key={i}>• {n}</li>
        ))}
      </ul>
    </div>
  );
};

const InlineFinancialTermCard: React.FC<{
  card: FinancialTermCard;
  onExplainTerm: (term: string) => void;
}> = ({ card, onExplainTerm }) => {
  return (
    <div className="space-y-2.5 rounded-2xl border border-zinc-200/90 bg-zinc-50/70 p-3.5 text-xs dark:border-zinc-800 dark:bg-zinc-900/70">
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant="blue">{card.domain.replace(/_/g, ' ')}</Badge>
          <Badge variant="outline">{card.difficulty}</Badge>
          {card.regulatory_authority && <Badge variant="emerald">{card.regulatory_authority}</Badge>}
        </div>
        <span className="text-[10px] text-zinc-400">Verified {card.last_verified}</span>
      </div>

      {card.formula && (
        <div className="rounded-xl border border-zinc-200 bg-white px-3 py-2 font-mono text-[11px] text-zinc-800 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-200">
          {card.formula}
        </div>
      )}

      {card.common_misconceptions?.length > 0 && (
        <p className="text-[11px] text-amber-800 dark:text-amber-300">
          <strong>Common misconception:</strong> {card.common_misconceptions[0]}
        </p>
      )}

      {card.related_terms?.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
          <span className="text-[11px] text-zinc-500">Related:</span>
          {card.related_terms.slice(0, 4).map((rt) => (
            <button
              key={rt}
              type="button"
              onClick={() => onExplainTerm(rt)}
              className="rounded-full border border-zinc-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-zinc-700 transition hover:border-blue-400 hover:text-blue-600 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
            >
              {rt}
            </button>
          ))}
        </div>
      )}

      <p className="text-[10px] text-zinc-400">
        Source: {card.source_name || 'COVACH Reference'} • {card.jurisdiction} ({card.applicable_period})
      </p>
    </div>
  );
};

/* eslint-disable @typescript-eslint/no-explicit-any */

const InlineFinancialComparison: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  const rows: { dimension: string; a: string; b: string }[] = data.rows || [];
  return (
    <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-1.5 text-sm font-semibold">
          <TrendingUp className="h-4 w-4 text-cyan-600" />
          Financial Outcome Comparison
        </span>
        <Badge variant="outline">
          {data.assumptions?.is_illustrative ? 'Illustrative Benchmark' : 'PDF Document Data'}
        </Badge>
      </div>

      <div className="overflow-x-auto rounded-xl border border-zinc-200 dark:border-zinc-800">
        <table className="w-full border-collapse text-left">
          <thead className="bg-zinc-50 text-[11px] font-semibold text-zinc-600 dark:bg-zinc-950 dark:text-zinc-300">
            <tr>
              <th className="px-3 py-2">Financial Dimension</th>
              <th className="px-3 py-2 text-blue-600">{data.option_a_label}</th>
              <th className="px-3 py-2 text-emerald-600">{data.option_b_label}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
            {rows.map((r, i) => (
              <tr key={i}>
                <td className="px-3 py-2 font-medium text-zinc-800 dark:text-zinc-200">{r.dimension}</td>
                <td className="px-3 py-2 text-zinc-600 dark:text-zinc-300">{r.a}</td>
                <td className="px-3 py-2 text-zinc-600 dark:text-zinc-300">{r.b}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {data.missing_information?.length > 0 && (
        <div className="rounded-xl bg-amber-50/70 px-3 py-2 text-[11px] text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
          <strong>Missing / To Verify:</strong> {data.missing_information.join(' ')}
        </div>
      )}
      <p className="text-[10px] text-zinc-400">{data.disclaimer}</p>
    </div>
  );
};

const InlineValueCreated: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  return (
    <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-1.5 text-sm font-semibold">
          <Calculator className="h-4 w-4 text-emerald-600" />
          Value Created Calculator
        </span>
        <Badge variant={data.comparable_verified ? 'emerald' : 'outline'}>
          {data.comparable_verified ? 'Comparable Baseline' : 'Parity Unverified'}
        </Badge>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
        <div className="rounded-xl bg-zinc-50 p-2.5 dark:bg-zinc-950/60">
          <p className="text-[10px] text-zinc-500">Baseline</p>
          <p className="mt-0.5 font-semibold">{formatMoney(data.baseline_inr)}</p>
        </div>
        <div className="rounded-xl bg-zinc-50 p-2.5 dark:bg-zinc-950/60">
          <p className="text-[10px] text-zinc-500">Alternative</p>
          <p className="mt-0.5 font-semibold">{formatMoney(data.alternative_inr)}</p>
        </div>
        <div className="rounded-xl bg-zinc-50 p-2.5 dark:bg-zinc-950/60">
          <p className="text-[10px] text-zinc-500">Verified Value</p>
          <p className="mt-0.5 font-semibold text-blue-600">{formatMoney(data.verified_additional_value_inr)}</p>
        </div>
        <div className="rounded-xl bg-amber-50/70 p-2.5 dark:bg-amber-950/30">
          <p className="text-[10px] text-amber-700 dark:text-amber-300">Proposed 10% Fee</p>
          <p className="mt-0.5 font-semibold">{formatMoney(data.proposed_fee_inr)}</p>
        </div>
        <div className="rounded-xl bg-emerald-50/70 p-2.5 dark:bg-emerald-950/30">
          <p className="text-[10px] text-emerald-700 dark:text-emerald-300">Net User Benefit</p>
          <p className="mt-0.5 font-semibold text-emerald-700 dark:text-emerald-300">
            {formatMoney(data.remaining_customer_benefit_inr)}
          </p>
        </div>
      </div>
      <p className="text-[11px] text-zinc-500">{data.disclosure}</p>
    </div>
  );
};

const InlineVerifiedDiscovery: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  const products: Record<string, any>[] = data.products || [];
  return (
    <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-1.5 text-sm font-semibold">
          <BadgeCheck className="h-4 w-4 text-blue-600" />
          {data.adapter_name}
        </span>
        <Badge variant="outline">
          {data.live_api_connected ? 'Live Feed Active' : 'Official Directory • Live Quote API Pending'}
        </Badge>
      </div>

      <div className="grid gap-2.5 sm:grid-cols-2">
        {products.map((p, i) => (
          <div key={i} className="space-y-1.5 rounded-xl border border-zinc-200 p-3 dark:border-zinc-800">
            <p className="font-semibold text-zinc-900 dark:text-zinc-100">{p.insurer_name}</p>
            <p className="text-[11px] text-zinc-600 dark:text-zinc-300">{p.product_name}</p>
            <p className="text-[11px] text-zinc-500">{p.premium_info}</p>
            <div className="flex flex-wrap gap-2 pt-1">
              <a
                href={p.brochure_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-[11px] font-medium text-blue-600 hover:underline"
              >
                Brochure <ExternalLink className="h-3 w-3" />
              </a>
              <a
                href={p.wording_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-[11px] font-medium text-blue-600 hover:underline"
              >
                Policy Wording <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </div>
        ))}
      </div>
      <p className="text-[10px] text-zinc-400">Checked: {data.verified_timestamp}</p>
    </div>
  );
};

const InlineFamilyIntelligence: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  const matrix: Record<string, any>[] = data.member_matrix || [];
  return (
    <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-1.5 text-sm font-semibold">
          <Users className="h-4 w-4 text-blue-600" />
          Family-Wide Coverage Matrix
        </span>
        {data.employer_dependency_warning && <Badge variant="outline">Employer Cover Alert</Badge>}
      </div>

      <div className="grid gap-2 sm:grid-cols-2">
        {matrix.map((m, i) => (
          <div key={i} className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
            <div className="flex items-center justify-between">
              <strong className="text-zinc-900 dark:text-zinc-100">{m.member}</strong>
              <span className="text-[11px] text-zinc-500">Age: {m.age}</span>
            </div>
            <p className="mt-1 text-[11px] text-blue-600">{m.structure}</p>
            <p className="mt-0.5 text-[11px] text-zinc-600 dark:text-zinc-400">{m.caveat}</p>
          </div>
        ))}
      </div>
      <p className="text-[11px] text-zinc-500">{data.coverage_interaction_note}</p>
    </div>
  );
};

const InlineRiskAnalysis: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  const findings: Record<string, any>[] = data.findings || [];
  return (
    <div className="space-y-2.5 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-1.5 text-sm font-semibold">
          <Scale className="h-4 w-4 text-rose-600" />
          Policy &amp; Financial Risk Analysis
        </span>
        <Badge variant="outline">{data.finding_count} finding(s)</Badge>
      </div>
      {findings.slice(0, 6).map((f, i) => (
        <div key={i} className="rounded-xl border border-zinc-200/80 p-3 dark:border-zinc-800">
          <div className="flex items-center justify-between gap-2">
            <strong className="text-zinc-900 dark:text-zinc-100">{f.dimension}</strong>
            <Badge variant={f.severity === 'high' ? 'outline' : 'blue'}>{f.severity}</Badge>
          </div>
          <p className="mt-1 text-zinc-700 dark:text-zinc-300">{f.issue}</p>
          <p className="mt-1 text-[11px] text-zinc-500">
            <strong>Evidence:</strong> {f.evidence}
          </p>
          <p className="mt-1 text-[11px] text-blue-600">
            <strong>Review:</strong> {f.review_action}
          </p>
        </div>
      ))}
    </div>
  );
};

const InlinePurchaseGuide: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  const portals: { insurer: string; url: string; wording_url: string }[] = data.verified_portals || [];
  return (
    <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-center gap-1.5 text-sm font-semibold">
        <ShieldCheck className="h-4 w-4 text-teal-600" />
        Purchase &amp; Proposal Onboarding Checklist
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        {(data.proposal_checklist || []).map((c: { item: string; why: string }, i: number) => (
          <div key={i} className="rounded-xl bg-zinc-50 p-2.5 dark:bg-zinc-950/60">
            <p className="font-semibold">{c.item}</p>
            <p className="mt-0.5 text-[11px] text-zinc-500">{c.why}</p>
          </div>
        ))}
      </div>
      {portals.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {portals.map((p, i) => (
            <a
              key={i}
              href={p.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-full border border-zinc-200 px-3 py-1 text-[11px] font-medium text-blue-600 hover:border-blue-400 dark:border-zinc-700"
            >
              {p.insurer} <ExternalLink className="h-3 w-3" />
            </a>
          ))}
        </div>
      )}
      <p className="text-[11px] text-zinc-500">{data.transaction_boundary}</p>
    </div>
  );
};

const InlinePostPurchaseVault: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  const policies: Record<string, any>[] = data.tracked_policies || [];
  return (
    <div className="space-y-2.5 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-1.5 text-sm font-semibold">
          <FileText className="h-4 w-4 text-blue-600" />
          Tracked Post-Purchase Policies
        </span>
        <Badge variant="outline">{policies.length} saved</Badge>
      </div>
      {policies.map((t, i) => (
        <div key={i} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-zinc-50 px-3 py-2 dark:bg-zinc-950/60">
          <div>
            <p className="font-semibold">{t.policy_name}</p>
            <p className="text-[11px] text-zinc-500">
              {t.category} • Coverage: {t.coverage}
            </p>
          </div>
          <div className="text-right text-[11px]">
            <p className="font-medium text-blue-600">Renewal: {t.renewal_date}</p>
            {t.reminder_requested && <span className="text-emerald-600">Reminder requested</span>}
          </div>
        </div>
      ))}
      <p className="text-[11px] text-zinc-500">{data.reminder_note}</p>
    </div>
  );
};

const InlineRenewalIntelligence: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  return (
    <div className="space-y-2.5 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-1.5 text-sm font-semibold">
          <CalendarClock className="h-4 w-4 text-orange-500" />
          Renewal &amp; Continuity Timeline
        </span>
        <Badge variant="outline">{data.category}</Badge>
      </div>
      <div className="rounded-xl bg-amber-50/70 px-3 py-2 text-[11px] text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
        <strong>Renewal / Expiry:</strong> {data.detected_expiry}
      </div>
      <ul className="space-y-1 text-zinc-600 dark:text-zinc-300">
        {(data.renewal_checklist || []).map((step: string, i: number) => (
          <li key={i}>{step}</li>
        ))}
      </ul>
      <p className="text-[10px] text-zinc-400">{data.lapse_warning}</p>
    </div>
  );
};

const InlineGrievanceAssistant: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  const [copied, setCopied] = useState(false);
  const channels: Record<string, string>[] = data.official_channels || [];
  return (
    <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-1.5 text-sm font-semibold">
          <ShieldAlert className="h-4 w-4 text-amber-500" />
          Grievance Escalation &amp; Complaint Draft
        </span>
        <Badge variant="outline">{data.situation}</Badge>
      </div>

      <div className="space-y-2">
        {channels.map((ch, i) => (
          <div key={i} className="rounded-xl bg-zinc-50 p-2.5 dark:bg-zinc-950/60">
            <div className="flex items-center justify-between gap-2">
              <strong className="text-zinc-900 dark:text-zinc-100">{ch.stage}</strong>
              <a
                href={ch.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-[11px] font-medium text-blue-600 hover:underline"
              >
                Official Portal <ExternalLink className="h-3 w-3" />
              </a>
            </div>
            <p className="mt-0.5 text-[11px] text-zinc-600 dark:text-zinc-300">{ch.details}</p>
          </div>
        ))}
      </div>

      {data.complaint_draft && (
        <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-3 dark:border-zinc-800 dark:bg-zinc-950">
          <div className="mb-1.5 flex items-center justify-between">
            <span className="font-semibold text-zinc-700 dark:text-zinc-200">Editable Grievance Draft</span>
            <button
              type="button"
              onClick={async () => {
                await navigator.clipboard.writeText(data.complaint_draft);
                setCopied(true);
                setTimeout(() => setCopied(false), 1800);
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-medium hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900"
            >
              {copied ? <Check className="h-3 w-3 text-emerald-600" /> : <Copy className="h-3 w-3" />}
              {copied ? 'Copied' : 'Copy Draft'}
            </button>
          </div>
          <pre className="whitespace-pre-wrap font-sans text-[11px] text-zinc-600 dark:text-zinc-300">
            {data.complaint_draft}
          </pre>
        </div>
      )}
      <p className="text-[10px] text-zinc-400">{data.outcome_disclosure}</p>
    </div>
  );
};

const InlineFinancialScenario: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  const outputs: { label: string; value: string }[] = data.outputs || [];
  return (
    <div className="space-y-2.5 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
      <div className="font-semibold text-zinc-900 dark:text-zinc-100">{data.scenario_type}</div>
      <div className="flex flex-wrap gap-1.5">
        {Object.entries(data.assumptions || {}).map(([k, v]) => (
          <Badge key={k} variant="outline">
            {k}: {String(v)}
          </Badge>
        ))}
      </div>
      <div className="space-y-1.5">
        {outputs.map((o, i) => (
          <div key={i} className="flex flex-wrap justify-between gap-2 rounded-xl bg-zinc-50 px-3 py-2 dark:bg-zinc-950/60">
            <span className="font-medium text-zinc-700 dark:text-zinc-300">{o.label}</span>
            <span className="font-semibold text-blue-600">{o.value}</span>
          </div>
        ))}
      </div>
      <p className="text-[10px] text-zinc-400">{data.note}</p>
    </div>
  );
};

const InlineProfilePortfolio: React.FC<{ data: Record<string, any> }> = ({ data }) => {
  const m = data.metrics || {};
  const pols: Record<string, any>[] = data.policies || [];
  const cur = m.currency || 'INR';
  return (
    <div className="space-y-3 rounded-2xl border border-blue-200/80 bg-blue-50/40 p-4 text-xs dark:border-blue-900/50 dark:bg-blue-950/20">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold text-zinc-900 dark:text-zinc-100">
          Your Saved Insurance Portfolio Snapshot
        </span>
        <Badge variant="blue">{m.total_active_policies ?? 0} Active Policies</Badge>
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <div className="rounded-xl bg-white p-2.5 dark:bg-zinc-900">
          <p className="text-[10px] text-zinc-400">Annualized Premium</p>
          <p className="font-semibold text-zinc-900 dark:text-zinc-100">
            {formatMoney(m.total_annual_premium ?? 0, cur)}/yr
          </p>
        </div>
        <div className="rounded-xl bg-white p-2.5 dark:bg-zinc-900">
          <p className="text-[10px] text-zinc-400">Health Cover (Indiv/Floater)</p>
          <p className="font-semibold text-zinc-900 dark:text-zinc-100">
            {formatMoney((m.health_individual_coverage ?? 0) + (m.health_floater_coverage ?? 0), cur)}
          </p>
        </div>
        <div className="rounded-xl bg-white p-2.5 dark:bg-zinc-900">
          <p className="text-[10px] text-zinc-400">Life Sum Assured</p>
          <p className="font-semibold text-zinc-900 dark:text-zinc-100">
            {formatMoney(m.total_life_coverage ?? 0, cur)}
          </p>
        </div>
        <div className="rounded-xl bg-white p-2.5 dark:bg-zinc-900">
          <p className="text-[10px] text-zinc-400">Upcoming Renewals (60d)</p>
          <p className="font-semibold text-zinc-900 dark:text-zinc-100">{m.upcoming_renewals_count ?? 0}</p>
        </div>
      </div>
      {pols.length > 0 && (
        <div className="space-y-1.5">
          {pols.slice(0, 4).map((p) => (
            <div
              key={p.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white px-3 py-2 dark:bg-zinc-900"
            >
              <div>
                <p className="font-medium text-zinc-900 dark:text-zinc-100">{p.policy_name}</p>
                <p className="text-[10px] text-zinc-500">
                  {p.insurer || 'Insurer N/A'} · {String(p.category || '').replace('_', ' ')} ·{' '}
                  {String(p.verification_source || '').replace(/_/g, ' ')}
                </p>
              </div>
              <div className="text-right">
                <p className="font-semibold text-blue-700 dark:text-blue-400">
                  {formatMoney(p.sum_insured, p.currency || cur)} cover
                </p>
                <p className="text-[10px] text-zinc-500">
                  {p.premium_amount !== null ? `${formatMoney(p.premium_amount, p.currency || cur)}/${p.payment_frequency}` : 'Premium N/A'}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
