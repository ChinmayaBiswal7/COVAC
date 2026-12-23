import React, { Suspense, lazy, useCallback, useEffect, useRef, useState } from 'react';
import { GitCompare, Menu, PanelLeftOpen, PlayCircle } from 'lucide-react';
import { AuthGate } from '@/components/AuthGate';
import { ErrorBoundary } from '@/components/ErrorBoundary';
import { SettingsModal } from '@/components/SettingsModal';
import { Sidebar } from '@/components/Sidebar';
import { WelcomeScreen } from '@/components/WelcomeScreen';
import { CovachLogo } from '@/components/ui/CovachLogo';
import { Modal } from '@/components/ui/Primitives';
import { ChatInput } from '@/chat/ChatInput';
import { MessageBubble } from '@/chat/MessageBubble';
import { RequirementsBar } from '@/chat/RequirementsBar';
import { ComparisonTable } from '@/comparison/ComparisonTable';
import { PlanDetailsModal } from '@/insurance/PlanDetailsModal';
import type { ProfileTab } from '@/profile/ProfileDashboardPage';
import { useTheme } from '@/hooks/useTheme';
import { api } from '@/services/api';

const ProfileDashboardPage = lazy(() =>
  import('@/profile/ProfileDashboardPage').then((m) => ({ default: m.ProfileDashboardPage }))
);
const ExploreInsurancePage = lazy(() =>
  import('@/insurance/ExploreInsurancePage').then((m) => ({ default: m.ExploreInsurancePage }))
);
const ComparePage = lazy(() => import('@/comparison/ComparePage').then((m) => ({ default: m.ComparePage })));
const SavedDashboardPage = lazy(() =>
  import('@/comparison/SavedDashboardPage').then((m) => ({ default: m.SavedDashboardPage }))
);
const BusinessModelView = lazy(() =>
  import('@/components/BusinessModelModal').then((m) => ({ default: m.BusinessModelView }))
);
const SampleVideoPlayer = lazy(() =>
  import('@/components/SampleVideoPlayer').then((m) => ({ default: m.SampleVideoPlayer }))
);
import type {
  ActiveView,
  ChatMessage,
  ChatToolId,
  ComparisonResult,
  ConversationSummary,
  InsurancePlan,
  PolicyDocument,
  UserRequirements,
} from '@/types/covach';

const EMPTY_REQUIREMENTS: UserRequirements = {
  category: null,
  age: null,
  member_ages: [],
  family_members: null,
  covered_relationships: [],
  location: null,
  annual_income: null,
  budget_annual: null,
  desired_coverage: null,
  policy_duration: null,
  existing_insurance: null,
  dependents: null,
  vehicle_type: null,
  vehicle_age: null,
  travel_destination: null,
  travel_duration_days: null,
  pre_existing_conditions: null,
  preferences: [],
  preferred_region: 'GLOBAL',
  preferred_currency: 'INR',
};

export function App() {
  return (
    <ErrorBoundary>
      <AuthGate>{(onSignOut) => <CovachWorkspace onLock={onSignOut} />}</AuthGate>
    </ErrorBoundary>
  );
}

function CovachWorkspace({ onLock }: { onLock: () => void }) {
  const { theme, toggleTheme } = useTheme();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    return localStorage.getItem('covach-sidebar-collapsed') === 'true';
  });
  const [sampleVideoOpen, setSampleVideoOpen] = useState(false);
  const [activeView, setActiveView] = useState<ActiveView>('chat');
  const [settingsOpen, setSettingsOpen] = useState(false);

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [requirements, setRequirements] = useState<UserRequirements>(EMPTY_REQUIREMENTS);

  const [sending, setSending] = useState(false);
  const streamAbortRef = React.useRef<AbortController | null>(null);
  const streamSeqRef = React.useRef(0);
  const [voiceAutoSpeak, setVoiceAutoSpeak] = useState(false);
  const [uploadingPdf, setUploadingPdf] = useState(false);
  const [attachedDocs, setAttachedDocs] = useState<PolicyDocument[]>([]);

  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [savedPlanIds, setSavedPlanIds] = useState<string[]>([]);
  const [detailsPlan, setDetailsPlan] = useState<InsurancePlan | null>(null);

  const [compareModalOpen, setCompareModalOpen] = useState(false);
  const [compareModalResult, setCompareModalResult] = useState<ComparisonResult | null>(null);
  const [compareModalLoading, setCompareModalLoading] = useState(false);
  const [savedRefreshSignal, setSavedRefreshSignal] = useState(0);
  const [profileTab, setProfileTab] = useState<ProfileTab>('overview');
  const [profileSummary, setProfileSummary] = useState({
    full_name: '',
    email: '',
    avatar_url: '',
    policy_count: 0,
  });

  const bottomRef = useRef<HTMLDivElement>(null);

  const refreshProfileSummary = useCallback(async () => {
    try {
      const ov = await api.profile.getOverview();
      setProfileSummary({
        full_name: ov.profile.full_name,
        email: ov.profile.email,
        avatar_url: ov.profile.avatar_url,
        policy_count: ov.metrics.total_policies,
      });
    } catch {
      // ignore initial offline error
    }
  }, []);

  const refreshConversations = useCallback(async (q?: string) => {
    try {
      const list = await api.listConversations(q);
      setConversations(list);
    } catch {
      // ignore initial offline error
    }
  }, []);

  const refreshSavedIds = useCallback(async () => {
    try {
      const saved = await api.listSavedPlans();
      setSavedPlanIds(saved.map((s) => s.plan.plan_id));
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    const t = setTimeout(() => {
      refreshConversations(searchQuery);
    }, 220);
    return () => clearTimeout(t);
  }, [refreshConversations, searchQuery]);

  useEffect(() => {
    return () => {
      streamAbortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    refreshSavedIds();
    refreshProfileSummary();
  }, [refreshSavedIds, refreshProfileSummary]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, sending]);

  const handleToggleSidebarCollapse = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      localStorage.setItem('covach-sidebar-collapsed', String(next));
      return next;
    });
  };

  const handleNewChat = () => {
    streamAbortRef.current?.abort();
    streamSeqRef.current += 1;
    setSending(false);
    setActiveConvId(null);
    setMessages([]);
    setRequirements(EMPTY_REQUIREMENTS);
    setAttachedDocs([]);
    setActiveView('chat');
  };

  const handleSelectConversation = async (id: string) => {
    streamAbortRef.current?.abort();
    streamSeqRef.current += 1;
    setSending(false);
    try {
      const detail = await api.getConversation(id);
      setActiveConvId(detail.id);
      setMessages(detail.messages);
      setRequirements(detail.requirements);
      setAttachedDocs([]);
      setActiveView('chat');
    } catch {
      // keep current state on fetch error
    }
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await api.deleteConversation(id);
      if (activeConvId === id) {
        handleNewChat();
      }
      refreshConversations(searchQuery);
    } catch {
      // ignore failed delete cleanly
    }
  };

  const handleSendMessage = async (
    text: string,
    options?: {
      regenerate?: boolean;
      tool?: ChatToolId;
      docIdsOverride?: string[];
      displayOverride?: string;
      newChat?: boolean;
    }
  ) => {
    if (sending) return;
    const regenerate = options?.regenerate ?? false;
    const targetConvId = options?.newChat ? null : activeConvId;
    if (options?.newChat) {
      setActiveConvId(null);
      setAttachedDocs([]);
    }
    setActiveView('chat');
    setSending(true);

    const tempUserId = `temp_user_${Date.now()}`;
    const tempAssistantId = `temp_ai_${Date.now()}`;

    if (!regenerate) {
      const optimisticUser: ChatMessage = {
        id: tempUserId,
        conversation_id: targetConvId || 'pending',
        role: 'user',
        content: options?.displayOverride || text,
        follow_ups: [],
        metadata: {},
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => (options?.newChat ? [optimisticUser] : [...prev, optimisticUser]));
    }

    const streamingAssistant: ChatMessage = {
      id: tempAssistantId,
      conversation_id: targetConvId || 'pending',
      role: 'assistant',
      content: '',
      follow_ups: [],
      metadata: {},
      created_at: new Date().toISOString(),
      isStreaming: true,
    };
    setMessages((prev) => {
      const base = regenerate ? prev.slice(0, -1) : prev;
      return [...base, streamingAssistant];
    });

    const docIdsToSend = options?.docIdsOverride ?? (options?.newChat ? [] : attachedDocs.map((d) => d.id));
    streamAbortRef.current?.abort();
    const controller = new AbortController();
    streamAbortRef.current = controller;
    const reqId = ++streamSeqRef.current;

    try {
      await api.streamChat(
        {
          conversation_id: targetConvId,
          message: text,
          document_ids: docIdsToSend,
          tool: options?.tool || null,
          regenerate,
        },
        {
          onMeta: (meta) => {
            if (streamSeqRef.current !== reqId) return;
            setActiveConvId(meta.conversation.id);
            setRequirements(meta.conversation.requirements);
          },
          onToken: (delta) => {
            if (streamSeqRef.current !== reqId) return;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, content: m.content + delta } : m
              )
            );
          },
          onDone: (done) => {
            if (streamSeqRef.current !== reqId) return;
            setActiveConvId(done.conversation.id);
            setRequirements(done.conversation.requirements);
            setMessages((prev) =>
              prev.map((m) => (m.id === tempAssistantId ? { ...done.message, isStreaming: false } : m))
            );
            refreshConversations(searchQuery);
            if (voiceAutoSpeak && 'speechSynthesis' in window && done.message.content) {
              window.speechSynthesis.cancel();
              const plain = done.message.content.replace(/[#*_>`|]/g, ' ').replace(/\s+/g, ' ').trim();
              const utt = new SpeechSynthesisUtterance(plain.slice(0, 700));
              window.speechSynthesis.speak(utt);
            }
          },
        },
        controller.signal
      );
    } catch (err) {
      if (controller.signal.aborted || streamSeqRef.current !== reqId) return;
      setMessages((prev) =>
        prev.map((m) =>
          m.id === tempAssistantId
            ? {
                ...m,
                isStreaming: false,
                content:
                  'Sorry, I had trouble reaching COVACH right now. Please check your connection and try again.',
              }
            : m
        )
      );
    } finally {
      if (streamSeqRef.current === reqId) {
        setSending(false);
        streamAbortRef.current = null;
      }
    }
  };

  const handleRegenerateLast = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === 'user');
    if (lastUser) {
      handleSendMessage(lastUser.content, { regenerate: true });
    }
  };

  const handleUploadFiles = async (files: File[]) => {
    setUploadingPdf(true);
    try {
      const uploadedDocs: PolicyDocument[] = [];
      for (const f of files) {
        const up = await api.uploadDocument(f, activeConvId);
        uploadedDocs.push(up);
      }
      const nextDocs = [...attachedDocs, ...uploadedDocs];
      setAttachedDocs(nextDocs);
      setSavedRefreshSignal((s) => s + 1);
      const names = uploadedDocs.map((d) => d.filename).join(', ');
      await handleSendMessage('__AUTO_UPLOAD__', {
        docIdsOverride: nextDocs.map((d) => d.id),
        displayOverride: `Uploaded ${names}`,
      });
    } catch (err) {
      alert(`Could not upload document: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setUploadingPdf(false);
    }
  };

  const handleSelectTool = async (toolId: ChatToolId) => {
    const labels: Record<ChatToolId, string> = {
      health_check: 'Run Insurance Health Check',
      policy_compare: 'Compare Policies',
      policy_analyzer: 'Analyze a Policy',
      claim_assistant: 'Open Claim Assistant',
      red_flag_scanner: 'Scan Policy for Red Flags',
      what_if_simulator: 'Run What-If Simulator',
      financial_compare: 'Compare Financial Returns & Outcomes',
      value_calculator: 'Calculate Value Created (10% Fee Model)',
      verified_discovery: 'Check Verified Insurer Directory',
      renewal_grievance: 'Renewal & Grievance Assistance',
      family_risk: 'Audit Policy & Financial Risks',
      purchase_guide: 'Purchase & Onboarding Checklist',
    };
    await handleSendMessage('__TOOL_START__', {
      tool: toolId,
      displayOverride: labels[toolId],
    });
  };

  const handleResetRequirements = async () => {
    setRequirements(EMPTY_REQUIREMENTS);
    if (activeConvId) {
      await api.updateRequirements(activeConvId, EMPTY_REQUIREMENTS);
    }
  };

  const handleToggleCompare = (plan: InsurancePlan) => {
    setCompareIds((prev) =>
      prev.includes(plan.plan_id) ? prev.filter((id) => id !== plan.plan_id) : [...prev, plan.plan_id]
    );
  };

  const handleToggleSavePlan = async (plan: InsurancePlan) => {
    if (savedPlanIds.includes(plan.plan_id)) {
      await api.removeSavedPlan(plan.plan_id);
      setSavedPlanIds((prev) => prev.filter((id) => id !== plan.plan_id));
    } else {
      await api.savePlan(plan.plan_id);
      setSavedPlanIds((prev) => [...prev, plan.plan_id]);
    }
    setSavedRefreshSignal((s) => s + 1);
  };

  const openComparisonModal = async (planIds: string[]) => {
    setCompareIds(planIds);
    setCompareModalOpen(true);
    setCompareModalLoading(true);
    try {
      const res = await api.comparePlans(planIds);
      setCompareModalResult(res);
    } finally {
      setCompareModalLoading(false);
    }
  };

  const handleRemoveFromModalCompare = async (planId: string) => {
    const next = compareIds.filter((id) => id !== planId);
    setCompareIds(next);
    if (next.length === 0) {
      setCompareModalResult(null);
      return;
    }
    const res = await api.comparePlans(next);
    setCompareModalResult(res);
  };

  const handleFeedback = async (messageId: string, rating: 1 | -1) => {
    await api.submitFeedback({
      conversation_id: activeConvId,
      message_id: messageId,
      rating,
    });
  };

  const lastAssistantId = [...messages].reverse().find((m) => m.role === 'assistant')?.id;

  return (
    <div className="flex h-[100dvh] overflow-hidden bg-white text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        collapsed={sidebarCollapsed}
        onToggleCollapse={handleToggleSidebarCollapse}
        activeView={activeView}
        onSelectView={setActiveView}
        onOpenProfileTab={(t) => {
          setProfileTab(t);
          setActiveView('profile');
        }}
        profileSummary={profileSummary}
        conversations={conversations}
        activeConversationId={activeConvId}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        onNewChat={handleNewChat}
        onSelectConversation={handleSelectConversation}
        onDeleteConversation={handleDeleteConversation}
        compareCount={compareIds.length}
        onOpenSettings={() => setSettingsOpen(true)}
        onLock={onLock}
        theme={theme}
        onToggleTheme={toggleTheme}
      />

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header className="flex shrink-0 items-center justify-between gap-2 border-b border-zinc-200/80 px-3 pt-[max(0.5rem,env(safe-area-inset-top))] pb-2 sm:px-4 sm:py-2.5 dark:border-zinc-800/80">
          <div className="flex min-w-0 items-center gap-2">
            <button
              onClick={() => setSidebarOpen(true)}
              className="shrink-0 rounded-lg p-2 text-zinc-600 hover:bg-zinc-100 lg:hidden dark:text-zinc-300 dark:hover:bg-zinc-800"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            {sidebarCollapsed && (
              <button
                onClick={handleToggleSidebarCollapse}
                className="hidden rounded-lg p-1.5 text-zinc-600 transition hover:bg-zinc-100 hover:text-zinc-900 lg:inline-flex dark:text-zinc-300 dark:hover:bg-zinc-800"
                title="Expand side panel"
                aria-label="Expand side panel"
              >
                <PanelLeftOpen className="h-4 w-4" />
              </button>
            )}
            <div className="shrink-0 lg:hidden">
              <CovachLogo size={22} />
            </div>
            <span className="hidden truncate text-xs font-medium text-zinc-500 lg:inline dark:text-zinc-400">
              {activeView === 'chat'
                ? conversations.find((c) => c.id === activeConvId)?.title || 'Covach AI Assistant'
                : activeView === 'profile'
                ? 'My Profile & Insurance Portfolio'
                : activeView === 'explore'
                ? 'Explore Insurance & Kaggle Reference Data'
                : activeView === 'compare'
                ? 'Plan Comparison'
                : activeView === 'saved'
                ? 'Saved & Policy Documents'
                : 'Covach Transparency Model'}
            </span>
          </div>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <button
              onClick={() => setSampleVideoOpen(true)}
              aria-label="Watch Sample Video"
              className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50/70 px-2.5 py-1.5 text-xs font-medium text-blue-700 transition hover:bg-blue-100 sm:px-3 sm:py-1 dark:border-blue-800/60 dark:bg-blue-950/50 dark:text-blue-300"
            >
              <PlayCircle className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sample </span>
              <span>Video</span>
            </button>
            {compareIds.length > 0 && activeView !== 'compare' && (
              <button
                onClick={() => setActiveView('compare')}
                aria-label={`Compare ${compareIds.length} plans`}
                className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-1.5 text-xs font-medium text-blue-700 transition hover:bg-blue-100 sm:gap-1.5 sm:px-3 sm:py-1 dark:bg-blue-950/60 dark:text-blue-300"
              >
                <GitCompare className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Compare </span>
                <span>({compareIds.length})</span>
              </button>
            )}
          </div>
        </header>

        {/* Workspace View Body */}
        {activeView === 'chat' ? (
          <div className="flex min-h-0 flex-1 flex-col">
            {messages.length === 0 ? (
              <WelcomeScreen
                onSend={(t) => handleSendMessage(t)}
                onUploadFiles={handleUploadFiles}
                onSelectTool={handleSelectTool}
                attachedDocs={attachedDocs}
                onDetachDoc={(id) => setAttachedDocs((prev) => prev.filter((d) => d.id !== id))}
                uploading={uploadingPdf}
                sending={sending}
              />
            ) : (
              <>
                <RequirementsBar requirements={requirements} onReset={handleResetRequirements} />
                <div className="flex-1 overflow-y-auto overflow-x-hidden px-3 py-4 sm:px-4 sm:py-6">
                  <div className="mx-auto max-w-3xl space-y-5 sm:space-y-6">
                    {messages.map((msg) => (
                      <MessageBubble
                        key={msg.id}
                        message={msg}
                        compareIds={compareIds}
                        savedPlanIds={savedPlanIds}
                        onToggleCompare={handleToggleCompare}
                        onViewDetails={setDetailsPlan}
                        onToggleSave={handleToggleSavePlan}
                        onOpenComparisonModal={openComparisonModal}
                        onFollowUpClick={(t) => handleSendMessage(t)}
                        onUploadFiles={handleUploadFiles}
                        uploading={uploadingPdf}
                        onRegenerate={handleRegenerateLast}
                        onFeedback={handleFeedback}
                        isLastAssistant={msg.id === lastAssistantId}
                      />
                    ))}
                    <div ref={bottomRef} />
                  </div>
                </div>
                <div className="border-t border-zinc-100 bg-white/95 px-2.5 pt-2.5 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur-sm sm:px-4 sm:py-3 dark:border-zinc-800/80 dark:bg-zinc-950/95">
                  <ChatInput
                    onSend={(t) => handleSendMessage(t)}
                    onUploadFiles={handleUploadFiles}
                    onSelectTool={handleSelectTool}
                    attachedDocs={attachedDocs}
                    onDetachDoc={(id) => setAttachedDocs((prev) => prev.filter((d) => d.id !== id))}
                    activeTool={requirements.active_tool}
                    uploading={uploadingPdf}
                    disabled={sending}
                    showDisclaimer
                  />
                </div>
              </>
            )}
          </div>
        ) : (
          <div className="flex-1 overflow-y-auto">
            <Suspense
              fallback={
                <div className="flex h-full items-center justify-center p-10 text-xs text-zinc-500">
                  Loading view...
                </div>
              }
            >
              {activeView === 'profile' && (
                <ProfileDashboardPage
                  initialTab={profileTab}
                  onAskInChat={(prompt) => handleSendMessage(prompt, { newChat: true })}
                  onStartClaimAssist={(prompt) => handleSendMessage(prompt, { newChat: true, tool: 'claim_assistant' })}
                  onProfileSummaryChange={setProfileSummary}
                />
              )}
              {activeView === 'explore' && (
                <ExploreInsurancePage
                  compareIds={compareIds}
                  savedPlanIds={savedPlanIds}
                  onToggleCompare={handleToggleCompare}
                  onViewDetails={setDetailsPlan}
                  onToggleSave={handleToggleSavePlan}
                />
              )}
              {activeView === 'compare' && (
                <ComparePage
                  compareIds={compareIds}
                  onRemovePlan={(pid) => setCompareIds((prev) => prev.filter((id) => id !== pid))}
                  onAddPlan={(p) => setCompareIds((prev) => (prev.includes(p.plan_id) ? prev : [...prev, p.plan_id]))}
                  onSavedCallback={() => setSavedRefreshSignal((s) => s + 1)}
                />
              )}
              {activeView === 'saved' && (
                <SavedDashboardPage
                  conversations={conversations}
                  onOpenConversation={handleSelectConversation}
                  onLoadComparison={(ids) => {
                    setCompareIds(ids);
                    setActiveView('compare');
                  }}
                  onViewDetails={setDetailsPlan}
                  refreshSignal={savedRefreshSignal}
                />
              )}
              {activeView === 'model' && (
                <BusinessModelView
                  onAskInChat={(prompt) => handleSendMessage(prompt, { newChat: true })}
                />
              )}
            </Suspense>
          </div>
        )}
      </div>

      {/* Modals */}
      <PlanDetailsModal
        plan={detailsPlan}
        onClose={() => setDetailsPlan(null)}
        isSelectedForCompare={detailsPlan ? compareIds.includes(detailsPlan.plan_id) : false}
        isSaved={detailsPlan ? savedPlanIds.includes(detailsPlan.plan_id) : false}
        onToggleCompare={handleToggleCompare}
        onToggleSave={handleToggleSavePlan}
      />

      <Modal
        open={compareModalOpen}
        onClose={() => setCompareModalOpen(false)}
        title="Side-by-Side Insurance Comparison"
        subtitle="Clear differences, exclusions, waiting periods, and plain-language summary"
        maxWidth="max-w-5xl"
      >
        <ComparisonTable
          comparison={compareModalResult}
          loading={compareModalLoading}
          onRemovePlan={handleRemoveFromModalCompare}
          onSaveComparison={async (title) => {
            await api.saveComparison({
              title,
              plan_ids: compareIds,
              ai_summary: compareModalResult?.ai_explanation || '',
            });
            setSavedRefreshSignal((s) => s + 1);
          }}
        />
      </Modal>

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        theme={theme}
        onToggleTheme={toggleTheme}
        voiceAutoSpeak={voiceAutoSpeak}
        onToggleVoiceAutoSpeak={() => {
          const next = !voiceAutoSpeak;
          setVoiceAutoSpeak(next);
          if (!next && 'speechSynthesis' in window) window.speechSynthesis.cancel();
        }}
      />

      <Modal
        open={sampleVideoOpen}
        onClose={() => setSampleVideoOpen(false)}
        title="Sample Video Explainer Preview"
        subtitle="Code-drawn animation + voice narration (preview before connecting to all answers)"
        maxWidth="max-w-3xl"
      >
        <Suspense fallback={<div className="p-6 text-xs text-zinc-500">Loading player...</div>}>
          <SampleVideoPlayer />
        </Suspense>
      </Modal>
    </div>
  );
}

export default App;
