import type { ReactNode } from 'react';

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-bg px-4 py-10">
      <div className="mb-6 text-2xl font-bold tracking-tight text-brand-blue-deep">Meridian HR</div>
      <div className="w-full max-w-sm">{children}</div>
      <footer className="mt-8 text-xs text-muted">
        © {new Date().getFullYear()} Meridian HR
      </footer>
    </div>
  );
}
