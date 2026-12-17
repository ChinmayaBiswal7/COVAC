import React, { useEffect, useRef, useState } from 'react';
import { AlertCircle, ArrowLeftRight, Loader2, ShieldAlert, Upload } from 'lucide-react';
import { Badge } from '@/components/ui/Primitives';
import { api } from '@/services/api';
import type { PolicyDiffResponse, PolicyDocument } from '@/types/covach';

interface PolicyDiffPageProps {
  refreshSignal: number;
  onDocumentsChanged: () => void;
}

export const PolicyDiffPage: React.FC<PolicyDiffPageProps> = ({
  refreshSignal,
  onDocumentsChanged,
}) => {
  const [docs, setDocs] = useState<PolicyDocument[]>([]);
  const [docAId, setDocAId] = useState('');
  const [docBId, setDocBId] = useState('');
  const [diff, setDiff] = useState<PolicyDiffResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [uploadingSlot, setUploadingSlot] = useState<'A' | 'B' | null>(null);
  const [error, setError] = useState('');

  const fileARef = useRef<HTMLInputElement>(null);
  const fileBRef = useRef<HTMLInputElement>(null);

  const loadDocs = async () => {
    const list = await api.listDocuments();
    setDocs(list);
    if (list.length >= 2) {
      setDocAId((prev) => prev || list[0].id);
      setDocBId((prev) => prev || list[1].id);
    } else if (list.length === 1) {
      setDocAId((prev) => prev || list[0].id);
    }
  };

  useEffect(() => {
    loadDocs();
  }, [refreshSignal]);

  const handleUploadSlot = async (slot: 'A' | 'B', e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setUploadingSlot(slot);
    setError('');
    try {
      const uploaded = await api.uploadDocument(file);
      const list = await api.listDocuments();
      setDocs(list);
      if (slot === 'A') setDocAId(uploaded.id);
      else setDocBId(uploaded.id);
      onDocumentsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'PDF upload failed');
    } finally {
      setUploadingSlot(null);
    }
  };

  const handleCompare = async () => {
    if (!docAId || !docBId) return;
    setLoading(true);
    setError('');
    try {
      const res = await api.runPolicyDiff(docAId, docBId);
      setDiff(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Comparison failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <div>
        <div className="flex items-center gap-2">
          <ArrowLeftRight className="h-5 w-5 text-blue-600" />
          <h1 className="text-xl font-semibold tracking-tight">Policy Difference Detector</h1>
        </div>
        <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          Upload or select two policy PDFs to compare premiums, coverage, waiting periods, room rent limits, exclusions, and claim terms side-by-side.
        </p>
      </div>

      {/* Selector & Upload Bar */}
      <div className="grid gap-4 rounded-2xl border border-zinc-200 bg-white p-5 md:grid-cols-[1fr_1fr_auto] md:items-end dark:border-zinc-800 dark:bg-zinc-900">
        <div>
          <label className="mb-1.5 block text-xs font-medium text-zinc-600 dark:text-zinc-300">
            Policy A
          </label>
          <div className="flex gap-2">
            <select
              value={docAId}
              onChange={(e) => setDocAId(e.target.value)}
              className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
            >
              <option value="">Select Policy A PDF...</option>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.filename} ({d.page_count}p)
                </option>
              ))}
            </select>
            <input ref={fileARef} type="file" accept=".pdf,application/pdf" className="hidden" onChange={(e) => handleUploadSlot('A', e)} />
            <button
              onClick={() => fileARef.current?.click()}
              disabled={uploadingSlot !== null}
              className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-zinc-200 px-3 py-2 text-xs font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
            >
              {uploadingSlot === 'A' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
              Upload
            </button>
          </div>
        </div>

        <div>
          <label className="mb-1.5 block text-xs font-medium text-zinc-600 dark:text-zinc-300">
            Policy B
          </label>
          <div className="flex gap-2">
            <select
              value={docBId}
              onChange={(e) => setDocBId(e.target.value)}
              className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
            >
              <option value="">Select Policy B PDF...</option>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.filename} ({d.page_count}p)
                </option>
              ))}
            </select>
            <input ref={fileBRef} type="file" accept=".pdf,application/pdf" className="hidden" onChange={(e) => handleUploadSlot('B', e)} />
            <button
              onClick={() => fileBRef.current?.click()}
              disabled={uploadingSlot !== null}
              className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-zinc-200 px-3 py-2 text-xs font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
            >
              {uploadingSlot === 'B' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
              Upload
            </button>
          </div>
        </div>

        <button
          onClick={handleCompare}
          disabled={!docAId || !docBId || docAId === docBId || loading}
          className="rounded-xl bg-blue-600 px-5 py-2 text-xs font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
        >
          {loading ? 'Comparing...' : 'Detect Differences'}
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300">
          <AlertCircle className="h-4 w-4" />
          {error}
        </div>
      )}

      {!diff ? (
        <div className="rounded-2xl border border-dashed border-zinc-300 p-8 text-center text-xs text-zinc-500 dark:border-zinc-700">
          Upload or choose two different policy PDFs above and click <strong>Detect Differences</strong>.
        </div>
      ) : (
        <div className="space-y-5">
          {/* Highlights Grid */}
          <div className="grid gap-4 md:grid-cols-3">
            <div className="rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
              <h3 className="mb-2 font-semibold text-blue-600">Only in {diff.policy_a_name}</h3>
              {diff.only_in_a.length === 0 ? (
                <p className="text-zinc-500">No dimensions found exclusively in Policy A.</p>
              ) : (
                <ul className="space-y-1.5 text-zinc-700 dark:text-zinc-300">
                  {diff.only_in_a.map((item, i) => (
                    <li key={i}>• {item}</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
              <h3 className="mb-2 font-semibold text-emerald-600">Only in {diff.policy_b_name}</h3>
              {diff.only_in_b.length === 0 ? (
                <p className="text-zinc-500">No dimensions found exclusively in Policy B.</p>
              ) : (
                <ul className="space-y-1.5 text-zinc-700 dark:text-zinc-300">
                  {diff.only_in_b.map((item, i) => (
                    <li key={i}>• {item}</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900">
              <h3 className="mb-2 font-semibold">Favorable vs. Restrictive</h3>
              <ul className="space-y-1.5 text-zinc-700 dark:text-zinc-300">
                {diff.favorable_vs_restrictive.map((item, i) => (
                  <li key={i}>• {item}</li>
                ))}
              </ul>
            </div>
          </div>

          {/* 10-Dimension Side-by-Side Table */}
          <div className="overflow-x-auto rounded-2xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900">
            <table className="w-full min-w-[720px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-950/60">
                  <th className="w-44 px-4 py-3 font-semibold text-zinc-500">Clause / Dimension</th>
                  <th className="px-4 py-3 font-semibold">{diff.policy_a_name}</th>
                  <th className="px-4 py-3 font-semibold">{diff.policy_b_name}</th>
                  <th className="w-60 px-4 py-3 font-semibold text-zinc-500">Plain-Language Meaning</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
                {diff.rows.map((row) => (
                  <tr key={row.dimension} className="align-top hover:bg-zinc-50/50 dark:hover:bg-zinc-800/30">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-zinc-900 dark:text-zinc-100">{row.dimension}</p>
                      <p className="mt-1 text-[11px] text-blue-600 dark:text-blue-400">{row.assessment}</p>
                    </td>
                    <td className="px-4 py-3 text-zinc-700 dark:text-zinc-300">
                      <p>{row.policy_a_value}</p>
                      <Badge variant="outline" className="mt-1.5">
                        {row.policy_a_ref}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-zinc-700 dark:text-zinc-300">
                      <p>{row.policy_b_value}</p>
                      <Badge variant="outline" className="mt-1.5">
                        {row.policy_b_ref}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-zinc-500 dark:text-zinc-400">{row.plain_explanation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {diff.attention_clauses.length > 0 && (
            <div className="rounded-2xl border border-amber-200/70 bg-amber-50/50 p-4 text-xs dark:border-amber-900/50 dark:bg-amber-950/20">
              <h3 className="mb-2 flex items-center gap-1.5 font-semibold text-amber-900 dark:text-amber-200">
                <ShieldAlert className="h-4 w-4" />
                Clauses Worth Paying Attention To
              </h3>
              <ul className="space-y-1 text-zinc-700 dark:text-zinc-300">
                {diff.attention_clauses.map((c, i) => (
                  <li key={i}>• {c}</li>
                ))}
              </ul>
            </div>
          )}

          <p className="text-[11px] text-zinc-400">{diff.disclaimer}</p>
        </div>
      )}
    </div>
  );
};
