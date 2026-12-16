import type {
  ActionExecutionResult,
  ActionType,
  AnalysisDetail,
  AnalysisFormData,
  AnalysisStatus,
  ApiActionEditRequest,
  ApiActionResponse,
  ApiActionResultItem,
  ApiApplyResponse,
  ApiMeetingCreateRequest,
  ApiMeetingDetailResponse,
  ApiMeetingHistoryItem,
  ApiProblemItem,
  ApiTeamsPostRecord,
  ApiWisprConnectionStatus,
  ApiWisprNoteDetailResponse,
  ApiWisprNoteListItem,
  BackendActionType,
  DroppedAction,
  ExecutionResult,
  IntegrationConnectionStatus,
  MeetingType,
  OverallExecutionStatus,
  ProposedAction,
  RecentAnalysis,
  TargetStatus,
  TeamsPostInfo,
  WisprNoteDetail,
  WisprNoteSummary,
} from '../types/analysis';

export const ACTION_TYPE_LABELS: Record<ActionType, string> = {
  create_issue: 'Create Issue',
  update_issue: 'Update Issue',
  transition_issue: 'Transition Issue',
  flag_blocker: 'Flag Blocker',
};

export const MEETING_TYPE_OPTIONS: { value: MeetingType; label: string }[] = [
  { value: 'standup', label: 'Standup' },
  { value: 'sprint_planning', label: 'Sprint Planning' },
  { value: 'sprint_review', label: 'Sprint Review' },
  { value: 'retrospective', label: 'Retrospective' },
  { value: 'other', label: 'Other' },
];

export const MEETING_TYPE_LABELS: Record<MeetingType, string> = {
  standup: 'Standup',
  sprint_planning: 'Sprint Planning',
  sprint_review: 'Sprint Review',
  retrospective: 'Retrospective',
  other: 'Other',
};

export const TARGET_STATUS_OPTIONS: TargetStatus[] = [
  'To Do',
  'In Progress',
  'In Review',
  'Done',
];

export function mapBackendActionType(type: BackendActionType | string): ActionType {
  switch (type) {
    case 'create':
      return 'create_issue';
    case 'update':
      return 'update_issue';
    case 'transition':
      return 'transition_issue';
    case 'flag_blocker':
      return 'flag_blocker';
    default:
      return 'update_issue';
  }
}

export function mapFrontendActionType(type: ActionType): BackendActionType {
  switch (type) {
    case 'create_issue':
      return 'create';
    case 'update_issue':
      return 'update';
    case 'transition_issue':
      return 'transition';
    case 'flag_blocker':
      return 'flag_blocker';
  }
}

export function formatStatusLabel(status: AnalysisStatus): string {
  switch (status) {
    case 'processing':
      return 'Processing';
    case 'ready':
      return 'Ready for Review';
    case 'applied':
      return 'Applied';
    case 'failed':
      return 'Failed';
  }
}

/**
 * Determines whether the model that produced the plan was a fallback model
 * (PRD Section 8.2: main is qwen/qwen3.8-27b; cloud backup is openai/gpt-oss-120b;
 * laptop fallback is qwen2.5:7b-instruct).
 */
export function detectFallbackModel(model: string | null | undefined): {
  fallbackUsed: boolean;
  fallbackReason?: string;
} {
  if (!model) return { fallbackUsed: false };
  const normalized = model.toLowerCase();
  if (normalized.includes('qwen3.8-27b') || normalized.includes('qwen/qwen3.8')) {
    return { fallbackUsed: false };
  }
  if (normalized.includes('qwen2.5') || normalized.includes('ollama') || normalized.includes('laptop')) {
    return {
      fallbackUsed: true,
      fallbackReason: `Produced by offline laptop fallback model (${model}). Standup recall may be lower — review each action carefully.`,
    };
  }
  if (normalized.includes('gpt-oss') || normalized.includes('backup')) {
    return {
      fallbackUsed: true,
      fallbackReason: `Main model was unavailable; plan produced by cloud backup model (${model}).`,
    };
  }
  return {
    fallbackUsed: true,
    fallbackReason: `Plan produced by fallback model (${model}).`,
  };
}

export function mapMeetingCreateRequest(form: AnalysisFormData): ApiMeetingCreateRequest {
  return {
    title: form.meetingTitle.trim(),
    meeting_type: form.meetingType,
    meeting_date: form.meetingDate,
    project_key: form.jiraProject.trim().toUpperCase(),
    transcript: form.transcriptText,
    source: form.source,
    source_note_id: form.source === 'wispr_flow' ? form.sourceNoteId : null,
  };
}

export function mapApiAction(action: ApiActionResponse): ProposedAction {
  const actionType = mapBackendActionType(action.type);
  const summaryFallback =
    action.summary ||
    (actionType === 'transition_issue' && action.issue_key
      ? `Move ${action.issue_key} to ${action.target_status ?? 'new status'}`
      : actionType === 'flag_blocker' && action.issue_key
        ? `Flag blocker on ${action.issue_key}`
        : action.issue_key
          ? `Update ${action.issue_key}`
          : 'Untitled action');

  return {
    id: action.id,
    meetingId: action.meeting_id,
    actionType,
    summary: summaryFallback,
    description: action.description ?? undefined,
    issueKey: action.issue_key ?? undefined,
    issueType: actionType === 'create_issue' ? 'Task' : undefined,
    assignee: action.assignee ?? 'Unassigned',
    toStatus: action.target_status ?? undefined,
    blocker: action.blocker ?? undefined,
    evidence: action.evidence,
    reviewState: action.state,
  };
}

export function mapApiProblem(problem: ApiProblemItem, index: number): DroppedAction {
  const a = problem.action ?? {};
  const actionType = a.type ? mapBackendActionType(a.type) : undefined;
  const summary =
    a.summary ||
    a.blocker ||
    (a.target_status ? `Move to ${a.target_status}` : '') ||
    a.evidence ||
    'Dropped proposal';

  return {
    id: a.id || `dropped-${index}`,
    actionType,
    issueKey: a.issue_key ?? undefined,
    summary,
    description: a.description ?? undefined,
    assignee: a.assignee ?? undefined,
    toStatus: a.target_status ?? undefined,
    blocker: a.blocker ?? undefined,
    evidence: a.evidence,
    reason: problem.reason,
  };
}

export function mapActionEditRequest(
  actionType: ActionType,
  updates: {
    summary?: string;
    description?: string;
    issueKey?: string;
    assignee?: string;
    toStatus?: string;
    blocker?: string;
  },
): ApiActionEditRequest {
  const payload: ApiActionEditRequest = {};
  if (updates.summary !== undefined) {
    payload.summary = updates.summary.trim() || null;
  }
  if (updates.description !== undefined && actionType !== 'transition_issue') {
    payload.description = updates.description.trim() || null;
  }
  if (updates.issueKey !== undefined && actionType !== 'create_issue') {
    payload.issue_key = updates.issueKey.trim() || null;
  }
  if (updates.assignee !== undefined) {
    payload.assignee = updates.assignee === 'Unassigned' ? null : updates.assignee;
  }
  if (updates.toStatus !== undefined && actionType === 'transition_issue') {
    payload.target_status = updates.toStatus as TargetStatus;
  }
  if (updates.blocker !== undefined && actionType === 'flag_blocker') {
    payload.blocker = updates.blocker.trim() || null;
  }
  return payload;
}

export function mapApiTeamsPost(post: ApiTeamsPostRecord | null | undefined): TeamsPostInfo | null {
  if (!post) return null;
  return {
    meetingId: post.meeting_id,
    teamId: post.team_id,
    channelId: post.channel_id,
    teamName: post.team_name ?? undefined,
    channelName: post.channel_name ?? undefined,
    messageId: post.message_id ?? undefined,
    webUrl: post.web_url ?? undefined,
    postedBy: post.posted_by ?? undefined,
    postedAt: post.posted_at ?? undefined,
    status: post.status ?? 'sent',
    safeErrorCode: post.safe_error_code ?? undefined,
    alreadyPosted: post.already_posted ?? false,
  };
}

export function mapApiMeetingDetail(dto: ApiMeetingDetailResponse): AnalysisDetail {
  const fallback = detectFallbackModel(dto.model);
  return {
    id: dto.id,
    title: dto.title,
    meetingType: dto.meeting_type ?? 'other',
    date: dto.meeting_date,
    projectKey: dto.project_key,
    projectName: dto.project_key,
    transcript: dto.transcript ?? '',
    source: dto.source ?? 'manual',
    sourceNoteId: dto.source_note_id ?? null,
    status: dto.status,
    statusLabel: formatStatusLabel(dto.status),
    model: dto.model,
    error: dto.error,
    fallbackUsed: fallback.fallbackUsed,
    fallbackReason: fallback.fallbackReason,
    actions: (dto.actions ?? []).map(mapApiAction),
    droppedActions: (dto.problems ?? []).map(mapApiProblem),
    teamsPost: mapApiTeamsPost(dto.teams_post),
  };
}

export function mapApiHistoryItem(item: ApiMeetingHistoryItem): RecentAnalysis {
  return {
    id: item.id,
    title: item.title,
    meetingType: item.meeting_type ?? 'other',
    source: item.source ?? 'manual',
    sourceNoteId: item.source_note_id ?? null,
    projectKey: item.project_key ?? 'JIRA',
    projectName: item.project_key ?? 'Jira Project',
    date: item.meeting_date,
    time: '',
    transcriptLengthDesc: item.source === 'wispr_flow' ? 'Wispr Flow' : 'Meeting notes',
    status: item.status,
    statusLabel: formatStatusLabel(item.status),
    reviewRoute: item.status === 'ready' ? `/analysis/${item.id}/review` : undefined,
    resultsRoute: item.status === 'applied' ? `/analysis/${item.id}/results` : undefined,
  };
}

export function mapApiResultItem(
  item: ApiActionResultItem,
  actionLookup?: Map<string, ProposedAction>,
): ActionExecutionResult {
  const matchedAction = actionLookup?.get(item.action_id);
  const mappedType = mapBackendActionType(item.action_type);
  const summary =
    matchedAction?.summary ||
    (item.jira_key ? `${ACTION_TYPE_LABELS[mappedType]} (${item.jira_key})` : ACTION_TYPE_LABELS[mappedType]);

  return {
    actionId: item.action_id,
    actionType: mappedType,
    summary,
    outcome: item.outcome,
    jiraIssueKey: item.jira_key ?? matchedAction?.issueKey,
    jiraUrl: item.jira_url ?? undefined,
    verifiedReadback: item.verified_readback,
    verificationStatus:
      item.outcome === 'success'
        ? item.verified_readback
          ? 'Verified via Jira read-back'
          : 'Completed'
        : 'Failed',
    verificationDetail:
      item.outcome === 'success'
        ? item.verified_readback
          ? `Read-back confirmed ${item.jira_key ?? 'issue'} in Jira.`
          : 'Write completed.'
        : item.error || 'Jira execution failed.',
    failureReason: item.outcome === 'failed' ? item.error ?? 'Execution failed' : undefined,
    safeErrorCode: item.safe_error_code ?? undefined,
    appliedAt: item.applied_at ?? undefined,
  };
}

export function buildExecutionResultFromApply(
  applyRes: ApiApplyResponse,
  detail?: AnalysisDetail | null,
): ExecutionResult {
  const actionLookup = new Map<string, ProposedAction>(
    (detail?.actions ?? []).map((a) => [a.id, a]),
  );
  const outcomes = applyRes.results.map((r) => mapApiResultItem(r, actionLookup));
  const successfulCount = applyRes.applied_count;
  const failedCount = applyRes.failed_count;
  const totalExecuted = applyRes.total_approved;

  let overallStatus: OverallExecutionStatus = 'complete_success';
  let overallStatusLabel = `Complete Success (${successfulCount} of ${totalExecuted})`;
  if (totalExecuted === 0) {
    overallStatus = 'complete_success';
    overallStatusLabel = 'No Jira Changes Applied';
  } else if (successfulCount === 0) {
    overallStatus = 'complete_failure';
    overallStatusLabel = `Execution Failed (0 of ${totalExecuted})`;
  } else if (failedCount > 0) {
    overallStatus = 'partial_success';
    overallStatusLabel = `Partial Success (${successfulCount} of ${totalExecuted})`;
  }

  return {
    analysisId: applyRes.meeting_id,
    meetingTitle: detail?.title ?? `Meeting ${applyRes.meeting_id}`,
    meetingType: detail?.meetingType ?? 'other',
    meetingDate: detail?.date ?? '',
    projectKey: applyRes.project_key,
    projectName: detail?.projectName ?? applyRes.project_key,
    transcript: detail?.transcript ?? '',
    overallStatus,
    overallStatusLabel,
    successfulCount,
    failedCount,
    totalExecuted,
    executedAt: outcomes.find((o) => o.appliedAt)?.appliedAt ?? new Date().toISOString(),
    outcomes,
    teamsPost: detail?.teamsPost ?? null,
  };
}

export function buildExecutionResultFromDetail(detail: AnalysisDetail, rawResults: ApiActionResultItem[]): ExecutionResult {
  const actionLookup = new Map<string, ProposedAction>(detail.actions.map((a) => [a.id, a]));
  const outcomes = rawResults.map((r) => mapApiResultItem(r, actionLookup));
  const successfulCount = outcomes.filter((o) => o.outcome === 'success').length;
  const failedCount = outcomes.filter((o) => o.outcome === 'failed').length;
  const totalExecuted = outcomes.length;

  let overallStatus: OverallExecutionStatus = 'complete_success';
  let overallStatusLabel = `Complete Success (${successfulCount} of ${totalExecuted})`;
  if (totalExecuted === 0) {
    overallStatus = 'complete_success';
    overallStatusLabel = 'No Jira Changes Applied';
  } else if (successfulCount === 0) {
    overallStatus = 'complete_failure';
    overallStatusLabel = `Execution Failed (0 of ${totalExecuted})`;
  } else if (failedCount > 0) {
    overallStatus = 'partial_success';
    overallStatusLabel = `Partial Success (${successfulCount} of ${totalExecuted})`;
  }

  return {
    analysisId: detail.id,
    meetingTitle: detail.title,
    meetingType: detail.meetingType,
    meetingDate: detail.date,
    projectKey: detail.projectKey,
    projectName: detail.projectName,
    transcript: detail.transcript,
    overallStatus,
    overallStatusLabel,
    successfulCount,
    failedCount,
    totalExecuted,
    executedAt: outcomes.find((o) => o.appliedAt)?.appliedAt ?? '',
    outcomes,
    teamsPost: detail.teamsPost,
  };
}

export function mapWisprStatus(dto: ApiWisprConnectionStatus): IntegrationConnectionStatus {
  return {
    connected: dto.connected,
    connectedAccount: dto.connected_account,
    expiresAt: dto.expires_at,
    needsReauth: dto.needs_reauth,
    message: dto.message,
    available: true,
  };
}

export function mapWisprNoteSummary(dto: ApiWisprNoteListItem): WisprNoteSummary {
  return {
    noteId: dto.note_id,
    title: dto.title,
    date: dto.date,
    duration: dto.duration,
    durationSeconds: dto.duration_seconds,
    alreadyImported: dto.already_imported,
    alreadyImportedMeetingId: dto.already_imported_meeting_id,
  };
}

export function mapWisprNoteDetail(dto: ApiWisprNoteDetailResponse): WisprNoteDetail {
  return {
    noteId: dto.note_id,
    title: dto.title,
    date: dto.date,
    summary: dto.summary,
    duration: dto.duration,
    durationSeconds: dto.duration_seconds,
    alreadyImported: dto.already_imported,
    alreadyImportedMeetingId: dto.already_imported_meeting_id,
    reimportWarning: dto.reimport_warning,
  };
}

/**
 * Formats the exact Teams minutes message per PRD Section 11.2:
 * "The message is the meeting title, type and date, followed by the summary
 * exactly as imported, unchanged by the AI."
 * Does NOT append Jira ticket links or applied-action lists.
 */
export function formatTeamsMinutesMessage(params: {
  title: string;
  meetingType: MeetingType;
  meetingDate: string;
  summary: string;
}): string {
  const typeLabel = MEETING_TYPE_LABELS[params.meetingType] ?? 'Other';
  const body = params.summary.trim()
    ? params.summary
    : '[Meeting summary unavailable from current backend GET /api/v1/meetings/{id} response]';
  return `${params.title}\n${typeLabel} • ${params.meetingDate}\n\n${body}`;
}
