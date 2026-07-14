import { LogOut, Menu, MonitorSmartphone, User } from 'lucide-react';
import { Link } from 'react-router-dom';

import { useAuth } from '../../auth/AuthProvider';
import { Avatar } from '../ui/avatar';
import { Button } from '../ui/button';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '../ui/dropdown-menu';

type Props = { onMenu: () => void };

export function Topbar({ onMenu }: Props) {
  const { user, logout } = useAuth();
  const name = user?.full_name || user?.email || '';

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-border bg-surface/95 px-4 backdrop-blur sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenu}
          aria-label="Open menu"
          className="rounded-md p-2 text-fg outline-none hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-ring/50 md:hidden"
        >
          <Menu className="size-5" aria-hidden />
        </button>
        <span className="text-sm font-medium text-muted">Dashboard</span>
      </div>

      <div className="flex items-center gap-1.5">
        <DropdownMenu>
          <DropdownMenuTrigger className="flex items-center gap-2 rounded-md p-1 pr-2 outline-none hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-ring/50">
            <Avatar name={name} />
            <span className="hidden max-w-40 truncate text-sm font-medium sm:block">{name}</span>
          </DropdownMenuTrigger>
          <DropdownMenuContent>
            <DropdownMenuItem asChild>
              <Link to="/me">
                <User className="size-4" aria-hidden /> Profile
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <Link to="/sessions">
                <MonitorSmartphone className="size-4" aria-hidden /> Sessions
              </Link>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>

        {/* Visible top-level Log out (role=button) — e2e clicks it directly */}
        <Button variant="ghost" size="sm" onClick={() => void logout()}>
          <LogOut className="size-4" aria-hidden /> Log out
        </Button>
      </div>
    </header>
  );
}
