import { TARGET_STATUS_OPTIONS } from './apiMapping';
import type {
  ActionExecutionResult,
  ActionType,
  AnalysisDetail,
  AnalysisFormData,
  AnalysisSubmissionResult,
  ExecutionResult,
  IntegrationConnectionStatus,
  IntegrationsOverview,
  JiraIssueOption,
  JiraProjectOption,
  MockExecutionMode,
  OverallExecutionStatus,
  ProjectRosterMember,
  ProjectTeamsDefault,
  RecentAnalysis,
  ShellConnectionStatus,
  TargetStatus,
  TeamsChannel,
  TeamsChannelTestResult,
  TeamsPostInfo,
  TeamsTeam,
  WisprNoteDetail,
  WisprNotesListResult,
} from '../types/analysis';

export const MOCK_JIRA_PROJECTS: JiraProjectOption[] = [
  { key: 'PM', name: 'Project Management', label: 'PM — Project Management (Mock)' },
  { key: 'CORE', name: 'Core Platform', label: 'CORE — Core Platform (Mock)' },
  { key: 'ENG', name: 'Engineering Ops', label: 'ENG — Engineering Ops (Mock)' },
  { key: 'DES', name: 'Design Systems', label: 'DES — Design Systems (Mock)' },
];

export const MOCK_ELIGIBLE_ISSUES: JiraIssueOption[] = [
  { key: 'PM-55', summary: 'Design the Copilot API endpoints', currentStatus: 'To Do', currentAssignee: 'Unassigned' },
  { key: 'PM-56', summary: 'Build the review screen', currentStatus: 'In Progress', currentAssignee: 'Nishi Kasat' },
  { key: 'PM-58', summary: 'Finalize AI layer response format', currentStatus: 'In Progress', currentAssignee: 'Devon Reed' },
  { key: 'PM-62', summary: 'Auth token refresh worker', currentStatus: 'To Do', currentAssignee: 'Maya Lin' },
  { key: 'CORE-412', summary: 'OAuth token refresh fix', currentStatus: 'In Progress', currentAssignee: 'Maya Lin' },
  { key: 'CORE-419', summary: 'Transcript extraction prototype', currentStatus: 'To Do', currentAssignee: 'Devon Reed' },
  { key: 'ENG-104', summary: 'Staging Redis cluster memory scaling', currentStatus: 'To Do', currentAssignee: 'Liam Chen' },
  { key: 'DES-208', summary: 'Dark theme review screen tokens', currentStatus: 'In Review', currentAssignee: 'Elena Rostova' },
];

export const MOCK_PROJECT_ROSTER: ProjectRosterMember[] = [
  { id: 'unassigned', name: 'Unassigned', role: 'No assignee', initials: '--' },
  { id: 'nishi', name: 'Nishi Kasat', role: 'Frontend Engineer', initials: 'NK' },
  { id: 'arya', name: 'Arya Yadav', role: 'Engineering Lead', initials: 'AY' },
  { id: 'devon', name: 'Devon Reed', role: 'AI / ML Engineer', initials: 'DR' },
  { id: 'maya', name: 'Maya Lin', role: 'Product Manager', initials: 'ML' },
  { id: 'liam', name: 'Liam Chen', role: 'Infrastructure Engineer', initials: 'LC' },
  { id: 'elena', name: 'Elena Rostova', role: 'Design Systems Lead', initials: 'ER' },
];

export const MOCK_PERMITTED_TRANSITIONS: TargetStatus[] = TARGET_STATUS_OPTIONS;

const MOCK_WISPR_NOTES: WisprNoteDetail[] = [
  {
    noteId: 'wf-note-101',
    title: 'Sprint 24 Daily Standup',
    date: '2026-12-09',
    duration: '14m',
    durationSeconds: 840,
    summary:
      'Nishi: I finished the review screen (PM-56) and the PR is up for review. Also Nishi will build the Teams minutes preview panel.\n' +
      'Arya: Taking over PM-55 to design the Copilot API endpoints.\n' +
      'Devon: I am blocked on PM-58 until the backend API contract is finalized.',
    alreadyImported: true,
    alreadyImportedMeetingId: 'sprint-24-standup',
    reimportWarning: 'This Wispr Flow note was already imported in meeting sprint-24-standup.',
  },
  {
    noteId: 'wf-note-102',
    title: 'Sprint 25 Planning — Backlog Grooming',
    date: '2026-12-08',
    duration: '32m',
    durationSeconds: 1920,
    summary:
      'Maya: Let us create a new backlog task for Nishi to wire the Wispr Flow dropdown.\n' +
      'Liam: I am starting work on ENG-104 for staging Redis cluster memory scaling.\n' +
      'Elena: DES-208 is ready and merged to main.',
    alreadyImported: false,
    alreadyImportedMeetingId: null,
    reimportWarning: null,
  },
  {
    noteId: 'wf-note-103',
    title: 'Team Sync (Empty Summary Test)',
    date: '2026-12-07',
    duration: '5m',
    durationSeconds: 300,
    summary: '   ',
    alreadyImported: false,
    alreadyImportedMeetingId: null,
    reimportWarning: null,
  },
];

const MOCK_TEAMS_LIST: TeamsTeam[] = [
  { id: 'team-darn', displayName: 'STAI344 Team 03 (DARN)' },
  { id: 'team-eng', displayName: 'Engineering Operations' },
];

const MOCK_TEAMS_CHANNELS: Record<string, TeamsChannel[]> = {
  'team-darn': [
    { id: 'chan-mom', displayName: 'Minutes of Meeting' },
    { id: 'chan-general', displayName: 'General' },
    { id: 'chan-standups', displayName: 'Daily Standups' },
  ],
  'team-eng': [
    { id: 'chan-eng-general', displayName: 'General' },
    { id: 'chan-eng-releases', displayName: 'Release Updates' },
  ],
};

export const INITIAL_MOCK_RECENT_ANALYSES: RecentAnalysis[] = [
  {
    id: 'sprint-24-standup',
    title: 'Sprint 24 Daily Standup',
    meetingType: 'standup',
    source: 'wispr_flow',
    sourceNoteId: 'wf-note-101',
    projectKey: 'PM',
    projectName: 'Project Management',
    date: '2026-12-09',
    time: '09:30 AM',
    transcriptLengthDesc: 'Wispr Flow • 14m',
    status: 'ready',
    statusLabel: 'Ready for Review',
    proposalsCount: 4,
    warningsCount: 1,
    warningNote: '4 proposals • 1 dropped by validation',
    reviewRoute: '/analysis/sprint-24-standup/review',
  },
  {
    id: 'api-integration-planning',
    title: 'API Integration Planning',
    meetingType: 'sprint_planning',
    source: 'manual',
    sourceNoteId: null,
    projectKey: 'CORE',
    projectName: 'Core Platform',
    date: '2026-12-08',
    time: '02:15 PM',
    transcriptLengthDesc: '38m transcript',
    status: 'processing',
    statusLabel: 'Processing',
    processingPercent: 64,
    processingNote: 'Extracting action items & schema validation...',
  },
  {
    id: 'frontend-review-meeting',
    title: 'Frontend Review Meeting',
    meetingType: 'sprint_review',
    source: 'manual',
    sourceNoteId: null,
    projectKey: 'DES',
    projectName: 'Design Systems',
    date: '2026-12-07',
    time: '11:00 AM',
    transcriptLengthDesc: '22m notes',
    status: 'applied',
    statusLabel: 'Applied',
    syncedCount: 3,
    totalCount: 4,
    resultsRoute: '/analysis/frontend-review-meeting/results',
    teamsPosted: false,
  },
  {
    id: 'auth-rate-limiter-arch',
    title: 'Auth Rate-Limiter Architecture',
    meetingType: 'other',
    source: 'manual',
    sourceNoteId: null,
    projectKey: 'ENG',
    projectName: 'Engineering Ops',
    date: '2026-12-06',
    time: '04:00 PM',
    transcriptLengthDesc: '45m transcript',
    status: 'failed',
    statusLabel: 'Failed',
    failureReason: 'Model pipeline failed after fallback • Retryable',
  },
];

const INITIAL_ANALYSIS_DETAILS: Record<string, AnalysisDetail> = {
  'sprint-24-standup': {
    id: 'sprint-24-standup',
    title: 'Sprint 24 Daily Standup',
    meetingType: 'standup',
    date: '2026-12-09',
    projectKey: 'PM',
    projectName: 'Project Management',
    transcript:
      'Nishi: I finished the review screen (PM-56) and the PR is up for review. Also Nishi will build the Teams minutes preview panel.\n' +
      'Arya: Taking over PM-55 to design the Copilot API endpoints.\n' +
      'Devon: I am blocked on PM-58 until the backend API contract is finalized.',
    source: 'wispr_flow',
    sourceNoteId: 'wf-note-101',
    status: 'ready',
    statusLabel: 'Ready for Review',
    model: 'openai/gpt-oss-120b',
    fallbackUsed: true,
    fallbackReason:
      'Main model was unavailable; plan produced by cloud backup model (openai/gpt-oss-120b).',
    actions: [
      {
        id: 'act-1',
        meetingId: 'sprint-24-standup',
        actionType: 'create_issue',
        summary: 'Build the review screen',
        description: 'Implement human-in-the-loop review interface for proposed Jira actions.',
        issueType: 'Task',
        assignee: 'Nishi Kasat',
        evidence: 'Nishi will build the review screen.',
        reviewState: 'pending',
      },
      {
        id: 'act-2',
        meetingId: 'sprint-24-standup',
        actionType: 'update_issue',
        issueKey: 'PM-55',
        summary: 'Design the Copilot API endpoints',
        description: 'Assign ownership of API endpoint design to Arya Yadav.',
        assignee: 'Arya Yadav',
        previousAssignee: 'Unassigned',
        evidence: 'Arya is taking over the API endpoint design.',
        reviewState: 'pending',
      },
      {
        id: 'act-3',
        meetingId: 'sprint-24-standup',
        actionType: 'transition_issue',
        issueKey: 'PM-56',
        summary: 'Build the review screen',
        assignee: 'Nishi Kasat',
        fromStatus: 'In Progress',
        toStatus: 'In Review',
        evidence: 'I finished the review screen (PM-56) and the PR is up for review.',
        reviewState: 'pending',
      },
      {
        id: 'act-4',
        meetingId: 'sprint-24-standup',
        actionType: 'flag_blocker',
        issueKey: 'PM-58',
        summary: 'Finalize AI layer response format',
        blocker: 'Waiting for the backend API contract',
        description: 'Waiting for the backend API contract',
        assignee: 'Devon Reed',
        evidence: 'I am blocked on PM-58 until the backend API contract is finalized.',
        reviewState: 'pending',
      },
    ],
    droppedActions: [
      {
        id: 'drop-1',
        actionType: 'update_issue',
        issueKey: 'PM-10',
        summary: 'Update estimate for PM-10',
        reason: 'PM-10 is not an existing open ticket.',
      },
    ],
    teamsPost: null,
  },
  'frontend-review-meeting': {
    id: 'frontend-review-meeting',
    title: 'Frontend Review Meeting',
    meetingType: 'sprint_review',
    date: '2026-12-07',
    projectKey: 'DES',
    projectName: 'Design Systems',
    transcript:
      'Elena: Dark theme tokens on DES-208 are ready for design review.\n' +
      'Nishi: I will audit keyboard focus states across the shell.\n' +
      'Devon: PM-58 is blocked on schema sign-off.',
    source: 'manual',
    sourceNoteId: null,
    status: 'applied',
    statusLabel: 'Applied',
    model: 'qwen/qwen3.8-27b',
    fallbackUsed: false,
    actions: [
      {
        id: 'fr-1',
        meetingId: 'frontend-review-meeting',
        actionType: 'transition_issue',
        issueKey: 'DES-208',
        summary: 'Dark theme review screen tokens',
        assignee: 'Elena Rostova',
        fromStatus: 'In Progress',
        toStatus: 'In Review',
        evidence: 'Dark theme tokens on DES-208 are ready for design review.',
        reviewState: 'applied',
      },
      {
        id: 'fr-2',
        meetingId: 'frontend-review-meeting',
        actionType: 'create_issue',
        summary: 'Audit keyboard focus states across shell',
        description: 'Verify focus-visible rings on sidebar and header controls.',
        issueType: 'Task',
        assignee: 'Nishi Kasat',
        evidence: 'I will audit keyboard focus states across the shell.',
        reviewState: 'applied',
      },
      {
        id: 'fr-3',
        meetingId: 'frontend-review-meeting',
        actionType: 'update_issue',
        issueKey: 'PM-56',
        summary: 'Build the review screen',
        assignee: 'Nishi Kasat',
        previousAssignee: 'Unassigned',
        evidence: 'Assign PM-56 to Nishi for review screen work.',
        reviewState: 'applied',
      },
      {
        id: 'fr-4',
        meetingId: 'frontend-review-meeting',
        actionType: 'flag_blocker',
        issueKey: 'PM-58',
        summary: 'Finalize AI layer response format',
        blocker: 'Waiting for final JSON schema approval',
        description: 'Waiting for final JSON schema approval',
        assignee: 'Devon Reed',
        evidence: 'PM-58 is blocked on schema sign-off.',
        reviewState: 'failed',
      },
    ],
    droppedActions: [],
    teamsPost: null,
  },
};

const INITIAL_EXECUTION_RESULTS: Record<string, ExecutionResult> = {
  'frontend-review-meeting': {
    analysisId: 'frontend-review-meeting',
    meetingTitle: 'Frontend Review Meeting',
    meetingType: 'sprint_review',
    meetingDate: '2026-12-07',
    projectKey: 'DES',
    projectName: 'Design Systems',
    transcript: INITIAL_ANALYSIS_DETAILS['frontend-review-meeting'].transcript,
    overallStatus: 'partial_success',
    overallStatusLabel: 'Partial Success (3 of 4)',
    successfulCount: 3,
    failedCount: 1,
    totalExecuted: 4,
    executedAt: '2026-12-07T11:18:00Z',
    teamsPost: null,
    outcomes: [
      {
        actionId: 'fr-1',
        actionType: 'transition_issue',
        summary: 'Dark theme review screen tokens',
        outcome: 'success',
        jiraIssueKey: 'DES-208',
        jiraUrl: 'https://example.atlassian.net/browse/DES-208',
        verifiedReadback: true,
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: 'Mock read-back confirmed status transitioned to In Review.',
        detailText: 'In Progress → In Review',
      },
      {
        actionId: 'fr-2',
        actionType: 'create_issue',
        summary: 'Audit keyboard focus states across shell',
        outcome: 'success',
        jiraIssueKey: 'DES-214',
        jiraUrl: 'https://example.atlassian.net/browse/DES-214',
        verifiedReadback: true,
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: 'Mock read-back confirmed DES-214 created in project backlog.',
        detailText: 'New Task • Assignee: Nishi Kasat',
      },
      {
        actionId: 'fr-3',
        actionType: 'update_issue',
        summary: 'Build the review screen',
        outcome: 'success',
        jiraIssueKey: 'PM-56',
        jiraUrl: 'https://example.atlassian.net/browse/PM-56',
        verifiedReadback: true,
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: 'Mock read-back confirmed PM-56 assignee updated to Nishi Kasat.',
        detailText: 'Assignee: Unassigned → Nishi Kasat',
      },
      {
        actionId: 'fr-4',
        actionType: 'flag_blocker',
        summary: 'Finalize AI layer response format',
        outcome: 'failed',
        jiraIssueKey: 'PM-58',
        verifiedReadback: false,
        verificationStatus: 'Failed',
        verificationDetail: 'Mock Jira write failed.',
        failureReason: 'Jira MCP timeout while adding blocker label on PM-58.',
        safeErrorCode: 'JIRA_TIMEOUT',
        detailText: 'Flag blocker: Waiting for final JSON schema approval',
      },
    ],
  },
};

export const SAMPLE_TRANSCRIPT = `Standup — Sprint 24
Date: December 9, 2026
Participants: Nishi Kasat, Arya Yadav, Devon Reed, Maya Lin

Nishi: I finished the review screen (PM-56) and the PR is up for review. Also Nishi will build the Teams minutes preview panel in the backlog.
Arya: I'm taking over PM-55 to design the Copilot API endpoints.
Devon: I'm blocked on PM-58 until the AI layer's response format is defined.
Maya: Sounds good, let's review those actions after standup.`;

export type MockViewVariant = 'default' | 'loading' | 'empty' | 'error';

class MockAnalysisService {
  public readonly isMockMode = true;

  private items: RecentAnalysis[] = INITIAL_MOCK_RECENT_ANALYSES.map((item) => ({ ...item }));
  private details: Record<string, AnalysisDetail> = structuredClone(INITIAL_ANALYSIS_DETAILS);
  private results: Record<string, ExecutionResult> = structuredClone(INITIAL_EXECUTION_RESULTS);
  private nextMockIssueNumber = 140;

  private wisprStatus: IntegrationConnectionStatus = {
    connected: true,
    connectedAccount: 'nishi.kasat@university.edu (Mock)',
    expiresAt: null,
    needsReauth: false,
    message: null,
    available: true,
  };

  private teamsStatus: IntegrationConnectionStatus = {
    connected: true,
    connectedAccount: 'nishi.kasat@university.edu (Mock)',
    expiresAt: null,
    needsReauth: false,
    message: null,
    available: true,
  };

  private projectDefaults: Record<string, ProjectTeamsDefault> = {
    PM: {
      projectKey: 'PM',
      teamId: 'team-darn',
      teamName: 'STAI344 Team 03 (DARN)',
      channelId: 'chan-mom',
      channelName: 'Minutes of Meeting',
    },
  };

  constructor() {
    // PRD Section 12: Never persist confidential transcripts or evidence in localStorage.
    try {
      window.localStorage.removeItem('jira_copilot_mock_state_v1');
    } catch {
      // Ignore storage errors
    }
  }

  async getHealth(): Promise<{ healthy: boolean }> {
    return { healthy: true };
  }

  async getProjects(): Promise<JiraProjectOption[]> {
    return MOCK_JIRA_PROJECTS;
  }

  async getRecentAnalyses(variant: MockViewVariant = 'default'): Promise<RecentAnalysis[]> {
    if (variant === 'loading') {
      await new Promise((resolve) => setTimeout(resolve, 600));
    } else {
      await new Promise((resolve) => setTimeout(resolve, 120));
    }

    if (variant === 'empty') return [];
    if (variant === 'error') {
      throw new Error('Simulated mock error while loading recent analyses.');
    }

    return this.items.map((item) => ({ ...item }));
  }

  async getAnalysisHistory(variant: MockViewVariant = 'default'): Promise<RecentAnalysis[]> {
    return this.getRecentAnalyses(variant);
  }

  async getAnalysisById(id: string): Promise<AnalysisDetail | null> {
    await new Promise((resolve) => setTimeout(resolve, 100));
    const detail = this.details[id];
    if (!detail) return null;
    return structuredClone(detail);
  }

  async getProjectRoster(projectKey?: string): Promise<ProjectRosterMember[]> {
    void projectKey;
    return MOCK_PROJECT_ROSTER;
  }

  async getEligibleIssues(projectKey?: string, meetingId?: string): Promise<JiraIssueOption[]> {
    void meetingId;
    if (!projectKey) return MOCK_ELIGIBLE_ISSUES;
    const projectIssues = MOCK_ELIGIBLE_ISSUES.filter((i) => i.key.startsWith(`${projectKey}-`));
    return projectIssues.length > 0 ? projectIssues : MOCK_ELIGIBLE_ISSUES;
  }

  getPermittedTransitions(): TargetStatus[] {
    return MOCK_PERMITTED_TRANSITIONS;
  }

  async setActionReviewState(
    analysisId: string,
    actionId: string,
    state: 'approved' | 'rejected',
  ): Promise<AnalysisDetail> {
    await new Promise((resolve) => setTimeout(resolve, 80));
    const detail = this.details[analysisId];
    if (!detail) throw new Error(`Analysis "${analysisId}" not found.`);
    const action = detail.actions.find((a) => a.id === actionId);
    if (!action) throw new Error(`Action "${actionId}" not found.`);
    if (action.reviewState === 'applied' || action.reviewState === 'failed') {
      throw new Error(`Cannot modify an action that is already ${action.reviewState}.`);
    }
    action.reviewState = state;
    return structuredClone(detail);
  }

  async editProposedAction(
    analysisId: string,
    actionId: string,
    updates: {
      summary?: string;
      description?: string;
      issueKey?: string;
      assignee?: string;
      toStatus?: string;
      blocker?: string;
    },
  ): Promise<AnalysisDetail> {
    await new Promise((resolve) => setTimeout(resolve, 100));
    const detail = this.details[analysisId];
    if (!detail) throw new Error(`Analysis "${analysisId}" not found.`);
    const action = detail.actions.find((a) => a.id === actionId);
    if (!action) throw new Error(`Action "${actionId}" not found.`);

    if (updates.summary !== undefined) action.summary = updates.summary.trim();
    if (updates.description !== undefined) action.description = updates.description.trim() || undefined;
    if (updates.issueKey !== undefined) {
      action.issueKey = updates.issueKey;
      const matched = MOCK_ELIGIBLE_ISSUES.find((i) => i.key === updates.issueKey);
      if (matched) {
        action.fromStatus = matched.currentStatus;
      }
    }
    if (updates.assignee !== undefined) action.assignee = updates.assignee;
    if (updates.toStatus !== undefined) action.toStatus = updates.toStatus;
    if (updates.blocker !== undefined) action.blocker = updates.blocker.trim() || undefined;

    // PRD Section 14: Editing an approved action clears approval and requires explicit reapproval.
    if (action.reviewState === 'approved') {
      action.reviewState = 'pending';
    }

    return structuredClone(detail);
  }

  async applyApprovedActions(
    analysisId: string,
    mode: MockExecutionMode = 'partial',
  ): Promise<ExecutionResult> {
    await new Promise((resolve) => setTimeout(resolve, 500));

    if (mode === 'error') {
      throw new Error('Simulated Jira MCP gateway error (503). No actions were written.');
    }

    const detail = this.details[analysisId];
    if (!detail) throw new Error(`Analysis "${analysisId}" not found.`);

    const approvedActions = detail.actions.filter((a) => a.reviewState === 'approved');
    if (approvedActions.length === 0) {
      throw new Error('There are no approved actions to apply.');
    }

    const outcomes: ActionExecutionResult[] = approvedActions.map((action, index) => {
      const shouldFail =
        mode === 'failure' || (mode === 'partial' && index === approvedActions.length - 1 && approvedActions.length > 1);

      const resolvedKey =
        action.actionType === 'create_issue'
          ? `${detail.projectKey}-${this.nextMockIssueNumber++}`
          : action.issueKey ?? `${detail.projectKey}-101`;

      if (shouldFail) {
        action.reviewState = 'failed';
        return {
          actionId: action.id,
          actionType: action.actionType,
          summary: action.summary,
          outcome: 'failed',
          jiraIssueKey: action.issueKey,
          verifiedReadback: false,
          verificationStatus: 'Failed',
          verificationDetail: 'Mock execution failed.',
          failureReason: 'Simulated Jira write permission error (Mock).',
          safeErrorCode: 'JIRA_PERMISSION_DENIED',
          appliedAt: new Date().toISOString(),
        };
      }

      action.reviewState = 'applied';
      return {
        actionId: action.id,
        actionType: action.actionType,
        summary: action.summary,
        outcome: 'success',
        jiraIssueKey: resolvedKey,
        jiraUrl: `https://example.atlassian.net/browse/${resolvedKey}`,
        verifiedReadback: true,
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: `Mock read-back confirmed ${resolvedKey} in Jira.`,
        appliedAt: new Date().toISOString(),
      };
    });

    const successfulCount = outcomes.filter((o) => o.outcome === 'success').length;
    const failedCount = outcomes.filter((o) => o.outcome === 'failed').length;
    const totalExecuted = outcomes.length;

    let overallStatus: OverallExecutionStatus = 'complete_success';
    let overallStatusLabel = `Complete Success (${successfulCount} of ${totalExecuted})`;
    if (successfulCount === 0) {
      overallStatus = 'complete_failure';
      overallStatusLabel = `Execution Failed (0 of ${totalExecuted})`;
    } else if (failedCount > 0) {
      overallStatus = 'partial_success';
      overallStatusLabel = `Partial Success (${successfulCount} of ${totalExecuted})`;
    }

    const executionResult: ExecutionResult = {
      analysisId,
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
      executedAt: new Date().toISOString(),
      outcomes,
      teamsPost: detail.teamsPost,
    };

    this.results[analysisId] = executionResult;
    detail.status = successfulCount > 0 ? 'applied' : 'failed';
    detail.statusLabel = successfulCount > 0 ? 'Applied' : 'Failed';

    const listItem = this.items.find((item) => item.id === analysisId);
    if (listItem) {
      listItem.status = detail.status;
      listItem.statusLabel = detail.statusLabel;
      listItem.syncedCount = successfulCount;
      listItem.totalCount = totalExecuted;
      listItem.resultsRoute = `/analysis/${analysisId}/results`;
    }

    return structuredClone(executionResult);
  }

  async getExecutionResult(analysisId: string): Promise<ExecutionResult | null> {
    await new Promise((resolve) => setTimeout(resolve, 100));
    const existing = this.results[analysisId];
    if (existing) {
      return structuredClone(existing);
    }

    const detail = this.details[analysisId];
    if (!detail) return null;

    const allRejectedOrEmpty =
      detail.actions.length === 0 || detail.actions.every((a) => a.reviewState === 'rejected');
    if (allRejectedOrEmpty || detail.teamsPost) {
      return {
        analysisId: detail.id,
        meetingTitle: detail.title,
        meetingType: detail.meetingType,
        meetingDate: detail.date,
        projectKey: detail.projectKey,
        projectName: detail.projectName,
        transcript: detail.transcript,
        overallStatus: 'complete_success',
        overallStatusLabel: 'No Jira Changes Applied',
        successfulCount: 0,
        failedCount: 0,
        totalExecuted: 0,
        executedAt: '',
        outcomes: [],
        teamsPost: detail.teamsPost,
      };
    }

    return null;
  }

  async retryAnalysis(id: string): Promise<RecentAnalysis> {
    await new Promise((resolve) => setTimeout(resolve, 400));
    const target = this.items.find((item) => item.id === id);
    if (!target) throw new Error(`Analysis with ID ${id} not found.`);

    target.status = 'ready';
    target.statusLabel = 'Ready for Review';
    target.proposalsCount = 3;
    target.warningsCount = 0;
    target.warningNote = '3 proposals extracted';
    target.reviewRoute = `/analysis/${target.id}/review`;
    delete target.failureReason;

    if (!this.details[target.id]) {
      this.details[target.id] = this.createGeneratedDetail(
        target.id,
        target.title,
        target.meetingType,
        target.date,
        target.projectKey,
        target.projectName,
        false,
        target.source,
        target.sourceNoteId,
        '',
      );
    }

    return { ...target };
  }

  async submitAnalysis(
    data: AnalysisFormData,
    simulateFailure = false,
  ): Promise<AnalysisSubmissionResult> {
    await new Promise((resolve) => setTimeout(resolve, 500));

    if (simulateFailure) {
      throw new Error(
        'Input guardrail or AI pipeline rejected the request (Simulated Mock Failure).',
      );
    }

    const trimmedNotes = data.transcriptText.trim();
    if (!trimmedNotes) {
      throw new Error('Meeting transcript or notes cannot be empty.');
    }
    if (data.transcriptText.length > 15000) {
      throw new Error('Transcript exceeds the maximum allowed length of 15,000 characters.');
    }

    const baseSlug =
      data.meetingTitle
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/(^-|-$)/g, '') || 'analysis';
    const uniqueSlug = this.details[baseSlug]
      ? `${baseSlug}-${Date.now().toString().slice(-4)}`
      : baseSlug;

    const projectName =
      MOCK_JIRA_PROJECTS.find((p) => p.key === data.jiraProject)?.name ?? data.jiraProject;

    const isNothingActionable = trimmedNotes.toLowerCase().includes('nothing actionable');
    const fallbackUsed = trimmedNotes.toLowerCase().includes('fallback');

    const detail = this.createGeneratedDetail(
      uniqueSlug,
      data.meetingTitle.trim(),
      data.meetingType,
      data.meetingDate,
      data.jiraProject,
      projectName,
      fallbackUsed,
      data.source,
      data.sourceNoteId,
      data.transcriptText,
      isNothingActionable,
    );
    this.details[uniqueSlug] = detail;

    const newEntry: RecentAnalysis = {
      id: uniqueSlug,
      title: data.meetingTitle.trim(),
      meetingType: data.meetingType,
      source: data.source,
      sourceNoteId: data.sourceNoteId,
      projectKey: data.jiraProject,
      projectName,
      date: data.meetingDate,
      time: 'Just now',
      transcriptLengthDesc:
        data.source === 'wispr_flow'
          ? 'Wispr Flow'
          : `${Math.max(1, Math.round(trimmedNotes.split(/\s+/).length))} words`,
      status: 'ready',
      statusLabel: 'Ready for Review',
      proposalsCount: detail.actions.length,
      warningsCount: detail.droppedActions.length,
      warningNote: `${detail.actions.length} proposals • ${detail.droppedActions.length} dropped by validation`,
      reviewRoute: `/analysis/${uniqueSlug}/review`,
    };

    this.items = [newEntry, ...this.items];

    return {
      id: uniqueSlug,
      meetingTitle: data.meetingTitle.trim(),
      jiraProject: data.jiraProject,
      status: 'ready',
      createdAt: new Date().toISOString(),
    };
  }

  // ============================================================================
  // Wispr Flow Mock Methods
  // ============================================================================

  async getWisprStatus(): Promise<IntegrationConnectionStatus> {
    return { ...this.wisprStatus };
  }

  async connectWispr(): Promise<{ authorizationUrl: string; state: string }> {
    await new Promise((resolve) => setTimeout(resolve, 250));
    this.wisprStatus = {
      connected: true,
      connectedAccount: 'nishi.kasat@university.edu (Mock)',
      expiresAt: null,
      needsReauth: false,
      message: null,
      available: true,
    };
    return { authorizationUrl: '#mock-wispr-connected', state: 'mock-state' };
  }

  async disconnectWispr(): Promise<{ disconnected: boolean; message: string }> {
    await new Promise((resolve) => setTimeout(resolve, 200));
    this.wisprStatus = {
      connected: false,
      connectedAccount: null,
      expiresAt: null,
      needsReauth: false,
      message: 'Disconnected Wispr Flow account (Mock).',
      available: true,
    };
    return { disconnected: true, message: 'Disconnected Wispr Flow account (Mock).' };
  }

  async listWisprNotes(): Promise<WisprNotesListResult> {
    await new Promise((resolve) => setTimeout(resolve, 150));
    if (!this.wisprStatus.connected || this.wisprStatus.needsReauth) {
      throw new Error('Wispr Flow is not connected or sign-in expired.');
    }
    return {
      connected: true,
      notes: MOCK_WISPR_NOTES.map((n) => ({
        noteId: n.noteId,
        title: n.title,
        date: n.date,
        duration: n.duration,
        durationSeconds: n.durationSeconds,
        alreadyImported: n.alreadyImported,
        alreadyImportedMeetingId: n.alreadyImportedMeetingId,
      })),
      emptyHint: null,
    };
  }

  async getWisprNote(noteId: string): Promise<WisprNoteDetail> {
    await new Promise((resolve) => setTimeout(resolve, 150));
    const found = MOCK_WISPR_NOTES.find((n) => n.noteId === noteId);
    if (!found) {
      throw new Error(`Wispr Flow note "${noteId}" not found.`);
    }
    if (!found.summary.trim()) {
      throw new Error('Imported Wispr Flow note is empty and cannot be analysed.');
    }
    return { ...found };
  }

  // ============================================================================
  // Microsoft Teams Mock Methods
  // ============================================================================

  async getIntegrationsOverview(): Promise<IntegrationsOverview> {
    return {
      wisprFlow: { ...this.wisprStatus },
      microsoftTeams: { ...this.teamsStatus },
      projectTeamsDefaults: Object.values(this.projectDefaults),
    };
  }

  async getTeamsStatus(): Promise<IntegrationConnectionStatus> {
    return { ...this.teamsStatus };
  }

  async connectTeams(): Promise<{ authorizationUrl: string; state: string }> {
    await new Promise((resolve) => setTimeout(resolve, 250));
    this.teamsStatus = {
      connected: true,
      connectedAccount: 'nishi.kasat@university.edu (Mock)',
      expiresAt: null,
      needsReauth: false,
      message: null,
      available: true,
    };
    return { authorizationUrl: '#mock-teams-connected', state: 'mock-state' };
  }

  async disconnectTeams(): Promise<{ disconnected: boolean; message: string }> {
    await new Promise((resolve) => setTimeout(resolve, 200));
    this.teamsStatus = {
      connected: false,
      connectedAccount: null,
      expiresAt: null,
      needsReauth: false,
      message: 'Disconnected Microsoft Teams account (Mock).',
      available: true,
    };
    return { disconnected: true, message: 'Disconnected Microsoft Teams account (Mock).' };
  }

  async listTeamsTeams(): Promise<TeamsTeam[]> {
    await new Promise((resolve) => setTimeout(resolve, 150));
    if (!this.teamsStatus.connected) {
      throw new Error('Microsoft Teams is not connected.');
    }
    return MOCK_TEAMS_LIST;
  }

  async listTeamsChannels(teamId: string): Promise<TeamsChannel[]> {
    await new Promise((resolve) => setTimeout(resolve, 120));
    if (!this.teamsStatus.connected) {
      throw new Error('Microsoft Teams is not connected.');
    }
    return MOCK_TEAMS_CHANNELS[teamId] ?? [];
  }

  async getProjectTeamsDefault(projectKey: string): Promise<ProjectTeamsDefault | null> {
    return this.projectDefaults[projectKey.toUpperCase()] ?? null;
  }

  async saveProjectTeamsDefault(
    projectKey: string,
    teamId: string,
    channelId: string,
    teamName?: string,
    channelName?: string,
  ): Promise<ProjectTeamsDefault> {
    await new Promise((resolve) => setTimeout(resolve, 150));
    const entry: ProjectTeamsDefault = {
      projectKey: projectKey.toUpperCase(),
      teamId,
      teamName: teamName ?? MOCK_TEAMS_LIST.find((t) => t.id === teamId)?.displayName,
      channelId,
      channelName:
        channelName ??
        (MOCK_TEAMS_CHANNELS[teamId] ?? []).find((c) => c.id === channelId)?.displayName,
    };
    this.projectDefaults[entry.projectKey] = entry;
    return entry;
  }

  async listTeamsWebhookChannels(): Promise<
    Array<{
      channelId: string;
      teamId: string;
      teamName: string;
      channelName: string;
      addedBy?: string | null;
      addedAt: string;
    }>
  > {
    const channels: Array<{
      channelId: string;
      teamId: string;
      teamName: string;
      channelName: string;
      addedBy?: string | null;
      addedAt: string;
    }> = [];
    for (const team of MOCK_TEAMS_LIST) {
      for (const ch of MOCK_TEAMS_CHANNELS[team.id] ?? []) {
        channels.push({
          channelId: ch.id,
          teamId: team.id,
          teamName: team.displayName,
          channelName: ch.displayName,
          addedBy: 'mock',
          addedAt: new Date().toISOString(),
        });
      }
    }
    return channels;
  }

  async addTeamsWebhookChannel(teamName: string, channelName: string, webhookUrl: string) {
    void webhookUrl;
    return {
      channelId: `chan-${Date.now()}`,
      teamId: `team-${teamName.toLowerCase().replace(/\s+/g, '-')}`,
      teamName,
      channelName,
      addedBy: 'mock',
      addedAt: new Date().toISOString(),
    };
  }

  async deleteTeamsWebhookChannel(channelId: string) {
    return { deleted: true, channel_id: channelId, message: 'Teams channel removed (Mock).' };
  }

  async testTeamsWebhookChannel(channelId: string): Promise<TeamsChannelTestResult> {
    await new Promise((resolve) => setTimeout(resolve, 300));
    return { ok: true, channelId, messageId: 'mock-test-run' };
  }

  /** Mock mode has no backend preview; null makes the page use its local formatter. */
  async getTeamsPreview(meetingId: string): Promise<string | null> {
    void meetingId;
    return null;
  }

  async postMeetingToTeams(
    meetingId: string,
    teamId: string,
    channelId: string,
    confirmRetry = false,
  ): Promise<TeamsPostInfo> {
    void confirmRetry;
    await new Promise((resolve) => setTimeout(resolve, 350));
    if (!this.teamsStatus.connected) {
      throw new Error('Microsoft Teams is not connected.');
    }
    const detail = this.details[meetingId];
    if (!detail) {
      throw new Error(`Meeting "${meetingId}" not found.`);
    }

    // PRD Section 11.2: At most once per channel; repeated request returns stored link.
    if (detail.teamsPost && detail.teamsPost.channelId === channelId) {
      return { ...detail.teamsPost };
    }

    const teamName = MOCK_TEAMS_LIST.find((t) => t.id === teamId)?.displayName ?? teamId;
    const channelName =
      (MOCK_TEAMS_CHANNELS[teamId] ?? []).find((c) => c.id === channelId)?.displayName ?? channelId;

    const postInfo: TeamsPostInfo = {
      meetingId,
      teamId,
      channelId,
      teamName,
      channelName,
      messageId: `mock-msg-${Date.now()}`,
      webUrl: `https://teams.microsoft.com/l/message/${encodeURIComponent(channelId)}/mock-${meetingId}`,
      postedBy: this.teamsStatus.connectedAccount ?? 'Mock User',
      postedAt: new Date().toISOString(),
    };

    detail.teamsPost = postInfo;
    if (this.results[meetingId]) {
      this.results[meetingId].teamsPost = postInfo;
    }
    const listItem = this.items.find((i) => i.id === meetingId);
    if (listItem) {
      listItem.teamsPosted = true;
      listItem.teamsPostUrl = postInfo.webUrl;
    }

    return { ...postInfo };
  }

  async getShellConnectionStatus(): Promise<ShellConnectionStatus> {
    return {
      mode: 'mock',
      apiHealthy: true,
      jiraStatus: 'unknown',
      jiraLabel: 'Mock mode (no live Jira)',
      wisprStatus: this.wisprStatus.needsReauth
        ? 'expired'
        : this.wisprStatus.connected
          ? 'connected'
          : 'disconnected',
      wisprLabel: this.wisprStatus.connected ? 'Connected (Mock)' : 'Not connected',
      teamsStatus: this.teamsStatus.needsReauth
        ? 'expired'
        : this.teamsStatus.connected
          ? 'connected'
          : 'disconnected',
      teamsLabel: this.teamsStatus.connected ? 'Connected (Mock)' : 'Not connected',
    };
  }

  private createGeneratedDetail(
    id: string,
    title: string,
    meetingType: AnalysisFormData['meetingType'],
    date: string,
    projectKey: string,
    projectName: string,
    fallbackUsed: boolean,
    source: AnalysisFormData['source'],
    sourceNoteId: string | null,
    transcriptText: string,
    nothingActionable = false,
  ): AnalysisDetail {
    const eligible = MOCK_ELIGIBLE_ISSUES.filter((i) => i.key.startsWith(`${projectKey}-`));
    const firstIssue = eligible[0]?.key ?? 'PM-55';
    const secondIssue = eligible[1]?.key ?? 'PM-56';
    const thirdIssue = eligible[2]?.key ?? 'PM-58';

    const firstLine =
      transcriptText
        .split('\n')
        .map((l) => l.trim())
        .find((l) => l.length > 10) ?? 'Action item identified from submitted meeting notes.';

    return {
      id,
      title,
      meetingType,
      date,
      projectKey,
      projectName,
      transcript: transcriptText,
      source,
      sourceNoteId,
      status: 'ready',
      statusLabel: 'Ready for Review',
      model: fallbackUsed ? 'qwen2.5:7b-instruct' : 'qwen/qwen3.8-27b',
      fallbackUsed,
      fallbackReason: fallbackUsed
        ? 'Produced by offline laptop fallback model (qwen2.5:7b-instruct). Review carefully.'
        : undefined,
      actions: nothingActionable
        ? []
        : [
            {
              id: `${id}-act-1`,
              meetingId: id,
              actionType: 'create_issue',
              summary: `Follow up on ${title}`,
              description: 'Create new task in backlog from meeting notes.',
              issueType: 'Task',
              assignee: 'Nishi Kasat',
              evidence: firstLine.slice(0, 140),
              reviewState: 'pending',
            },
            {
              id: `${id}-act-2`,
              meetingId: id,
              actionType: 'update_issue',
              issueKey: firstIssue,
              summary: eligible[0]?.summary ?? 'Update issue owner',
              description: 'Assign owner based on meeting discussion.',
              assignee: 'Arya Yadav',
              previousAssignee: eligible[0]?.currentAssignee ?? 'Unassigned',
              evidence: 'Assigned ownership during the meeting review.',
              reviewState: 'pending',
            },
            {
              id: `${id}-act-3`,
              meetingId: id,
              actionType: 'transition_issue',
              issueKey: secondIssue,
              summary: eligible[1]?.summary ?? 'Advance workflow status',
              assignee: 'Devon Reed',
              fromStatus: eligible[1]?.currentStatus ?? 'To Do',
              toStatus: 'In Progress',
              evidence: 'Work has started and is moving into active progress.',
              reviewState: 'pending',
            },
            {
              id: `${id}-act-4`,
              meetingId: id,
              actionType: 'flag_blocker',
              issueKey: thirdIssue,
              summary: eligible[2]?.summary ?? 'Flag dependency blocker',
              blocker: 'Waiting on upstream API verification',
              description: 'Waiting on upstream API verification',
              assignee: 'Maya Lin',
              evidence: 'Blocked until upstream verification completes.',
              reviewState: 'pending',
            },
          ],
      droppedActions: nothingActionable
        ? []
        : [
            {
              id: `${id}-drop-1`,
              actionType: 'update_issue',
              issueKey: `${projectKey}-999`,
              summary: `Update ${projectKey}-999`,
              reason: `${projectKey}-999 is not an existing open ticket.`,
            },
          ],
      teamsPost: null,
    };
  }
}

export const mockAnalysisService = new MockAnalysisService();

export const ACTION_TYPE_LABELS: Record<ActionType, string> = {
  create_issue: 'Create Issue',
  update_issue: 'Update Issue',
  transition_issue: 'Transition Issue',
  flag_blocker: 'Flag Blocker',
};
