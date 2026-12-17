import React, { useEffect, useState } from 'react';
import { Check, Cpu, Moon, Shield, Sun, Volume2, VolumeX } from 'lucide-react';
import { Badge, Modal } from '@/components/ui/Primitives';
import { api } from '@/services/api';
import type { LLMSettings } from '@/types/covach';
import type { Theme } from '@/hooks/useTheme';

interface SettingsModalProps {
  open: boolean;
  onClose: () => void;
  theme: Theme;
  onToggleTheme: () => void;
  voiceAutoSpeak?: boolean;
  onToggleVoiceAutoSpeak?: () => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  open,
  onClose,
  theme,
  onToggleTheme,
  voiceAutoSpeak = false,
  onToggleVoiceAutoSpeak,
}) => {
  const [llm, setLlm] = useState<LLMSettings | null>(null);
  const [provider, setProvider] = useState('auto');
  const [geminiKey, setGeminiKey] = useState('');
  const [groqKey, setGroqKey] = useState('');
  const [openaiKey, setOpenaiKey] = useState('');
  const [savedMsg, setSavedMsg] = useState('');

  useEffect(() => {
    if (!open) return;
    api.getLLMSettings().then((res) => {
      setLlm(res);
      setProvider(res.configured_provider);
    }).catch(() => {});
  }, [open]);

  const handleSave = async () => {
    const updated = await api.updateLLMSettings({
      provider,
      gemini_api_key: geminiKey || undefined,
      groq_api_key: groqKey || undefined,
      openai_api_key: openaiKey || undefined,
    });
    setLlm(updated);
    setGeminiKey('');
    setGroqKey('');
    setOpenaiKey('');
    setSavedMsg('Saved on backend');
    setTimeout(() => setSavedMsg(''), 2500);
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Settings & AI Configuration"
      subtitle="Appearance, backend LLM provider, and safety disclosures"
    >
      <div className="space-y-6">
        {/* Theme */}
        <div className="flex items-center justify-between rounded-xl border border-zinc-200 p-4 dark:border-zinc-800">
          <div>
            <p className="text-sm font-medium">Theme</p>
            <p className="text-xs text-zinc-500">Switch between clean Light and Dark mode</p>
          </div>
          <button
            onClick={onToggleTheme}
            className="inline-flex items-center gap-2 rounded-xl border border-zinc-200 px-3 py-1.5 text-xs font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
          >
            {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            {theme === 'dark' ? 'Light Mode' : 'Dark Mode'}
          </button>
        </div>

        {/* Voice Readback */}
        {onToggleVoiceAutoSpeak && (
          <div className="flex items-center justify-between rounded-xl border border-zinc-200 p-4 dark:border-zinc-800">
            <div>
              <p className="text-sm font-medium">Automatic Voice Readback</p>
              <p className="text-xs text-zinc-500">Speak AI replies aloud automatically after responding</p>
            </div>
            <button
              onClick={onToggleVoiceAutoSpeak}
              className="inline-flex items-center gap-2 rounded-xl border border-zinc-200 px-3 py-1.5 text-xs font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
            >
              {voiceAutoSpeak ? <Volume2 className="h-4 w-4 text-blue-600" /> : <VolumeX className="h-4 w-4" />}
              {voiceAutoSpeak ? 'Voice On' : 'Voice Off'}
            </button>
          </div>
        )}

        {/* LLM Provider */}
        <div className="space-y-3 rounded-xl border border-zinc-200 p-4 dark:border-zinc-800">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Cpu className="h-4 w-4 text-blue-600" />
              <p className="text-sm font-medium">Configurable LLM Engine</p>
            </div>
            {llm && (
              <Badge variant="blue">
                Active: {llm.active_provider} ({llm.active_model})
              </Badge>
            )}
          </div>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            Keys are stored only in backend memory/environment and never exposed in frontend code. Without an external key, COVACH uses its built-in structured insurance intelligence engine.
          </p>

          <div className="grid gap-3 pt-1">
            <div>
              <label className="mb-1 block text-xs font-medium">Provider Preference</label>
              <select
                value={provider}
                onChange={(e) => setProvider(e.target.value)}
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
              >
                <option value="auto">Auto (Use configured key or Local Structured Engine)</option>
                <option value="local">Built-in Structured Engine (Offline / Deterministic)</option>
                <option value="gemini">Google Gemini</option>
                <option value="groq">Groq</option>
                <option value="openai">OpenAI-Compatible</option>
              </select>
            </div>

            <div>
              <label className="mb-1 flex items-center justify-between text-xs font-medium">
                <span>Gemini API Key</span>
                {llm?.has_gemini_key && <span className="text-emerald-600">Configured</span>}
              </label>
              <input
                type="password"
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                placeholder="Optional: enter backend Gemini key"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>

            <div>
              <label className="mb-1 flex items-center justify-between text-xs font-medium">
                <span>Groq API Key</span>
                {llm?.has_groq_key && <span className="text-emerald-600">Configured</span>}
              </label>
              <input
                type="password"
                value={groqKey}
                onChange={(e) => setGroqKey(e.target.value)}
                placeholder="Optional: enter backend Groq key"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>

            <div>
              <label className="mb-1 flex items-center justify-between text-xs font-medium">
                <span>OpenAI API Key</span>
                {llm?.has_openai_key && <span className="text-emerald-600">Configured</span>}
              </label>
              <input
                type="password"
                value={openaiKey}
                onChange={(e) => setOpenaiKey(e.target.value)}
                placeholder="Optional: enter backend OpenAI key"
                className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs dark:border-zinc-700 dark:bg-zinc-950"
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            {savedMsg && (
              <span className="inline-flex items-center gap-1 text-xs text-emerald-600">
                <Check className="h-3.5 w-3.5" />
                {savedMsg}
              </span>
            )}
            <button
              onClick={handleSave}
              className="rounded-xl bg-blue-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
            >
              Apply LLM Settings
            </button>
          </div>
        </div>

        {/* Safety notice */}
        <div className="flex items-start gap-2.5 rounded-xl bg-zinc-50 p-3.5 text-xs text-zinc-600 dark:bg-zinc-950/60 dark:text-zinc-400">
          <Shield className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" />
          <p>
            COVACH is an educational &amp; discovery prototype. Always check official insurer policy documents before purchasing.
          </p>
        </div>
      </div>
    </Modal>
  );
};
