import {
  Database,
  FileText,
  Home,
  MonitorSmartphone,
  Sparkles,
  User,
  type LucideIcon,
} from 'lucide-react';
import { Link, NavLink } from 'react-router-dom';

import { useAuth } from '../../auth/AuthProvider';
import { cn } from '../../lib/cn';

type NavItem = { to: string; label: string; icon: LucideIcon; end?: boolean; adminOnly?: boolean };

const NAV: NavItem[] = [
  { to: '/', label: 'Home', icon: Home, end: true },
  { to: '/documents', label: 'Documents', icon: FileText },
  { to: '/ai', label: 'Ask AI', icon: Sparkles },
  { to: '/data-sources', label: 'Data sources', icon: Database, adminOnly: true },
  { to: '/me', label: 'Profile', icon: User },
  { to: '/sessions', label: 'Sessions', icon: MonitorSmartphone },
];

type Props = { mobileOpen: boolean; onNavigate: () => void };

/**
 * The single primary navigation (one `<nav aria-label="primary">` in the DOM).
 * Fixed column on md+, off-canvas drawer on mobile (translate) — never a second
 * copy, so accessible-name lookups stay unambiguous.
 */
export function Sidebar({ mobileOpen, onNavigate }: Props) {
  const { user } = useAuth();
  const items = NAV.filter((item) => !item.adminOnly || user?.role === 'admin');
  return (
    <aside
      className={cn(
        'fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-border bg-surface transition-transform duration-200 md:translate-x-0',
        mobileOpen ? 'translate-x-0 shadow-3' : '-translate-x-full',
      )}
    >
      <Link
        to="/"
        onClick={onNavigate}
        className="flex items-center gap-2 border-b-[3px] border-b-brand-red px-4 py-4 text-lg font-bold tracking-tight text-brand-blue-deep"
      >
        App Starter
      </Link>
      <nav aria-label="primary" className="flex-1 space-y-0.5 overflow-y-auto p-3">
        {items.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium outline-none transition-colors focus-visible:ring-2 focus-visible:ring-ring/50',
                isActive
                  ? 'bg-brand-blue/10 text-brand-blue'
                  : 'text-fg hover:bg-surface-2 hover:text-brand-blue-deep',
              )
            }
          >
            <Icon className="size-4 shrink-0" aria-hidden />
            {label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
