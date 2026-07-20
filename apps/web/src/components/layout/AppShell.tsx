import { useNotificationsUnreadCount } from '@app/contracts';
import { Bell, Languages, LogOut, Moon, Sun, Sparkles, User, MonitorSmartphone, FileText, Database } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link, NavLink } from 'react-router-dom';

import { useAuth } from '../../auth/AuthProvider';
import { EntitySwitcher } from '../../features/entities/EntitySwitcher';
import { useI18n } from '../../i18n/I18nProvider';
import type { MessageKey } from '../../i18n/strings';
import { useTheme } from '../../theme/ThemeProvider';
import { cn } from '../../lib/cn';
import {
  Avatar,
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '../ui';

type NavItem = { to: string; key: MessageKey; end?: boolean };

const NAV: NavItem[] = [
  { to: '/', key: 'nav_dashboard', end: true },
  { to: '/people', key: 'nav_core_hr' },
  { to: '/time', key: 'nav_time_leave' },
  { to: '/payroll', key: 'nav_payroll' },
  { to: '/compliance', key: 'nav_compliance' },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const { t, lang, toggleLang } = useI18n();
  const { theme, toggleTheme } = useTheme();
  const name = user?.full_name || user?.email || '';
  const canManageData = user?.role === 'super_admin';
  const unread = useNotificationsUnreadCount({ query: { refetchInterval: 60_000 } });
  const unreadCount = unread.data?.unread ?? 0;

  return (
    <div className="min-h-screen bg-bg">
      <header className="sticky top-0 z-20 h-16 border-b border-border bg-surface/95 backdrop-blur">
        <div className="mx-auto flex h-full max-w-[1400px] items-center gap-4 px-10">
          <Link to="/" className="flex items-center gap-2.5" aria-label="Meridian HR home">
            <span
              className="grid size-7 place-items-center rounded-md bg-primary text-sm font-bold text-primary-fg"
              aria-hidden
            >
              M
            </span>
            <span className="text-base font-semibold tracking-tight">Meridian HR</span>
          </Link>

          <EntitySwitcher />

          <nav aria-label="primary" className="ms-2 hidden items-center gap-1 md:flex">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    'rounded-md px-3 py-1.5 text-sm font-medium text-muted hover:text-fg',
                    isActive && 'bg-accent-soft text-primary',
                  )
                }
              >
                {t(item.key)}
              </NavLink>
            ))}
          </nav>

          <div className="ms-auto flex items-center gap-1.5">
            <button
              type="button"
              onClick={toggleLang}
              className="rounded-md px-2 py-1.5 text-sm font-medium text-muted hover:bg-surface-2 hover:text-fg"
              aria-label="Toggle language"
            >
              <span className="inline-flex items-center gap-1.5">
                <Languages className="size-4" aria-hidden />
                {lang === 'en' ? 'EN | عربي' : 'عربي | EN'}
              </span>
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              className="grid size-8 place-items-center rounded-md border border-border text-muted hover:bg-surface-2 hover:text-fg"
              aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            >
              {theme === 'dark' ? <Sun className="size-4" /> : <Moon className="size-4" />}
            </button>
            <Link
              to="/notifications"
              className="relative grid size-8 place-items-center rounded-md border border-border text-muted hover:bg-surface-2 hover:text-fg"
              aria-label={`Notifications${unreadCount > 0 ? ` (${unreadCount} unread)` : ''}`}
            >
              <Bell className="size-4" />
              {unreadCount > 0 ? (
                <span className="absolute -end-1 -top-1 grid size-4 place-items-center rounded-full bg-danger text-[10px] font-semibold text-danger-fg">
                  {unreadCount > 9 ? '9+' : unreadCount}
                </span>
              ) : null}
            </Link>

            <DropdownMenu>
              <DropdownMenuTrigger
                className="rounded-full outline-none hover:opacity-90 focus-visible:ring-2 focus-visible:ring-ring/50"
                aria-label="Account menu"
              >
                <Avatar name={name} />
              </DropdownMenuTrigger>
              <DropdownMenuContent>
                <DropdownMenuItem asChild>
                  <Link to="/me">
                    <User className="size-4" aria-hidden /> {t('action_profile')}
                  </Link>
                </DropdownMenuItem>
                <DropdownMenuItem asChild>
                  <Link to="/sessions">
                    <MonitorSmartphone className="size-4" aria-hidden /> {t('action_sessions')}
                  </Link>
                </DropdownMenuItem>
                <DropdownMenuItem asChild>
                  <Link to="/documents">
                    <FileText className="size-4" aria-hidden /> {t('action_documents')}
                  </Link>
                </DropdownMenuItem>
                <DropdownMenuItem asChild>
                  <Link to="/ai">
                    <Sparkles className="size-4" aria-hidden /> {t('action_ask_ai')}
                  </Link>
                </DropdownMenuItem>
                {canManageData ? (
                  <DropdownMenuItem asChild>
                    <Link to="/data-sources">
                      <Database className="size-4" aria-hidden /> {t('action_data_sources')}
                    </Link>
                  </DropdownMenuItem>
                ) : null}
                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => void logout()}>
                  <LogOut className="size-4" aria-hidden /> {t('action_logout')}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1400px] px-10 py-8">{children}</main>
    </div>
  );
}
