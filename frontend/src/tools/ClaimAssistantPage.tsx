import React, { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  AlertTriangle,
  CheckSquare,
  FileText,
  LifeBuoy,
  Loader2,
  Send,
  Upload,
} from 'lucide-react';
import { Badge } from '@/components/ui/Primitives';
import { api } from '@/services/api';
import type { ClaimAssistResponse, PolicyDocument } from '@/types/covach';

interface ClaimAssistantPageProps {
  refreshSignal: number;
  onDocumentsChanged: () => void;
}

const SAMPLE_QUESTIONS = [
  'How do I claim my insurance?',
  'What documents do I need?',
  'What happens if my claim is rejected?',
  'Does my policy cover day-care or cataract procedures?',
];

export const ClaimAssistantPage: React.FC<ClaimAssistantPageProps> = ({
  refreshSignal,
  onDocumentsChanged,
}) => {
  const [docs, setDocs] = useState<PolicyDocument[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState<ClaimAssistResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.listDocuments().then((list) => {
      setDocs(list);
      if (list.length > 0 && selectedDocIds.length === 0) {
        setSelectedDocIds([list[0].id]);
      }
    }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshSignal]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setUploading(true);
    setError('');
    try {
      const uploaded = await api.uploadDocument(file);
      const list = await api.listDocuments();
      setDocs(list);
      setSelectedDocIds((prev) => Array.from(new Set([...prev, uploaded.id])));
      onDocumentsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'PDF upload failed');
    } finally {
      setUploading(false);
    }
  };

  const askQuestion = async (qText: string) => {
    const trimmed = qText.trim();
    if (!trimmed) return;
    setQuestion(trimmed);
    setLoading(true);
    setError('');
    try {
      const res = await api.runClaimAssist(trimmed, selectedDocIds);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Claim Assistant request failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <div className="flex items-center gap-2">
            <LifeBuoy className="h-5 w-5 text-blue-600" />
            <h1 className="text-xl font-semibold tracking-tight">AI Claim Assistant</h1>
          </div>
          <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
            Ask how to file a claim, what documents are needed, or what to do if a claim is rejected — backed by your uploaded policy PDFs.
          </p>
        </div>

        <div>
          <input ref={fileRef} type="file" accept=".pdf,application/pdf" className="hidden" onChange={handleUpload} />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={uploading}
            className="inline-flex items-center gap-2 rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:hover:bg-zinc-800"
          >
            {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
            {uploading ? 'Uploading PDF...' : 'Attach Policy PDF'}
          </button>
        </div>
      </div>

      {/* Attached policy selector */}
      {docs.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-zinc-200 bg-white px-4 py-3 text-xs dark:border-zinc-800 dark:bg-zinc-900">
          <span className="flex items-center gap-1.5 font-medium text-zinc-500">
            <FileText className="h-3.5 w-3.5" />
            Reference Policy PDF(s):
          </span>
          {docs.map((d) => {
            const active = selectedDocIds.includes(d.id);
            return (
              <button
                key={d.id}
                onClick={() =>
                  setSelectedDocIds((prev) =>
                    active ? prev.filter((x) => x !== d.id) : [...prev, d.id]
                  )
                }
                className={`rounded-full px-3 py-1 transition ${
                  active
                    ? 'bg-blue-600 text-white'
                    : 'border border-zinc-200 text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300'
                }`}
              >
                {d.filename}
              </button>
            );
          })}
        </div>
      )}

      {/* Question form + Quick chips */}
      <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            askQuestion(question);
          }}
          className="flex gap-2"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a claim question (e.g. Does my policy cover emergency hospitalization?)..."
            className="flex-1 rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs outline-none focus:border-blue-500 dark:border-zinc-700 dark:bg-zinc-950"
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
            Ask
          </button>
        </form>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_QUESTIONS.map((sq) => (
            <button
              key={sq}
              onClick={() => askQuestion(sq)}
              className="rounded-full border border-zinc-200 px-3 py-1 text-xs text-zinc-600 transition hover:border-blue-400 hover:text-blue-600 dark:border-zinc-700 dark:text-zinc-300"
            >
              {sq}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300">
          {error}
        </div>
      )}

      {!result && !loading && (
        <div className="rounded-2xl border border-dashed border-zinc-300 p-8 text-center text-xs text-zinc-500 dark:border-zinc-700">
          Click a common claim question above or type your situation to get policy-grounded claim guidance and a document checklist.
        </div>
      )}

      {result && (
        <div className="space-y-4">
          {/* Plain Answer */}
          <div className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
            <Badge variant="blue" className="mb-2">
              Claim Guidance
            </Badge>
            <div className="covach-prose text-sm">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{result.answer}</ReactMarkdown>
            </div>
            <div className="mt-3 flex items-start gap-2 rounded-xl bg-amber-50/70 px-3 py-2 text-xs text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{result.uncertainty_or_limits}</span>
            </div>
          </div>

          {/* Policy Clauses + Checklist + Steps */}
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
              <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
                <CheckSquare className="h-4 w-4 text-emerald-600" />
                Required Documents Checklist
              </h3>
              <ul className="space-y-2.5 text-xs">
                {result.required_documents_checklist.map((docItem, i) => (
                  <li key={i} className="rounded-xl bg-zinc-50 p-2.5 dark:bg-zinc-950/60">
                    <p className="font-medium text-zinc-900 dark:text-zinc-100">{docItem.item}</p>
                    <p className="mt-0.5 text-[11px] text-zinc-500">{docItem.source}</p>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
              <h3 className="mb-3 text-sm font-semibold">Step-by-Step Claim Process</h3>
              <ol className="list-decimal space-y-2 pl-4 text-xs text-zinc-700 dark:text-zinc-300">
                {result.claim_steps.map((st, i) => (
                  <li key={i}>{st}</li>
                ))}
              </ol>
            </div>
          </div>

          {result.extracted_policy_clauses.length > 0 && (
            <div className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
              <h3 className="mb-2.5 text-sm font-semibold">Extracted Policy Document Excerpts</h3>
              <div className="space-y-2 text-xs text-zinc-600 dark:text-zinc-300">
                {result.extracted_policy_clauses.map((cl, i) => (
                  <p key={i} className="rounded-xl bg-zinc-50 p-3 dark:bg-zinc-950/60">
                    {cl}
                  </p>
                ))}
              </div>
            </div>
          )}

          <p className="text-[11px] text-zinc-400">{result.disclaimer}</p>
        </div>
      )}
    </div>
  );
};
