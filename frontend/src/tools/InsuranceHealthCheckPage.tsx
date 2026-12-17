import React, { useEffect, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  FileText,
  Layers,
  Loader2,
  ShieldAlert,
  Trash2,
  Upload,
  Users,
} from 'lucide-react';
import { Badge, cn } from '@/components/ui/Primitives';
import { api } from '@/services/api';
import type { FamilyProfile, HealthCheckResponse, PolicyDocument } from '@/types/covach';

interface InsuranceHealthCheckPageProps {
  refreshSignal: number;
  onDocumentsChanged: () => void;
}

const DEFAULT_PROFILE: FamilyProfile = {
  user_age: null,
  spouse_age: null,
  parent_ages: [],
  children_count: 0,
  dependents_count: 0,
  annual_income: null,
  city: '',
  has_vehicle: false,
  notes: '',
};

export const InsuranceHealthCheckPage: React.FC<InsuranceHealthCheckPageProps> = ({
  refreshSignal,
  onDocumentsChanged,
}) => {
  const [profile, setProfile] = useState<FamilyProfile>(DEFAULT_PROFILE);
  const [parentAgesInput, setParentAgesInput] = useState('');
  const [docs, setDocs] = useState<PolicyDocument[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [result, setResult] = useState<HealthCheckResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  const loadInitial = async () => {
    setLoading(true);
    setError('');
    try {
      const [prof, docList] = await Promise.all([api.getFamilyProfile(), api.listDocuments()]);
      setProfile(prof);
      setParentAgesInput(prof.parent_ages.join(', '));
      setDocs(docList);
      const ids = docList.map((d) => d.id);
      setSelectedDocIds(ids);
      const hc = await api.runHealthCheck(prof, ids);
      setResult(hc);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Insurance Health Check');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInitial();
  }, [refreshSignal]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    e.target.value = '';
    if (!files.length) return;
    setUploading(true);
    setUploadProgress(20);
    setError('');
    try {
      const uploadedIds: string[] = [];
      for (let i = 0; i < files.length; i++) {
        const doc = await api.uploadDocument(files[i]);
        uploadedIds.push(doc.id);
        setUploadProgress(Math.round(((i + 1) / files.length) * 100));
      }
      const docList = await api.listDocuments();
      setDocs(docList);
      const nextSelected = Array.from(new Set([...selectedDocIds, ...uploadedIds]));
      setSelectedDocIds(nextSelected);
      onDocumentsChanged();
      const hc = await api.runHealthCheck(profile, nextSelected);
      setResult(hc);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
      setTimeout(() => setUploadProgress(0), 600);
    }
  };

  const handleRunCheck = async (e?: React.FormEvent) => {
    e?.preventDefault();
    setAnalyzing(true);
    setError('');
    try {
      const parsedParents = parentAgesInput
        .split(',')
        .map((s) => parseInt(s.trim(), 10))
        .filter((n) => !Number.isNaN(n) && n >= 18 && n <= 105);
      const updatedProfile: FamilyProfile = { ...profile, parent_ages: parsedParents };
      setProfile(updatedProfile);
      const hc = await api.runHealthCheck(updatedProfile, selectedDocIds);
      setResult(hc);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not run Health Check');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleDeleteDoc = async (id: string) => {
    await api.deleteDocument(id);
    const remaining = docs.filter((d) => d.id !== id);
    setDocs(remaining);
    const nextIds = selectedDocIds.filter((x) => x !== id);
    setSelectedDocIds(nextIds);
    onDocumentsChanged();
    const hc = await api.runHealthCheck(profile, nextIds);
    setResult(hc);
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-blue-600" />
            <h1 className="text-xl font-semibold tracking-tight">Insurance Health Check</h1>
          </div>
          <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
            Upload your existing policy PDFs and enter basic family details to inspect protection, gaps, and overlaps.
          </p>
        </div>

        <div>
          <input ref={fileRef} type="file" accept=".pdf,application/pdf" multiple className="hidden" onChange={handleUpload} />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={uploading}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
          >
            {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
            {uploading ? `Uploading (${uploadProgress}%)` : 'Upload Policy PDF(s)'}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300">
          {error}
        </div>
      )}

      {/* Inputs: Family Profile + Uploaded Policies Selector */}
      <div className="grid gap-4 lg:grid-cols-2">
        <form
          onSubmit={handleRunCheck}
          className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900"
        >
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-semibold">
              <Users className="h-4 w-4 text-blue-600" />
              Your &amp; Family Details
            </h2>
            <button
              type="submit"
              disabled={analyzing}
              className="rounded-xl bg-zinc-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
            >
              {analyzing ? 'Analyzing...' : 'Run Health Check'}
            </button>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-zinc-500">Your Age</label>
              <input
                type="number"
                min={18}
                max={100}
                value={profile.user_age ?? ''}
                onChange={(e) => setProfile({ ...profile, user_age: e.target.value ? Number(e.target.value) : null })}
                placeholder="e.g. 28"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-zinc-500">Spouse Age</label>
              <input
                type="number"
                min={18}
                max={100}
                value={profile.spouse_age ?? ''}
                onChange={(e) => setProfile({ ...profile, spouse_age: e.target.value ? Number(e.target.value) : null })}
                placeholder="Optional"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-zinc-500">Parent Ages</label>
              <input
                type="text"
                value={parentAgesInput}
                onChange={(e) => setParentAgesInput(e.target.value)}
                placeholder="e.g. 55, 50"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-zinc-500">Children Count</label>
              <input
                type="number"
                min={0}
                max={10}
                value={profile.children_count}
                onChange={(e) => setProfile({ ...profile, children_count: Math.max(0, Number(e.target.value) || 0) })}
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-zinc-500">Dependents</label>
              <input
                type="number"
                min={0}
                max={15}
                value={profile.dependents_count}
                onChange={(e) => setProfile({ ...profile, dependents_count: Math.max(0, Number(e.target.value) || 0) })}
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-zinc-500">Annual Income (₹)</label>
              <input
                type="number"
                min={0}
                step={50000}
                value={profile.annual_income ?? ''}
                onChange={(e) => setProfile({ ...profile, annual_income: e.target.value ? Number(e.target.value) : null })}
                placeholder="e.g. 800000"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 pt-1 text-xs">
            <input
              type="text"
              value={profile.city}
              onChange={(e) => setProfile({ ...profile, city: e.target.value })}
              placeholder="City (e.g. Pune)"
              className="w-40 rounded-xl border border-zinc-200 bg-white px-3 py-1.5 dark:border-zinc-700 dark:bg-zinc-950"
            />
            <label className="inline-flex items-center gap-2 text-zinc-600 dark:text-zinc-300">
              <input
                type="checkbox"
                checked={profile.has_vehicle}
                onChange={(e) => setProfile({ ...profile, has_vehicle: e.target.checked })}
              />
              Own a car/two-wheeler
            </label>
          </div>
        </form>

        {/* Uploaded Policies List */}
        <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <h2 className="flex items-center gap-2 text-sm font-semibold">
            <FileText className="h-4 w-4 text-blue-600" />
            Uploaded Policies Included ({selectedDocIds.length}/{docs.length})
          </h2>
          {docs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-zinc-300 p-6 text-center text-xs text-zinc-500 dark:border-zinc-700">
              No policy PDFs uploaded yet. Upload your health, life, or motor PDFs to include them in the check.
            </div>
          ) : (
            <div className="max-h-52 space-y-2 overflow-y-auto pr-1">
              {docs.map((d) => {
                const checked = selectedDocIds.includes(d.id);
                return (
                  <div
                    key={d.id}
                    className="flex items-center justify-between rounded-xl border border-zinc-100 px-3 py-2 text-xs dark:border-zinc-800"
                  >
                    <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-2.5">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setSelectedDocIds((prev) =>
                            checked ? prev.filter((x) => x !== d.id) : [...prev, d.id]
                          )
                        }
                      />
                      <span className="truncate font-medium">{d.filename}</span>
                      <Badge variant="outline">{d.page_count}p</Badge>
                    </label>
                    <button
                      onClick={() => handleDeleteDoc(d.id)}
                      className="rounded p-1 text-zinc-400 hover:text-red-500"
                      title="Delete PDF"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Dashboard Output */}
      {loading ? (
        <div className="h-44 animate-pulse rounded-2xl border border-zinc-200 bg-zinc-100 dark:border-zinc-800 dark:bg-zinc-900" />
      ) : (
        result && (
          <div className="space-y-5">
            {result.uncertainty_note && (
              <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <span className="font-semibold">Insufficient Data Notice: </span>
                  {result.uncertainty_note}
                </div>
              </div>
            )}

            {/* Current Protection Overview */}
            <section className="space-y-3">
              <h3 className="text-sm font-semibold">Current Protection Overview</h3>
              {result.protection_overview.length === 0 ? (
                <p className="rounded-2xl border border-dashed border-zinc-200 p-5 text-xs text-zinc-500 dark:border-zinc-800">
                  Upload existing policy PDFs to view extracted coverage, deductibles, and covered members here.
                </p>
              ) : (
                <div className="grid gap-3 md:grid-cols-2">
                  {result.protection_overview.map((p) => (
                    <div
                      key={p.document_id}
                      className="space-y-2 rounded-2xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-zinc-900"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-semibold text-sm">{p.filename}</span>
                        <Badge variant="blue">{p.detected_category}</Badge>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {p.covered_members.map((m) => (
                          <Badge key={m} variant="outline">
                            {m}
                          </Badge>
                        ))}
                      </div>
                      <p>
                        <strong className="text-zinc-500">Coverage:</strong> {p.sum_insured_text}
                      </p>
                      <p>
                        <strong className="text-zinc-500">Premium:</strong> {p.premium_text}
                      </p>
                      <p>
                        <strong className="text-zinc-500">Deductible / Co-pay:</strong> {p.deductible_text}
                      </p>
                      <p>
                        <strong className="text-zinc-500">Waiting Period:</strong> {p.waiting_period_text}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Family Breakdown + Gaps + Overlaps */}
            <div className="grid gap-4 lg:grid-cols-3">
              <div className="rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
                <h3 className="mb-3 text-sm font-semibold">Family Coverage Breakdown</h3>
                <div className="space-y-2">
                  {result.family_breakdown.map((fb, i) => (
                    <div key={i} className="flex items-center justify-between rounded-xl bg-zinc-50 px-3 py-2 text-xs dark:bg-zinc-950/60">
                      <div>
                        <span className="font-medium">{fb.member}</span>
                        {fb.age !== null && <span className="ml-1.5 text-zinc-500">({fb.age} yrs)</span>}
                      </div>
                      <span className="text-[11px] text-zinc-500">{fb.status}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
                <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
                  <ShieldAlert className="h-4 w-4 text-amber-500" />
                  Potential Coverage Gaps
                </h3>
                <div className="space-y-2.5">
                  {result.potential_gaps.map((g, i) => (
                    <div key={i} className="rounded-xl border border-zinc-100 p-3 text-xs dark:border-zinc-800">
                      <p className="font-semibold text-zinc-900 dark:text-zinc-100">{g.title}</p>
                      <p className="mt-1 text-zinc-600 dark:text-zinc-400">{g.reason}</p>
                      {g.evidence && <p className="mt-1 text-[11px] text-zinc-400">Evidence: {g.evidence}</p>}
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
                <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
                  <Layers className="h-4 w-4 text-blue-600" />
                  Overlapping Benefits
                </h3>
                {result.overlapping_benefits.length === 0 ? (
                  <p className="text-xs text-zinc-500">No overlapping policy categories detected across selected PDFs.</p>
                ) : (
                  <div className="space-y-2.5">
                    {result.overlapping_benefits.map((ov, i) => (
                      <div key={i} className="rounded-xl border border-blue-100 bg-blue-50/40 p-3 text-xs dark:border-blue-900/40 dark:bg-blue-950/20">
                        <p className="font-semibold">{ov.title}</p>
                        <p className="mt-1 text-zinc-600 dark:text-zinc-300">{ov.reason}</p>
                        {ov.evidence && <p className="mt-1 text-[11px] text-zinc-500">{ov.evidence}</p>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Exclusions & Next Steps */}
            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
                <h3 className="mb-2.5 text-sm font-semibold">Important Exclusions &amp; Limitations</h3>
                {result.exclusions_and_limitations.length === 0 ? (
                  <p className="text-xs text-zinc-500">No explicit exclusion clauses extracted yet.</p>
                ) : (
                  <ul className="space-y-1.5 text-xs text-zinc-600 dark:text-zinc-300">
                    {result.exclusions_and_limitations.map((ex, i) => (
                      <li key={i} className="rounded-lg bg-zinc-50 px-2.5 py-1.5 dark:bg-zinc-950/60">
                        {ex}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
                <h3 className="mb-2.5 text-sm font-semibold">Suggested Next Steps</h3>
                <ul className="space-y-2 text-xs text-zinc-600 dark:text-zinc-300">
                  {result.suggested_next_steps.map((step, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      <span>{step}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            <p className="text-[11px] text-zinc-400">{result.disclaimer}</p>
          </div>
        )
      )}
    </div>
  );
};
