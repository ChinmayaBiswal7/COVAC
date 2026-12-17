import React, { useEffect, useState } from 'react';
import { Bookmark, FileText, GitCompare, MessageSquare, Trash2 } from 'lucide-react';
import { Badge } from '@/components/ui/Primitives';
import { api, formatMoney } from '@/services/api';
import type {
  ConversationSummary,
  InsurancePlan,
  PolicyDocument,
  SavedComparison,
  SavedPlan,
} from '@/types/covach';

interface SavedDashboardPageProps {
  conversations: ConversationSummary[];
  onOpenConversation: (id: string) => void;
  onLoadComparison: (planIds: string[]) => void;
  onViewDetails: (plan: InsurancePlan) => void;
  refreshSignal: number;
}

export const SavedDashboardPage: React.FC<SavedDashboardPageProps> = ({
  conversations,
  onOpenConversation,
  onLoadComparison,
  onViewDetails,
  refreshSignal,
}) => {
  const [savedPlans, setSavedPlans] = useState<SavedPlan[]>([]);
  const [savedComparisons, setSavedComparisons] = useState<SavedComparison[]>([]);
  const [docs, setDocs] = useState<PolicyDocument[]>([]);

  const loadAll = async () => {
    const [sp, sc, d] = await Promise.all([
      api.listSavedPlans(),
      api.listSavedComparisons(),
      api.listDocuments(),
    ]);
    setSavedPlans(sp);
    setSavedComparisons(sc);
    setDocs(d);
  };

  useEffect(() => {
    loadAll();
  }, [refreshSignal]);

  const handleRemoveSavedPlan = async (planId: string) => {
    await api.removeSavedPlan(planId);
    loadAll();
  };

  const handleDeleteComparison = async (id: string) => {
    await api.deleteSavedComparison(id);
    loadAll();
  };

  const handleDeleteDoc = async (id: string) => {
    await api.deleteDocument(id);
    loadAll();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-6 sm:px-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-100">
          Saved Plans, Comparisons &amp; Policy Documents
        </h1>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          Revisit bookmarked plans, saved side-by-side comparisons, uploaded policy PDFs, and recent conversations.
        </p>
      </div>

      {/* Saved Comparisons */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <GitCompare className="h-4 w-4 text-blue-600" />
          <h2 className="text-sm font-semibold">Saved Comparisons ({savedComparisons.length})</h2>
        </div>
        {savedComparisons.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-zinc-200 p-5 text-xs text-zinc-500 dark:border-zinc-800">
            No saved comparisons yet. Select plans in chat or Compare Plans and click &ldquo;Save Comparison&rdquo;.
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {savedComparisons.map((cmp) => (
              <div
                key={cmp.id}
                className="flex flex-col justify-between rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-sm font-semibold">{cmp.title}</h3>
                    <button
                      onClick={() => handleDeleteComparison(cmp.id)}
                      className="rounded p-1 text-zinc-400 hover:text-red-500"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {cmp.plans.map((p) => (
                      <Badge key={p.plan_id} variant="outline">
                        {p.plan_name}
                      </Badge>
                    ))}
                  </div>
                </div>
                <button
                  onClick={() => onLoadComparison(cmp.plans.map((p) => p.plan_id))}
                  className="mt-4 w-full rounded-xl bg-zinc-900 py-1.5 text-xs font-medium text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900"
                >
                  Open Side-by-Side Table
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Saved Plans */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <Bookmark className="h-4 w-4 text-blue-600" />
          <h2 className="text-sm font-semibold">Saved Plans ({savedPlans.length})</h2>
        </div>
        {savedPlans.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-zinc-200 p-5 text-xs text-zinc-500 dark:border-zinc-800">
            No saved plans yet. Click the bookmark icon on any plan card.
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {savedPlans.map((sp) => (
              <div
                key={sp.id}
                className="rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <Badge variant={sp.plan.is_demo ? 'amber' : 'outline'}>
                      {sp.plan.is_demo ? 'DEMO DATA' : 'KAGGLE REF'}
                    </Badge>
                    <h3 className="mt-2 text-sm font-semibold">{sp.plan.plan_name}</h3>
                    <p className="text-xs text-zinc-500">{sp.plan.provider}</p>
                  </div>
                  <button
                    onClick={() => handleRemoveSavedPlan(sp.plan.plan_id)}
                    className="rounded p-1 text-zinc-400 hover:text-red-500"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
                <p className="mt-3 text-xs text-zinc-600 dark:text-zinc-300">
                  {formatMoney(sp.plan.premium, sp.plan.currency)}/yr • Cover:{' '}
                  {formatMoney(sp.plan.coverage, sp.plan.currency)}
                </p>
                <button
                  onClick={() => onViewDetails(sp.plan)}
                  className="mt-3 text-xs font-medium text-blue-600 hover:underline"
                >
                  View details
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Uploaded Policy PDFs */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-blue-600" />
          <h2 className="text-sm font-semibold">Uploaded Policy PDFs ({docs.length})</h2>
        </div>
        {docs.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-zinc-200 p-5 text-xs text-zinc-500 dark:border-zinc-800">
            No policy PDFs uploaded yet. Use the paperclip icon in chat to upload and analyze a policy PDF.
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {docs.map((doc) => (
              <div
                key={doc.id}
                className="rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="text-sm font-semibold">{doc.filename}</h3>
                    <p className="text-xs text-zinc-500">{doc.page_count} page(s)</p>
                  </div>
                  <button
                    onClick={() => handleDeleteDoc(doc.id)}
                    className="rounded p-1 text-zinc-400 hover:text-red-500"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
                {doc.summary?.waiting_period_mentions?.length ? (
                  <p className="mt-2 line-clamp-2 text-xs text-zinc-600 dark:text-zinc-400">
                    Waiting period mention: {doc.summary.waiting_period_mentions[0]}
                  </p>
                ) : null}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Recent Conversations */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-4 w-4 text-blue-600" />
          <h2 className="text-sm font-semibold">Recent Conversations ({conversations.length})</h2>
        </div>
        <div className="grid gap-2.5 sm:grid-cols-2">
          {conversations.slice(0, 6).map((c) => (
            <button
              key={c.id}
              onClick={() => onOpenConversation(c.id)}
              className="flex items-center justify-between rounded-2xl border border-zinc-200 bg-white px-4 py-3 text-left transition hover:border-blue-400 dark:border-zinc-800 dark:bg-zinc-900"
            >
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-zinc-800 dark:text-zinc-200">{c.title}</p>
                <p className="mt-0.5 text-[11px] text-zinc-400">{c.message_count} messages</p>
              </div>
              {c.active_category && <Badge variant="blue">{c.active_category}</Badge>}
            </button>
          ))}
        </div>
      </section>
    </div>
  );
};
