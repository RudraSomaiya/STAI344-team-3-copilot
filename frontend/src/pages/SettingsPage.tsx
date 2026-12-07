import React from 'react';
import { Check, Info, Moon, Sun } from 'lucide-react';
import { useTheme } from '../theme/useTheme';

export const SettingsPage: React.FC = () => {
  const { theme, setTheme } = useTheme();
  const isLight = theme === 'light';
  const isDark = theme === 'dark';

  const handleSelectTheme = (
    target: 'light' | 'dark',
    e: React.MouseEvent<HTMLElement>,
  ) => {
    if (theme === target) return;
    const rect = e.currentTarget.getBoundingClientRect();
    setTheme(target, {
      x: rect.left + rect.width / 2,
      y: rect.top + rect.height / 2,
    });
  };

  return (
    <div className="w-full max-w-[1200px] mx-auto py-8 flex flex-col gap-8">
      {/* Title Area */}
      <div className="flex flex-col gap-1">
        <h1 className="font-headline-lg text-headline-lg text-[var(--color-text-primary)] tracking-tight">
          Settings
        </h1>
        <p className="font-body-md text-body-md text-[var(--color-text-secondary)] max-w-xl">
          Manage application appearance and personal interface theme preferences.
        </p>
      </div>

      {/* Main Section: Appearance */}
      <div className="flex flex-col gap-5">
        <div className="flex flex-col gap-1">
          <span className="font-label-sm text-label-sm text-[var(--color-brand-plum)] uppercase tracking-widest font-semibold">
            Appearance
          </span>
          <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] max-w-2xl">
            Choose how Jira Copilot renders surfaces, contrast levels, and interactive elements across your workspace.
          </p>
        </div>

        {/* Theme Selector Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-stretch">
          {/* Card 1: Alabaster Plum (Light Theme) */}
          <div
            role="radio"
            aria-checked={isLight}
            tabIndex={0}
            onClick={(e) => handleSelectTheme('light', e)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                if (!isLight) {
                  const rect = e.currentTarget.getBoundingClientRect();
                  setTheme('light', {
                    x: rect.left + rect.width / 2,
                    y: rect.top + rect.height / 2,
                  });
                }
              }
            }}
            className={`group relative flex flex-col justify-between rounded-xl p-6 transition-all duration-200 cursor-pointer ${
              isLight
                ? 'bg-[var(--color-card)] border-2 border-[var(--color-primary-accent)] ring-2 ring-[var(--color-primary-accent)]/20 shadow-md'
                : 'bg-[var(--color-card)] border border-[var(--color-border-default)] hover:bg-[var(--color-hover)]/40 shadow-xs'
            }`}
          >
            <div className="flex flex-col gap-4">
              {/* Header inside card */}
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]">
                    Alabaster Plum
                  </span>
                  {isLight ? (
                    <span className="font-mono-sm text-mono-sm px-2.5 py-0.5 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-semibold">
                      Active Theme
                    </span>
                  ) : (
                    <span className="font-mono-sm text-mono-sm px-2 py-0.5 rounded-full bg-[var(--color-surface-container)] text-[var(--color-text-secondary)] border border-[var(--color-border-subtle)]">
                      Light
                    </span>
                  )}
                </div>

                {isLight ? (
                  <div className="w-5 h-5 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] flex items-center justify-center shadow-xs">
                    <Check className="w-3.5 h-3.5" strokeWidth={2.5} aria-hidden="true" />
                  </div>
                ) : (
                  <div className="w-5 h-5 rounded-full border border-[var(--color-border-strong)] group-hover:border-[var(--color-brand-plum)] transition-colors" />
                )}
              </div>

              {/* Mini UI Preview Schematic: Light Theme */}
              <div className="w-full h-36 rounded-lg bg-[#FFF7FC] p-3 flex gap-2.5 overflow-hidden shadow-inner border border-[#E8DCE8] select-none pointer-events-none">
                <div className="w-16 h-full rounded bg-[#FDEFFF] p-1.5 flex flex-col justify-between border-r border-[#E8DCE8]/60">
                  <div className="flex flex-col gap-1.5">
                    <div className="w-4 h-4 rounded bg-[#C5DE3D]" />
                    <div className="w-10 h-1.5 rounded-full bg-[#E7D4EC]" />
                    <div className="w-8 h-1.5 rounded-full bg-[#E7D4EC]" />
                    <div className="w-9 h-1.5 rounded-full bg-[#E7D4EC]" />
                  </div>
                  <div className="w-full h-2 rounded bg-[#EFDCF4]" />
                </div>
                <div className="flex-1 h-full flex flex-col gap-2">
                  <div className="w-full h-3 rounded bg-[#FFFFFF] flex items-center justify-between px-1.5 border border-[#E8DCE8]">
                    <div className="w-12 h-1 rounded-full bg-[#E7D4EC]" />
                    <div className="w-2 h-2 rounded-full bg-[#576500]" />
                  </div>
                  <div className="flex-1 flex flex-col gap-1.5">
                    <div className="w-full bg-[#FFFFFF] rounded p-1.5 flex flex-col gap-1 shadow-xs border border-[#E8DCE8]/60">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[8px] leading-tight text-[#201325] font-bold">
                          CORE-104
                        </span>
                        <div className="w-8 h-1.5 rounded-full bg-[#C5DE3D]" />
                      </div>
                      <div className="w-3/4 h-1 rounded-full bg-[#EFDCF4]" />
                    </div>
                    <div className="w-full bg-[#FFFFFF] rounded p-1.5 flex flex-col gap-1 shadow-xs border border-[#E8DCE8]/60">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[8px] leading-tight text-[#201325] font-bold">
                          CORE-105
                        </span>
                        <div className="w-6 h-1.5 rounded-full bg-[#EFDCF4]" />
                      </div>
                      <div className="w-1/2 h-1 rounded-full bg-[#EFDCF4]" />
                    </div>
                  </div>
                </div>
              </div>

              <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                Crisp alabaster surfaces with plum typography and high-clarity contrast for daytime sprint planning.
              </p>
            </div>

            {/* Bottom Action Area */}
            <div className="pt-4 mt-4 flex items-center justify-between border-t border-[var(--color-border-subtle)]">
              <span className="font-label-sm text-label-sm text-[var(--color-text-secondary)]">
                Mode 01
              </span>
              {isLight ? (
                <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-semibold shadow-xs">
                  <Check className="w-4 h-4" aria-hidden="true" />
                  <span>Selected</span>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleSelectTheme('light', e);
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-surface-container)] hover:bg-[var(--color-hover)] text-[var(--color-text-primary)] font-label-lg text-label-lg font-medium transition-colors border border-[var(--color-border-default)] cursor-pointer"
                >
                  <Sun className="w-4 h-4 text-[var(--color-brand-plum)]" aria-hidden="true" />
                  <span>Switch to Alabaster Plum</span>
                </button>
              )}
            </div>
          </div>

          {/* Card 2: Void Aubergine (Dark Theme) */}
          <div
            role="radio"
            aria-checked={isDark}
            tabIndex={0}
            onClick={(e) => handleSelectTheme('dark', e)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                if (!isDark) {
                  const rect = e.currentTarget.getBoundingClientRect();
                  setTheme('dark', {
                    x: rect.left + rect.width / 2,
                    y: rect.top + rect.height / 2,
                  });
                }
              }
            }}
            className={`group relative flex flex-col justify-between rounded-xl p-6 transition-all duration-200 cursor-pointer ${
              isDark
                ? 'bg-[var(--color-card)] border-2 border-[var(--color-primary-accent)] ring-2 ring-[var(--color-primary-accent)]/20 shadow-md'
                : 'bg-[var(--color-card)] border border-[var(--color-border-default)] hover:bg-[var(--color-hover)]/40 shadow-xs'
            }`}
          >
            <div className="flex flex-col gap-4">
              {/* Header inside card */}
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]">
                    Void Aubergine
                  </span>
                  {isDark ? (
                    <span className="font-mono-sm text-mono-sm px-2.5 py-0.5 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-semibold">
                      Active Theme
                    </span>
                  ) : (
                    <span className="font-mono-sm text-mono-sm px-2 py-0.5 rounded-full bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] border border-[var(--color-border-subtle)]">
                      Dark
                    </span>
                  )}
                </div>

                {isDark ? (
                  <div className="w-5 h-5 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] flex items-center justify-center shadow-xs">
                    <Check className="w-3.5 h-3.5" strokeWidth={2.5} aria-hidden="true" />
                  </div>
                ) : (
                  <div className="w-5 h-5 rounded-full border border-[var(--color-border-strong)] group-hover:border-[var(--color-brand-plum)] transition-colors" />
                )}
              </div>

              {/* Mini UI Preview Schematic: Dark Theme */}
              <div className="w-full h-36 rounded-lg bg-[#0E0712] p-3 flex gap-2.5 overflow-hidden shadow-inner border border-[#2C1D36] select-none pointer-events-none">
                <div className="w-16 h-full rounded bg-[#160D1E] p-1.5 flex flex-col justify-between border-r border-[#2C1D36]/60">
                  <div className="flex flex-col gap-1.5">
                    <div className="w-4 h-4 rounded bg-[#C5DE3D]" />
                    <div className="w-10 h-1.5 rounded-full bg-[#352344]" />
                    <div className="w-8 h-1.5 rounded-full bg-[#352344]" />
                    <div className="w-9 h-1.5 rounded-full bg-[#352344]" />
                  </div>
                  <div className="w-full h-2 rounded bg-[#2C1D36]" />
                </div>
                <div className="flex-1 h-full flex flex-col gap-2">
                  <div className="w-full h-3 rounded bg-[#1C1224] flex items-center justify-between px-1.5 border border-[#2C1D36]">
                    <div className="w-12 h-1 rounded-full bg-[#352344]" />
                    <div className="w-2 h-2 rounded-full bg-[#C5DE3D]" />
                  </div>
                  <div className="flex-1 flex flex-col gap-1.5">
                    <div className="w-full bg-[#1C1224] rounded p-1.5 flex flex-col gap-1 shadow-xs border border-[#2C1D36]">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[8px] leading-tight text-[#F6EDF8] font-bold">
                          CORE-412
                        </span>
                        <div className="w-8 h-1.5 rounded-full bg-[#C5DE3D]" />
                      </div>
                      <div className="w-3/4 h-1 rounded-full bg-[#352344]" />
                    </div>
                    <div className="w-full bg-[#1C1224] rounded p-1.5 flex flex-col gap-1 shadow-xs border border-[#2C1D36]">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[8px] leading-tight text-[#F6EDF8] font-bold">
                          CORE-413
                        </span>
                        <div className="w-6 h-1.5 rounded-full bg-[#352344]" />
                      </div>
                      <div className="w-1/2 h-1 rounded-full bg-[#352344]" />
                    </div>
                  </div>
                </div>
              </div>

              <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                Deep void tones engineered for low-light environments and extended review sessions.
              </p>
            </div>

            {/* Bottom Action Area */}
            <div className="pt-4 mt-4 flex items-center justify-between border-t border-[var(--color-border-subtle)]">
              <span className="font-label-sm text-label-sm text-[var(--color-text-secondary)]">
                Mode 02
              </span>
              {isDark ? (
                <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-semibold shadow-xs">
                  <Check className="w-4 h-4" aria-hidden="true" />
                  <span>Selected</span>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleSelectTheme('dark', e);
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-surface-container)] hover:bg-[var(--color-hover)] text-[var(--color-text-primary)] font-label-lg text-label-lg font-medium transition-colors border border-[var(--color-border-default)] cursor-pointer"
                >
                  <Moon className="w-4 h-4 text-[var(--color-brand-plum)]" aria-hidden="true" />
                  <span>Switch to Void Aubergine</span>
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Quiet Reassurance Footer Note */}
      <div className="p-4 rounded-xl bg-[var(--color-surface-container)] border border-[var(--color-border-default)] flex items-start gap-3 max-w-3xl shadow-xs">
        <Info className="w-5 h-5 text-[var(--color-brand-plum)] mt-0.5 shrink-0" aria-hidden="true" />
        <div className="flex flex-col gap-0.5">
          <span className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold">
            Local Environment Persistence
          </span>
          <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
            Theme selection is saved to your local device profile and persists across all meeting analysis workflows without altering underlying screen layouts or ticket data.
          </p>
        </div>
      </div>
    </div>
  );
};
