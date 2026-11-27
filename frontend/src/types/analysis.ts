export type AnalysisStatus = 'ready' | 'processing' | 'applied' | 'failed';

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
