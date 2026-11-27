import React from 'react';
import { useLocation } from 'react-router-dom';
import { Menu, User } from 'lucide-react';
import { ThemeToggle } from '../theme/ThemeToggle';

interface HeaderProps {
  onOpenMobileMenu: () => void;
}

interface BreadcrumbItem {
  label: string;
  isCurrent?: boolean;
}

function getBreadcrumbs(pathname: string): BreadcrumbItem[] {
  if (pathname === '/') {
    return [{ label: 'Home' }, { label: 'Overview', isCurrent: true }];
  }
  if (pathname === '/analysis/new') {
    return [{ label: 'Workspace' }, { label: 'New Analysis', isCurrent: true }];
  }
  if (pathname.includes('/review')) {
    return [{ label: 'New Analysis' }, { label: 'Review', isCurrent: true }];
  }
  if (pathname.includes('/results')) {
    return [{ label: 'Analysis' }, { label: 'Results', isCurrent: true }];
  }
  if (pathname === '/history') {
    return [{ label: 'Workspace' }, { label: 'History', isCurrent: true }];
  }
  if (pathname === '/settings') {
    return [{ label: 'Workspace' }, { label: 'Settings', isCurrent: true }];
  }

  // Fallback
  const parts = pathname.split('/').filter(Boolean);
  return parts.map((part, index) => ({
    label: part.charAt(0).toUpperCase() + part.slice(1),
    isCurrent: index === parts.length - 1,
  }));
}

export const Header: React.FC<HeaderProps> = ({ onOpenMobileMenu }) => {
  const location = useLocation();
  const breadcrumbs = getBreadcrumbs(location.pathname);

  return (
    <header className="fixed top-0 left-0 lg:left-[240px] right-0 h-14 bg-[var(--color-header)] backdrop-blur-xl border-b border-[var(--color-border-default)] z-20">
      <div className="h-full max-w-[1200px] mx-auto px-4 sm:px-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          {/* Mobile hamburger menu button */}
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            className="lg:hidden p-1.5 rounded-lg text-[var(--color-text-secondary)] hover:bg-[var(--color-hover)] hover:text-[var(--color-text-primary)]"
          >
            <Menu className="w-5 h-5" />
          </button>

          {/* Route-aware breadcrumb */}
          <nav aria-label="Breadcrumb" className="flex items-center gap-2 font-body-sm text-body-sm">
            {breadcrumbs.map((crumb, idx) => (
              <React.Fragment key={crumb.label}>
                {idx > 0 && (
                  <span className="text-[var(--color-text-disabled)]" aria-hidden="true">
                    /
                  </span>
                )}
                {crumb.isCurrent ? (
                  <span
                    aria-current="page"
                    className="text-[var(--color-text-primary)] font-medium"
                  >
                    {crumb.label}
                  </span>
                ) : (
                  <span className="text-[var(--color-text-secondary)]">
                    {crumb.label}
                  </span>
                )}
              </React.Fragment>
            ))}
          </nav>
        </div>

        {/* Right side tools: ThemeToggle and User Profile icon */}
        <div className="flex items-center gap-3">
          <ThemeToggle />
          <div
            className="w-8 h-8 rounded-full bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)] flex items-center justify-center text-[var(--color-text-primary)]"
            title="User Profile"
            aria-label="User Profile"
          >
            <User className="w-[18px] h-[18px]" aria-hidden="true" />
          </div>
        </div>
      </div>
    </header>
  );
};
