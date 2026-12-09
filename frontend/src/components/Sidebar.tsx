import React, { useEffect, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { Home, PlusCircle, History, Settings, X } from 'lucide-react';
import { analysisService } from '../services/analysisService';
import type { ServiceHealthState, ShellConnectionStatus } from '../types/analysis';

interface SidebarProps {
  isOpen?: boolean;
  onClose?: () => void;
}

function getDotColor(state: ServiceHealthState): string {
  switch (state) {
    case 'connected':
      return 'bg-[var(--color-status-success)]';
    case 'expired':
      return 'bg-[var(--color-status-warning)]';
    case 'disconnected':
      return 'bg-[var(--color-status-error)]';
    case 'unknown':
    default:
      return 'bg-[var(--color-connection-dot)]';
  }
}

export const Sidebar: React.FC<SidebarProps> = ({ isOpen = false, onClose }) => {
  const location = useLocation();
  const [status, setStatus] = useState<ShellConnectionStatus | null>(null);

  useEffect(() => {
    let ignore = false;
    const loadStatus = () => {
      analysisService
        .getShellConnectionStatus()
        .then((next) => {
          if (!ignore) setStatus(next);
        })
        .catch(() => {
          // Connection status failures must not crash the shell
        });
    };

    loadStatus();
    return () => {
      ignore = true;
    };
  }, [location.pathname]);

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

  const connectionRows: { name: string; state: ServiceHealthState; label: string }[] = status
    ? [
        { name: 'Jira', state: status.jiraStatus, label: status.jiraLabel },
        { name: 'Wispr Flow', state: status.wisprStatus, label: status.wisprLabel },
        { name: 'Teams', state: status.teamsStatus, label: status.teamsLabel },
      ]
    : [
        { name: 'Jira', state: 'unknown', label: 'Checking...' },
        { name: 'Wispr Flow', state: 'unknown', label: 'Checking...' },
        { name: 'Teams', state: 'unknown', label: 'Checking...' },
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

      {/* Connection Status Area: Jira, Wispr Flow, and Microsoft Teams */}
      <div
        className="bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)] rounded-xl p-3.5 shadow-sm flex flex-col gap-2"
        aria-label="Integration connection status"
      >
        <div className="flex items-center justify-between">
          <span className="font-label-sm text-label-sm text-[var(--color-text-primary)] font-semibold uppercase tracking-wider">
            Connections
          </span>
          {analysisService.isMockMode && (
            <span className="px-1.5 py-0.5 rounded bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] font-mono-sm text-[10px] text-[var(--color-text-secondary)] uppercase">
              Mock
            </span>
          )}
        </div>

        <div className="flex flex-col gap-1.5">
          {connectionRows.map((row) => (
            <div key={row.name} className="flex items-center justify-between gap-2 text-xs">
              <div className="flex items-center gap-1.5 min-w-0">
                <span className={`w-2 h-2 rounded-full shrink-0 ${getDotColor(row.state)}`} />
                <span className="font-label-sm text-[var(--color-text-primary)] font-medium">
                  {row.name}
                </span>
              </div>
              <span
                className="font-mono-sm text-[11px] text-[var(--color-text-secondary)] truncate max-w-[110px]"
                title={row.label}
              >
                {row.label}
              </span>
            </div>
          ))}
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
