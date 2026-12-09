import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  History as HistoryIcon,
  Loader2,
  MessageSquare,
  Plus,
  RotateCw,
} from 'lucide-react';
import { analysisService, MEETING_TYPE_LABELS } from '../services/analysisService';
import type { MockViewVariant } from '../services/mockAnalysisService';
import type { RecentAnalysis } from '../types/analysis';

export const HistoryPage: React.FC = () => {
  const [analyses, setAnalyses] = useState<RecentAnalysis[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [viewVariant, setViewVariant] = useState<MockViewVariant>('default');
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadHistory = useCallback((variant: MockViewVariant) => {
    setLoading(true);
    setError(null);
    const promise = analysisService.isMockMode
      ? analysisService.getAnalysisHistory(variant)
      : analysisService.getAnalysisHistory();

    return promise
      .then((data) => {
        setAnalyses(data);
        setError(null);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Unable to load analysis history.');
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    let ignore = false;
    const promise = analysisService.isMockMode
      ? analysisService.getAnalysisHistory(viewVariant)
      : analysisService.getAnalysisHistory();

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
          setError(err instanceof Error ? err.message : 'Unable to load analysis history.');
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
    setActionError(null);
    try {
      const updated = await analysisService.retryAnalysis(id);
      setAnalyses((prev) => prev.map((item) => (item.id === id ? updated : item)));
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to retry analysis.');
    } finally {
      setRetryingId(null);
    }
  };

  return (
    <div className="w-full max-w-[1200px] mx-auto py-8 flex flex-col gap-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="font-headline-lg text-headline-lg text-[var(--color-text-primary)] tracking-tight">
            Analysis history
          </h1>
          <p className="font-body-md text-body-md text-[var(--color-text-secondary)]">
            Review past meeting analyses, Jira outcomes, and Microsoft Teams posts.
          </p>
        </div>

        {/* Dev-only Mock View Switcher */}
        {analysisService.isMockMode && (
          <div className="flex items-center gap-1.5 p-1 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] text-xs font-mono-sm self-start sm:self-auto">
            <span className="px-2 text-[var(--color-text-secondary)]">Mock view:</span>
            {(['default', 'loading', 'empty', 'error'] as MockViewVariant[]).map((variant) => (
              <button
                key={variant}
                type="button"
                onClick={() => handleVariantChange(variant)}
                className={`px-2.5 py-1 rounded capitalize transition-colors cursor-pointer ${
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

      {actionError && (
        <div
          role="alert"
          className="p-4 rounded-xl bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] font-body-sm flex items-start gap-2.5"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{actionError}</span>
        </div>
      )}

      {/* Loading State */}
      {loading && (
        <div className="bg-[var(--color-card)] border border-[var(--color-border-default)] rounded-xl p-6 shadow-xs flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <span className="font-label-sm text-label-sm text-[var(--color-text-secondary)] font-medium">
              Loading analyses...
            </span>
            <Loader2 className="w-4 h-4 text-[var(--color-brand-plum)] animate-spin" />
          </div>
          <div className="flex flex-col gap-3 animate-pulse">
            <div className="h-10 bg-[var(--color-surface-container)] rounded-lg w-full" />
            <div className="h-10 bg-[var(--color-surface-container)] rounded-lg w-5/6" />
            <div className="h-10 bg-[var(--color-surface-container)] rounded-lg w-4/6" />
          </div>
        </div>
      )}

      {/* Error State */}
      {!loading && error && (
        <div className="p-6 rounded-xl bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] shadow-xs">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
            <div className="flex-1">
              <div className="font-title-md font-semibold">Unable to load analysis history</div>
              <p className="font-body-sm mt-1">{error}</p>
              <button
                type="button"
                onClick={() => {
                  if (analysisService.isMockMode && viewVariant !== 'default') {
                    handleVariantChange('default');
                  } else {
                    void loadHistory(viewVariant);
                  }
                }}
                className="mt-3 px-3 py-1.5 rounded-lg bg-[var(--color-card)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] font-label-lg text-label-lg hover:bg-[var(--color-hover)] transition-colors cursor-pointer"
              >
                Retry Loading
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Empty State */}
      {!loading && !error && analyses.length === 0 && (
        <div className="bg-[var(--color-card)] border border-[var(--color-border-default)] rounded-xl p-10 shadow-xs flex flex-col items-center justify-center text-center gap-3">
          <div className="w-11 h-11 rounded-full bg-[var(--color-surface-container)] flex items-center justify-center text-[var(--color-brand-plum)]">
            <HistoryIcon className="w-5 h-5" aria-hidden="true" />
          </div>
          <div className="flex flex-col gap-1">
            <h2 className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]">
              No analyses yet
            </h2>
            <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] max-w-xs">
              Run your first meeting analysis to see proposed Jira actions and outcomes here.
            </p>
          </div>
          <Link
            to="/analysis/new"
            className="mt-2 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-semibold hover:brightness-105 transition-all"
          >
            <Plus className="w-4 h-4" aria-hidden="true" />
            <span>New Analysis</span>
          </Link>
        </div>
      )}

      {/* History Table */}
      {!loading && !error && analyses.length > 0 && (
        <div className="bg-[var(--color-card)] border border-[var(--color-border-default)] rounded-xl shadow-xs overflow-hidden">
          {/* Desktop Table Header */}
          <div className="hidden md:grid bg-[var(--color-surface-subtle)] border-b border-[var(--color-border-default)] px-6 py-3 grid-cols-12 gap-4 items-center">
            <div className="col-span-4 font-label-sm text-label-sm text-[var(--color-text-secondary)] uppercase tracking-wider font-semibold">
              Meeting title
            </div>
            <div className="col-span-2 font-label-sm text-label-sm text-[var(--color-text-secondary)] uppercase tracking-wider font-semibold">
              Date
            </div>
            <div className="col-span-2 font-label-sm text-label-sm text-[var(--color-text-secondary)] uppercase tracking-wider font-semibold">
              Jira project
            </div>
            <div className="col-span-2 font-label-sm text-label-sm text-[var(--color-text-secondary)] uppercase tracking-wider font-semibold">
              Status
            </div>
            <div className="col-span-2 font-label-sm text-label-sm text-[var(--color-text-secondary)] uppercase tracking-wider font-semibold text-right">
              Action
            </div>
          </div>

          <div className="flex flex-col divide-y divide-[var(--color-border-subtle)]">
            {analyses.map((item) => {
              const isRetrying = retryingId === item.id;
              return (
                <div
                  key={item.id}
                  className="bg-[var(--color-card)] hover:bg-[var(--color-hover)]/50 transition-colors px-4 sm:px-6 py-4 grid grid-cols-1 md:grid-cols-12 gap-3 md:gap-4 items-start md:items-center"
                >
                  {/* Meeting Title & Compact Metadata */}
                  <div className="md:col-span-4 min-w-0 flex flex-col gap-0.5">
                    <p className="font-body-md text-body-md text-[var(--color-text-primary)] font-medium truncate">
                      {item.title}
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5 font-mono-sm text-[11px] text-[var(--color-text-secondary)]">
                      <span>{MEETING_TYPE_LABELS[item.meetingType]}</span>
                      <span>•</span>
                      <span>{item.source === 'wispr_flow' ? 'Wispr Flow' : 'Manual'}</span>
                      {item.teamsPosted && (
                        <>
                          <span>•</span>
                          <span className="inline-flex items-center gap-1 text-[var(--color-status-success-text)]">
                            <MessageSquare className="w-3 h-3" aria-hidden="true" />
                            Teams posted
                          </span>
                        </>
                      )}
                    </div>
                    {item.status === 'failed' && item.failureReason && (
                      <span className="font-body-sm text-body-sm text-[var(--color-status-error)]">
                        {item.failureReason}
                      </span>
                    )}
                    {item.status === 'ready' && item.warningNote && (
                      <span className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                        {item.warningNote}
                      </span>
                    )}
                  </div>

                  {/* Date */}
                  <div className="md:col-span-2">
                    <span className="font-body-sm text-body-sm text-[var(--color-text-secondary)] tabular-nums">
                      {item.date}
                    </span>
                  </div>

                  {/* Jira Project */}
                  <div className="md:col-span-2">
                    <span className="inline-flex items-center px-2 py-0.5 rounded bg-[var(--color-surface-container)] text-[var(--color-text-primary)] font-mono-sm text-mono-sm font-semibold border border-[var(--color-border-subtle)]">
                      {item.projectKey}
                    </span>
                  </div>

                  {/* Status Pill */}
                  <div className="md:col-span-2">
                    <HistoryStatusBadge status={item.status} label={item.statusLabel} />
                  </div>

                  {/* Contextual Action */}
                  <div className="md:col-span-2 md:text-right">
                    {item.status === 'ready' && (
                      <Link
                        to={`/analysis/${item.id}/review`}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-semibold hover:brightness-105 transition-all"
                      >
                        <span>Review</span>
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Link>
                    )}

                    {item.status === 'applied' && (
                      <Link
                        to={`/analysis/${item.id}/results`}
                        className="inline-flex items-center gap-1 font-label-lg text-label-lg text-[var(--color-text-primary)] hover:text-[var(--color-brand-plum)] font-medium transition-colors"
                      >
                        <span>View Results</span>
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Link>
                    )}

                    {item.status === 'processing' && (
                      <Link
                        to={`/analysis/${item.id}/review`}
                        className="inline-flex items-center gap-1.5 font-label-lg text-label-lg text-[var(--color-brand-plum)] hover:underline font-medium"
                      >
                        <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                        <span>Track Progress</span>
                      </Link>
                    )}

                    {item.status === 'failed' && (
                      <div className="inline-flex items-center gap-3">
                        {item.totalCount !== undefined && item.totalCount > 0 && (
                          <Link
                            to={`/analysis/${item.id}/results`}
                            className="font-label-lg text-label-lg text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] transition-colors"
                          >
                            View Results
                          </Link>
                        )}
                        <button
                          type="button"
                          disabled={isRetrying}
                          onClick={() => handleRetryFailed(item.id)}
                          className="inline-flex items-center gap-1.5 font-label-lg text-label-lg text-[var(--color-status-error)] hover:underline font-medium transition-colors cursor-pointer disabled:opacity-50"
                        >
                          <RotateCw
                            className={`w-3.5 h-3.5 ${isRetrying ? 'animate-spin' : ''}`}
                            aria-hidden="true"
                          />
                          <span>{isRetrying ? 'Retrying...' : 'Retry'}</span>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};

const HistoryStatusBadge: React.FC<{
  status: RecentAnalysis['status'];
  label: string;
}> = ({ status, label }) => {
  if (status === 'ready') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-sm text-label-sm font-semibold">
        <span className="w-1.5 h-1.5 rounded-full bg-current" />
        <span>{label}</span>
      </span>
    );
  }
  if (status === 'applied') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] font-label-sm text-label-sm font-semibold">
        <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-status-success)]" />
        <span>{label}</span>
      </span>
    );
  }
  if (status === 'processing') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] font-label-sm text-label-sm font-semibold">
        <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-brand-plum)] animate-pulse" />
        <span>{label}</span>
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] font-label-sm text-label-sm font-semibold">
      <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-status-error)]" />
      <span>{label}</span>
    </span>
  );
};
