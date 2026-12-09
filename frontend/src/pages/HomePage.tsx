import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Plus,
  ArrowRight,
  FileText,
  Brain,
  CheckCircle2,
  Clock,
  AlertTriangle,
  RotateCw,
  Loader2,
  FolderKanban,
  Check,
} from 'lucide-react';
import { analysisService, MEETING_TYPE_LABELS } from '../services/analysisService';
import type { MockViewVariant } from '../services/mockAnalysisService';
import type { RecentAnalysis } from '../types/analysis';

export const HomePage: React.FC = () => {
  const [analyses, setAnalyses] = useState<RecentAnalysis[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [viewVariant, setViewVariant] = useState<MockViewVariant>('default');
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [retryNotice, setRetryNotice] = useState<string | null>(null);

  const loadAnalyses = useCallback(
    (variant: MockViewVariant) => {
      setLoading(true);
      setError(null);
      const promise = analysisService.isMockMode
        ? analysisService.getRecentAnalyses(variant)
        : analysisService.getRecentAnalyses();

      return promise
        .then((data) => {
          setAnalyses(data);
          setError(null);
        })
        .catch((err) => {
          setError(err instanceof Error ? err.message : 'Failed to load analyses.');
        })
        .finally(() => {
          setLoading(false);
        });
    },
    [],
  );

  useEffect(() => {
    let ignore = false;
    const promise = analysisService.isMockMode
      ? analysisService.getRecentAnalyses(viewVariant)
      : analysisService.getRecentAnalyses();

    promise
      .then((data) => {
        if (!ignore) {
          setAnalyses(data);
          setError(null);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!ignore) {
          setError(err instanceof Error ? err.message : 'Failed to load analyses.');
          setLoading(false);
        }
      });

    return () => {
      ignore = true;
    };
  }, [viewVariant]);

  const handleVariantChange = (variant: MockViewVariant) => {
    setLoading(true);
    setError(null);
    setViewVariant(variant);
  };

  const handleRetryFailed = async (id: string) => {
    if (retryingId) return;
    setRetryingId(id);
    setRetryNotice(null);
    try {
      const updated = await analysisService.retryAnalysis(id);
      setAnalyses((prev) => prev.map((item) => (item.id === id ? updated : item)));
    } catch (err) {
      setRetryNotice(err instanceof Error ? err.message : 'Unable to retry analysis.');
    } finally {
      setRetryingId(null);
    }
  };

  return (
    <div className="w-full max-w-[1200px] mx-auto py-8">
      {/* Top Editorial Header & Primary Action Row */}
      <section className="flex flex-col md:flex-row md:items-end justify-between gap-6 pb-8 border-b border-[var(--color-border-subtle)]">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)] text-[var(--color-text-secondary)] font-mono-sm text-mono-sm mb-3">
            <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-primary-accent)]" />
            <span>Jira Copilot</span>
            <span className="text-[var(--color-text-disabled)]">/</span>
            <span className="text-[var(--color-text-primary)] font-medium">Human-in-the-Loop</span>
          </div>
          <h1 className="font-headline-lg text-headline-lg text-[var(--color-text-primary)] tracking-tight">
            From meeting notes to Jira actions.
          </h1>
          <p className="font-body-lg text-body-lg text-[var(--color-text-secondary)] mt-2 max-w-xl">
            Import notes from Wispr Flow or paste a transcript, review AI-proposed Jira changes,
            apply approved updates, and post minutes to Microsoft Teams.
          </p>
        </div>

        <div className="shrink-0 flex items-center gap-3">
          <Link
            to="/analysis/new"
            className="group inline-flex items-center justify-center gap-2 px-6 py-3 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-semibold font-title-md text-title-md shadow-sm hover:brightness-105 active:scale-[0.99] transition-all cursor-pointer"
          >
            <Plus className="w-5 h-5 transition-transform group-hover:rotate-90" aria-hidden="true" />
            <span>New Analysis</span>
          </Link>
        </div>
      </section>

      {/* Compact 3-Step Workflow Strip */}
      <section className="mt-8 mb-10">
        <div className="w-full bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] rounded-xl p-2 shadow-sm grid grid-cols-1 md:grid-cols-[1fr_auto_1fr_auto_1fr] items-stretch gap-2">
          <div className="min-w-0 flex items-center gap-3 px-4 py-3 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-subtle)] shadow-xs">
            <div className="w-8 h-8 rounded-lg bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] flex items-center justify-center shrink-0">
              <FileText className="w-4 h-4" aria-hidden="true" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="font-title-md text-body-md text-[var(--color-text-primary)] font-medium truncate">
                1. Submit notes
              </div>
              <div className="font-body-sm text-body-sm text-[var(--color-text-secondary)] truncate">
                Wispr Flow, paste, or .txt upload
              </div>
            </div>
          </div>

          <div className="hidden md:flex items-center justify-center px-1 text-[var(--color-text-disabled)]" aria-hidden="true">
            <ArrowRight className="w-4 h-4" />
          </div>

          <div className="min-w-0 flex items-center gap-3 px-4 py-3 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-subtle)] shadow-xs">
            <div className="w-8 h-8 rounded-lg bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] flex items-center justify-center shrink-0">
              <Brain className="w-4 h-4" aria-hidden="true" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="font-title-md text-body-md text-[var(--color-text-primary)] flex items-center gap-2 font-medium">
                <span className="truncate">2. Review proposals</span>
                <span className="shrink-0 whitespace-nowrap inline-flex px-1.5 py-0.5 rounded text-[10px] uppercase font-mono-sm bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] border border-[var(--color-border-subtle)] font-semibold">
                  Code checks
                </span>
              </div>
              <div className="font-body-sm text-body-sm text-[var(--color-text-secondary)] truncate">
                Approve, reject, or edit actions
              </div>
            </div>
          </div>

          <div className="hidden md:flex items-center justify-center px-1 text-[var(--color-text-disabled)]" aria-hidden="true">
            <ArrowRight className="w-4 h-4" />
          </div>

          <div className="min-w-0 flex items-center gap-3 px-4 py-3 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-subtle)] shadow-xs">
            <div className="w-8 h-8 rounded-lg bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] flex items-center justify-center shrink-0">
              <Check className="w-4 h-4" aria-hidden="true" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="font-title-md text-body-md text-[var(--color-text-primary)] flex items-center gap-2 font-medium">
                <span className="truncate">3. Apply &amp; post</span>
                <span className="shrink-0 whitespace-nowrap inline-flex px-1.5 py-0.5 rounded text-[10px] uppercase font-mono-sm bg-[var(--color-surface-container)] text-[var(--color-text-primary)] border border-[var(--color-border-subtle)] font-semibold">
                  Humans decide
                </span>
              </div>
              <div className="font-body-sm text-body-sm text-[var(--color-text-secondary)] truncate">
                Jira writes &amp; Teams minutes
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Recent Analyses Section */}
      <section>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
          <div className="flex items-baseline gap-2">
            <h2 className="font-headline-sm text-headline-sm text-[var(--color-text-primary)] tracking-tight">
              Recent Analyses
            </h2>
            {!loading && !error && (
              <span className="font-label-sm text-label-sm text-[var(--color-text-secondary)]">
                ({analyses.length} items)
              </span>
            )}
          </div>

          {/* Dev-only mock view switcher (never shown in real API or production mode) */}
          {analysisService.isMockMode && (
            <div className="flex items-center gap-1.5 p-1 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] text-xs font-mono-sm">
              <span className="px-2 text-[var(--color-text-secondary)]">Mock view:</span>
              {(['default', 'loading', 'empty', 'error'] as MockViewVariant[]).map((variant) => (
                <button
                  key={variant}
                  type="button"
                  onClick={() => handleVariantChange(variant)}
                  className={`px-2.5 py-1 rounded capitalize transition-colors ${
                    viewVariant === variant
                      ? 'bg-[var(--color-card)] text-[var(--color-text-primary)] font-semibold shadow-xs border border-[var(--color-border-subtle)]'
                      : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]'
                  }`}
                >
                  {variant}
                </button>
              ))}
            </div>
          )}
        </div>

        {retryNotice && (
          <div
            role="alert"
            className="mb-4 p-4 rounded-xl bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] font-body-sm flex items-start gap-2.5"
          >
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{retryNotice}</span>
          </div>
        )}

        {/* Loading State */}
        {loading && (
          <div className="p-12 rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] flex flex-col items-center justify-center text-center shadow-sm">
            <Loader2 className="w-6 h-6 text-[var(--color-brand-plum)] animate-spin mb-3" />
            <div className="font-title-md text-title-md text-[var(--color-text-primary)]">
              Loading recent analyses...
            </div>
            <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] mt-1">
              {analysisService.isMockMode ? 'Loading mock meeting records' : 'Fetching analyses from backend'}
            </p>
          </div>
        )}

        {/* Error State */}
        {!loading && error && (
          <div className="p-8 rounded-xl bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] shadow-sm">
            <div className="flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
              <div className="flex-1">
                <div className="font-title-md font-semibold">Failed to load analyses</div>
                <p className="font-body-sm mt-1">{error}</p>
                <button
                  type="button"
                  onClick={() => {
                    if (analysisService.isMockMode && viewVariant !== 'default') {
                      handleVariantChange('default');
                    } else {
                      void loadAnalyses(viewVariant);
                    }
                  }}
                  className="mt-4 px-3 py-1.5 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-lg text-label-lg hover:bg-[var(--color-hover)] transition-colors inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <RotateCw className="w-3.5 h-3.5" />
                  <span>Retry</span>
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Empty State */}
        {!loading && !error && analyses.length === 0 && (
          <div className="p-12 rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] flex flex-col items-center justify-center text-center shadow-sm">
            <div className="w-12 h-12 rounded-full bg-[var(--color-surface-container)] flex items-center justify-center text-[var(--color-text-secondary)] mb-4">
              <FolderKanban className="w-6 h-6" />
            </div>
            <h3 className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]">
              No recent meeting analyses
            </h3>
            <p className="font-body-md text-body-md text-[var(--color-text-secondary)] mt-1 max-w-md">
              Import a meeting from Wispr Flow, paste notes, or upload a .txt transcript to generate your first Jira action plan.
            </p>
            <Link
              to="/analysis/new"
              className="mt-6 inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-semibold font-label-lg text-label-lg shadow-sm hover:brightness-105 transition-all"
            >
              <Plus className="w-4 h-4" />
              <span>Start New Analysis</span>
            </Link>
          </div>
        )}

        {/* Analyses Cards List */}
        {!loading && !error && analyses.length > 0 && (
          <div className="grid grid-cols-1 gap-3">
            {analyses.slice(0, 6).map((item) => {
              const isRetrying = retryingId === item.id;

              return (
                <article
                  key={item.id}
                  className="group rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] p-4 sm:p-5 shadow-xs hover:border-[var(--color-border-strong)] transition-all"
                >
                  <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                    {/* Left Meta Info */}
                    <div className="flex items-start gap-3.5 min-w-0">
                      <div className="w-10 h-10 rounded-lg bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] flex items-center justify-center shrink-0 mt-0.5 border border-[var(--color-border-subtle)]">
                        <FileText className="w-5 h-5" aria-hidden="true" />
                      </div>

                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2.5 mb-1">
                          {item.projectKey && (
                            <span className="font-mono-md text-mono-md px-2 py-0.5 rounded bg-[var(--color-surface-container)] text-[var(--color-text-primary)] font-medium border border-[var(--color-border-subtle)]">
                              {item.projectKey}
                            </span>
                          )}
                          <h3 className="font-title-md text-title-md text-[var(--color-text-primary)] font-semibold truncate">
                            {item.title}
                          </h3>

                          {item.status === 'ready' && (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-label-sm text-label-sm bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] font-semibold">
                              <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-status-success)]" />
                              Ready for Review
                            </span>
                          )}

                          {item.status === 'processing' && (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-label-sm text-label-sm bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] border border-[var(--color-border-subtle)] font-medium">
                              <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-brand-plum)] animate-pulse" />
                              {item.statusLabel}
                            </span>
                          )}

                          {item.status === 'applied' && (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-label-sm text-label-sm bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] font-medium">
                              <CheckCircle2 className="w-3.5 h-3.5 text-[var(--color-status-success)]" />
                              Applied
                            </span>
                          )}

                          {item.status === 'failed' && (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-label-sm text-label-sm bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] font-medium">
                              <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-status-error)]" />
                              Failed
                            </span>
                          )}
                        </div>

                        {/* Secondary metadata row */}
                        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                          <span className="flex items-center gap-1">
                            <Clock className="w-3.5 h-3.5" aria-hidden="true" />
                            {item.date}
                            {item.time ? ` • ${item.time}` : ''}
                          </span>
                          <span className="text-[var(--color-text-disabled)]">•</span>
                          <span>{MEETING_TYPE_LABELS[item.meetingType]}</span>
                          <span className="text-[var(--color-text-disabled)]">•</span>
                          <span>{item.source === 'wispr_flow' ? 'Wispr Flow' : 'Manual'}</span>

                          {item.warningNote && (
                            <>
                              <span className="text-[var(--color-text-disabled)]">•</span>
                              <span className="text-[var(--color-status-error)] font-medium">
                                {item.warningNote}
                              </span>
                            </>
                          )}

                          {item.syncedCount !== undefined && item.totalCount !== undefined && (
                            <>
                              <span className="text-[var(--color-text-disabled)]">•</span>
                              <span className="font-mono-sm text-mono-sm text-[var(--color-text-primary)] font-medium">
                                {item.syncedCount} of {item.totalCount} synced to Jira
                              </span>
                            </>
                          )}

                          {item.failureReason && (
                            <>
                              <span className="text-[var(--color-text-disabled)]">•</span>
                              <span className="text-[var(--color-status-error)] font-medium">
                                {item.failureReason}
                              </span>
                            </>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* Right Contextual Action Button */}
                    <div className="flex items-center justify-end gap-2 shrink-0 pt-2 lg:pt-0">
                      {item.status === 'ready' && (
                        <Link
                          to={`/analysis/${item.id}/review`}
                          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-semibold font-label-lg text-label-lg shadow-sm hover:brightness-105 active:scale-[0.98] transition-all cursor-pointer"
                        >
                          <span>Review Proposals</span>
                          <ArrowRight className="w-4 h-4" aria-hidden="true" />
                        </Link>
                      )}

                      {item.status === 'processing' && (
                        <Link
                          to={`/analysis/${item.id}/review`}
                          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[var(--color-surface-container)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] hover:bg-[var(--color-hover)] font-label-lg text-label-lg transition-colors"
                        >
                          <Loader2 className="w-4 h-4 text-[var(--color-brand-plum)] animate-spin" />
                          <span>Track Progress</span>
                        </Link>
                      )}

                      {item.status === 'applied' && (
                        <Link
                          to={`/analysis/${item.id}/results`}
                          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] hover:bg-[var(--color-hover)] font-label-lg text-label-lg transition-colors cursor-pointer shadow-xs"
                        >
                          <span>View Results</span>
                          <ArrowRight className="w-4 h-4" aria-hidden="true" />
                        </Link>
                      )}

                      {item.status === 'failed' && (
                        <button
                          type="button"
                          onClick={() => handleRetryFailed(item.id)}
                          disabled={isRetrying}
                          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--color-card)] border border-[var(--color-status-error)]/40 text-[var(--color-status-error)] hover:bg-[var(--color-status-error-bg)] font-label-lg text-label-lg transition-colors cursor-pointer shadow-xs disabled:opacity-60"
                        >
                          <RotateCw
                            className={`w-4 h-4 ${isRetrying ? 'animate-spin' : ''}`}
                            aria-hidden="true"
                          />
                          <span>{isRetrying ? 'Retrying...' : 'Retry Analysis'}</span>
                        </button>
                      )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
};
