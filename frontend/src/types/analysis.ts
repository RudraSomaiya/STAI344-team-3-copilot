export type AnalysisStatus = 'ready' | 'processing' | 'applied' | 'failed';

export type ActionType =
  | 'create_issue'
  | 'update_issue'
  | 'transition_issue'
  | 'flag_blocker';

export type ReviewState = 'pending' | 'approved' | 'rejected';

export interface ProposedAction {
  id: string;
  actionType: ActionType;
  summary: string;
  description?: string;
  issueKey?: string;
  issueType?: string;
  assignee: string;
  previousAssignee?: string;
  fromStatus?: string;
  toStatus?: string;
  evidence: string;
  reviewState: ReviewState;
}

export interface DroppedAction {
  id: string;
  issueKey?: string;
  summary: string;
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

export interface PermittedTransition {
  from: string;
  to: string;
}

export interface AnalysisDetail {
  id: string;
  title: string;
  date: string;
  projectKey: string;
  projectName: string;
  status: AnalysisStatus;
  statusLabel: string;
  fallbackUsed: boolean;
  fallbackReason?: string;
  actions: ProposedAction[];
  droppedActions: DroppedAction[];
}

export type ExecutionOutcomeStatus = 'success' | 'failed';

export interface ActionExecutionResult {
  actionId: string;
  actionType: ActionType;
  summary: string;
  outcome: ExecutionOutcomeStatus;
  jiraIssueKey?: string;
  verificationStatus: string;
  verificationDetail: string;
  failureReason?: string;
  recommendation?: string;
  detailText?: string;
}

export type OverallExecutionStatus =
  | 'complete_success'
  | 'partial_success'
  | 'complete_failure';

export interface ExecutionResult {
  analysisId: string;
  meetingTitle: string;
  meetingDate: string;
  projectKey: string;
  projectName: string;
  overallStatus: OverallExecutionStatus;
  overallStatusLabel: string;
  successfulCount: number;
  failedCount: number;
  totalExecuted: number;
  executedAt: string;
  outcomes: ActionExecutionResult[];
}

export type MockExecutionMode = 'partial' | 'success' | 'failure' | 'error';

export interface RecentAnalysis {
  id: string;
  title: string;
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
}

export interface JiraProjectOption {
  key: string;
  name: string;
  label: string;
}

export interface AnalysisFormData {
  meetingTitle: string;
  meetingDate: string;
  jiraProject: string;
  inputMode: 'paste' | 'upload';
  transcriptText: string;
  fileName?: string;
  fileSize?: number;
}

export interface AnalysisSubmissionResult {
  id: string;
  meetingTitle: string;
  jiraProject: string;
  createdAt: string;
}
