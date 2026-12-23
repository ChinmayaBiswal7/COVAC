import React, { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Bookmark,
  ChevronRight,
  Compass,
  GitCompare,
  HelpCircle,
  Lock,
  MessageSquare,
  Moon,
  PanelLeftClose,
  Plus,
  Scale,
  Search,
  Settings,
  Shield,
  SlidersHorizontal,
  Sun,
  Trash2,
  User,
  X,
} from 'lucide-react';
import { CovachLogo } from '@/components/ui/CovachLogo';
import { cn } from '@/components/ui/Primitives';
import type { ActiveView, ConversationSummary } from '@/types/covach';
import type { Theme } from '@/hooks/useTheme';
import type { ProfileTab } from '@/profile/ProfileDashboardPage';

interface SidebarProps {
  open: boolean;
  onClose: () => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  activeView: ActiveView;
  onSelectView: (view: ActiveView) => void;
  onOpenProfileTab: (tab: ProfileTab) => void;
  profileSummary: { full_name: string; email: string; avatar_url: string; policy_count: number };
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  onNewChat: () => void;
  onSelectConversation: (id: string) => void;
  onDeleteConversation: (id: string) => void;
  compareCount: number;
  onOpenSettings: () => void;
  onLock: () => void;
  theme: Theme;
  onToggleTheme: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  open,
  onClose,
  collapsed,
  onToggleCollapse,
  activeView,
  onSelectView,
  onOpenProfileTab,
  profileSummary,
  conversations,
  activeConversationId,
  searchQuery,
  onSearchChange,
  onNewChat,
  onSelectConversation,
  onDeleteConversation,
  compareCount,
  onOpenSettings,
  onLock,
  theme,
  onToggleTheme,
}) => {
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!accountMenuOpen) return;
    const handleClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setAccountMenuOpen(false);
      }
    };
    window.addEventListener('mousedown', handleClick);
    return () => window.removeEventListener('mousedown', handleClick);
  }, [accountMenuOpen]);

  const navItems: { id: ActiveView; label: string; icon: React.ReactNode; badge?: number }[] = [
    { id: 'explore', label: 'Explore Insurance', icon: <Compass className="h-4 w-4" /> },
    {
      id: 'compare',
      label: 'Compare Plans',
      icon: <GitCompare className="h-4 w-4" />,
      badge: compareCount > 0 ? compareCount : undefined,
    },
    { id: 'saved', label: 'Saved & Policies', icon: <Bookmark className="h-4 w-4" /> },
    { id: 'model', label: 'Covach Transparency', icon: <Scale className="h-4 w-4" /> },
  ];

  const displayName = profileSummary.full_name.trim() || 'My Covach Profile';
  const initials = (profileSummary.full_name.trim() || 'CO')
    .split(/\s+/)
    .map((s) => s[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();
  const subLabel =
    profileSummary.policy_count > 0
      ? `${profileSummary.policy_count} saved polic${profileSummary.policy_count === 1 ? 'y' : 'ies'}`
      : profileSummary.email || 'Free · Personal Vault';

  const content = (
    <aside className="flex h-full w-[min(84vw,300px)] flex-col border-r border-zinc-200/80 bg-zinc-50/95 pt-[env(safe-area-inset-top)] pb-[env(safe-area-inset-bottom)] lg:w-72 dark:border-zinc-800/80 dark:bg-zinc-950">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3.5">
        <button
          onClick={() => {
            onSelectView('chat');
            onNewChat();
          }}
          className="text-left"
        >
          <CovachLogo size={26} />
        </button>
        <button
          onClick={onToggleCollapse}
          className="hidden rounded-lg p-1.5 text-zinc-500 transition hover:bg-zinc-200/60 hover:text-zinc-900 lg:inline-flex dark:hover:bg-zinc-800 dark:hover:text-zinc-100"
          title="Minimize side panel"
          aria-label="Minimize side panel"
        >
          <PanelLeftClose className="h-4 w-4" />
        </button>
        <button
          onClick={onClose}
          className="rounded-lg p-1.5 text-zinc-500 hover:bg-zinc-200/60 lg:hidden dark:hover:bg-zinc-800"
          aria-label="Close sidebar"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* New Chat Button */}
      <div className="px-3 pb-2">
        <button
          onClick={() => {
            onSelectView('chat');
            onNewChat();
            onClose();
          }}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs font-medium text-zinc-800 shadow-2xs transition hover:border-blue-400 hover:text-blue-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:border-blue-600"
        >
          <Plus className="h-4 w-4" />
          New Chat
        </button>
      </div>

      {/* Search Conversations */}
      <div className="px-3 pb-2">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search conversations..."
            className="w-full rounded-xl border border-zinc-200/80 bg-white py-1.5 pl-8 pr-3 text-xs text-zinc-800 placeholder:text-zinc-400 focus:border-blue-500 focus:outline-none dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-200"
          />
        </div>
      </div>

      {/* Primary Workspace Navigation */}
      <div className="space-y-0.5 px-2.5 pb-3">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => {
              onSelectView(item.id);
              onClose();
            }}
            className={cn(
              'flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-xs font-medium transition',
              activeView === item.id
                ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
                : 'text-zinc-600 hover:bg-zinc-200/50 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-900 dark:hover:text-zinc-100'
            )}
          >
            <span className="flex items-center gap-2.5">
              {item.icon}
              {item.label}
            </span>
            {item.badge !== undefined && (
              <span className="rounded-full bg-blue-600 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                {item.badge}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Chat History */}
      <div className="flex-1 overflow-y-auto border-t border-zinc-200/70 px-2.5 pt-3 dark:border-zinc-800/80">
        <p className="mb-2 px-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
          Chat History
        </p>
        {conversations.length === 0 ? (
          <p className="px-2 py-2 text-xs text-zinc-400">No conversations yet.</p>
        ) : (
          <div className="space-y-0.5">
            {conversations.map((conv) => {
              const active = activeView === 'chat' && activeConversationId === conv.id;
              return (
                <div
                  key={conv.id}
                  className={cn(
                    'group flex items-center justify-between rounded-xl px-2.5 py-2 text-xs transition',
                    active
                      ? 'bg-zinc-200/70 font-medium text-zinc-900 dark:bg-zinc-800 dark:text-zinc-100'
                      : 'text-zinc-600 hover:bg-zinc-200/40 dark:text-zinc-400 dark:hover:bg-zinc-900'
                  )}
                >
                  <button
                    onClick={() => {
                      onSelectView('chat');
                      onSelectConversation(conv.id);
                      onClose();
                    }}
                    className="flex min-w-0 flex-1 items-center gap-2 text-left"
                  >
                    <MessageSquare className="h-3.5 w-3.5 shrink-0 opacity-60" />
                    <span className="truncate">{conv.title}</span>
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteConversation(conv.id);
                    }}
                    title="Delete conversation"
                    aria-label={`Delete conversation ${conv.title}`}
                    className="ml-1 rounded p-1 text-zinc-400 opacity-0 transition hover:text-red-500 focus:opacity-100 group-hover:opacity-100 group-focus-within:opacity-100"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* ChatGPT-Style Bottom Account Profile Bar + Floating Popover Menu */}
      <div ref={menuRef} className="relative border-t border-zinc-200/70 p-2.5 dark:border-zinc-800/80">
        <AnimatePresence>
          {accountMenuOpen && (
            <motion.div
              initial={{ opacity: 0, y: 8, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8, scale: 0.97 }}
              transition={{ duration: 0.14 }}
              className="absolute bottom-full left-2.5 right-2.5 z-50 mb-2 overflow-hidden rounded-2xl border border-zinc-200 bg-white p-1.5 shadow-2xl dark:border-zinc-700/80 dark:bg-zinc-900"
            >
              {/* Popover Header */}
              <button
                type="button"
                onClick={() => {
                  setAccountMenuOpen(false);
                  onOpenProfileTab('overview');
                  onClose();
                }}
                className="flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-left transition hover:bg-zinc-100 dark:hover:bg-zinc-800"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  {profileSummary.avatar_url ? (
                    <img src={profileSummary.avatar_url} alt={displayName} className="h-8 w-8 shrink-0 rounded-full object-cover" />
                  ) : (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-amber-400 text-xs font-bold text-zinc-950">
                      {initials}
                    </div>
                  )}
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-zinc-900 dark:text-zinc-100">{displayName}</p>
                    <p className="truncate text-[11px] text-zinc-500 dark:text-zinc-400">{subLabel}</p>
                  </div>
                </div>
                <ChevronRight className="h-4 w-4 shrink-0 text-zinc-400" />
              </button>

              <div className="my-1 border-t border-zinc-100 dark:border-zinc-800" />

              <button
                type="button"
                onClick={() => {
                  setAccountMenuOpen(false);
                  onOpenProfileTab('policies');
                  onClose();
                }}
                className="flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs text-zinc-700 transition hover:bg-zinc-100 dark:text-zinc-200 dark:hover:bg-zinc-800"
              >
                <Shield className="h-4 w-4 text-zinc-500" />
                My Insurance
              </button>

              <button
                type="button"
                onClick={() => {
                  setAccountMenuOpen(false);
                  onOpenProfileTab('preferences');
                  onClose();
                }}
                className="flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs text-zinc-700 transition hover:bg-zinc-100 dark:text-zinc-200 dark:hover:bg-zinc-800"
              >
                <SlidersHorizontal className="h-4 w-4 text-zinc-500" />
                Personalization
              </button>

              <button
                type="button"
                onClick={() => {
                  setAccountMenuOpen(false);
                  onOpenProfileTab('overview');
                  onClose();
                }}
                className="flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs text-zinc-700 transition hover:bg-zinc-100 dark:text-zinc-200 dark:hover:bg-zinc-800"
              >
                <User className="h-4 w-4 text-zinc-500" />
                Profile
              </button>

              <div className="flex items-center justify-between rounded-xl px-2.5 py-1 text-xs text-zinc-700 hover:bg-zinc-100 dark:text-zinc-200 dark:hover:bg-zinc-800">
                <button
                  type="button"
                  onClick={() => {
                    setAccountMenuOpen(false);
                    onOpenSettings();
                  }}
                  className="flex flex-1 items-center gap-2.5 py-1 text-left"
                >
                  <Settings className="h-4 w-4 text-zinc-500" />
                  Settings
                </button>
                <button
                  type="button"
                  onClick={onToggleTheme}
                  title={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
                  className="rounded-lg p-1 text-zinc-500 hover:bg-zinc-200 dark:hover:bg-zinc-700"
                >
                  {theme === 'dark' ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
                </button>
              </div>

              <div className="my-1 border-t border-zinc-100 dark:border-zinc-800" />

              <button
                type="button"
                onClick={() => {
                  setAccountMenuOpen(false);
                  onSelectView('model');
                  onClose();
                }}
                className="flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-xs text-zinc-700 transition hover:bg-zinc-100 dark:text-zinc-200 dark:hover:bg-zinc-800"
              >
                <span className="flex items-center gap-2.5">
                  <HelpCircle className="h-4 w-4 text-zinc-500" />
                  Transparency & Help
                </span>
                <ChevronRight className="h-3.5 w-3.5 text-zinc-400" />
              </button>

              <button
                type="button"
                onClick={() => {
                  setAccountMenuOpen(false);
                  onLock();
                }}
                className="flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-xs text-zinc-700 transition hover:bg-zinc-100 dark:text-zinc-200 dark:hover:bg-zinc-800"
              >
                <span className="flex items-center gap-2.5">
                  <Lock className="h-4 w-4 text-zinc-500" />
                  Sign Out
                </span>
              </button>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Bottom Profile Pill Trigger (matches ChatGPT layout) */}
        <div
          className={cn(
            'flex items-center justify-between gap-2 rounded-xl px-2 py-1.5 transition',
            activeView === 'profile' || accountMenuOpen
              ? 'bg-zinc-200/70 dark:bg-zinc-800/90'
              : 'hover:bg-zinc-200/50 dark:hover:bg-zinc-900'
          )}
        >
          <button
            type="button"
            onClick={() => setAccountMenuOpen((o) => !o)}
            className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
          >
            {profileSummary.avatar_url ? (
              <img src={profileSummary.avatar_url} alt={displayName} className="h-8 w-8 shrink-0 rounded-full object-cover" />
            ) : (
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-amber-400 text-xs font-bold text-zinc-950">
                {initials}
              </div>
            )}
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-zinc-900 dark:text-zinc-100">{displayName}</p>
              <p className="truncate text-[10px] text-zinc-500 dark:text-zinc-400">{subLabel}</p>
            </div>
          </button>

          <button
            type="button"
            onClick={() => {
              setAccountMenuOpen(false);
              onOpenProfileTab('overview');
              onClose();
            }}
            className="shrink-0 rounded-full border border-zinc-300 bg-white px-2.5 py-1 text-[11px] font-medium text-zinc-800 transition hover:border-blue-500 hover:text-blue-600 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-200 dark:hover:border-blue-500"
          >
            Profile
          </button>
        </div>
      </div>
    </aside>
  );

  return (
    <>
      {/* Desktop collapsible sidebar with smooth width animation */}
      <motion.div
        initial={false}
        animate={{ width: collapsed ? 0 : 288, opacity: collapsed ? 0 : 1 }}
        transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
        className="hidden h-full shrink-0 overflow-hidden lg:block"
        aria-hidden={collapsed}
      >
        <div className="h-full w-72">{content}</div>
      </motion.div>

      {/* Mobile slide-over drawer */}
      <AnimatePresence>
        {open && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.18 }}
              onClick={onClose}
              className="fixed inset-0 bg-zinc-950/45 backdrop-blur-[1px]"
            />
            <motion.div
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
              className="relative z-10 h-full"
            >
              {content}
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </>
  );
};
