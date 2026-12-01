import React from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { Home, PlusCircle, History, Settings, X, AlertCircle } from 'lucide-react';

interface SidebarProps {
  isOpen?: boolean;
  onClose?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ isOpen = false, onClose }) => {
  const location = useLocation();

  // Navigation items: exactly Home, New Analysis, History, and Settings
  const navItems = [
    {
      to: '/',
      label: 'Home',
      icon: Home,
      isActive: location.pathname === '/',
    },
    {
      to: '/analysis/new',
      label: 'New Analysis',
      icon: PlusCircle,
      // Active on /analysis/new AND workflow routes /analysis/:id/review and /analysis/:id/results
      isActive: location.pathname.startsWith('/analysis'),
    },
    {
      to: '/history',
      label: 'History',
      icon: History,
      isActive: location.pathname === '/history',
    },
    {
      to: '/settings',
      label: 'Settings',
      icon: Settings,
      isActive: location.pathname === '/settings',
    },
  ];

  const sidebarContent = (
    <div className="h-full flex flex-col justify-between py-6 px-4">
      <div>
        {/* Logo and brand header */}
        <div className="flex items-center justify-between px-2 mb-8">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-bold flex items-center justify-center font-mono-md text-mono-md shadow-sm">
              JC
            </div>
            <span className="font-title-md text-title-md text-[var(--color-text-primary)] font-semibold tracking-tight">
              Jira Copilot
            </span>
          </div>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close navigation sidebar"
              className="lg:hidden p-1 rounded-lg text-[var(--color-text-secondary)] hover:bg-[var(--color-hover)] hover:text-[var(--color-text-primary)]"
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>

        {/* Navigation list */}
        <nav className="flex flex-col gap-1" aria-label="Main navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = item.isActive;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={onClose}
                aria-current={active ? 'page' : undefined}
                className={`flex items-center gap-3 px-4 py-2.5 rounded-lg font-label-lg text-label-lg transition-colors ${
                  active
                    ? 'bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-semibold shadow-sm'
                    : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-hover)] hover:text-[var(--color-text-primary)]'
                }`}
              >
                <Icon className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      {/* Jira Connection Status Area (Clearly labeled mock / unconfirmed status) */}
      <div className="bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)] rounded-xl p-4 shadow-sm">
        <div className="flex items-center gap-2 mb-1.5">
          <span className="w-2 h-2 rounded-full bg-[var(--color-connection-dot)] shrink-0 animate-pulse" />
          <span className="font-label-sm text-label-sm text-[var(--color-text-primary)] font-semibold uppercase tracking-wider">
            Jira Status: Mock
          </span>
        </div>
        <div className="flex items-start gap-1.5 text-[var(--color-text-secondary)] font-mono-sm text-mono-sm">
          <AlertCircle className="w-3.5 h-3.5 mt-0.5 shrink-0 text-[var(--color-connection-dot)]" aria-hidden="true" />
          <span className="truncate">Unverified backend (mock)</span>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Fixed Sidebar */}
      <aside className="hidden lg:flex fixed left-0 top-0 h-full w-[240px] bg-[var(--color-sidebar)] border-r border-[var(--color-border-default)] z-30 flex-col">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer Backdrop */}
      {isOpen && (
        <div
          className="lg:hidden fixed inset-0 bg-black/50 backdrop-blur-xs z-40 transition-opacity"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      {/* Mobile Slide-Over Drawer */}
      <aside
        className={`lg:hidden fixed left-0 top-0 h-full w-[260px] bg-[var(--color-sidebar)] border-r border-[var(--color-border-default)] z-50 transform transition-transform duration-200 ease-in-out ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
        aria-label="Mobile navigation"
      >
        {sidebarContent}
      </aside>
    </>
  );
};
