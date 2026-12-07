import React, { useEffect, useState, useMemo } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Ban,
  Calendar,
  Check,
  ChevronDown,
  ChevronRight,
  Clock,
  Edit3,
  Flag,
  FolderKanban,
  Loader2,
  Quote,
  RotateCcw,
  Save,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import {
  ACTION_TYPE_LABELS,
  mockAnalysisService,
} from '../services/mockAnalysisService';
import type {
  ActionType,
  AnalysisDetail,
  MockExecutionMode,
  ProposedAction,
  ReviewState,
} from '../types/analysis';

const ACTION_CATEGORIES: {
  type: ActionType;
  heading: string;
  badgeText: string;
}[] = [
  { type: 'create_issue', heading: 'Create Issue', badgeText: 'CREATE ISSUE' },
  { type: 'update_issue', heading: 'Update Issue', badgeText: 'UPDATE ISSUE' },
  { type: 'transition_issue', heading: 'Transition Issue', badgeText: 'TRANSITION ISSUE' },
  { type: 'flag_blocker', heading: 'Flag Blocker', badgeText: 'FLAG BLOCKER' },
];

function getInitials(name: string): string {
  if (!name || name === 'Unassigned') return '--';
  return name
    .split(/\s+/)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .slice(0, 2)
    .join('');
}

export const ReviewPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [analysis, setAnalysis] = useState<AnalysisDetail | null>(null);
  const [loading, setLoading] = useState(Boolean(id));
  const [notFound, setNotFound] = useState(!id);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Accordion states
  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({});
  const [droppedExpanded, setDroppedExpanded] = useState(true);

  // Edit Drawer state
  const [editingAction, setEditingAction] = useState<ProposedAction | null>(null);
  const [editSummary, setEditSummary] = useState('');
  const [editDescription, setEditDescription] = useState('');
  const [editIssueKey, setEditIssueKey] = useState('');
  const [editAssignee, setEditAssignee] = useState('Unassigned');
  const [editToStatus, setEditToStatus] = useState('');
  const [editError, setEditError] = useState<string | null>(null);
  const [isSavingEdit, setIsSavingEdit] = useState(false);

  // Apply / Execution state
  const [isApplying, setIsApplying] = useState(false);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [executionMode, setExecutionMode] = useState<MockExecutionMode>('partial');

  useEffect(() => {
    if (!id) return;

    let ignore = false;
    mockAnalysisService
      .getAnalysisById(id)
      .then((detail) => {
        if (ignore) return;
        if (!detail) {
          setNotFound(true);
        } else {
          setNotFound(false);
          setAnalysis(detail);
        }
        setLoadError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (ignore) return;
        setLoadError(err instanceof Error ? err.message : 'Unable to load analysis details.');
        setLoading(false);
      });

    return () => {
      ignore = true;
    };
  }, [id]);

  const roster = useMemo(() => mockAnalysisService.getProjectRoster(), []);
  const eligibleIssues = useMemo(
    () => mockAnalysisService.getEligibleIssues(analysis?.projectKey),
    [analysis?.projectKey],
  );
  const permittedTransitions = useMemo(() => mockAnalysisService.getPermittedTransitions(), []);

  const counts = useMemo(() => {
    const actions = analysis?.actions ?? [];
    return {
      total: actions.length,
      approved: actions.filter((a) => a.reviewState === 'approved').length,
      rejected: actions.filter((a) => a.reviewState === 'rejected').length,
      pending: actions.filter((a) => a.reviewState === 'pending').length,
    };
  }, [analysis]);

  const groupedActions = useMemo(() => {
    const actions = analysis?.actions ?? [];
    return ACTION_CATEGORIES.map((cat) => ({
      ...cat,
      items: actions.filter((a) => a.actionType === cat.type),
    }));
  }, [analysis]);

  const toggleGroup = (key: string) => {
    setCollapsedGroups((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const handleReviewState = async (actionId: string, state: ReviewState) => {
    if (!analysis || isApplying) return;
    setApplyError(null);
    try {
      const updated = await mockAnalysisService.setActionReviewState(analysis.id, actionId, state);
      setAnalysis(updated);
    } catch (err) {
      setApplyError(err instanceof Error ? err.message : 'Could not update review decision.');
    }
  };

  const openEditDrawer = (action: ProposedAction) => {
    if (isApplying) return;
    setEditingAction(action);
    setEditSummary(action.summary);
    setEditDescription(action.description ?? '');
    setEditIssueKey(action.issueKey ?? eligibleIssues[0]?.key ?? '');
    setEditAssignee(action.assignee || 'Unassigned');
    setEditToStatus(action.toStatus ?? permittedTransitions[0] ?? 'In Progress');
    setEditError(null);
  };

  const closeEditDrawer = () => {
    if (isSavingEdit) return;
    setEditingAction(null);
    setEditError(null);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!analysis || !editingAction || isSavingEdit) return;

    if (!editSummary.trim()) {
      setEditError('Issue summary / title is required.');
      return;
    }

    setIsSavingEdit(true);
    setEditError(null);
    try {
      const updated = await mockAnalysisService.editProposedAction(analysis.id, editingAction.id, {
        summary: editSummary.trim(),
        description:
          editingAction.actionType === 'transition_issue' ? undefined : editDescription.trim(),
        issueKey: editingAction.actionType === 'create_issue' ? undefined : editIssueKey,
        assignee: editAssignee,
        toStatus: editingAction.actionType === 'transition_issue' ? editToStatus : undefined,
      });
      setAnalysis(updated);
      setEditingAction(null);
    } catch (err) {
      setEditError(err instanceof Error ? err.message : 'Unable to save changes.');
    } finally {
      setIsSavingEdit(false);
    }
  };

  const handleApplyApproved = async () => {
    if (!analysis || counts.approved === 0 || isApplying) return;

    setIsApplying(true);
    setApplyError(null);
    try {
      await mockAnalysisService.applyApprovedActions(analysis.id, executionMode);
      navigate(`/analysis/${analysis.id}/results`);
    } catch (err) {
      setApplyError(
        err instanceof Error
          ? err.message
          : 'Mock execution failed before producing results. Your review decisions were preserved.',
      );
      setIsApplying(false);
    }
  };

  if (loading) {
    return (
      <div className="w-full max-w-[1080px] mx-auto py-16 flex flex-col items-center justify-center text-center">
        <Loader2 className="w-7 h-7 text-[var(--color-brand-plum)] animate-spin mb-3" />
        <h2 className="font-title-md text-title-md text-[var(--color-text-primary)]">
          Loading proposed Jira actions...
        </h2>
        <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] mt-1">
          Retrieving mock analysis {id}
        </p>
      </div>
    );
  }

  if (notFound || loadError || !analysis) {
    return (
      <div className="w-full max-w-[820px] mx-auto py-12">
        <div className="p-8 rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] shadow-sm flex flex-col items-start gap-4">
          <div className="w-10 h-10 rounded-full bg-[var(--color-status-error-bg)] text-[var(--color-status-error)] flex items-center justify-center">
            <AlertCircle className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-headline-md text-headline-md text-[var(--color-text-primary)]">
              Analysis not found
            </h1>
            <p className="font-body-md text-body-md text-[var(--color-text-secondary)] mt-1">
              {loadError ??
                `No mock analysis record exists for ID "${id ?? ''}". It may have been cleared or the URL is invalid.`}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Link
              to="/history"
              className="px-4 py-2 rounded-lg bg-[var(--color-surface-container)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-lg text-label-lg hover:bg-[var(--color-hover)] transition-colors"
            >
              View History
            </Link>
            <Link
              to="/analysis/new"
              className="px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-semibold hover:brightness-105 transition-all"
            >
              Start New Analysis
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full max-w-[1080px] mx-auto py-8 pb-32">
      {/* Top Meeting Context Header Section */}
      <div className="flex flex-col gap-4 mb-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="font-label-sm text-label-sm uppercase tracking-widest text-[var(--color-text-secondary)]">
              Analysis Review
            </span>
            <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-border-strong)]" />
            <span className="font-mono-sm text-mono-sm text-[var(--color-brand-plum)] bg-[var(--color-surface-container)] px-2 py-0.5 rounded border border-[var(--color-border-default)]">
              ID: {analysis.id}
            </span>
          </div>

          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--color-card)] border border-[var(--color-border-default)] font-mono-sm text-mono-sm text-[var(--color-text-secondary)]">
            <Sparkles className="w-3.5 h-3.5 text-[var(--color-brand-plum)]" aria-hidden="true" />
            <span>Status: {analysis.statusLabel}</span>
          </div>
        </div>

        {/* Editorial Heading & Live Counters */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <h1 className="font-headline-lg text-headline-lg text-[var(--color-text-primary)] tracking-tight">
              Review proposed changes
            </h1>
            <p className="font-body-md text-body-md text-[var(--color-text-secondary)] mt-1">
              Verify automated ticket proposals extracted from meeting notes before applying mock Jira updates.
            </p>
          </div>

          <div className="flex items-center gap-2 bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] p-1.5 rounded-xl shadow-xs shrink-0">
            <div className="px-3 py-1 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-subtle)] flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[var(--color-brand-plum)]" />
              <span className="font-label-sm text-label-sm text-[var(--color-text-primary)] font-semibold tabular-nums">
                {counts.total} Proposed
              </span>
            </div>
            <div className="px-3 py-1 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-subtle)] flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[var(--color-status-success)]" />
              <span className="font-label-sm text-label-sm text-[var(--color-text-primary)] tabular-nums">
                {counts.approved} Approved
              </span>
            </div>
            <div className="px-3 py-1 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-subtle)] flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[var(--color-status-error)]" />
              <span className="font-label-sm text-label-sm text-[var(--color-text-primary)] tabular-nums">
                {counts.rejected} Rejected
              </span>
            </div>
          </div>
        </div>

        {/* Meeting Metadata Strip */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-4 rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] shadow-xs">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-[var(--color-surface-container)] flex items-center justify-center shrink-0 border border-[var(--color-border-subtle)]">
              <Calendar className="w-4 h-4 text-[var(--color-brand-plum)]" aria-hidden="true" />
            </div>
            <div className="flex flex-col min-w-0">
              <span className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]">
                Meeting Title
              </span>
              <span className="font-title-md text-body-md font-semibold text-[var(--color-text-primary)] truncate">
                {analysis.title}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-[var(--color-surface-container)] flex items-center justify-center shrink-0 border border-[var(--color-border-subtle)]">
              <Clock className="w-4 h-4 text-[var(--color-brand-plum)]" aria-hidden="true" />
            </div>
            <div className="flex flex-col min-w-0">
              <span className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]">
                Recorded Date
              </span>
              <span className="font-title-md text-body-md font-semibold text-[var(--color-text-primary)]">
                {analysis.date}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-[var(--color-surface-container)] flex items-center justify-center shrink-0 border border-[var(--color-border-subtle)]">
              <FolderKanban className="w-4 h-4 text-[var(--color-brand-plum)]" aria-hidden="true" />
            </div>
            <div className="flex flex-col min-w-0">
              <span className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]">
                Target Project
              </span>
              <span className="font-title-md text-body-md font-semibold text-[var(--color-text-primary)] truncate">
                {analysis.projectKey} — {analysis.projectName}
              </span>
            </div>
          </div>
        </div>

        {/* Fallback Extraction Notice */}
        {analysis.fallbackUsed && (
          <div className="flex items-start gap-3 p-4 rounded-xl bg-[var(--color-status-warning-bg)] border border-[var(--color-status-warning)]/40 text-[var(--color-status-warning-text)]">
            <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5 text-[var(--color-status-warning)]" aria-hidden="true" />
            <div className="flex flex-col gap-0.5">
              <span className="font-title-md text-body-md font-semibold">
                Fallback extraction used
              </span>
              <span className="font-body-sm text-body-sm opacity-90">
                {analysis.fallbackReason ??
                  'Fallback extraction was used for this analysis. Please review all proposed changes carefully before applying.'}
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Grouped Action Categories */}
      <div className="flex flex-col gap-6">
        {groupedActions.map((group) => {
          if (group.items.length === 0) return null;
          const isCollapsed = !!collapsedGroups[group.type];

          return (
            <section key={group.type} className="flex flex-col gap-3">
              <div className="flex items-center gap-2 pb-1">
                <button
                  type="button"
                  onClick={() => toggleGroup(group.type)}
                  aria-expanded={!isCollapsed}
                  className="flex items-center gap-2 text-left group cursor-pointer"
                >
                  {isCollapsed ? (
                    <ChevronRight className="w-4 h-4 text-[var(--color-text-secondary)]" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-[var(--color-text-secondary)]" />
                  )}
                  <h2 className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]">
                    {group.heading}
                  </h2>
                </button>
                <span className="font-mono-sm text-mono-sm px-2 py-0.5 rounded-full bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] border border-[var(--color-border-subtle)] tabular-nums">
                  {group.items.length} {group.items.length === 1 ? 'action' : 'actions'}
                </span>
              </div>

              {!isCollapsed && (
                <div className="flex flex-col gap-3">
                  {group.items.map((action) => (
                    <ActionReviewCard
                      key={action.id}
                      action={action}
                      badgeText={group.badgeText}
                      disabled={isApplying}
                      onApprove={() => handleReviewState(action.id, 'approved')}
                      onReject={() => handleReviewState(action.id, 'rejected')}
                      onResetPending={() => handleReviewState(action.id, 'pending')}
                      onEdit={() => openEditDrawer(action)}
                    />
                  ))}
                </div>
              )}
            </section>
          );
        })}

        {/* Dropped by Validation Checks */}
        {analysis.droppedActions.length > 0 && (
          <section className="rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] overflow-hidden shadow-xs">
            <button
              type="button"
              onClick={() => setDroppedExpanded((v) => !v)}
              aria-expanded={droppedExpanded}
              className="w-full p-4 flex items-center justify-between text-left hover:bg-[var(--color-surface-subtle)] transition-colors cursor-pointer"
            >
              <div className="flex flex-wrap items-center gap-2">
                <ShieldAlert className="w-5 h-5 text-[var(--color-status-warning)]" aria-hidden="true" />
                <span className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]">
                  Dropped by validation ({analysis.droppedActions.length})
                </span>
                <span className="font-mono-sm text-mono-sm px-2 py-0.5 rounded-full bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] border border-[var(--color-status-error)]/30">
                  Excluded from execution
                </span>
              </div>
              {droppedExpanded ? (
                <ChevronDown className="w-5 h-5 text-[var(--color-text-secondary)]" />
              ) : (
                <ChevronRight className="w-5 h-5 text-[var(--color-text-secondary)]" />
              )}
            </button>

            {droppedExpanded && (
              <div className="p-4 pt-2 border-t border-[var(--color-border-subtle)] flex flex-col gap-3 bg-[var(--color-surface-subtle)]">
                {analysis.droppedActions.map((dropped) => (
                  <div
                    key={dropped.id}
                    className="p-4 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] flex flex-col gap-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        {dropped.issueKey && (
                          <span className="font-mono-md text-mono-md text-[var(--color-status-error-text)] bg-[var(--color-status-error-bg)] px-2 py-0.5 rounded border border-[var(--color-status-error)]/30">
                            {dropped.issueKey}
                          </span>
                        )}
                        <span className="font-title-md text-body-md font-semibold text-[var(--color-text-primary)]">
                          {dropped.summary}
                        </span>
                      </div>
                      <span className="font-label-sm text-label-sm uppercase px-2 py-0.5 rounded bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] font-semibold">
                        Dropped
                      </span>
                    </div>
                    <div className="p-2.5 rounded bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] font-mono-sm text-mono-sm text-[var(--color-status-error-text)] flex items-start gap-2">
                      <Ban className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                      <span>{dropped.reason}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}
      </div>

      {/* Apply Error Banner */}
      {applyError && (
        <div className="mt-6 p-4 rounded-xl bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/40 text-[var(--color-status-error-text)] flex items-start gap-3">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <div className="flex-1">
            <div className="font-title-md font-semibold">Mock Execution Interrupted</div>
            <p className="font-body-sm mt-1">{applyError}</p>
          </div>
        </div>
      )}

      {/* Dev-only Mock Execution Simulator */}
      {import.meta.env.DEV && (
        <div className="mt-6 p-3 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] flex flex-wrap items-center justify-between gap-3 text-xs font-mono-sm">
          <span className="text-[var(--color-text-secondary)]">
            Dev Mock Execution Outcome:
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                { value: 'partial', label: 'Default (Partial if blocker)' },
                { value: 'success', label: 'Complete Success' },
                { value: 'failure', label: 'Complete Failure' },
                { value: 'error', label: 'Pre-Result Error' },
              ] as { value: MockExecutionMode; label: string }[]
            ).map((opt) => (
              <button
                key={opt.value}
                type="button"
                disabled={isApplying}
                onClick={() => setExecutionMode(opt.value)}
                className={`px-2.5 py-1 rounded transition-colors cursor-pointer ${
                  executionMode === opt.value
                    ? 'bg-[var(--color-card)] text-[var(--color-text-primary)] font-semibold border border-[var(--color-border-default)] shadow-xs'
                    : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Sticky Bottom Decision Action Bar */}
      <div className="fixed bottom-0 left-0 lg:left-[240px] right-0 z-30 border-t border-[var(--color-border-default)] bg-[var(--color-header)] backdrop-blur-xl">
        <div className="max-w-[1080px] mx-auto px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-4 font-mono-sm text-mono-sm tabular-nums">
            <span className="text-[var(--color-status-success)] font-semibold">
              {counts.approved} Approved
            </span>
            <span className="text-[var(--color-text-disabled)]">•</span>
            <span className="text-[var(--color-status-error)] font-semibold">
              {counts.rejected} Rejected
            </span>
            <span className="text-[var(--color-text-disabled)]">•</span>
            <span className="text-[var(--color-text-secondary)]">
              {counts.pending} Pending
            </span>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden sm:inline font-body-sm text-body-sm text-[var(--color-text-secondary)]">
              {isApplying
                ? 'Running mock execution and verification...'
                : counts.approved > 0
                  ? `Ready to apply ${counts.approved} approved ${counts.approved === 1 ? 'action' : 'actions'}.`
                  : 'Approve at least 1 action to apply.'}
            </span>
            <button
              type="button"
              disabled={counts.approved === 0 || isApplying}
              onClick={handleApplyApproved}
              className={`px-5 py-2.5 rounded-lg font-label-lg text-label-lg font-semibold inline-flex items-center gap-2 transition-all ${
                counts.approved === 0 || isApplying
                  ? 'bg-[var(--color-surface-container)] border border-[var(--color-border-default)] text-[var(--color-text-disabled)] cursor-not-allowed'
                  : 'bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] hover:brightness-105 shadow-sm cursor-pointer'
              }`}
            >
              {isApplying ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Applying...</span>
                </>
              ) : (
                <>
                  <Check className="w-4 h-4" />
                  <span>Apply Approved ({counts.approved})</span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Slide-Over Edit Drawer */}
      {editingAction && (
        <div
          className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex justify-end"
          role="dialog"
          aria-modal="true"
          aria-labelledby="edit-drawer-title"
        >
          <div className="w-full max-w-lg bg-[var(--color-card)] border-l border-[var(--color-border-default)] shadow-2xl flex flex-col justify-between h-full">
            <div className="p-6 border-b border-[var(--color-border-subtle)] flex items-start justify-between gap-4">
              <div className="flex flex-col gap-1">
                <div className="flex items-center gap-2">
                  <span className="font-label-sm text-label-sm uppercase px-2 py-0.5 rounded bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] border border-[var(--color-border-subtle)] font-semibold">
                    {ACTION_TYPE_LABELS[editingAction.actionType]}
                  </span>
                  {editingAction.issueKey && (
                    <span className="font-mono-md text-mono-md text-[var(--color-text-primary)]">
                      {editingAction.issueKey}
                    </span>
                  )}
                </div>
                <h2
                  id="edit-drawer-title"
                  className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]"
                >
                  Edit Proposed Action
                </h2>
                <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                  Saving changes to an approved action resets its status to Pending.
                </p>
              </div>
              <button
                type="button"
                onClick={closeEditDrawer}
                aria-label="Close edit drawer"
                className="w-8 h-8 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form
              id="edit-action-form"
              onSubmit={handleSaveEdit}
              className="p-6 overflow-y-auto flex-1 flex flex-col gap-4"
            >
              {editingAction.actionType !== 'create_issue' && (
                <div className="flex flex-col gap-1.5">
                  <label
                    htmlFor="edit-issue-key"
                    className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]"
                  >
                    Existing Jira Issue Key
                  </label>
                  <select
                    id="edit-issue-key"
                    value={editIssueKey}
                    onChange={(e) => setEditIssueKey(e.target.value)}
                    className="w-full h-10 px-3 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-mono-md text-mono-md focus:outline-none focus:border-[var(--color-brand-plum)]"
                  >
                    {eligibleIssues.map((issue) => (
                      <option key={issue.key} value={issue.key}>
                        {issue.key} — {issue.summary}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="edit-summary"
                  className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]"
                >
                  Issue Title / Summary
                </label>
                <input
                  id="edit-summary"
                  type="text"
                  value={editSummary}
                  onChange={(e) => {
                    setEditSummary(e.target.value);
                    if (editError) setEditError(null);
                  }}
                  className="w-full h-10 px-3 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-body-md text-body-md focus:outline-none focus:border-[var(--color-brand-plum)]"
                />
              </div>

              {editingAction.actionType !== 'transition_issue' && (
                <div className="flex flex-col gap-1.5">
                  <label
                    htmlFor="edit-description"
                    className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]"
                  >
                    {editingAction.actionType === 'flag_blocker'
                      ? 'Blocker Reason / Modification'
                      : 'Proposed Description / Modification'}
                  </label>
                  <textarea
                    id="edit-description"
                    rows={3}
                    value={editDescription}
                    onChange={(e) => setEditDescription(e.target.value)}
                    className="w-full p-3 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-body-md text-body-md focus:outline-none focus:border-[var(--color-brand-plum)] resize-y"
                  />
                </div>
              )}

              {editingAction.actionType === 'transition_issue' && (
                <div className="flex flex-col gap-1.5">
                  <label
                    htmlFor="edit-status"
                    className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]"
                  >
                    Target Status Transition ({editingAction.fromStatus ?? 'Current'} →)
                  </label>
                  <select
                    id="edit-status"
                    value={editToStatus}
                    onChange={(e) => setEditToStatus(e.target.value)}
                    className="w-full h-10 px-3 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-body-md text-body-md focus:outline-none focus:border-[var(--color-brand-plum)]"
                  >
                    {permittedTransitions.map((status) => (
                      <option key={status} value={status}>
                        {status}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor="edit-assignee"
                  className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]"
                >
                  Proposed Assignee
                </label>
                <select
                  id="edit-assignee"
                  value={editAssignee}
                  onChange={(e) => setEditAssignee(e.target.value)}
                  className="w-full h-10 px-3 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-body-md text-body-md focus:outline-none focus:border-[var(--color-brand-plum)]"
                >
                  {roster.map((member) => (
                    <option key={member.id} value={member.name}>
                      {member.name}
                      {member.name !== 'Unassigned' ? ` (${member.role})` : ''}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <span className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]">
                  Transcript Evidence (Read-only)
                </span>
                <div className="p-3 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] text-[var(--color-text-secondary)] italic font-body-sm text-body-sm">
                  {editingAction.evidence}
                </div>
              </div>

              {editError && (
                <div className="p-3 rounded-lg bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] font-body-sm text-body-sm flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0" />
                  <span>{editError}</span>
                </div>
              )}
            </form>

            <div className="p-5 border-t border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)] flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={closeEditDrawer}
                disabled={isSavingEdit}
                className="px-4 py-2 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-card)] text-[var(--color-text-primary)] hover:bg-[var(--color-hover)] font-label-lg text-label-lg transition-colors cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                form="edit-action-form"
                disabled={isSavingEdit}
                className="px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] hover:brightness-105 font-label-lg text-label-lg font-semibold inline-flex items-center gap-1.5 transition-all cursor-pointer"
              >
                <Save className="w-4 h-4" />
                <span>
                  {editingAction.reviewState === 'approved'
                    ? 'Save Changes & Reset to Pending'
                    : 'Save Changes'}
                </span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

interface ActionReviewCardProps {
  action: ProposedAction;
  badgeText: string;
  disabled: boolean;
  onApprove: () => void;
  onReject: () => void;
  onResetPending: () => void;
  onEdit: () => void;
}

const ActionReviewCard: React.FC<ActionReviewCardProps> = ({
  action,
  badgeText,
  disabled,
  onApprove,
  onReject,
  onResetPending,
  onEdit,
}) => {
  const isApproved = action.reviewState === 'approved';
  const isRejected = action.reviewState === 'rejected';

  const cardBorder = isApproved
    ? 'border-[var(--color-status-success)]/60'
    : isRejected
      ? 'border-[var(--color-status-error)]/50 opacity-80'
      : 'border-[var(--color-border-default)] hover:border-[var(--color-brand-plum)]/40';

  return (
    <article
      className={`rounded-xl bg-[var(--color-card)] border p-5 flex flex-col gap-4 transition-all shadow-xs ${cardBorder}`}
    >
      {/* Top Row: Type, Issue Key (where applicable), Assignee, Review State */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`font-label-sm text-label-sm uppercase px-2 py-0.5 rounded font-semibold tracking-wider border ${
              action.actionType === 'flag_blocker'
                ? 'bg-[var(--color-status-warning-bg)] text-[var(--color-status-warning-text)] border-[var(--color-status-warning)]/40'
                : 'bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] border-[var(--color-border-subtle)]'
            }`}
          >
            {badgeText}
          </span>

          {action.issueKey && (
            <span className="font-mono-md text-mono-md text-[var(--color-text-primary)] px-2 py-0.5 bg-[var(--color-surface-subtle)] rounded border border-[var(--color-border-default)]">
              {action.issueKey}
            </span>
          )}

          <div className="flex items-center gap-1.5 bg-[var(--color-surface-subtle)] px-2 py-0.5 rounded-md border border-[var(--color-border-subtle)]">
            <span className="w-4 h-4 rounded-full bg-[var(--color-brand-plum)] text-white font-mono-sm text-[9px] flex items-center justify-center font-bold">
              {getInitials(action.assignee)}
            </span>
            <span className="font-body-sm text-body-sm text-[var(--color-text-primary)]">
              {action.assignee || 'Unassigned'}
            </span>
          </div>
        </div>

        {/* Review State Badge */}
        <div
          className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border font-label-sm text-label-sm font-medium ${
            isApproved
              ? 'bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] border-[var(--color-status-success)]/30'
              : isRejected
                ? 'bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] border-[var(--color-status-error)]/30'
                : 'bg-[var(--color-status-warning-bg)] text-[var(--color-status-warning-text)] border-[var(--color-status-warning)]/30'
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              isApproved
                ? 'bg-[var(--color-status-success)]'
                : isRejected
                  ? 'bg-[var(--color-status-error)]'
                  : 'bg-[var(--color-status-warning)]'
            }`}
          />
          <span>
            {isApproved ? 'Approved' : isRejected ? 'Rejected' : 'Pending'}
          </span>
        </div>
      </div>

      {/* Issue Summary */}
      <div className="flex flex-col gap-1">
        <span className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)]">
          {action.actionType === 'create_issue' ? 'Proposed Issue Title' : 'Issue Summary'}
        </span>
        <h3 className="font-title-md text-title-md text-[var(--color-text-primary)]">
          {action.summary}
        </h3>
      </div>

      {/* Action-Specific Details */}
      {action.actionType === 'create_issue' && (
        <div className="bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] rounded-lg p-3 flex flex-col gap-1.5">
          <div className="font-mono-sm text-mono-sm text-[var(--color-text-secondary)] flex flex-wrap gap-x-3 gap-y-1">
            <span>
              Type: <strong className="text-[var(--color-text-primary)]">{action.issueType ?? 'Task'}</strong>
            </span>
            <span>•</span>
            <span>
              Assignee: <strong className="text-[var(--color-text-primary)]">{action.assignee}</strong>
            </span>
          </div>
          {action.description && (
            <p className="font-body-sm text-body-sm text-[var(--color-text-primary)]">
              {action.description}
            </p>
          )}
        </div>
      )}

      {action.actionType === 'update_issue' && (
        <div className="bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] rounded-lg p-3 flex flex-col gap-2">
          <div className="flex flex-wrap items-center gap-2 font-mono-sm text-mono-sm">
            <span className="text-[var(--color-text-secondary)] uppercase">Assignee:</span>
            {action.previousAssignee && action.previousAssignee !== action.assignee ? (
              <>
                <span className="line-through text-[var(--color-status-error-text)] bg-[var(--color-status-error-bg)] px-2 py-0.5 rounded">
                  {action.previousAssignee}
                </span>
                <ArrowRight className="w-3.5 h-3.5 text-[var(--color-brand-plum)]" />
                <span className="text-[var(--color-status-success-text)] bg-[var(--color-status-success-bg)] px-2 py-0.5 rounded font-semibold">
                  {action.assignee}
                </span>
              </>
            ) : (
              <span className="text-[var(--color-text-primary)] font-semibold">
                {action.assignee}
              </span>
            )}
          </div>
          {action.description && (
            <p className="font-body-sm text-body-sm text-[var(--color-text-primary)]">
              {action.description}
            </p>
          )}
        </div>
      )}

      {action.actionType === 'transition_issue' && (
        <div className="bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] rounded-lg p-3 flex flex-wrap items-center gap-3">
          <span className="font-mono-sm text-mono-sm text-[var(--color-text-secondary)] uppercase">
            Status Transition:
          </span>
          <div className="flex items-center gap-2 font-mono-md text-mono-md">
            <span className="text-[var(--color-text-secondary)] bg-[var(--color-card)] px-2.5 py-0.5 rounded border border-[var(--color-border-default)]">
              {action.fromStatus ?? 'To Do'}
            </span>
            <ArrowRight className="w-4 h-4 text-[var(--color-brand-plum)]" />
            <span className="text-[var(--color-primary-accent-text)] bg-[var(--color-primary-accent)] px-2.5 py-0.5 rounded font-semibold">
              {action.toStatus ?? 'In Review'}
            </span>
          </div>
        </div>
      )}

      {action.actionType === 'flag_blocker' && (
        <div className="bg-[var(--color-status-warning-bg)] border-l-4 border-[var(--color-status-warning)] p-3 rounded-r-lg flex items-start gap-2.5">
          <Flag className="w-4 h-4 text-[var(--color-status-warning)] shrink-0 mt-0.5" aria-hidden="true" />
          <div className="flex flex-col gap-0.5">
            <span className="font-mono-sm text-mono-sm text-[var(--color-status-warning-text)] font-semibold uppercase">
              Blocker Note
            </span>
            <span className="font-body-md text-body-md text-[var(--color-text-primary)]">
              {action.description ?? 'Blocked pending external dependency.'}
            </span>
          </div>
        </div>
      )}

      {/* Transcript Evidence Quote */}
      <div className="bg-[var(--color-surface-subtle)] border-l-2 border-[var(--color-brand-plum)] p-3 rounded-r-lg flex items-start gap-2">
        <Quote className="w-4 h-4 text-[var(--color-brand-plum)] shrink-0 mt-0.5" aria-hidden="true" />
        <blockquote className="font-body-sm text-body-sm italic text-[var(--color-text-secondary)]">
          {action.evidence}
        </blockquote>
      </div>

      {/* Footer Decision Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[var(--color-border-subtle)]">
        <span className="font-mono-sm text-mono-sm text-[var(--color-text-secondary)]">
          {isApproved
            ? 'Included in Apply Approved batch'
            : isRejected
              ? 'Excluded from execution'
              : 'Awaiting human decision'}
        </span>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={disabled}
            onClick={onEdit}
            className="px-3 py-1.5 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-card)] text-[var(--color-text-primary)] hover:bg-[var(--color-hover)] font-label-lg text-label-lg inline-flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-50"
          >
            <Edit3 className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Edit</span>
          </button>

          {action.reviewState !== 'pending' && (
            <button
              type="button"
              disabled={disabled}
              onClick={onResetPending}
              className="px-3 py-1.5 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-card)] text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-hover)] font-label-lg text-label-lg inline-flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-50"
            >
              <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Reset</span>
            </button>
          )}

          <button
            type="button"
            disabled={disabled}
            onClick={onReject}
            aria-pressed={isRejected}
            className={`px-3 py-1.5 rounded-lg border font-label-lg text-label-lg inline-flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-50 ${
              isRejected
                ? 'bg-[var(--color-status-error-bg)] border-[var(--color-status-error)] text-[var(--color-status-error-text)] font-semibold'
                : 'bg-[var(--color-card)] border-[var(--color-border-default)] text-[var(--color-status-error)] hover:bg-[var(--color-status-error-bg)]'
            }`}
          >
            <X className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Reject</span>
          </button>

          <button
            type="button"
            disabled={disabled}
            onClick={onApprove}
            aria-pressed={isApproved}
            className={`px-3.5 py-1.5 rounded-lg font-label-lg text-label-lg font-semibold inline-flex items-center gap-1.5 transition-all cursor-pointer disabled:opacity-50 ${
              isApproved
                ? 'bg-[var(--color-status-success)] text-white shadow-xs'
                : 'bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] hover:brightness-105'
            }`}
          >
            <Check className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{isApproved ? 'Approved' : 'Approve'}</span>
          </button>
        </div>
      </div>
    </article>
  );
};
