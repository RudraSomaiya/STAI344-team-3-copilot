import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  FolderKanban,
  History,
  Info,
  Loader2,
  Plus,
  ShieldCheck,
  Users,
  XCircle,
} from 'lucide-react';
import {
  ACTION_TYPE_LABELS,
  mockAnalysisService,
} from '../services/mockAnalysisService';
import type { AnalysisDetail, ExecutionResult } from '../types/analysis';

export const ResultsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();

  const [result, setResult] = useState<ExecutionResult | null>(null);
  const [pendingAnalysis, setPendingAnalysis] = useState<AnalysisDetail | null>(null);
  const [loading, setLoading] = useState(Boolean(id));
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;

    let ignore = false;
    Promise.all([
      mockAnalysisService.getExecutionResult(id),
      mockAnalysisService.getAnalysisById(id),
    ])
      .then(([execResult, detail]) => {
        if (ignore) return;
        if (execResult) {
          setResult(execResult);
          setPendingAnalysis(null);
        } else if (detail) {
          setResult(null);
          setPendingAnalysis(detail);
        } else {
          setResult(null);
          setPendingAnalysis(null);
        }
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (ignore) return;
        setError(err instanceof Error ? err.message : 'Unable to load execution results.');
        setLoading(false);
      });

    return () => {
      ignore = true;
    };
  }, [id]);

  if (loading) {
    return (
      <div className="w-full max-w-[1080px] mx-auto py-16 flex flex-col items-center justify-center text-center">
        <Loader2 className="w-7 h-7 text-[var(--color-brand-plum)] animate-spin mb-3" />
        <h2 className="font-title-md text-title-md text-[var(--color-text-primary)]">
          Loading mock execution results...
        </h2>
        <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] mt-1">
          Retrieving verification summary for {id}
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="w-full max-w-[820px] mx-auto py-12">
        <div className="p-8 rounded-xl bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/40 text-[var(--color-status-error-text)] flex flex-col items-start gap-4">
          <AlertCircle className="w-6 h-6" />
          <div>
            <h1 className="font-headline-md text-headline-md">Unable to load results</h1>
            <p className="font-body-md mt-1">{error}</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link
              to="/history"
              className="px-4 py-2 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-lg text-label-lg"
            >
              Return to History
            </Link>
            <Link
              to="/analysis/new"
              className="px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-semibold"
            >
              New Analysis
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (!result) {
    return (
      <div className="w-full max-w-[820px] mx-auto py-12">
        <div className="p-8 rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] shadow-sm flex flex-col items-start gap-4">
          <div className="w-10 h-10 rounded-full bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] flex items-center justify-center">
            <Info className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-headline-md text-headline-md text-[var(--color-text-primary)]">
              {pendingAnalysis
                ? 'No execution results yet'
                : 'Execution result not found'}
            </h1>
            <p className="font-body-md text-body-md text-[var(--color-text-secondary)] mt-1">
              {pendingAnalysis
                ? `Analysis "${pendingAnalysis.title}" has not been applied yet. Review and approve proposed actions first.`
                : `No mock execution result exists for analysis ID "${id ?? ''}".`}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 pt-2">
            {pendingAnalysis && (
              <Link
                to={`/analysis/${pendingAnalysis.id}/review`}
                className="px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-semibold hover:brightness-105 transition-all"
              >
                Go to Review
              </Link>
            )}
            <Link
              to="/history"
              className="px-4 py-2 rounded-lg bg-[var(--color-surface-container)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-lg text-label-lg hover:bg-[var(--color-hover)] transition-colors"
            >
              View History
            </Link>
            <Link
              to="/analysis/new"
              className="px-4 py-2 rounded-lg border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-lg text-label-lg hover:bg-[var(--color-hover)] transition-colors"
            >
              New Analysis
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const statusPillStyle =
    result.overallStatus === 'complete_success'
      ? 'bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] border-[var(--color-status-success)]/40'
      : result.overallStatus === 'partial_success'
        ? 'bg-[var(--color-status-warning-bg)] text-[var(--color-status-warning-text)] border-[var(--color-status-warning)]/40'
        : 'bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] border-[var(--color-status-error)]/40';

  return (
    <div className="w-full max-w-[1200px] mx-auto py-8 flex flex-col gap-6">
      {/* Top Workflow Indicator */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 font-mono-sm text-mono-sm text-[var(--color-text-secondary)]">
          <span>NEW ANALYSIS</span>
          <span className="text-[var(--color-text-disabled)]">/</span>
          <span>REVIEW</span>
          <span className="text-[var(--color-text-disabled)]">/</span>
          <span className="text-[var(--color-text-primary)] font-semibold">RESULTS</span>
        </div>

        <div
          className={`inline-flex items-center gap-2 px-3 py-1 rounded-full border font-mono-sm text-mono-sm font-semibold uppercase tracking-wider ${statusPillStyle}`}
        >
          <span className="w-1.5 h-1.5 rounded-full bg-current" />
          <span>{result.overallStatusLabel}</span>
        </div>
      </div>

      {/* Main Headline */}
      <div className="flex flex-col gap-1">
        <span className="font-mono-sm text-mono-sm text-[var(--color-brand-plum)] tracking-widest uppercase font-semibold">
          MOCK EXECUTION REPORT • POST-APPLY VERIFICATION
        </span>
        <h1 className="font-headline-lg text-headline-lg text-[var(--color-text-primary)] tracking-tight">
          Application results
        </h1>
      </div>

      {/* Execution Summary Strip */}
      <div className="w-full p-4 rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] shadow-xs flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-2 bg-[var(--color-surface-container)] px-3 py-1.5 rounded-lg border border-[var(--color-border-subtle)]">
            <Users className="w-4 h-4 text-[var(--color-brand-plum)]" aria-hidden="true" />
            <span className="font-title-md text-body-md font-semibold text-[var(--color-text-primary)]">
              {result.meetingTitle}
            </span>
          </div>

          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] text-[var(--color-text-secondary)] font-body-sm text-body-sm">
            <Calendar className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{result.meetingDate}</span>
          </div>

          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] text-[var(--color-text-secondary)] font-mono-sm text-mono-sm">
            <FolderKanban className="w-3.5 h-3.5" aria-hidden="true" />
            <span>
              {result.projectKey} — {result.projectName}
            </span>
          </div>
        </div>

        {/* Execution Stats Pills */}
        <div className="flex flex-wrap items-center gap-3 ml-auto">
          <div className="flex items-center gap-2.5 px-3 py-1.5 rounded-full bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] font-mono-sm text-mono-sm tabular-nums">
            <span className="inline-flex items-center gap-1.5 text-[var(--color-status-success)] font-semibold">
              <span className="w-2 h-2 rounded-full bg-[var(--color-status-success)]" />
              {result.successfulCount} successful
            </span>
            <span className="text-[var(--color-text-disabled)]">•</span>
            <span className="inline-flex items-center gap-1.5 text-[var(--color-status-error)] font-semibold">
              <span className="w-2 h-2 rounded-full bg-[var(--color-status-error)]" />
              {result.failedCount} failed
            </span>
            <span className="text-[var(--color-text-disabled)]">•</span>
            <span className="text-[var(--color-text-secondary)]">
              {result.totalExecuted} executed
            </span>
          </div>
        </div>
      </div>

      {/* Mock Verification Banner */}
      <div className="w-full p-4 rounded-xl bg-[var(--color-surface-container)] border border-[var(--color-border-default)] flex items-start gap-3">
        <ShieldCheck
          className="w-5 h-5 text-[var(--color-brand-plum)] shrink-0 mt-0.5"
          aria-hidden="true"
        />
        <div className="flex flex-col gap-0.5">
          <div className="font-title-md text-body-md font-semibold text-[var(--color-text-primary)]">
            Mock execution &amp; read-back verification (No live Jira writes)
          </div>
          <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
            Outcomes below represent simulated isolated execution and mock read-back verification.
            No real Jira issues were modified. A failure on one action does not block other approved actions.
          </p>
        </div>
      </div>

      {/* Outcomes List Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-1">
        <span className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)] font-semibold">
          Executed Actions ({result.totalExecuted})
        </span>
        <span className="font-mono-sm text-mono-sm text-[var(--color-text-secondary)]">
          Simulated at: {result.executedAt}
        </span>
      </div>

      {/* Individual Action Results */}
      <div className="flex flex-col gap-3">
        {result.outcomes.map((item) => {
          const isSuccess = item.outcome === 'success';
          return (
            <article
              key={item.actionId}
              className={`p-4 rounded-xl border shadow-xs flex flex-col gap-3 transition-colors ${
                isSuccess
                  ? 'bg-[var(--color-card)] border-[var(--color-border-default)]'
                  : 'bg-[var(--color-status-error-bg)]/40 border-[var(--color-status-error)]/40'
              }`}
            >
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span
                    className={`px-2 py-0.5 rounded font-mono-sm text-mono-sm font-semibold uppercase tracking-wider border ${
                      isSuccess
                        ? 'bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] border-[var(--color-border-subtle)]'
                        : 'bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] border-[var(--color-status-error)]/40'
                    }`}
                  >
                    {ACTION_TYPE_LABELS[item.actionType]}
                  </span>

                  {item.jiraIssueKey && (
                    <span className="font-mono-md text-mono-md text-[var(--color-text-primary)] font-semibold bg-[var(--color-surface-subtle)] px-2 py-0.5 rounded border border-[var(--color-border-default)]">
                      {item.jiraIssueKey}
                    </span>
                  )}

                  <h2 className="font-title-md text-title-md text-[var(--color-text-primary)]">
                    {item.summary}
                  </h2>
                </div>

                <span
                  className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full font-mono-sm text-mono-sm font-medium border ${
                    isSuccess
                      ? 'bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] border-[var(--color-status-success)]/30'
                      : 'bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] border-[var(--color-status-error)]/40'
                  }`}
                >
                  {isSuccess ? (
                    <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                  ) : (
                    <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                  )}
                  <span>{item.verificationStatus}</span>
                </span>
              </div>

              {item.detailText && (
                <div className="font-mono-sm text-mono-sm text-[var(--color-text-secondary)]">
                  {item.detailText}
                </div>
              )}

              {isSuccess ? (
                <div className="pt-2 border-t border-[var(--color-border-subtle)] flex items-center gap-2 text-[var(--color-text-secondary)] font-body-sm text-body-sm">
                  <CheckCircle2
                    className="w-4 h-4 text-[var(--color-status-success)] shrink-0"
                    aria-hidden="true"
                  />
                  <span>{item.verificationDetail}</span>
                </div>
              ) : (
                <div className="p-3 rounded-lg bg-[var(--color-card)] border border-[var(--color-status-error)]/30 flex flex-col gap-1.5">
                  <div className="flex items-start gap-2 text-[var(--color-status-error-text)] font-body-sm text-body-sm font-medium">
                    <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                    <span>{item.failureReason ?? 'Mock execution failed for this action.'}</span>
                  </div>
                  <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] pl-6">
                    {item.verificationDetail}
                  </p>
                  {item.recommendation && (
                    <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] pl-6">
                      Recommendation: {item.recommendation}
                    </p>
                  )}
                </div>
              )}
            </article>
          );
        })}
      </div>

      {/* Bottom Navigation Actions */}
      <div className="w-full pt-6 border-t border-[var(--color-border-subtle)] flex flex-wrap items-center justify-between gap-4">
        <span className="font-mono-sm text-mono-sm text-[var(--color-text-secondary)]">
          Mock execution record saved to History.
        </span>

        <div className="flex flex-wrap items-center gap-3">
          <Link
            to="/history"
            className="px-4 py-2 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] hover:bg-[var(--color-hover)] transition-colors font-body-md text-body-md font-medium inline-flex items-center gap-2 shadow-xs"
          >
            <History className="w-4 h-4" aria-hidden="true" />
            <span>View History</span>
          </Link>

          <Link
            to="/analysis/new"
            className="px-5 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] hover:brightness-105 transition-all font-body-md text-body-md font-semibold inline-flex items-center gap-2 shadow-xs"
          >
            <Plus className="w-4 h-4" aria-hidden="true" />
            <span>New Analysis</span>
          </Link>
        </div>
      </div>
    </div>
  );
};
