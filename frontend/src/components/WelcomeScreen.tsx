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
    <div className="flex flex-1 flex-col items-center justify-center px-4 pb-10">
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.24 }}
        className="w-full max-w-2xl text-center"
      >
        <div className="mb-4 flex justify-center">
          <CovachLogo size={36} showWordmark={false} />
        </div>

        <h1 className="text-2xl font-medium tracking-tight text-zinc-900 sm:text-[28px] dark:text-zinc-100">
          Insurance, made understandable.
        </h1>

        <div className="mt-7 text-left">
          <ChatInput
            centered
            onSend={onSend}
            onUploadFiles={onUploadFiles}
            onSelectTool={onSelectTool}
            attachedDocs={attachedDocs}
            onDetachDoc={onDetachDoc}
            uploading={uploading}
            disabled={sending}
            placeholder="Ask Covach, use Tools, or tap mic..."
          />
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
          {SUGGESTED_PROMPTS.map((item) => (
            <button
              key={item.label}
              onClick={() => onSend(item.label)}
              className="inline-flex items-center gap-2 rounded-full border border-zinc-200/90 bg-white px-3.5 py-2 text-xs text-zinc-700 transition hover:border-zinc-300 hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900/90 dark:text-zinc-300 dark:hover:border-zinc-700 dark:hover:bg-zinc-800"
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
        </div>
      </motion.div>
    </div>
  );
};
