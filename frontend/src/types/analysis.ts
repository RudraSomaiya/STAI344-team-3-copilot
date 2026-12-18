// ============================================================================
// PRD v1.1 Shared Data Contracts & Frontend Domain Types
// ============================================================================

export type AnalysisStatus = 'ready' | 'processing' | 'applied' | 'failed';

export type MeetingType =
  | 'standup'
  | 'sprint_planning'
  | 'sprint_review'
  | 'retrospective'
  | 'other';

export type MeetingSource = 'wispr_flow' | 'manual';

export type BackendActionType = 'create' | 'update' | 'transition' | 'flag_blocker';

export type ActionType =
  | 'create_issue'
  | 'update_issue'
  | 'transition_issue'
  | 'flag_blocker';

export type TargetStatus = 'To Do' | 'In Progress' | 'In Review' | 'Done';

export type ActionState = 'pending' | 'approved' | 'rejected' | 'applied' | 'failed';

export type ReviewState = ActionState;

// ============================================================================
// Backend API DTOs (snake_case at API boundary)
// ============================================================================

export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: unknown[];
  request_id?: string;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}

export interface ApiMeetingCreateRequest {
  title: string;
  meeting_type?: MeetingType;
  meeting_date: string; // ISO YYYY-MM-DD
  project_key: string;
  transcript: string;
  source?: MeetingSource;
  source_note_id?: string | null;
}

export interface ApiMeetingAcceptedResponse {
  meeting_id: string;
  status: AnalysisStatus;
  message: string;
}

export interface ApiMeetingHistoryItem {
  id: string;
  title: string;
  meeting_date: string;
  status: AnalysisStatus;
  meeting_type?: MeetingType;
  project_key?: string;
  source?: MeetingSource;
  source_note_id?: string | null;
}

export interface ApiActionResponse {
  id: string;
  meeting_id: string;
  state: ActionState;
  evidence: string;
  type: BackendActionType;
  issue_key: string | null;
  summary: string | null;
  description: string | null;
  assignee: string | null;
  target_status: TargetStatus | null;
  blocker: string | null;
}

export interface ApiActionEditRequest {
  issue_key?: string | null;
  summary?: string | null;
  description?: string | null;
  assignee?: string | null;
  target_status?: TargetStatus | null;
  blocker?: string | null;
}

export interface ApiActionOutcomeResponse {
  message: string;
  action: ApiActionResponse;
}

export interface ApiProblemItem {
  action: {
    id?: string;
    evidence?: string;
    type?: BackendActionType;
    issue_key?: string | null;
    summary?: string | null;
    description?: string | null;
    assignee?: string | null;
    target_status?: TargetStatus | null;
    blocker?: string | null;
  };
  reason: string;
}

export interface ApiActionResultItem {
  action_id: string;
  action_type: BackendActionType | string;
  outcome: 'success' | 'failed';
  jira_key: string | null;
  jira_url: string | null;
  verified_readback: boolean;
  error: string | null;
  safe_error_code: string | null;
  applied_at: string | null;
}

export interface ApiApplyResponse {
  meeting_id: string;
  project_key: string;
  total_approved: number;
  applied_count: number;
  failed_count: number;
  results: ApiActionResultItem[];
}

export interface ApiTeamsPostRecord {
  id?: string | null;
  meeting_id: string;
  team_id: string;
  channel_id: string;
  team_name?: string | null;
  channel_name?: string | null;
  message_id?: string | null;
  web_url?: string | null;
  posted_by?: string | null;
  posted_at?: string | null;
  status?: 'sending' | 'sent' | 'unconfirmed' | 'failed';
  safe_error_code?: string | null;
  already_posted?: boolean;
}

export interface ApiMeetingDetailResponse {
  id: string;
  title: string;
  meeting_date: string;
  project_key: string;
  status: AnalysisStatus;
  meeting_type?: MeetingType;
  transcript?: string;
  source?: MeetingSource;
  source_note_id?: string | null;
  model: string | null;
  error: string | null;
  actions: ApiActionResponse[];
  problems: ApiProblemItem[];
  results: ApiActionResultItem[];
  teams_post?: ApiTeamsPostRecord | null;
}

export interface ApiWisprConnectionStatus {
  connected: boolean;
  connected_account: string | null;
  expires_at: string | null;
  needs_reauth: boolean;
  message: string | null;
}

export interface ApiWisprConnectResponse {
  authorization_url: string;
  state: string;
}

export interface ApiWisprDisconnectResponse {
  disconnected: boolean;
  message: string;
}

export interface ApiWisprNoteListItem {
  note_id: string;
  title: string;
  date: string | null;
  duration: string | null;
  duration_seconds: number | null;
  already_imported: boolean;
  already_imported_meeting_id: string | null;
}

export interface ApiWisprNotesResponse {
  connected: boolean;
  notes: ApiWisprNoteListItem[];
  empty_hint: string | null;
}

export interface ApiWisprNoteDetailResponse {
  note_id: string;
  title: string;
  date: string | null;
  summary: string;
  duration: string | null;
  duration_seconds: number | null;
  already_imported: boolean;
  already_imported_meeting_id: string | null;
  reimport_warning: string | null;
}

export interface ApiTeamsTeam {
  id: string;
  display_name: string;
}

export interface ApiTeamsChannel {
  id: string;
  display_name: string;
}

export interface ApiProjectTeamsDefault {
  project_key: string;
  team_id: string;
  team_name?: string | null;
  channel_id: string;
  channel_name?: string | null;
}

export interface ApiTeamsChannelCreateRequest {
  team_name: string;
  channel_name: string;
  webhook_url: string;
}

export interface ApiTeamsChannelItem {
  channel_id: string;
  team_id: string;
  team_name: string;
  channel_name: string;
  added_by?: string | null;
  added_at: string;
}

export interface TeamsWebhookChannel {
  channelId: string;
  teamId: string;
  teamName: string;
  channelName: string;
  addedBy?: string | null;
  addedAt: string;
}

export interface ApiTeamsPostRequest {
  team_id: string;
  channel_id: string;
  confirm_retry?: boolean;
}

export interface ApiIntegrationsResponse {
  wispr_flow: ApiWisprConnectionStatus;
  microsoft_teams: {
    connected: boolean;
    connected_account: string | null;
    expires_at: string | null;
    needs_reauth: boolean;
    message: string | null;
    channels_count?: number | null;
  };
  jira?: {
    connected: boolean;
    connected_account?: string | null;
    message?: string | null;
  } | null;
  project_teams_defaults: ApiProjectTeamsDefault[];
  teams_channels_count?: number;
}

// ============================================================================
// Frontend Domain Models
// ============================================================================

export interface ProposedAction {
  id: string;
  meetingId: string;
  actionType: ActionType;
  summary: string;
  description?: string;
  issueKey?: string;
  issueType?: string;
  assignee: string;
  previousAssignee?: string;
  fromStatus?: string;
  toStatus?: string;
  blocker?: string;
  evidence: string;
  reviewState: ActionState;
}

export interface DroppedAction {
  id: string;
  actionType?: ActionType;
  issueKey?: string;
  summary: string;
  description?: string;
  assignee?: string;
  toStatus?: string;
  blocker?: string;
  evidence?: string;
  reason: string;
}

export interface JiraIssueOption {
  key: string;
  summary: string;
  currentStatus: string;
  currentAssignee: string;
}

export interface ProjectRosterMember {
  id: string;
  name: string;
  role: string;
  initials: string;
}

/** Result of sending a [TEST] card to a saved Teams channel (PM-150). */
export interface TeamsChannelTestResult {
  ok: boolean;
  channelId: string;
  messageId?: string;
}

export interface TeamsPostInfo {
  id?: string;
  meetingId: string;
  teamId: string;
  channelId: string;
  teamName?: string;
  channelName?: string;
  messageId?: string;
  webUrl?: string;
  postedBy?: string;
  postedAt?: string;
  status?: 'sending' | 'sent' | 'unconfirmed' | 'failed';
  safeErrorCode?: string;
  alreadyPosted?: boolean;
}

export interface AnalysisDetail {
  id: string;
  title: string;
  meetingType: MeetingType;
  date: string;
  projectKey: string;
  projectName: string;
  transcript: string;
  source: MeetingSource;
  sourceNoteId: string | null;
  status: AnalysisStatus;
  statusLabel: string;
  model: string | null;
  error?: string | null;
  fallbackUsed: boolean;
  fallbackReason?: string;
  actions: ProposedAction[];
  droppedActions: DroppedAction[];
  teamsPost: TeamsPostInfo | null;
}

export type ExecutionOutcomeStatus = 'success' | 'failed';

export interface ActionExecutionResult {
  actionId: string;
  actionType: ActionType;
  summary: string;
  outcome: ExecutionOutcomeStatus;
  jiraIssueKey?: string;
  jiraUrl?: string;
  verifiedReadback: boolean;
  verificationStatus: string;
  verificationDetail: string;
  failureReason?: string;
  safeErrorCode?: string;
  recommendation?: string;
  detailText?: string;
  appliedAt?: string;
}

export type OverallExecutionStatus =
  | 'complete_success'
  | 'partial_success'
  | 'complete_failure';

export interface ExecutionResult {
  analysisId: string;
  meetingTitle: string;
  meetingType: MeetingType;
  meetingDate: string;
  projectKey: string;
  projectName: string;
  transcript: string;
  overallStatus: OverallExecutionStatus;
  overallStatusLabel: string;
  successfulCount: number;
  failedCount: number;
  totalExecuted: number;
  executedAt: string;
  outcomes: ActionExecutionResult[];
  teamsPost: TeamsPostInfo | null;
}

export type MockExecutionMode = 'partial' | 'success' | 'failure' | 'error';

export interface RecentAnalysis {
  id: string;
  title: string;
  meetingType: MeetingType;
  source: MeetingSource;
  sourceNoteId: string | null;
  projectKey: string;
  projectName: string;
  date: string;
  time: string;
  transcriptLengthDesc: string;
  status: AnalysisStatus;
  statusLabel: string;
  proposalsCount?: number;
  warningsCount?: number;
  warningNote?: string;
  syncedCount?: number;
  totalCount?: number;
  processingPercent?: number;
  processingNote?: string;
  failureReason?: string;
  reviewRoute?: string;
  resultsRoute?: string;
  teamsPosted?: boolean;
  teamsPostUrl?: string;
}

export interface JiraProjectOption {
  key: string;
  name: string;
  label: string;
}

export interface AnalysisFormData {
  meetingTitle: string;
  meetingType: MeetingType;
  meetingDate: string;
  jiraProject: string;
  inputMode: 'wispr_flow' | 'paste' | 'upload';
  source: MeetingSource;
  sourceNoteId: string | null;
  transcriptText: string;
  fileName?: string;
  fileSize?: number;
}

export interface AnalysisSubmissionResult {
  id: string;
  meetingTitle: string;
  jiraProject: string;
  status: AnalysisStatus;
  createdAt: string;
}

// ============================================================================
// Wispr Flow & Microsoft Teams Domain Types
// ============================================================================

export interface IntegrationConnectionStatus {
  connected: boolean;
  connectedAccount: string | null;
  expiresAt: string | null;
  needsReauth: boolean;
  message: string | null;
  available: boolean; // false when backend endpoint is not yet implemented
  channelsCount?: number;
}

export interface WisprNoteSummary {
  noteId: string;
  title: string;
  date: string | null;
  duration: string | null;
  durationSeconds: number | null;
  alreadyImported: boolean;
  alreadyImportedMeetingId: string | null;
}

export interface WisprNotesListResult {
  connected: boolean;
  notes: WisprNoteSummary[];
  emptyHint: string | null;
}

export interface WisprNoteDetail {
  noteId: string;
  title: string;
  date: string | null;
  summary: string;
  duration: string | null;
  durationSeconds: number | null;
  alreadyImported: boolean;
  alreadyImportedMeetingId: string | null;
  reimportWarning: string | null;
}

export interface TeamsTeam {
  id: string;
  displayName: string;
}

export interface TeamsChannel {
  id: string;
  displayName: string;
}

export interface ProjectTeamsDefault {
  projectKey: string;
  teamId: string;
  teamName?: string;
  channelId: string;
  channelName?: string;
}

export interface IntegrationsOverview {
  wisprFlow: IntegrationConnectionStatus;
  microsoftTeams: IntegrationConnectionStatus;
  jira?: IntegrationConnectionStatus;
  projectTeamsDefaults: ProjectTeamsDefault[];
  teamsChannelsCount?: number;
}

export type ServiceHealthState = 'connected' | 'disconnected' | 'expired' | 'unknown';

export interface ShellConnectionStatus {
  mode: 'mock' | 'real';
  apiHealthy: boolean | null;
  jiraStatus: ServiceHealthState;
  jiraLabel: string;
  wisprStatus: ServiceHealthState;
  wisprLabel: string;
  teamsStatus: ServiceHealthState;
  teamsLabel: string;
}
