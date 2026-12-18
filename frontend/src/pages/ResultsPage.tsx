import React, { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertCircle,
  Calendar,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  FolderKanban,
  History,
  Info,
  Link2,
  Loader2,
  MessageSquare,
  Plus,
  Send,
  Settings,
  ShieldCheck,
  Users,
  XCircle,
} from 'lucide-react';
import { TeamsChannelSelector } from '../components/TeamsChannelSelector';
import {
  ACTION_TYPE_LABELS,
  analysisService,
  formatTeamsMinutesMessage,
  MEETING_TYPE_LABELS,
} from '../services/analysisService';
import type {
  AnalysisDetail,
  ExecutionResult,
  IntegrationConnectionStatus,
  ProjectTeamsDefault,
  TeamsPostInfo,
} from '../types/analysis';

export const ResultsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();

  const [result, setResult] = useState<ExecutionResult | null>(null);
  const [pendingAnalysis, setPendingAnalysis] = useState<AnalysisDetail | null>(null);
  const [loading, setLoading] = useState(Boolean(id));
  const [error, setError] = useState<string | null>(null);

  // Teams / Post Minutes state
  const [teamsStatus, setTeamsStatus] = useState<IntegrationConnectionStatus | null>(null);
  const [projectDefault, setProjectDefault] = useState<ProjectTeamsDefault | null>(null);
  const [selectedTeamId, setSelectedTeamId] = useState('');
  const [selectedChannelId, setSelectedChannelId] = useState('');
  const [postedInfo, setPostedInfo] = useState<TeamsPostInfo | null>(null);
  const [isPosting, setIsPosting] = useState(false);
  const [postError, setPostError] = useState<string | null>(null);
  const [unconfirmedWarning, setUnconfirmedWarning] = useState(false);
  const [copiedMinutes, setCopiedMinutes] = useState(false);

  useEffect(() => {
    if (!id) return;

    let ignore = false;
    Promise.all([
      analysisService.getExecutionResult(id),
      analysisService.getAnalysisById(id),
      analysisService.getTeamsStatus().catch(() => null),
    ])
      .then(([execResult, detail, tStatus]) => {
        if (ignore) return;
        setTeamsStatus(tStatus);

        if (execResult) {
          setResult(execResult);
          setPendingAnalysis(null);
          setPostedInfo(execResult.teamsPost ?? detail?.teamsPost ?? null);
        } else if (detail) {
          setResult(null);
          setPendingAnalysis(detail);
          setPostedInfo(detail.teamsPost ?? null);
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

  // Load project default Teams channel once projectKey is known
  const activeProjectKey = result?.projectKey ?? pendingAnalysis?.projectKey ?? '';
  useEffect(() => {
    if (!activeProjectKey) return;
    let ignore = false;
    analysisService
      .getProjectTeamsDefault(activeProjectKey)
      .then((def) => {
        if (!ignore) setProjectDefault(def);
      })
      .catch(() => {
        if (!ignore) setProjectDefault(null);
      });
    return () => {
      ignore = true;
    };
  }, [activeProjectKey]);

  // Exact card text from the backend (PM-150); the local formatter is only a fallback.
  const [backendPreview, setBackendPreview] = useState<string | null>(null);
  useEffect(() => {
    if (!result || !id) return;
    let ignore = false;
    analysisService
      .getTeamsPreview(id)
      .then((text) => {
        if (!ignore) setBackendPreview(text);
      })
      .catch(() => {
        if (!ignore) setBackendPreview(null);
      });
    return () => {
      ignore = true;
    };
  }, [result, id]);

  const previewMessage = useMemo(() => {
    if (!result) return '';
    if (backendPreview) return backendPreview;
    return formatTeamsMinutesMessage({
      title: result.meetingTitle,
      meetingType: result.meetingType,
      meetingDate: result.meetingDate,
      summary: result.transcript,
    });
  }, [result, backendPreview]);

  const handleCopyMinutes = async () => {
    if (!previewMessage) return;
    try {
      await navigator.clipboard.writeText(previewMessage);
      setCopiedMinutes(true);
      window.setTimeout(() => setCopiedMinutes(false), 2000);
    } catch {
      // Clipboard API unavailable
    }
  };

  const handlePostToTeams = async (confirmRetry = false) => {
    if (!result || !selectedTeamId || !selectedChannelId || isPosting) return;
    setIsPosting(true);
    setPostError(null);
    try {
      const info = await analysisService.postMeetingToTeams(
        result.analysisId,
        selectedTeamId,
        selectedChannelId,
        confirmRetry,
      );
      setPostedInfo(info);
      setUnconfirmedWarning(info.status === 'unconfirmed');
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : 'Failed to post minutes to Microsoft Teams. Your Jira results remain intact.';
      setPostError(msg);
      if (
        msg.toLowerCase().includes('timed out') ||
        msg.toLowerCase().includes('unconfirmed')
      ) {
        setUnconfirmedWarning(true);
      }
    } finally {
      setIsPosting(false);
    }
  };

  if (loading) {
    return (
      <div className="w-full max-w-[1080px] mx-auto py-16 flex flex-col items-center justify-center text-center">
        <Loader2 className="w-7 h-7 text-[var(--color-brand-plum)] animate-spin mb-3" />
        <h2 className="font-title-md text-title-md text-[var(--color-text-primary)]">
          Loading execution results...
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
              {pendingAnalysis ? 'No execution results yet' : 'Execution result not found'}
            </h1>
            <p className="font-body-md text-body-md text-[var(--color-text-secondary)] mt-1">
              {pendingAnalysis
                ? `Analysis "${pendingAnalysis.title}" has not been applied yet. Review and approve proposed actions first.`
                : `No execution result exists for analysis ID "${id ?? ''}".`}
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

  const alreadyPostedToSelectedChannel =
    Boolean(postedInfo && postedInfo.channelId === selectedChannelId);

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
          {analysisService.isMockMode
            ? 'MOCK EXECUTION REPORT • POST-APPLY VERIFICATION'
            : 'POST-APPLY READ-BACK VERIFICATION'}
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
            <span>{MEETING_TYPE_LABELS[result.meetingType]}</span>
          </div>

          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] text-[var(--color-text-secondary)] font-body-sm text-body-sm">
            <Calendar className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{result.meetingDate}</span>
          </div>

          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] text-[var(--color-text-secondary)] font-mono-sm text-mono-sm">
            <FolderKanban className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{result.projectKey}</span>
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

      {/* Verification Banner */}
      <div className="w-full p-4 rounded-xl bg-[var(--color-surface-container)] border border-[var(--color-border-default)] flex items-start gap-3">
        <ShieldCheck
          className="w-5 h-5 text-[var(--color-brand-plum)] shrink-0 mt-0.5"
          aria-hidden="true"
        />
        <div className="flex flex-col gap-0.5">
          <div className="font-title-md text-body-md font-semibold text-[var(--color-text-primary)]">
            {analysisService.isMockMode
              ? 'Mock execution & read-back verification (No live Jira writes)'
              : 'Read-back verified Jira execution'}
          </div>
          <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
            {result.totalExecuted === 0
              ? 'No Jira actions were applied for this meeting. You can still post the meeting minutes to Microsoft Teams below.'
              : 'Each approved action is verified by reading the ticket back from Jira. A failure on one action does not block others.'}
          </p>
        </div>
      </div>

      {/* Individual Action Results */}
      {result.totalExecuted > 0 && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 px-1">
            <span className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)] font-semibold">
              Executed Actions ({result.totalExecuted})
            </span>
            {result.executedAt && (
              <span className="font-mono-sm text-mono-sm text-[var(--color-text-secondary)]">
                Applied at: {result.executedAt}
              </span>
            )}
          </div>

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
                        item.jiraUrl && isSuccess ? (
                          <a
                            href={item.jiraUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1.5 font-mono-md text-mono-md text-[var(--color-brand-plum)] font-semibold bg-[var(--color-surface-subtle)] px-2.5 py-0.5 rounded border border-[var(--color-border-default)] hover:underline"
                          >
                            <span>{item.jiraIssueKey}</span>
                            <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                          </a>
                        ) : (
                          <span className="font-mono-md text-mono-md text-[var(--color-text-primary)] font-semibold bg-[var(--color-surface-subtle)] px-2 py-0.5 rounded border border-[var(--color-border-default)]">
                            {item.jiraIssueKey}
                          </span>
                        )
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

                  {isSuccess ? (
                    <div className="pt-2 border-t border-[var(--color-border-subtle)] flex items-center justify-between gap-2 text-[var(--color-text-secondary)] font-body-sm text-body-sm">
                      <div className="flex items-center gap-2">
                        <CheckCircle2
                          className="w-4 h-4 text-[var(--color-status-success)] shrink-0"
                          aria-hidden="true"
                        />
                        <span>{item.verificationDetail}</span>
                      </div>
                      {item.jiraUrl && (
                        <a
                          href={item.jiraUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 font-label-sm text-[var(--color-brand-plum)] hover:underline shrink-0"
                        >
                          <span>Open in Jira</span>
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </div>
                  ) : (
                    <div className="p-3 rounded-lg bg-[var(--color-card)] border border-[var(--color-status-error)]/30 flex flex-col gap-1.5">
                      <div className="flex items-start gap-2 text-[var(--color-status-error-text)] font-body-sm text-body-sm font-medium">
                        <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                        <span>{item.failureReason ?? 'Execution failed for this action.'}</span>
                      </div>
                      {item.safeErrorCode && (
                        <span className="font-mono-sm text-xs text-[var(--color-text-secondary)] pl-6">
                          Code: {item.safeErrorCode}
                        </span>
                      )}
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </>
      )}

      {/* ===================================================================== */}
      {/* Post Minutes Panel (Microsoft Teams) — Independent of Jira Results    */}
      {/* ===================================================================== */}
      <section
        aria-labelledby="post-minutes-heading"
        className="mt-2 rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] p-6 shadow-xs flex flex-col gap-5"
      >
        <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[var(--color-border-subtle)]">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] flex items-center justify-center shrink-0 border border-[var(--color-border-subtle)]">
              <MessageSquare className="w-4 h-4" />
            </div>
            <div>
              <h2
                id="post-minutes-heading"
                className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]"
              >
                Post minutes to Microsoft Teams
              </h2>
              <p className="font-body-sm text-[var(--color-text-secondary)] mt-0.5">
                Preview and explicitly post the exact meeting summary to your chosen Teams channel.
              </p>
            </div>
          </div>

          {teamsStatus && (
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full font-mono-sm text-xs border ${
                !teamsStatus.available
                  ? 'bg-[var(--color-surface-container)] text-[var(--color-text-secondary)] border-[var(--color-border-subtle)]'
                  : teamsStatus.connected && !teamsStatus.needsReauth
                    ? 'bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] border-[var(--color-status-success)]/30'
                    : 'bg-[var(--color-status-warning-bg)] text-[var(--color-status-warning-text)] border-[var(--color-status-warning)]/30'
              }`}
            >
              {!teamsStatus.available
                ? 'Backend pending'
                : teamsStatus.connected
                  ? teamsStatus.connectedAccount ?? 'Webhook channels saved'
                  : 'No channels saved'}
            </span>
          )}
        </div>

        {/* Backend-blocked state */}
        {teamsStatus && !teamsStatus.available ? (
          <div className="p-4 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] font-body-sm text-[var(--color-text-secondary)] flex items-start gap-2.5">
            <Info className="w-4 h-4 text-[var(--color-brand-plum)] shrink-0 mt-0.5" />
            <div>
              <strong className="text-[var(--color-text-primary)]">
                Microsoft Teams webhook service is unavailable:
              </strong>{' '}
              {teamsStatus.message ||
                'Unable to reach Teams webhook configuration endpoints.'}
            </div>
          </div>
        ) : teamsStatus && !teamsStatus.connected ? (
          <div className="flex flex-col gap-4">
            <div className="p-4 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <Link2 className="w-4 h-4 text-[var(--color-brand-plum)] shrink-0 mt-0.5" />
                <div className="font-body-sm text-[var(--color-text-secondary)]">
                  No Microsoft Teams Workflows webhook channels are saved yet. Add a channel in Settings or copy the formatted minutes below.
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => void handleCopyMinutes()}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-sm font-semibold hover:bg-[var(--color-hover)] cursor-pointer"
                >
                  {copiedMinutes ? <Check className="w-4 h-4 text-[var(--color-status-success)]" /> : <Copy className="w-4 h-4" />}
                  <span>{copiedMinutes ? 'Copied' : 'Copy minutes'}</span>
                </button>
                <Link
                  to="/settings"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg font-semibold"
                >
                  <Settings className="w-4 h-4" />
                  <span>Add channel</span>
                </Link>
              </div>
            </div>

            <div className="flex flex-col gap-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)] font-semibold">
                  Exact Message Preview
                </span>
                <span className="font-mono-sm text-[11px] text-[var(--color-text-secondary)]">
                  Unchanged summary • No Jira links appended
                </span>
              </div>
              <pre className="p-4 rounded-xl bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] font-sans text-sm text-[var(--color-text-primary)] whitespace-pre-wrap break-words max-h-64 overflow-y-auto">
                {previewMessage}
              </pre>
            </div>
          </div>
        ) : (
          <>
            <TeamsChannelSelector
              selectedTeamId={selectedTeamId}
              selectedChannelId={selectedChannelId}
              defaultTeamId={projectDefault?.teamId}
              defaultChannelId={projectDefault?.channelId}
              disabled={isPosting}
              onChange={(sel) => {
                setSelectedTeamId(sel.teamId);
                setSelectedChannelId(sel.channelId);
                setPostError(null);
                setUnconfirmedWarning(false);
              }}
            />

            {/* Exact Message Preview */}
            <div className="flex flex-col gap-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)] font-semibold">
                  Exact Message Preview
                </span>
                <div className="flex items-center gap-3">
                  <span className="font-mono-sm text-[11px] text-[var(--color-text-secondary)]">
                    Unchanged summary • No Jira links appended
                  </span>
                  <button
                    type="button"
                    onClick={() => void handleCopyMinutes()}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-sm text-xs hover:bg-[var(--color-hover)] cursor-pointer"
                  >
                    {copiedMinutes ? <Check className="w-3.5 h-3.5 text-[var(--color-status-success)]" /> : <Copy className="w-3.5 h-3.5" />}
                    <span>{copiedMinutes ? 'Copied' : 'Copy minutes'}</span>
                  </button>
                </div>
              </div>
              <pre className="p-4 rounded-xl bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] font-sans text-sm text-[var(--color-text-primary)] whitespace-pre-wrap break-words max-h-64 overflow-y-auto">
                {previewMessage}
              </pre>
            </div>

            {postError && (
              <div
                role="alert"
                className="p-3.5 rounded-lg bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] font-body-sm flex items-start gap-2"
              >
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{postError}</span>
              </div>
            )}

            {unconfirmedWarning && (
              <div className="p-4 rounded-xl bg-[var(--color-status-warning-bg)] border border-[var(--color-status-warning)]/30 text-[var(--color-status-warning-text)] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="font-body-sm">
                  <strong>Post unconfirmed:</strong> The webhook request timed out and may have been delivered. Check the Teams channel before retrying.
                </div>
                <button
                  type="button"
                  disabled={isPosting}
                  onClick={() => void handlePostToTeams(true)}
                  className="shrink-0 inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-sm font-semibold hover:bg-[var(--color-hover)] cursor-pointer"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Confirm &amp; Retry</span>
                </button>
              </div>
            )}

            {postedInfo && postedInfo.status !== 'unconfirmed' && (
              <div className="p-4 rounded-xl bg-[var(--color-status-success-bg)] border border-[var(--color-status-success)]/30 text-[var(--color-status-success-text)] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="flex items-start gap-2.5">
                  <CheckCircle2 className="w-5 h-5 shrink-0 mt-0.5" />
                  <div className="font-body-sm">
                    <strong>Sent to Teams</strong>
                    {postedInfo.channelName ? ` (#${postedInfo.channelName})` : ''}.
                    {postedInfo.messageId ? ` Run ID: ${postedInfo.messageId}.` : ''}
                    {postedInfo.postedAt ? ` Posted at ${postedInfo.postedAt}.` : ''}
                  </div>
                </div>
                {postedInfo.webUrl && (
                  <a
                    href={postedInfo.webUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-sm font-semibold hover:bg-[var(--color-hover)] shrink-0"
                  >
                    <span>Open in Teams</span>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                )}
              </div>
            )}

            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                type="button"
                disabled={
                  isPosting ||
                  !selectedTeamId ||
                  !selectedChannelId ||
                  alreadyPostedToSelectedChannel
                }
                onClick={() => void handlePostToTeams(false)}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg font-semibold shadow-sm hover:brightness-105 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
              >
                {isPosting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Posting to Teams...</span>
                  </>
                ) : alreadyPostedToSelectedChannel ? (
                  <>
                    <CheckCircle2 className="w-4 h-4" />
                    <span>Posted to Channel</span>
                  </>
                ) : (
                  <>
                    <Send className="w-4 h-4" />
                    <span>Post to Teams</span>
                  </>
                )}
              </button>
            </div>
          </>
        )}
      </section>

      {/* Bottom Navigation Actions */}
      <div className="w-full pt-6 border-t border-[var(--color-border-subtle)] flex flex-wrap items-center justify-between gap-4">
        <span className="font-mono-sm text-mono-sm text-[var(--color-text-secondary)]">
          Analysis record saved to History.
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
