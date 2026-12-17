import React from 'react';
import { CheckCircle2, Eye, Scale, ShieldCheck } from 'lucide-react';
import { Badge } from '@/components/ui/Primitives';
import { BRAND_BASE } from '@/services/api';

export const BusinessModelView: React.FC<{ onAskInChat: (prompt: string) => void }> = ({
  onAskInChat,
}) => {
  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-8 sm:px-6">
      <div>
        <Badge variant="blue" className="mb-2">
          Proposed Business Model (Prototype Concept)
        </Badge>
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
          Transparent Pricing &amp; the Covach Vision
        </h1>
        <blockquote className="mt-3 rounded-2xl border-l-4 border-blue-600 bg-blue-50/70 px-4 py-3 text-sm font-medium text-zinc-800 dark:bg-blue-950/30 dark:text-zinc-200">
          &ldquo;At Covach, we believe you should understand what you&apos;re paying for and what you&apos;re getting.&rdquo;
        </blockquote>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <Eye className="h-5 w-5 text-blue-600" />
          <h3 className="mt-3 text-sm font-semibold">No Commission-Driven Rankings</h3>
          <p className="mt-1.5 text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">
            Traditional portals may prioritize plans that pay higher sales commissions. Covach scores plans strictly on suitability for your requirements, coverage adequacy, deductibles, and exclusions.
          </p>
        </div>

        <div className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <Scale className="h-5 w-5 text-blue-600" />
          <h3 className="mt-3 text-sm font-semibold">Proposed 10% Value-Aligned Fee</h3>
          <p className="mt-1.5 text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">
            Where legally permitted and contractually defined, Covach proposes a 10% fee strictly on additional measurable value created — computed only when a valid comparable baseline and verified product data exist.
          </p>
        </div>
      </div>

      <div className="rounded-2xl border border-zinc-200 bg-zinc-50/70 p-5 dark:border-zinc-800 dark:bg-zinc-900/60">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-emerald-600" />
          <h3 className="text-sm font-semibold">Prototype Safety &amp; Accuracy Commitments</h3>
        </div>
        <ul className="mt-3 space-y-2 text-xs text-zinc-600 dark:text-zinc-400">
          <li className="flex items-start gap-2">
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
            <span>
              <strong>Educational prototype only:</strong> Covach is not an operational insurer, licensed broker, or legally approved advisory service.
            </span>
          </li>
          <li className="flex items-start gap-2">
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
            <span>
              <strong>No fabricated savings or guaranteed returns:</strong> We never invent savings or claim guaranteed returns.
            </span>
          </li>
          <li className="flex items-start gap-2">
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
            <span>
              <strong>Strict data source separation:</strong> Synthetic Indian DEMO DATA, Kaggle US reference datasets, and verified insurer products are always labeled separately.
            </span>
          </li>
        </ul>
      </div>

      <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">COVACH Brand System &amp; Visuals (Figma &amp; Canva)</h3>
          <Badge variant="outline">Official App Assets</Badge>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="overflow-hidden rounded-xl border border-zinc-200 dark:border-zinc-800">
            <img
              src={`${BRAND_BASE}/brand/covach-figma-brand-sheet.png`}
              alt="COVACH Figma Brand Identity Sheet"
              className="aspect-video w-full bg-slate-50 object-contain"
            />
            <p className="px-3 py-2 text-[11px] text-zinc-500 dark:text-zinc-400">
              Figma Brand Logo Lockups &amp; Color Palette
            </p>
          </div>
          <div className="overflow-hidden rounded-xl border border-zinc-200 dark:border-zinc-800">
            <img
              src={`${BRAND_BASE}/brand/covach-hero-banner.png`}
              alt="COVACH Canva Showcase Banner"
              className="aspect-video w-full bg-[#061124] object-contain"
            />
            <p className="px-3 py-2 text-[11px] text-zinc-500 dark:text-zinc-400">
              Canva Product Explainer &amp; Hero Visual
            </p>
          </div>
        </div>
      </div>

      <div>
        <button
          onClick={() => onAskInChat('Explain how Covach ranks plans and its proposed 10% fee model.')}
          className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-blue-700"
        >
          Ask Covach AI about our model
        </button>
      </div>
    </div>
  );
};
