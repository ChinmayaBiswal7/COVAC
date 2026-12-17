import React, { useEffect, useRef, useState } from 'react';
import { HelpCircle, Loader2, ShieldAlert, Upload } from 'lucide-react';
import { Badge } from '@/components/ui/Primitives';
import { api } from '@/services/api';
import type { PolicyDocument, RedFlagResponse } from '@/types/covach';

interface RedFlagScannerPageProps {
  refreshSignal: number;
  onDocumentsChanged: () => void;
}

export const RedFlagScannerPage: React.FC<RedFlagScannerPageProps> = ({
  refreshSignal,
  onDocumentsChanged,
}) => {
  const [docs, setDocs] = useState<PolicyDocument[]>([]);
  const [selectedDocId, setSelectedDocId] = useState('');
  const [scan, setScan] = useState<RedFlagResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.listDocuments().then((list) => {
      setDocs(list);
      if (list.length > 0 && !selectedDocId) {
        setSelectedDocId(list[0].id);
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
      setSelectedDocId(uploaded.id);
      onDocumentsChanged();
      setLoading(true);
      const res = await api.runRedFlags(uploaded.id);
      setScan(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload or scan failed');
    } finally {
      setUploading(false);
      setLoading(false);
    }
  };

  const handleScan = async () => {
    if (!selectedDocId) return;
    setLoading(true);
    setError('');
    try {
      const res = await api.runRedFlags(selectedDocId);
      setScan(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Scan failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
      <div>
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-5 w-5 text-amber-500" />
          <h1 className="text-xl font-semibold tracking-tight">Policy Red Flag Scanner</h1>
        </div>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          Scan uploaded insurance PDFs for restrictive exclusions, waiting periods, co-payments, deductibles, sub-limits, claim conditions, and ambiguous phrasing.
        </p>
      </div>

      {/* Selector & Upload */}
      <div className="flex flex-col gap-3 rounded-2xl border border-zinc-200 bg-white p-5 sm:flex-row sm:items-end dark:border-zinc-800 dark:bg-zinc-900">
        <div className="flex-1">
          <label className="mb-1.5 block text-xs font-medium text-zinc-600 dark:text-zinc-300">
            Select Policy PDF to Scan
          </label>
          <select
            value={selectedDocId}
            onChange={(e) => setSelectedDocId(e.target.value)}
            className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
          >
            <option value="">Choose an uploaded policy PDF...</option>
            {docs.map((d) => (
              <option key={d.id} value={d.id}>
                {d.filename} ({d.page_count}p)
              </option>
            ))}
          </select>
        </div>

        <div className="flex gap-2">
          <input ref={fileRef} type="file" accept=".pdf,application/pdf" className="hidden" onChange={handleUpload} />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={uploading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 px-3.5 py-2 text-xs font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
          >
            {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
            Upload PDF
          </button>
          <button
            onClick={handleScan}
            disabled={!selectedDocId || loading}
            className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? 'Scanning...' : 'Scan Clauses'}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300">
          {error}
        </div>
      )}

      {!scan ? (
        <div className="rounded-2xl border border-dashed border-zinc-300 p-8 text-center text-xs text-zinc-500 dark:border-zinc-700">
          Upload or select a policy PDF above and click <strong>Scan Clauses</strong> to review key clauses and questions to ask your insurer.
        </div>
      ) : (
        <div className="space-y-4">
          <div className="rounded-2xl border border-zinc-200 bg-zinc-50/70 p-4 text-xs text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900/60 dark:text-zinc-300">
            {scan.summary_note}
          </div>

          {scan.flags.map((flag, idx) => {
            const badgeVariant =
              flag.attention_level === 'restrictive'
                ? 'amber'
                : flag.attention_level === 'pay_attention'
                ? 'blue'
                : 'outline';
            return (
              <div
                key={idx}
                className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge variant={badgeVariant}>{flag.category}</Badge>
                    <Badge variant="outline">{flag.page_reference}</Badge>
                  </div>
                </div>

                {/* 1. Original wording */}
                <div>
                  <p className="mb-1 text-[11px] font-semibold text-zinc-500 dark:text-zinc-400">
                    Original Policy Wording
                  </p>
                  <blockquote className="rounded-xl border-l-2 border-amber-500 bg-zinc-50 px-3.5 py-2.5 text-xs italic text-zinc-700 dark:bg-zinc-950/70 dark:text-zinc-300">
                    &ldquo;{flag.original_wording}&rdquo;
                  </blockquote>
                </div>

                {/* 2 & 3. Simple explanation & Why it matters */}
                <div className="grid gap-3 text-xs sm:grid-cols-2">
                  <div>
                    <p className="font-semibold text-zinc-800 dark:text-zinc-200">Simple Explanation</p>
                    <p className="mt-1 text-zinc-600 dark:text-zinc-400">{flag.simple_explanation}</p>
                  </div>
                  <div>
                    <p className="font-semibold text-zinc-800 dark:text-zinc-200">Why This Matters</p>
                    <p className="mt-1 text-zinc-600 dark:text-zinc-400">{flag.why_it_matters}</p>
                  </div>
                </div>

                {/* 4. Questions for insurer */}
                <div className="rounded-xl bg-blue-50/50 p-3 text-xs dark:bg-blue-950/20">
                  <p className="mb-1.5 flex items-center gap-1.5 font-semibold text-blue-800 dark:text-blue-300">
                    <HelpCircle className="h-3.5 w-3.5" />
                    Questions to Ask the Insurer
                  </p>
                  <ul className="space-y-1 text-zinc-700 dark:text-zinc-300">
                    {flag.questions_for_insurer.map((q, qi) => (
                      <li key={qi}>• {q}</li>
                    ))}
                  </ul>
                </div>
              </div>
            );
          })}

          <p className="text-[11px] text-zinc-400">{scan.disclaimer}</p>
        </div>
      )}
    </div>
  );
};
