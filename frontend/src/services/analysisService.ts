import { env } from '../config/env';
import { mockAnalysisService } from './mockAnalysisService';
import { realAnalysisService } from './realAnalysisService';

export type AnalysisService = typeof realAnalysisService | typeof mockAnalysisService;

/**
 * Active service implementation.
 * Uses mock service ONLY when explicitly configured in development (VITE_USE_MOCK_API=true).
 * Production builds always use realAnalysisService.
 */
export const analysisService: AnalysisService = env.useMockApi
  ? mockAnalysisService
  : realAnalysisService;

export { ACTION_TYPE_LABELS, MEETING_TYPE_LABELS, MEETING_TYPE_OPTIONS, TARGET_STATUS_OPTIONS, formatTeamsMinutesMessage } from './apiMapping';
