import React, { useEffect, useRef, useState } from 'react';
import {
  Activity,
  ArrowLeftRight,
  ArrowUp,
  AudioLines,
  BadgeCheck,
  Calculator,
  CalendarClock,
  FileSearch,
  FileText,
  LifeBuoy,
  Loader2,
  Mic,
  MicOff,
  Plus,
  Scale,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Sparkles,
  TrendingUp,
  Wrench,
  X,
} from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';
import { cn } from '@/components/ui/Primitives';
import type { ChatToolId, PolicyDocument } from '@/types/covach';

interface SpeechRecognitionAlternative {
  transcript: string;
}

interface SpeechRecognitionResult {
  isFinal: boolean;
  0: SpeechRecognitionAlternative;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResult>;
}

interface SpeechRecognitionInstance {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export const CHAT_TOOLS: {
  id: ChatToolId;
  title: string;
  description: string;
  icon: React.ReactNode;
}[] = [
  {
    id: 'health_check',
    title: 'Insurance Health Check',
    description: 'Review existing coverage & spot gaps or overlaps',
    icon: <Activity className="h-4 w-4 text-blue-600" />,
  },
  {
    id: 'policy_compare',
    title: 'Compare Policies',
    description: 'Upload 2+ policy PDFs for side-by-side analysis',
    icon: <ArrowLeftRight className="h-4 w-4 text-indigo-600" />,
  },
  {
    id: 'policy_analyzer',
    title: 'Policy Analyzer',
    description: 'Upload a policy & ask about coverage or clauses',
    icon: <FileSearch className="h-4 w-4 text-emerald-600" />,
  },
  {
    id: 'claim_assistant',
    title: 'Claim Assistant',
    description: 'Get claim checklists, next steps & rejection help',
    icon: <LifeBuoy className="h-4 w-4 text-sky-600" />,
  },
  {
    id: 'red_flag_scanner',
    title: 'Policy Red Flag Scanner',
    description: 'Highlight exclusions, waiting periods & sub-limits',
    icon: <ShieldAlert className="h-4 w-4 text-amber-500" />,
  },
  {
    id: 'what_if_simulator',
    title: 'What-If Simulator',
    description: 'Test budgets, coverage limits & family scope',
    icon: <Sliders className="h-4 w-4 text-violet-600" />,
  },
  {
    id: 'financial_compare',
    title: 'Financial Outcome Compare',
    description: 'IRR, total premiums, surrender, tax & inflation comparison',
    icon: <TrendingUp className="h-4 w-4 text-cyan-600" />,
  },
  {
    id: 'value_calculator',
    title: 'Value Created Calculator',
    description: 'Baseline vs alternative + 10% prototype fee model',
    icon: <Calculator className="h-4 w-4 text-emerald-600" />,
  },
  {
    id: 'verified_discovery',
    title: 'Verified Product Directory',
    description: 'Official insurer portals, wordings & data boundaries',
    icon: <BadgeCheck className="h-4 w-4 text-blue-600" />,
  },
  {
    id: 'family_risk',
    title: 'Family & Risk Audit',
    description: 'Coverage adequacy, affordability & surrender risks',
    icon: <Scale className="h-4 w-4 text-rose-600" />,
  },
  {
    id: 'renewal_grievance',
    title: 'Renewal & Grievance Help',
    description: 'Expiry rules, complaint drafts & IRDAI Ombudsman',
    icon: <CalendarClock className="h-4 w-4 text-orange-500" />,
  },
  {
    id: 'purchase_guide',
    title: 'Purchase & Onboarding Guide',
    description: 'Proposal checklist, disclosures & free-look steps',
    icon: <ShieldCheck className="h-4 w-4 text-teal-600" />,
  },
];

interface ChatInputProps {
  onSend: (text: string) => void;
  onUploadFiles: (files: File[]) => Promise<void>;
  onSelectTool: (tool: ChatToolId) => void;
  attachedDocs: PolicyDocument[];
  onDetachDoc: (id: string) => void;
  activeTool?: string | null;
  disabled?: boolean;
  uploading?: boolean;
  placeholder?: string;
  centered?: boolean;
  showDisclaimer?: boolean;
}

export const ChatInput: React.FC<ChatInputProps> = ({
  onSend,
  onUploadFiles,
  onSelectTool,
  attachedDocs,
  onDetachDoc,
  activeTool,
  disabled = false,
  uploading = false,
  placeholder = 'Ask Covach anything...',
  centered = false,
  showDisclaimer = false,
}) => {
  const [text, setText] = useState('');
  const [toolsOpen, setToolsOpen] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceError, setVoiceError] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const toolsPopoverRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const spokenTextRef = useRef('');

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop();
    };
  }, []);

  useEffect(() => {
    if (!toolsOpen) return;
    const handleOutside = (e: MouseEvent) => {
      if (toolsPopoverRef.current && !toolsPopoverRef.current.contains(e.target as Node)) {
        setToolsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, [toolsOpen]);

  const handleSubmit = (overrideText?: string) => {
    const trimmed = (overrideText ?? text).trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setText('');
    spokenTextRef.current = '';
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setText(e.target.value);
    const el = textareaRef.current;
    if (el) {
      el.style.height = 'auto';
      el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    e.target.value = '';
    if (!files.length) return;
    await onUploadFiles(files);
  };

  const toggleVoiceInput = () => {
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }

    const SpeechCtor =
      (window as unknown as { SpeechRecognition?: new () => SpeechRecognitionInstance; webkitSpeechRecognition?: new () => SpeechRecognitionInstance })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => SpeechRecognitionInstance })
        .webkitSpeechRecognition;

    if (!SpeechCtor) {
      setVoiceError('Voice input requires Chrome or Edge.');
      setTimeout(() => setVoiceError(''), 3000);
      return;
    }

    setVoiceError('');
    spokenTextRef.current = '';
    const rec = new SpeechCtor();
    rec.continuous = false;
    rec.interimResults = true;
    rec.lang = 'en-IN';

    rec.onresult = (event: SpeechRecognitionEventLike) => {
      let combined = '';
      for (let i = 0; i < event.results.length; i++) {
        combined += event.results[i][0].transcript;
      }
      const cleaned = combined.trim();
      spokenTextRef.current = cleaned;
      setText(cleaned);
    };

    rec.onerror = () => {
      setListening(false);
      setVoiceError('Could not hear microphone clearly. Try again.');
      setTimeout(() => setVoiceError(''), 2800);
    };

    rec.onend = () => {
      setListening(false);
      const finalSpoken = spokenTextRef.current.trim();
      if (finalSpoken) {
        handleSubmit(finalSpoken);
      }
    };

    recognitionRef.current = rec;
    setListening(true);
    rec.start();
  };

  return (
    <div className={cn('relative w-full', centered ? 'max-w-2xl' : 'mx-auto max-w-3xl')} ref={toolsPopoverRef}>
      {/* Tools Popover */}
      <AnimatePresence>
        {toolsOpen && (
          <motion.div
            initial={{ opacity: 0, y: 8, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.98 }}
            transition={{ duration: 0.15 }}
            className={cn(
              'absolute left-0 z-30 max-h-[60dvh] w-full max-w-lg overflow-y-auto rounded-2xl border border-zinc-200 bg-white p-2.5 shadow-xl dark:border-zinc-800 dark:bg-zinc-900',
              centered ? 'top-full mt-2' : 'bottom-full mb-2.5'
            )}
          >
            <div className="mb-1.5 flex items-center justify-between px-2 py-1">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                <Sparkles className="h-3 w-3 text-blue-500" />
                Covach Chat Tools
              </span>
              <button
                type="button"
                onClick={() => setToolsOpen(false)}
                className="rounded-md p-1 text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="grid gap-1 sm:grid-cols-2">
              {CHAT_TOOLS.map((tool) => (
                <button
                  key={tool.id}
                  type="button"
                  onClick={() => {
                    setToolsOpen(false);
                    onSelectTool(tool.id);
                  }}
                  className={cn(
                    'flex items-start gap-2.5 rounded-xl p-2.5 text-left transition hover:bg-zinc-100/80 dark:hover:bg-zinc-800/80',
                    activeTool === tool.id && 'bg-blue-50/80 ring-1 ring-blue-500/30 dark:bg-blue-950/40'
                  )}
                >
                  <div className="mt-0.5 shrink-0 rounded-lg bg-zinc-100 p-1.5 dark:bg-zinc-800">
                    {tool.icon}
                  </div>
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-zinc-900 dark:text-zinc-100">{tool.title}</p>
                    <p className="mt-0.5 line-clamp-2 text-[11px] leading-snug text-zinc-500 dark:text-zinc-400">
                      {tool.description}
                    </p>
                  </div>
                </button>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Attached Document Chips */}
      {attachedDocs.length > 0 && (
        <div className="mb-2 flex flex-wrap gap-1.5">
          {attachedDocs.map((doc) => (
            <div
              key={doc.id}
              className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50/80 px-3 py-1 text-xs text-blue-800 dark:border-blue-800/70 dark:bg-blue-950/50 dark:text-blue-200"
            >
              <FileText className="h-3.5 w-3.5" />
              <span className="max-w-[180px] truncate font-medium">{doc.filename}</span>
              <span className="text-[11px] opacity-75">({doc.page_count}p)</span>
              <button
                type="button"
                onClick={() => onDetachDoc(doc.id)}
                className="rounded-full p-0.5 hover:bg-blue-200/60 dark:hover:bg-blue-900"
                title="Remove attachment"
              >
                <X className="h-3 w-3" />
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Sleek Pill Input Bar */}
      <div
        className={cn(
          'relative flex items-center gap-1 rounded-[28px] border bg-white px-2 py-1.5 shadow-sm transition sm:gap-1.5 sm:px-3 sm:py-2 dark:bg-zinc-900',
          listening
            ? 'border-blue-500 ring-2 ring-blue-500/25'
            : 'border-zinc-200/90 focus-within:border-zinc-400 focus-within:shadow-md dark:border-zinc-800 dark:focus-within:border-zinc-600'
        )}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md,application/pdf,image/png,image/jpeg,image/webp,text/plain"
          multiple
          className="hidden"
          onChange={handleFileChange}
        />

        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading || disabled}
          aria-label="Upload policy PDF or image"
          title="Upload policy PDF or image (.pdf, .png, .jpg, .webp)"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900 disabled:opacity-40 sm:h-8 sm:w-8 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100"
        >
          {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
        </button>

        <button
          type="button"
          onClick={() => setToolsOpen((o) => !o)}
          disabled={disabled}
          aria-label="Tools"
          className={cn(
            'inline-flex h-9 shrink-0 items-center justify-center gap-1.5 rounded-full px-2.5 text-xs font-medium transition sm:h-8',
            toolsOpen || activeTool
              ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
              : 'text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800'
          )}
        >
          <Wrench className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Tools</span>
        </button>

        <textarea
          ref={textareaRef}
          rows={1}
          value={text}
          onChange={handleInput}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          placeholder={listening ? 'Listening... speak naturally' : placeholder}
          className="max-h-36 min-h-[28px] min-w-0 flex-1 resize-none bg-transparent py-1 pl-0.5 text-[16px] leading-6 text-zinc-900 placeholder:text-zinc-400 focus:outline-none sm:pl-1 sm:text-[15px] dark:text-zinc-100 dark:placeholder:text-zinc-500"
        />

        <button
          type="button"
          onClick={toggleVoiceInput}
          disabled={disabled}
          aria-label={listening ? 'Stop listening and send' : 'Speak to Covach AI'}
          title={listening ? 'Stop listening & send' : 'Speak to Covach AI'}
          className={cn(
            'h-9 w-9 shrink-0 items-center justify-center rounded-full transition sm:h-8 sm:w-8',
            text.trim() || listening ? 'flex' : 'hidden sm:flex',
            listening
              ? 'animate-pulse bg-red-500 text-white'
              : 'text-zinc-500 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100'
          )}
        >
          {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
        </button>

        <button
          type="button"
          onClick={() => (text.trim() ? handleSubmit() : toggleVoiceInput())}
          disabled={disabled}
          aria-label={text.trim() ? 'Send message' : 'Start voice input'}
          className={cn(
            'flex h-9 w-9 shrink-0 items-center justify-center rounded-full transition sm:h-8 sm:w-8',
            text.trim() && !disabled
              ? 'bg-blue-600 text-white hover:bg-blue-700'
              : 'bg-zinc-900 text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-white'
          )}
        >
          {text.trim() ? <ArrowUp className="h-4 w-4" /> : <AudioLines className="h-4 w-4" />}
        </button>
      </div>

      {voiceError && <p className="mt-1.5 text-center text-xs text-amber-500">{voiceError}</p>}

      {showDisclaimer && (
        <p className="mt-2 text-center text-[11px] text-zinc-400 dark:text-zinc-500">
          Demo &amp; Kaggle reference data only — check official insurer documents before buying.
        </p>
      )}
    </div>
  );
};
