import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { motion } from 'framer-motion';
import {
  Check,
  Copy,
  GitCompare,
  RotateCw,
  ThumbsDown,
  ThumbsUp,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { CovachLogo } from '@/components/ui/CovachLogo';
import { RichChatBlocks } from '@/chat/RichChatBlocks';
import { PlanCard } from '@/insurance/PlanCard';
import type { ChatMessage, InsurancePlan, RichBlock } from '@/types/covach';

interface MessageBubbleProps {
  message: ChatMessage;
  compareIds: string[];
  savedPlanIds: string[];
  onToggleCompare: (plan: InsurancePlan) => void;
  onViewDetails: (plan: InsurancePlan) => void;
  onToggleSave: (plan: InsurancePlan) => void;
  onOpenComparisonModal: (planIds: string[]) => void;
  onFollowUpClick: (text: string) => void;
  onUploadFiles: (files: File[]) => Promise<void>;
  uploading?: boolean;
  onRegenerate?: () => void;
  onFeedback?: (messageId: string, rating: 1 | -1) => void;
  isLastAssistant?: boolean;
}

export const MessageBubble: React.FC<MessageBubbleProps> = React.memo(({
  message,
  compareIds,
  savedPlanIds,
  onToggleCompare,
  onViewDetails,
  onToggleSave,
  onOpenComparisonModal,
  onFollowUpClick,
  onUploadFiles,
  uploading = false,
  onRegenerate,
  onFeedback,
  isLastAssistant = false,
}) => {
  const [copied, setCopied] = useState(false);
  const [rated, setRated] = useState<1 | -1 | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [selectedPhrase, setSelectedPhrase] = useState('');

  const handleTextSelection = () => {
    const sel = window.getSelection()?.toString().trim() || '';
    const words = sel.split(/\s+/).filter(Boolean);
    if (sel.length >= 2 && sel.length <= 45 && words.length <= 5) {
      setSelectedPhrase(sel);
    } else {
      setSelectedPhrase('');
    }
  };

  const isUser = message.role === 'user';
  const timeStr = new Date(message.created_at).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });

  const handleCopy = async () => {
    await navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleSpeak = () => {
    if (!('speechSynthesis' in window)) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    window.speechSynthesis.cancel();
    const plain = message.content.replace(/[#*_>`|]/g, ' ').replace(/\s+/g, ' ').trim();
    const utt = new SpeechSynthesisUtterance(plain.slice(0, 900));
    utt.rate = 1.02;
    utt.onend = () => setSpeaking(false);
    utt.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utt);
  };

  const handleRate = (val: 1 | -1) => {
    setRated(val);
    onFeedback?.(message.id, val);
  };

  if (isUser) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.18 }}
        className="flex justify-end"
      >
        <div className="max-w-[88%] break-words rounded-2xl bg-zinc-100 px-3.5 py-2.5 text-[15px] leading-relaxed text-zinc-900 sm:max-w-[82%] sm:px-4 sm:py-3 dark:bg-zinc-800 dark:text-zinc-100">
          <p className="whitespace-pre-wrap">{message.content}</p>
          <span className="mt-1 block text-right text-[10px] text-zinc-400">{timeStr}</span>
        </div>
      </motion.div>
    );
  }

  const recs = message.recommendations || [];
  const selectedRecsCount = recs.filter((r) => compareIds.includes(r.plan_id)).length;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="flex items-start gap-2.5 sm:gap-3"
    >
      <div className="mt-1 shrink-0">
        <CovachLogo size={26} showWordmark={false} />
      </div>

      <div className="min-w-0 flex-1 space-y-3">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-zinc-800 dark:text-zinc-200">Covach AI</span>
          <span className="text-[11px] text-zinc-400">{timeStr}</span>
        </div>

        {/* Markdown response or typing dots */}
        <div className="covach-prose" onMouseUp={handleTextSelection}>
          {message.isStreaming && !message.content ? (
            <div className="flex items-center gap-1.5 py-2">
              <span className="h-2 w-2 animate-bounce rounded-full bg-blue-500 [animation-delay:-0.2s]" />
              <span className="h-2 w-2 animate-bounce rounded-full bg-blue-500 [animation-delay:-0.1s]" />
              <span className="h-2 w-2 animate-bounce rounded-full bg-blue-500" />
            </div>
          ) : (
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
          )}
        </div>

        {/* Highlight-to-Explain floating action */}
        {selectedPhrase && !message.isStreaming && (
          <div>
            <button
              type="button"
              onClick={() => {
                const phrase = selectedPhrase;
                setSelectedPhrase('');
                window.getSelection()?.removeAllRanges();
                onFollowUpClick(`Explain "${phrase}" in simple words`);
              }}
              className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700 shadow-xs transition hover:bg-blue-100 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-300"
            >
              Explain &ldquo;{selectedPhrase}&rdquo;
            </button>
          </div>
        )}

        {/* Rich Inline Tool Components */}
        {!message.isStreaming && Array.isArray(message.metadata?.rich_blocks) && (
          <RichChatBlocks
            blocks={message.metadata.rich_blocks as RichBlock[]}
            onUploadFiles={onUploadFiles}
            onSendQuickMessage={onFollowUpClick}
            uploading={uploading}
          />
        )}

        {/* Interactive Recommendation Cards */}
        {recs.length > 0 && (
          <div className="space-y-3 pt-1">
            <div className="no-scrollbar -mx-1 flex snap-x snap-mandatory gap-3 overflow-x-auto px-1 pb-2 sm:mx-0 sm:grid sm:grid-cols-3 sm:overflow-visible sm:px-0">
              {recs.map((plan) => (
                <PlanCard
                  key={plan.plan_id}
                  plan={plan}
                  isSelectedForCompare={compareIds.includes(plan.plan_id)}
                  isSaved={savedPlanIds.includes(plan.plan_id)}
                  onToggleCompare={onToggleCompare}
                  onViewDetails={onViewDetails}
                  onToggleSave={onToggleSave}
                />
              ))}
            </div>

            {/* Inline Compare Trigger Bar */}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-200/90 bg-zinc-50 px-3.5 py-2.5 dark:border-zinc-800 dark:bg-zinc-900/70">
              <span className="text-xs text-zinc-600 dark:text-zinc-400">
                {compareIds.length >= 2
                  ? `${compareIds.length} plans selected for side-by-side comparison`
                  : selectedRecsCount === 1
                  ? 'Select 1 more plan to compare side-by-side'
                  : 'Compare these 3 recommendations or select specific ones'}
              </span>
              <button
                onClick={() =>
                  onOpenComparisonModal(
                    compareIds.length >= 2 ? compareIds : recs.map((r) => r.plan_id)
                  )
                }
                className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-1.5 text-xs font-medium text-white transition hover:bg-blue-700"
              >
                <GitCompare className="h-3.5 w-3.5" />
                {compareIds.length >= 2
                  ? `Compare Selected Plans (${compareIds.length})`
                  : 'Compare All 3 Plans'}
              </button>
            </div>
          </div>
        )}

        {/* Action row: copy, regenerate, feedback */}
        {!message.isStreaming && message.content && (
          <div className="flex flex-wrap items-center gap-1 pt-0.5 text-zinc-400">
            <button
              onClick={handleSpeak}
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] transition hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
            >
              {speaking ? <VolumeX className="h-3.5 w-3.5 text-blue-500" /> : <Volume2 className="h-3.5 w-3.5" />}
              {speaking ? 'Stop' : 'Listen'}
            </button>
            <button
              onClick={handleCopy}
              className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] transition hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
            {isLastAssistant && onRegenerate && (
              <button
                onClick={onRegenerate}
                className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] transition hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
              >
                <RotateCw className="h-3.5 w-3.5" />
                Regenerate
              </button>
            )}
            <button
              onClick={() => handleRate(1)}
              title="Helpful response"
              className={`rounded-lg p-1.5 transition hover:bg-zinc-100 dark:hover:bg-zinc-800 ${
                rated === 1 ? 'text-emerald-600' : 'hover:text-zinc-700 dark:hover:text-zinc-200'
              }`}
            >
              <ThumbsUp className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => handleRate(-1)}
              title="Not helpful"
              className={`rounded-lg p-1.5 transition hover:bg-zinc-100 dark:hover:bg-zinc-800 ${
                rated === -1 ? 'text-red-500' : 'hover:text-zinc-700 dark:hover:text-zinc-200'
              }`}
            >
              <ThumbsDown className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* Follow-up prompt pills */}
        {!message.isStreaming && message.follow_ups?.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-1">
            {message.follow_ups.map((f, i) => (
              <button
                key={i}
                onClick={() => onFollowUpClick(f)}
                className="rounded-full border border-zinc-200 bg-white px-3 py-1.5 text-xs text-zinc-700 transition hover:border-blue-400 hover:bg-blue-50/50 hover:text-blue-700 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:border-blue-600 dark:hover:bg-blue-950/30"
              >
                {f}
              </button>
            ))}
          </div>
        )}
      </div>
    </motion.div>
  );
});
