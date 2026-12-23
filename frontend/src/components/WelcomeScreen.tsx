import React from 'react';
import { motion } from 'framer-motion';
import { Compass, GitCompare, HelpCircle, ShieldCheck } from 'lucide-react';
import { CovachLogo } from '@/components/ui/CovachLogo';
import { ChatInput } from '@/chat/ChatInput';
import type { ChatToolId, PolicyDocument } from '@/types/covach';

interface WelcomeScreenProps {
  onSend: (text: string) => void;
  onUploadFiles: (files: File[]) => Promise<void>;
  onSelectTool: (tool: ChatToolId) => void;
  attachedDocs: PolicyDocument[];
  onDetachDoc: (id: string) => void;
  uploading: boolean;
  sending: boolean;
}

const SUGGESTED_PROMPTS = [
  { label: 'Find health insurance for my family', icon: <ShieldCheck className="h-3.5 w-3.5 text-blue-500" /> },
  { label: 'I need ₹1 Crore term life insurance', icon: <Compass className="h-3.5 w-3.5 text-emerald-500" /> },
  { label: 'Compare insurance plans', icon: <GitCompare className="h-3.5 w-3.5 text-indigo-500" /> },
  { label: 'Explain deductibles in simple language', icon: <HelpCircle className="h-3.5 w-3.5 text-amber-500" /> },
];

export const WelcomeScreen: React.FC<WelcomeScreenProps> = ({
  onSend,
  onUploadFiles,
  onSelectTool,
  attachedDocs,
  onDetachDoc,
  uploading,
  sending,
}) => {
  return (
    <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto px-3 py-6 sm:px-4 sm:pb-10">
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.24 }}
        className="w-full max-w-2xl text-center"
      >
        <div className="mb-3 flex justify-center sm:mb-4">
          <CovachLogo size={36} showWordmark={false} />
        </div>

        <h1 className="text-[22px] font-medium tracking-tight text-zinc-900 sm:text-[28px] dark:text-zinc-100">
          Insurance, made understandable.
        </h1>

        <div className="mt-5 text-left sm:mt-7">
          <ChatInput
            centered
            onSend={onSend}
            onUploadFiles={onUploadFiles}
            onSelectTool={onSelectTool}
            attachedDocs={attachedDocs}
            onDetachDoc={onDetachDoc}
            uploading={uploading}
            disabled={sending}
            placeholder="Ask Covach anything..."
          />
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-1.5 sm:mt-5 sm:gap-2">
          {SUGGESTED_PROMPTS.map((item) => (
            <button
              key={item.label}
              onClick={() => onSend(item.label)}
              className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-zinc-200/90 bg-white px-3 py-1.5 text-left text-[11px] text-zinc-700 transition hover:border-zinc-300 hover:bg-zinc-50 sm:gap-2 sm:px-3.5 sm:py-2 sm:text-xs dark:border-zinc-800 dark:bg-zinc-900/90 dark:text-zinc-300 dark:hover:border-zinc-700 dark:hover:bg-zinc-800"
            >
              <span className="shrink-0">{item.icon}</span>
              <span className="truncate">{item.label}</span>
            </button>
          ))}
        </div>
      </motion.div>
    </div>
  );
};
