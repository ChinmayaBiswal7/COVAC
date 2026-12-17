import React from 'react';
import { Cpu, Moon, Shield, Sun, Volume2, VolumeX } from 'lucide-react';
import { Badge, Modal } from '@/components/ui/Primitives';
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
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Settings"
      subtitle="Appearance, voice preferences, and platform disclosures"
    >
      <div className="space-y-5">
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

        {/* Server-managed AI status (no user API keys needed) */}
        <div className="flex items-center justify-between rounded-xl border border-zinc-200 p-4 dark:border-zinc-800">
          <div className="flex items-center gap-2.5">
            <Cpu className="h-4 w-4 text-blue-600" />
            <div>
              <p className="text-sm font-medium">COVACH AI Engine</p>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Powered securely from COVACH&apos;s servers — no personal API key required.
              </p>
            </div>
          </div>
          <Badge variant="blue">Active</Badge>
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
