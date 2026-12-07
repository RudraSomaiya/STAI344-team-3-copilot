import type {
  ActionExecutionResult,
  ActionType,
  AnalysisDetail,
  AnalysisFormData,
  AnalysisSubmissionResult,
  ExecutionResult,
  JiraIssueOption,
  JiraProjectOption,
  MockExecutionMode,
  OverallExecutionStatus,
  ProjectRosterMember,
  ProposedAction,
  RecentAnalysis,
  ReviewState,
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

export const MOCK_PERMITTED_TRANSITIONS: string[] = [
  'Backlog',
  'To Do',
  'In Progress',
  'In Review',
  'Blocked',
  'Done',
];

export const INITIAL_MOCK_RECENT_ANALYSES: RecentAnalysis[] = [
  {
    id: 'sprint-24-standup',
    title: 'Sprint 24 Daily Standup',
    projectKey: 'PM',
    projectName: 'Project Management',
    date: 'May 14, 2025',
    time: '09:30 AM',
    transcriptLengthDesc: '14m transcript',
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
    projectKey: 'CORE',
    projectName: 'Core Platform',
    date: 'May 13, 2025',
    time: '02:15 PM',
    transcriptLengthDesc: '38m transcript',
    status: 'processing',
    statusLabel: 'Processing (64%)',
    processingPercent: 64,
    processingNote: 'Extracting action items & schema validation...',
  },
  {
    id: 'frontend-review-meeting',
    title: 'Frontend Review Meeting',
    projectKey: 'DES',
    projectName: 'Design Systems',
    date: 'May 12, 2025',
    time: '11:00 AM',
    transcriptLengthDesc: '22m notes',
    status: 'applied',
    statusLabel: 'Applied',
    syncedCount: 3,
    totalCount: 4,
    resultsRoute: '/analysis/frontend-review-meeting/results',
  },
  {
    id: 'auth-rate-limiter-arch',
    title: 'Auth Rate-Limiter Architecture',
    projectKey: 'ENG',
    projectName: 'Engineering Ops',
    date: 'May 08, 2025',
    time: '04:00 PM',
    transcriptLengthDesc: '45m transcript',
    status: 'failed',
    statusLabel: 'Analysis Failed',
    failureReason: 'Transcript parsing error • 0 issues extracted',
  },
];

const INITIAL_ANALYSIS_DETAILS: Record<string, AnalysisDetail> = {
  'sprint-24-standup': {
    id: 'sprint-24-standup',
    title: 'Sprint 24 Daily Standup',
    date: 'May 14, 2025',
    projectKey: 'PM',
    projectName: 'Project Management',
    status: 'ready',
    statusLabel: 'Ready for Review',
    fallbackUsed: true,
    fallbackReason:
      'Fallback extraction was used for this mock analysis due to simulated upstream latency. Please review all proposed changes carefully before applying.',
    actions: [
      {
        id: 'act-1',
        actionType: 'create_issue',
        summary: 'Build the review screen',
        description: 'Implement human-in-the-loop review interface for proposed Jira actions.',
        issueType: 'Task',
        assignee: 'Nishi Kasat',
        evidence: '“Nishi will build the review screen.”',
        reviewState: 'pending',
      },
      {
        id: 'act-2',
        actionType: 'update_issue',
        issueKey: 'PM-55',
        summary: 'Design the Copilot API endpoints',
        description: 'Assign ownership of API endpoint design to Arya Yadav.',
        assignee: 'Arya Yadav',
        previousAssignee: 'Unassigned',
        evidence: '“Arya is taking over the API endpoint design.”',
        reviewState: 'pending',
      },
      {
        id: 'act-3',
        actionType: 'transition_issue',
        issueKey: 'PM-56',
        summary: 'Build the review screen',
        assignee: 'Nishi Kasat',
        fromStatus: 'In Progress',
        toStatus: 'In Review',
        evidence: '“I’ve finished the review screen and the PR is up.”',
        reviewState: 'pending',
      },
      {
        id: 'act-4',
        actionType: 'flag_blocker',
        issueKey: 'PM-58',
        summary: 'Finalize AI layer response format',
        description: 'Waiting for the backend API contract',
        assignee: 'Devon Reed',
        evidence: '“I’m blocked until the backend API contract is ready.”',
        reviewState: 'pending',
      },
    ],
    droppedActions: [
      {
        id: 'drop-1',
        issueKey: 'PM-49',
        summary: 'Update estimate for PM-49 to 8 pts',
        reason:
          'Rejected by validation: Story point re-estimation is not permitted in the v1.0 action schema.',
      },
    ],
  },
  'frontend-review-meeting': {
    id: 'frontend-review-meeting',
    title: 'Frontend Review Meeting',
    date: 'May 12, 2025',
    projectKey: 'DES',
    projectName: 'Design Systems',
    status: 'applied',
    statusLabel: 'Applied',
    fallbackUsed: false,
    actions: [
      {
        id: 'fr-1',
        actionType: 'transition_issue',
        issueKey: 'DES-208',
        summary: 'Dark theme review screen tokens',
        assignee: 'Elena Rostova',
        fromStatus: 'In Progress',
        toStatus: 'In Review',
        evidence: '“Dark theme tokens are ready for design review.”',
        reviewState: 'approved',
      },
      {
        id: 'fr-2',
        actionType: 'create_issue',
        summary: 'Audit keyboard focus states across shell',
        description: 'Verify focus-visible rings on sidebar and header controls.',
        issueType: 'Task',
        assignee: 'Nishi Kasat',
        evidence: '“Nishi will audit keyboard focus states across the shell.”',
        reviewState: 'approved',
      },
      {
        id: 'fr-3',
        actionType: 'update_issue',
        issueKey: 'PM-56',
        summary: 'Build the review screen',
        assignee: 'Nishi Kasat',
        previousAssignee: 'Unassigned',
        evidence: '“Assign PM-56 to Nishi for review screen work.”',
        reviewState: 'approved',
      },
      {
        id: 'fr-4',
        actionType: 'flag_blocker',
        issueKey: 'PM-58',
        summary: 'Finalize AI layer response format',
        description: 'Waiting for final JSON schema approval',
        assignee: 'Devon Reed',
        evidence: '“PM-58 is blocked on schema sign-off.”',
        reviewState: 'approved',
      },
    ],
    droppedActions: [],
  },
};

const INITIAL_EXECUTION_RESULTS: Record<string, ExecutionResult> = {
  'frontend-review-meeting': {
    analysisId: 'frontend-review-meeting',
    meetingTitle: 'Frontend Review Meeting',
    meetingDate: 'May 12, 2025',
    projectKey: 'DES',
    projectName: 'Design Systems',
    overallStatus: 'partial_success',
    overallStatusLabel: 'Partial Success (3 of 4)',
    successfulCount: 3,
    failedCount: 1,
    totalExecuted: 4,
    executedAt: 'May 12, 2025, 11:18 AM',
    outcomes: [
      {
        actionId: 'fr-1',
        actionType: 'transition_issue',
        summary: 'Dark theme review screen tokens',
        outcome: 'success',
        jiraIssueKey: 'DES-208 (Mock)',
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: 'Mock read-back confirmed status transitioned from In Progress to In Review.',
        detailText: 'In Progress → In Review',
      },
      {
        actionId: 'fr-2',
        actionType: 'create_issue',
        summary: 'Audit keyboard focus states across shell',
        outcome: 'success',
        jiraIssueKey: 'DES-214 (Mock)',
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: 'Mock read-back confirmed new Task created and assigned to Nishi Kasat.',
        detailText: 'New Task • Assignee: Nishi Kasat',
      },
      {
        actionId: 'fr-3',
        actionType: 'update_issue',
        summary: 'Build the review screen',
        outcome: 'success',
        jiraIssueKey: 'PM-56 (Mock)',
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: 'Mock read-back confirmed assignee updated to Nishi Kasat.',
        detailText: 'Assignee: Unassigned → Nishi Kasat',
      },
      {
        actionId: 'fr-4',
        actionType: 'flag_blocker',
        summary: 'Finalize AI layer response format',
        outcome: 'failed',
        jiraIssueKey: 'PM-58 (Mock)',
        verificationStatus: 'Not Applied',
        verificationDetail: 'Issue PM-58 remains unchanged in its prior state.',
        failureReason:
          'Mock execution rejected: The current mock role lacks permission to flag impediments on PM-58.',
        recommendation: 'Request project admin permissions or flag the blocker manually in Jira.',
        detailText: 'Flag blocker: Waiting for final JSON schema approval',
      },
    ],
  },
};

export const SAMPLE_TRANSCRIPT = `Sprint 24 Daily Standup - 05/12/2025

- Maya Lin: Finished OAuth token refresh fix (CORE-412). Needs QA verification before Friday release.
- Liam Chen: Blocked on staging Redis cluster timeout when running batch exports. Action: Create high-priority bug ticket for Infra team to scale memory limits.
- Elena Rostova: Updated Figma design tokens for the new dark theme review screens. Action: Create story in PM project for frontend engineering with acceptance criteria.
- Devon Reed: Starting the transcript extraction prototype. Transition CORE-419 to In Progress.`;

export type MockViewVariant = 'default' | 'loading' | 'empty' | 'error';

const PERSISTENCE_KEY = 'jira_copilot_mock_workflow_v1';

interface PersistedMockState {
  items: RecentAnalysis[];
  details: Record<string, Omit<AnalysisDetail, 'actions'> & {
    actions: Array<Omit<ProposedAction, 'evidence'>>;
  }>;
  results: Record<string, ExecutionResult>;
}

const DEFAULT_PRIVACY_EVIDENCE =
  'Transcript evidence is kept in memory only and not persisted in localStorage.';

class MockAnalysisService {
  private items: RecentAnalysis[] = [];
  private details: Record<string, AnalysisDetail> = {};
  private results: Record<string, ExecutionResult> = {};

  constructor() {
    this.hydrate();
  }

  private hydrate(): void {
    // Deep-clone built-in seeds first
    this.items = INITIAL_MOCK_RECENT_ANALYSES.map((item) => ({ ...item }));
    this.details = Object.fromEntries(
      Object.entries(INITIAL_ANALYSIS_DETAILS).map(([k, detail]) => [
        k,
        {
          ...detail,
          actions: detail.actions.map((a) => ({ ...a })),
          droppedActions: detail.droppedActions.map((d) => ({ ...d })),
        },
      ]),
    );
    this.results = Object.fromEntries(
      Object.entries(INITIAL_EXECUTION_RESULTS).map(([k, res]) => [
        k,
        {
          ...res,
          outcomes: res.outcomes.map((o) => ({ ...o })),
        },
      ]),
    );

    if (typeof window === 'undefined') return;
    try {
      const raw = localStorage.getItem(PERSISTENCE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as Partial<PersistedMockState>;
      if (Array.isArray(parsed.items)) {
        this.items = parsed.items;
      }
      if (parsed.details && typeof parsed.details === 'object') {
        for (const [id, persistedDetail] of Object.entries(parsed.details)) {
          const seedDetail = INITIAL_ANALYSIS_DETAILS[id];
          this.details[id] = {
            ...persistedDetail,
            actions: persistedDetail.actions.map((a) => {
              const seedAction = seedDetail?.actions.find((sa) => sa.id === a.id);
              return {
                ...a,
                evidence: seedAction?.evidence ?? DEFAULT_PRIVACY_EVIDENCE,
              };
            }),
          };
        }
      }
      if (parsed.results && typeof parsed.results === 'object') {
        this.results = { ...this.results, ...parsed.results };
      }
    } catch {
      // Ignore malformed persisted mock state
    }
  }

  private persist(): void {
    if (typeof window === 'undefined') return;
    try {
      // Strip raw transcript evidence before writing to localStorage
      const sanitizedDetails: PersistedMockState['details'] = {};
      for (const [id, detail] of Object.entries(this.details)) {
        sanitizedDetails[id] = {
          ...detail,
          actions: detail.actions.map((action) => {
            const { evidence: _omitted, ...rest } = action;
            void _omitted;
            return rest;
          }),
        };
      }
      const payload: PersistedMockState = {
        items: this.items,
        details: sanitizedDetails,
        results: this.results,
      };
      localStorage.setItem(PERSISTENCE_KEY, JSON.stringify(payload));
    } catch {
      // Ignore storage quota errors
    }
  }

  async getRecentAnalyses(variant: MockViewVariant = 'default'): Promise<RecentAnalysis[]> {
    if (variant === 'loading') {
      return new Promise(() => {
        // Keeps pending indefinitely for UI inspection of loading state
      });
    }

    if (variant === 'error') {
      await new Promise((resolve) => setTimeout(resolve, 300));
      throw new Error('Mock Service Error: Unable to fetch analyses from mock store.');
    }

    if (variant === 'empty') {
      await new Promise((resolve) => setTimeout(resolve, 200));
      return [];
    }

    await new Promise((resolve) => setTimeout(resolve, 150));
    return this.items.map((item) => ({ ...item }));
  }

  async getAnalysisHistory(variant: MockViewVariant = 'default'): Promise<RecentAnalysis[]> {
    return this.getRecentAnalyses(variant);
  }

  async getAnalysisById(id: string): Promise<AnalysisDetail | null> {
    await new Promise((resolve) => setTimeout(resolve, 120));
    const detail = this.details[id];
    if (!detail) return null;
    return {
      ...detail,
      actions: detail.actions.map((a) => ({ ...a })),
      droppedActions: detail.droppedActions.map((d) => ({ ...d })),
    };
  }

  getEligibleIssues(projectKey?: string): JiraIssueOption[] {
    if (!projectKey) return [...MOCK_ELIGIBLE_ISSUES];
    const matching = MOCK_ELIGIBLE_ISSUES.filter((i) => i.key.startsWith(`${projectKey}-`));
    return matching.length > 0 ? matching : [...MOCK_ELIGIBLE_ISSUES];
  }

  getProjectRoster(): ProjectRosterMember[] {
    return [...MOCK_PROJECT_ROSTER];
  }

  getPermittedTransitions(): string[] {
    return [...MOCK_PERMITTED_TRANSITIONS];
  }

  async setActionReviewState(
    analysisId: string,
    actionId: string,
    reviewState: ReviewState,
  ): Promise<AnalysisDetail> {
    const detail = this.details[analysisId];
    if (!detail) {
      throw new Error('Analysis not found.');
    }
    const action = detail.actions.find((a) => a.id === actionId);
    if (!action) {
      throw new Error('Proposed action not found.');
    }
    action.reviewState = reviewState;
    this.persist();
    return {
      ...detail,
      actions: detail.actions.map((a) => ({ ...a })),
      droppedActions: detail.droppedActions.map((d) => ({ ...d })),
    };
  }

  async editProposedAction(
    analysisId: string,
    actionId: string,
    updates: {
      summary: string;
      description?: string;
      issueKey?: string;
      assignee: string;
      toStatus?: string;
    },
  ): Promise<AnalysisDetail> {
    const detail = this.details[analysisId];
    if (!detail) {
      throw new Error('Analysis not found.');
    }
    const action = detail.actions.find((a) => a.id === actionId);
    if (!action) {
      throw new Error('Proposed action not found.');
    }

    action.summary = updates.summary.trim() || action.summary;
    if (updates.description !== undefined) {
      action.description = updates.description;
    }
    if (action.actionType !== 'create_issue' && updates.issueKey !== undefined) {
      action.issueKey = updates.issueKey;
    }
    action.assignee = updates.assignee;
    if (action.actionType === 'transition_issue' && updates.toStatus !== undefined) {
      action.toStatus = updates.toStatus;
    }

    // PRD rule: Editing an approved action resets its approval state to Pending
    if (action.reviewState === 'approved') {
      action.reviewState = 'pending';
    }

    this.persist();
    return {
      ...detail,
      actions: detail.actions.map((a) => ({ ...a })),
      droppedActions: detail.droppedActions.map((d) => ({ ...d })),
    };
  }

  async applyApprovedActions(
    analysisId: string,
    mode: MockExecutionMode = 'partial',
  ): Promise<ExecutionResult> {
    const detail = this.details[analysisId];
    if (!detail) {
      throw new Error('Analysis record could not be found.');
    }

    const approvedActions = detail.actions.filter((a) => a.reviewState === 'approved');
    if (approvedActions.length === 0) {
      throw new Error('At least one action must be approved before applying.');
    }

    await new Promise((resolve) => setTimeout(resolve, 900));

    if (mode === 'error') {
      throw new Error(
        'Mock execution failed before committing changes. Your review decisions have been preserved.',
      );
    }

    let nextIssueSeq = 70;
    const outcomes: ActionExecutionResult[] = approvedActions.map((action, index) => {
      let shouldFail = false;
      if (mode === 'failure') {
        shouldFail = true;
      } else if (mode === 'partial') {
        if (action.actionType === 'flag_blocker') {
          shouldFail = true;
        } else if (
          approvedActions.length > 1 &&
          !approvedActions.some((a) => a.actionType === 'flag_blocker') &&
          index === approvedActions.length - 1
        ) {
          shouldFail = true;
        }
      }

      const assignedKey =
        action.actionType === 'create_issue'
          ? `${detail.projectKey}-${nextIssueSeq++} (Mock)`
          : `${action.issueKey ?? `${detail.projectKey}-50`} (Mock)`;

      const detailText = this.buildOutcomeDetailText(action);

      if (shouldFail) {
        return {
          actionId: action.id,
          actionType: action.actionType,
          summary: action.summary,
          outcome: 'failed',
          jiraIssueKey: action.actionType === 'create_issue' ? undefined : assignedKey,
          verificationStatus: 'Not Applied',
          verificationDetail: 'Mock read-back confirmed no changes were written for this action.',
          failureReason:
            action.actionType === 'flag_blocker'
              ? 'Mock Jira validation rejected flag operation: insufficient project permission to add impediment flag.'
              : 'Mock Jira execution timed out during isolated transaction; item remains in prior state.',
          recommendation: 'Retry manually in Jira or verify project workflow permissions.',
          detailText,
        };
      }

      return {
        actionId: action.id,
        actionType: action.actionType,
        summary: action.summary,
        outcome: 'success',
        jiraIssueKey: assignedKey,
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: this.buildVerificationText(action, assignedKey),
        detailText,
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
      meetingDate: detail.date,
      projectKey: detail.projectKey,
      projectName: detail.projectName,
      overallStatus,
      overallStatusLabel,
      successfulCount,
      failedCount,
      totalExecuted,
      executedAt: new Date().toLocaleString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      }),
      outcomes,
    };

    this.results[analysisId] = executionResult;

    // Update detail & summary item status
    detail.status = successfulCount > 0 ? 'applied' : 'failed';
    detail.statusLabel = successfulCount > 0 ? 'Applied' : 'Execution Failed';

    const listItem = this.items.find((item) => item.id === analysisId);
    if (listItem) {
      listItem.status = successfulCount > 0 ? 'applied' : 'failed';
      listItem.statusLabel = successfulCount > 0 ? 'Applied' : 'Execution Failed';
      listItem.syncedCount = successfulCount;
      listItem.totalCount = totalExecuted;
      listItem.resultsRoute = `/analysis/${analysisId}/results`;
      delete listItem.failureReason;
      if (successfulCount === 0) {
        listItem.failureReason = `0 of ${totalExecuted} approved actions succeeded`;
      }
    }

    this.persist();
    return {
      ...executionResult,
      outcomes: executionResult.outcomes.map((o) => ({ ...o })),
    };
  }

  async getExecutionResult(analysisId: string): Promise<ExecutionResult | null> {
    await new Promise((resolve) => setTimeout(resolve, 120));
    const result = this.results[analysisId];
    if (!result) return null;
    return {
      ...result,
      outcomes: result.outcomes.map((o) => ({ ...o })),
    };
  }

  private buildOutcomeDetailText(action: ProposedAction): string {
    switch (action.actionType) {
      case 'create_issue':
        return `New ${action.issueType ?? 'Task'} • Assignee: ${action.assignee}`;
      case 'update_issue':
        return `Assignee: ${action.previousAssignee ?? 'Unassigned'} → ${action.assignee}`;
      case 'transition_issue':
        return `${action.fromStatus ?? 'To Do'} → ${action.toStatus ?? 'In Review'}`;
      case 'flag_blocker':
        return `Flag blocker: ${action.description ?? 'Blocked'}`;
    }
  }

  private buildVerificationText(action: ProposedAction, key: string): string {
    switch (action.actionType) {
      case 'create_issue':
        return `Mock read-back verified new issue ${key} exists in project backlog.`;
      case 'update_issue':
        return `Mock read-back verified ${key} assignee updated to ${action.assignee}.`;
      case 'transition_issue':
        return `Mock read-back verified ${key} transitioned to ${action.toStatus ?? 'In Review'}.`;
      case 'flag_blocker':
        return `Mock read-back verified impediment flag applied to ${key}.`;
    }
  }

  async retryAnalysis(id: string): Promise<RecentAnalysis> {
    await new Promise((resolve) => setTimeout(resolve, 600));
    const target = this.items.find((item) => item.id === id);
    if (!target) {
      throw new Error(`Analysis with ID ${id} not found.`);
    }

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
        target.date,
        target.projectKey,
        target.projectName,
        false,
      );
    }

    this.persist();
    return { ...target };
  }

  async submitAnalysis(
    data: AnalysisFormData,
    simulateFailure = false,
  ): Promise<AnalysisSubmissionResult> {
    if (!data.meetingTitle.trim()) {
      throw new Error('Meeting title is required.');
    }
    if (!data.meetingDate.trim()) {
      throw new Error('Meeting date is required.');
    }
    if (!data.jiraProject.trim()) {
      throw new Error('Please select a target Jira project.');
    }

    const trimmedNotes = data.transcriptText.trim();
    if (!trimmedNotes) {
      throw new Error('Meeting transcript or notes cannot be empty.');
    }
    if (trimmedNotes.length > 15000) {
      throw new Error(
        `Transcript exceeds the maximum allowed length of 15,000 characters (current: ${trimmedNotes.length.toLocaleString()}).`,
      );
    }

    await new Promise((resolve) => setTimeout(resolve, 1000));

    if (simulateFailure) {
      throw new Error(
        'Simulated Pipeline Failure: AST structural validation rejected unverified ticket keys. Please review transcript syntax and retry.',
      );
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

    const formattedDate = this.formatDateDisplay(data.meetingDate);
    const fallbackUsed = trimmedNotes.toLowerCase().includes('fallback');

    const detail = this.createGeneratedDetail(
      uniqueSlug,
      data.meetingTitle.trim(),
      formattedDate,
      data.jiraProject,
      projectName,
      fallbackUsed,
      trimmedNotes,
    );
    this.details[uniqueSlug] = detail;

    const newEntry: RecentAnalysis = {
      id: uniqueSlug,
      title: data.meetingTitle.trim(),
      projectKey: data.jiraProject,
      projectName,
      date: formattedDate,
      time: 'Just now',
      transcriptLengthDesc: `${Math.max(1, Math.round(trimmedNotes.split(/\s+/).length))} words`,
      status: 'ready',
      statusLabel: 'Ready for Review',
      proposalsCount: detail.actions.length,
      warningsCount: detail.droppedActions.length,
      warningNote: `${detail.actions.length} proposals • ${detail.droppedActions.length} dropped by validation`,
      reviewRoute: `/analysis/${uniqueSlug}/review`,
    };

    this.items = [newEntry, ...this.items];
    this.persist();

    return {
      id: uniqueSlug,
      meetingTitle: data.meetingTitle.trim(),
      jiraProject: data.jiraProject,
      createdAt: new Date().toISOString(),
    };
  }

  private formatDateDisplay(isoDate: string): string {
    const parsed = new Date(`${isoDate}T00:00:00`);
    if (Number.isNaN(parsed.getTime())) return isoDate;
    return parsed.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  }

  private createGeneratedDetail(
    id: string,
    title: string,
    date: string,
    projectKey: string,
    projectName: string,
    fallbackUsed: boolean,
    transcriptText = '',
  ): AnalysisDetail {
    const eligible = this.getEligibleIssues(projectKey);
    const firstIssue = eligible[0]?.key ?? `${projectKey}-101`;
    const secondIssue = eligible[1]?.key ?? `${projectKey}-102`;
    const thirdIssue = eligible[2]?.key ?? `${projectKey}-103`;

    const firstLine =
      transcriptText
        .split('\n')
        .map((l) => l.trim())
        .find((l) => l.length > 10) ?? 'Action item identified from submitted meeting notes.';

    return {
      id,
      title,
      date,
      projectKey,
      projectName,
      status: 'ready',
      statusLabel: 'Ready for Review',
      fallbackUsed,
      fallbackReason: fallbackUsed
        ? 'Fallback extraction was used for this mock analysis. Please review all proposed actions before applying.'
        : undefined,
      actions: [
        {
          id: `${id}-act-1`,
          actionType: 'create_issue',
          summary: `Follow up on ${title} action items`,
          description: 'Create new task from submitted meeting notes.',
          issueType: 'Task',
          assignee: 'Nishi Kasat',
          evidence: `“${firstLine.slice(0, 140)}”`,
          reviewState: 'pending',
        },
        {
          id: `${id}-act-2`,
          actionType: 'update_issue',
          issueKey: firstIssue,
          summary: eligible[0]?.summary ?? 'Update issue owner',
          description: 'Assign owner based on meeting discussion.',
          assignee: 'Arya Yadav',
          previousAssignee: eligible[0]?.currentAssignee ?? 'Unassigned',
          evidence: '“Assigned ownership during the meeting review.”',
          reviewState: 'pending',
        },
        {
          id: `${id}-act-3`,
          actionType: 'transition_issue',
          issueKey: secondIssue,
          summary: eligible[1]?.summary ?? 'Advance workflow status',
          assignee: 'Devon Reed',
          fromStatus: eligible[1]?.currentStatus ?? 'To Do',
          toStatus: 'In Progress',
          evidence: '“Work has started and is moving into active progress.”',
          reviewState: 'pending',
        },
        {
          id: `${id}-act-4`,
          actionType: 'flag_blocker',
          issueKey: thirdIssue,
          summary: eligible[2]?.summary ?? 'Flag dependency blocker',
          description: 'Waiting on upstream API verification',
          assignee: 'Maya Lin',
          evidence: '“Blocked until upstream verification completes.”',
          reviewState: 'pending',
        },
      ],
      droppedActions: [
        {
          id: `${id}-drop-1`,
          summary: 'Unverified sprint velocity adjustment',
          reason:
            'Rejected by validation: Action type is outside the supported Jira Copilot v1.0 schema.',
        },
      ],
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
