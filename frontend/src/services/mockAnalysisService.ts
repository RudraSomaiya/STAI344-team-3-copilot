import type {
  ActionType,
  AnalysisDetail,
  AnalysisFormData,
  AnalysisSubmissionResult,
  ExecutionResult,
  JiraProjectOption,
  RecentAnalysis,
} from '../types/analysis';

export const MOCK_JIRA_PROJECTS: JiraProjectOption[] = [
  { key: 'PM', name: 'Project Management', label: 'PM — Project Management (Mock)' },
  { key: 'CORE', name: 'Core Platform', label: 'CORE — Core Platform (Mock)' },
  { key: 'ENG', name: 'Engineering Ops', label: 'ENG — Engineering Ops (Mock)' },
  { key: 'DES', name: 'Design Systems', label: 'DES — Design Systems (Mock)' },
];

export const INITIAL_MOCK_RECENT_ANALYSES: RecentAnalysis[] = [
  {
    id: 'sprint-24-standup',
    title: 'Sprint 24 Standup',
    projectKey: 'CORE',
    projectName: 'Core Platform',
    date: 'Today, Oct 24',
    time: '09:30 AM',
    transcriptLengthDesc: '14m transcript',
    status: 'ready',
    statusLabel: 'Ready for Review',
    proposalsCount: 4,
    warningsCount: 1,
    warningNote: '4 proposals • 1 warning (ambiguous owner)',
    reviewRoute: '/analysis/sprint-24-standup/review',
  },
  {
    id: 'api-integration-planning',
    title: 'API Integration Planning',
    projectKey: 'API',
    projectName: 'API Integration',
    date: 'Yesterday, Oct 23',
    time: '02:15 PM',
    transcriptLengthDesc: '38m transcript',
    status: 'processing',
    statusLabel: 'Processing (64%)',
    processingPercent: 64,
    processingNote: 'Extracting action items & dependency graph...',
  },
  {
    id: 'frontend-review-meeting',
    title: 'Frontend Review Meeting',
    projectKey: 'WEB',
    projectName: 'Web Experience',
    date: 'Oct 22, 2024',
    time: '11:00 AM',
    transcriptLengthDesc: '22m notes',
    status: 'applied',
    statusLabel: 'Applied',
    syncedCount: 6,
    totalCount: 6,
    resultsRoute: '/analysis/frontend-review-meeting/results',
  },
  {
    id: 'auth-rate-limiter-arch',
    title: 'Auth Rate-Limiter Architecture',
    projectKey: 'INFRA',
    projectName: 'Infrastructure',
    date: 'Oct 20, 2024',
    time: '04:00 PM',
    transcriptLengthDesc: '45m transcript',
    status: 'failed',
    statusLabel: 'Analysis Failed',
    failureReason: 'Formatting syntax corrupted • 0 issues parsed',
  },
];

const INITIAL_ANALYSIS_DETAILS: Record<string, AnalysisDetail> = {
  'sprint-24-standup': {
    id: 'sprint-24-standup',
    title: 'Sprint 24 Standup',
    date: 'Today, Oct 24',
    projectKey: 'CORE',
    projectName: 'Core Platform',
    status: 'ready',
    statusLabel: 'Ready for Review',
    fallbackUsed: false,
    actions: [],
    droppedActions: [],
  },
};

const INITIAL_EXECUTION_RESULTS: Record<string, ExecutionResult> = {
  'frontend-review-meeting': {
    analysisId: 'frontend-review-meeting',
    meetingTitle: 'Frontend Review Meeting',
    meetingDate: 'Oct 22, 2024',
    projectKey: 'WEB',
    projectName: 'Web Experience',
    overallStatus: 'partial_success',
    overallStatusLabel: 'Partial Success (3 of 4)',
    successfulCount: 3,
    failedCount: 1,
    totalExecuted: 4,
    executedAt: 'Oct 22, 2024, 11:18 AM',
    outcomes: [
      {
        actionId: 'fr-1',
        actionType: 'transition_issue',
        summary: 'Dark theme review screen tokens',
        outcome: 'success',
        jiraIssueKey: 'WEB-208 (Mock)',
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: 'Mock read-back confirmed status transitioned from In Progress to In Review.',
        detailText: 'In Progress → In Review',
      },
      {
        actionId: 'fr-2',
        actionType: 'create_issue',
        summary: 'Audit keyboard focus states across shell',
        outcome: 'success',
        jiraIssueKey: 'WEB-214 (Mock)',
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: 'Mock read-back confirmed new Task created and assigned to Nishi Kasat.',
        detailText: 'New Task • Assignee: Nishi Kasat',
      },
      {
        actionId: 'fr-3',
        actionType: 'update_issue',
        summary: 'Build the review screen',
        outcome: 'success',
        jiraIssueKey: 'WEB-156 (Mock)',
        verificationStatus: 'Verified (Mock Read-Back)',
        verificationDetail: 'Mock read-back confirmed assignee updated to Nishi Kasat.',
        detailText: 'Assignee: Unassigned → Nishi Kasat',
      },
      {
        actionId: 'fr-4',
        actionType: 'flag_blocker',
        summary: 'Finalize AI layer response format',
        outcome: 'failed',
        jiraIssueKey: 'WEB-158 (Mock)',
        verificationStatus: 'Not Applied',
        verificationDetail: 'Issue WEB-158 remains unchanged in its prior state.',
        failureReason:
          'Mock execution rejected: The current mock role lacks permission to flag impediments on WEB-158.',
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

class MockAnalysisService {
  private items: RecentAnalysis[] = [...INITIAL_MOCK_RECENT_ANALYSES];
  private details: Record<string, AnalysisDetail> = { ...INITIAL_ANALYSIS_DETAILS };
  private results: Record<string, ExecutionResult> = { ...INITIAL_EXECUTION_RESULTS };

  async getRecentAnalyses(variant: MockViewVariant = 'default'): Promise<RecentAnalysis[]> {
    if (variant === 'loading') {
      return new Promise(() => {
        // Keeps pending indefinitely for UI inspection of loading state
      });
    }

    if (variant === 'error') {
      await new Promise((resolve) => setTimeout(resolve, 300));
      throw new Error('Mock Service Error: Unable to fetch recent analyses from mock store.');
    }

    if (variant === 'empty') {
      await new Promise((resolve) => setTimeout(resolve, 200));
      return [];
    }

    // Default variant
    await new Promise((resolve) => setTimeout(resolve, 150));
    return [...this.items];
  }

  async getAnalysisById(id: string): Promise<AnalysisDetail | null> {
    await new Promise((resolve) => setTimeout(resolve, 120));
    const detail = this.details[id];
    return detail ? { ...detail } : null;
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

    await new Promise((resolve) => setTimeout(resolve, 1200));

    if (simulateFailure) {
      throw new Error(
        'Simulated Pipeline Failure: AST structural validation rejected unverified ticket keys. Please review transcript syntax and retry.',
      );
    }

    const slug =
      data.meetingTitle
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/(^-|-$)/g, '') || `analysis-${Date.now()}`;

    const newEntry: RecentAnalysis = {
      id: slug,
      title: data.meetingTitle.trim(),
      projectKey: data.jiraProject,
      projectName: MOCK_JIRA_PROJECTS.find((p) => p.key === data.jiraProject)?.name ?? data.jiraProject,
      date: 'Just now',
      time: 'Just now',
      transcriptLengthDesc: `${Math.round(trimmedNotes.length / 5)} words`,
      status: 'ready',
      statusLabel: 'Ready for Review',
      proposalsCount: 3,
      warningsCount: 0,
      warningNote: '3 proposals extracted',
      reviewRoute: `/analysis/${slug}/review`,
    };

    this.items = [newEntry, ...this.items];

    return {
      id: slug,
      meetingTitle: data.meetingTitle.trim(),
      jiraProject: data.jiraProject,
      createdAt: new Date().toISOString(),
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
