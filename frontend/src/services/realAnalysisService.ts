import { apiRequest, ApiClientError, BackendEndpointUnavailableError } from './apiClient';
import {
  buildExecutionResultFromApply,
  buildExecutionResultFromDetail,
  mapActionEditRequest,
  mapApiHistoryItem,
  mapApiMeetingDetail,
  mapMeetingCreateRequest,
  mapWisprNoteDetail,
  mapWisprNoteSummary,
  mapWisprStatus,
  TARGET_STATUS_OPTIONS,
} from './apiMapping';
import type {
  AnalysisDetail,
  AnalysisFormData,
  AnalysisSubmissionResult,
  ApiActionOutcomeResponse,
  ApiApplyResponse,
  ApiIntegrationsResponse,
  ApiMeetingAcceptedResponse,
  ApiMeetingDetailResponse,
  ApiMeetingHistoryItem,
  ApiProjectTeamsDefault,
  ApiTeamsChannel,
  ApiTeamsChannelItem,
  ApiTeamsPostRecord,
  ApiTeamsTeam,
  ApiWisprConnectionStatus,
  ApiWisprConnectResponse,
  ApiWisprDisconnectResponse,
  ApiWisprNoteDetailResponse,
  ApiWisprNotesResponse,
  ExecutionResult,
  IntegrationConnectionStatus,
  IntegrationsOverview,
  JiraIssueOption,
  JiraProjectOption,
  MockExecutionMode,
  ProjectRosterMember,
  ProjectTeamsDefault,
  RecentAnalysis,
  ShellConnectionStatus,
  TargetStatus,
  TeamsChannel,
  TeamsChannelTestResult,
  TeamsPostInfo,
  TeamsTeam,
  TeamsWebhookChannel,
  WisprNoteDetail,
  WisprNotesListResult,
} from '../types/analysis';

class RealAnalysisService {
  public readonly isMockMode = false;

  async getHealth(): Promise<{ healthy: boolean }> {
    try {
      const res = await apiRequest<{ status: string }>('/health', { timeoutMs: 5000 });
      return { healthy: res?.status === 'healthy' };
    } catch {
      return { healthy: false };
    }
  }

  async getProjects(): Promise<JiraProjectOption[]> {
    const keys = await apiRequest<string[]>('/api/v1/projects');
    return keys.map((key) => ({
      key,
      name: key,
      label: key,
    }));
  }

  async getRecentAnalyses(): Promise<RecentAnalysis[]> {
    const items = await apiRequest<ApiMeetingHistoryItem[]>('/api/v1/meetings');
    return items.map(mapApiHistoryItem);
  }

  async getAnalysisHistory(): Promise<RecentAnalysis[]> {
    return this.getRecentAnalyses();
  }

  async getAnalysisById(id: string): Promise<AnalysisDetail | null> {
    try {
      const dto = await apiRequest<ApiMeetingDetailResponse>(`/api/v1/meetings/${encodeURIComponent(id)}`);
      return mapApiMeetingDetail(dto);
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 404) {
        return null;
      }
      throw err;
    }
  }

  async submitAnalysis(data: AnalysisFormData): Promise<AnalysisSubmissionResult> {
    const payload = mapMeetingCreateRequest(data);
    const res = await apiRequest<ApiMeetingAcceptedResponse>('/api/v1/meetings', {
      method: 'POST',
      body: payload,
      timeoutMs: 30000,
    });
    return {
      id: res.meeting_id,
      meetingTitle: data.meetingTitle.trim(),
      jiraProject: payload.project_key,
      status: res.status,
      createdAt: new Date().toISOString(),
    };
  }

  async retryAnalysis(id: string): Promise<RecentAnalysis> {
    const res = await apiRequest<ApiMeetingAcceptedResponse>(
      `/api/v1/meetings/${encodeURIComponent(id)}/retry`,
      { method: 'POST' },
    );
    const detail = await this.getAnalysisById(res.meeting_id).catch(() => null);
    return {
      id: res.meeting_id,
      title: detail?.title ?? `Meeting ${res.meeting_id}`,
      meetingType: detail?.meetingType ?? 'other',
      source: detail?.source ?? 'manual',
      sourceNoteId: detail?.sourceNoteId ?? null,
      projectKey: detail?.projectKey ?? 'TEST',
      projectName: detail?.projectName ?? 'TEST',
      date: detail?.date ?? new Date().toISOString().slice(0, 10),
      time: '',
      transcriptLengthDesc: 'Retrying',
      status: res.status,
      statusLabel: 'Processing',
    };
  }

  async setActionReviewState(
    analysisId: string,
    actionId: string,
    state: 'approved' | 'rejected',
  ): Promise<AnalysisDetail> {
    const endpoint = state === 'approved' ? 'approve' : 'reject';
    await apiRequest<ApiActionOutcomeResponse>(
      `/api/v1/actions/${encodeURIComponent(actionId)}/${endpoint}`,
      { method: 'POST' },
    );
    const updated = await this.getAnalysisById(analysisId);
    if (!updated) {
      throw new ApiClientError({
        status: 404,
        code: 'NOT_FOUND',
        message: 'Meeting not found after updating action state.',
      });
    }
    return updated;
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
    const current = await this.getAnalysisById(analysisId);
    const targetAction = current?.actions.find((a) => a.id === actionId);
    if (!targetAction) {
      throw new ApiClientError({
        status: 404,
        code: 'NOT_FOUND',
        message: 'Action not found or cannot be edited in its current state.',
      });
    }

    const body = mapActionEditRequest(targetAction.actionType, updates);
    await apiRequest<ApiActionOutcomeResponse>(`/api/v1/actions/${encodeURIComponent(actionId)}`, {
      method: 'PATCH',
      body,
    });

    const updated = await this.getAnalysisById(analysisId);
    if (!updated) {
      throw new ApiClientError({
        status: 404,
        code: 'NOT_FOUND',
        message: 'Meeting not found after editing action.',
      });
    }
    return updated;
  }

  async applyApprovedActions(
    analysisId: string,
    mockMode?: MockExecutionMode,
  ): Promise<ExecutionResult> {
    void mockMode;
    const applyRes = await apiRequest<ApiApplyResponse>(
      `/api/v1/meetings/${encodeURIComponent(analysisId)}/apply`,
      {
        method: 'POST',
        timeoutMs: 120000,
      },
    );
    const detail = await this.getAnalysisById(analysisId).catch(() => null);
    return buildExecutionResultFromApply(applyRes, detail);
  }

  async getExecutionResult(analysisId: string): Promise<ExecutionResult | null> {
    try {
      const dto = await apiRequest<ApiMeetingDetailResponse>(
        `/api/v1/meetings/${encodeURIComponent(analysisId)}`,
      );
      const detail = mapApiMeetingDetail(dto);
      const hasResults = (dto.results ?? []).length > 0;
      const allRejectedOrEmpty =
        detail.status === 'ready' &&
        (detail.actions.length === 0 || detail.actions.every((a) => a.reviewState === 'rejected'));

      if (!hasResults && detail.status !== 'applied' && !allRejectedOrEmpty && !detail.teamsPost) {
        return null;
      }
      return buildExecutionResultFromDetail(detail, dto.results ?? []);
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 404) {
        return null;
      }
      throw err;
    }
  }

  async getProjectRoster(projectKey?: string): Promise<ProjectRosterMember[]> {
    const cleanKey = (projectKey || 'TEST').trim().toUpperCase();
    const names = await apiRequest<string[]>(
      `/api/v1/projects/${encodeURIComponent(cleanKey)}/roster`,
    );
    return names.map((name) => {
      const parts = name.trim().split(/\s+/);
      const initials =
        parts.length >= 2
          ? `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
          : name.slice(0, 2).toUpperCase();
      return {
        id: name,
        name,
        role: 'Team Member',
        initials,
      };
    });
  }

  async getEligibleIssues(projectKey?: string, meetingId?: string): Promise<JiraIssueOption[]> {
    void projectKey;
    if (!meetingId) {
      return [];
    }
    const items = await apiRequest<
      Array<{ key: string; summary: string; status: string; assignee: string | null }>
    >(`/api/v1/meetings/${encodeURIComponent(meetingId)}/tickets`);
    return items.map((t) => ({
      key: t.key,
      summary: t.summary,
      currentStatus: (t.status as TargetStatus) || 'To Do',
      currentAssignee: t.assignee ?? 'Unassigned',
    }));
  }

  getPermittedTransitions(): TargetStatus[] {
    return TARGET_STATUS_OPTIONS;
  }

  // ============================================================================
  // Wispr Flow Integration (Implemented in backend/routes/wispr.py)
  // ============================================================================

  async getWisprStatus(): Promise<IntegrationConnectionStatus> {
    const dto = await apiRequest<ApiWisprConnectionStatus>('/api/v1/wispr/status');
    return mapWisprStatus(dto);
  }

  async connectWispr(redirectUri?: string): Promise<{ authorizationUrl: string; state: string }> {
    const query = redirectUri ? `?redirect_uri=${encodeURIComponent(redirectUri)}` : '';
    const dto = await apiRequest<ApiWisprConnectResponse>(`/api/v1/wispr/connect${query}`, {
      method: 'POST',
    });
    return {
      authorizationUrl: dto.authorization_url,
      state: dto.state,
    };
  }

  async disconnectWispr(): Promise<{ disconnected: boolean; message: string }> {
    return apiRequest<ApiWisprDisconnectResponse>('/api/v1/wispr/disconnect', {
      method: 'POST',
    });
  }

  async listWisprNotes(signal?: AbortSignal): Promise<WisprNotesListResult> {
    const dto = await apiRequest<ApiWisprNotesResponse>('/api/v1/wispr/notes', { signal });
    return {
      connected: dto.connected,
      notes: (dto.notes ?? []).map(mapWisprNoteSummary),
      emptyHint: dto.empty_hint,
    };
  }

  async getWisprNote(noteId: string, signal?: AbortSignal): Promise<WisprNoteDetail> {
    const dto = await apiRequest<ApiWisprNoteDetailResponse>(
      `/api/v1/wispr/notes/${encodeURIComponent(noteId)}`,
      { signal },
    );
    return mapWisprNoteDetail(dto);
  }

  // ============================================================================
  // Microsoft Teams & Integrations Overview
  // ============================================================================

  async getIntegrationsOverview(): Promise<IntegrationsOverview> {
    try {
      const dto = await apiRequest<ApiIntegrationsResponse>('/api/v1/integrations');
      return {
        wisprFlow: mapWisprStatus(dto.wispr_flow),
        microsoftTeams: {
          connected: dto.microsoft_teams.connected,
          connectedAccount: dto.microsoft_teams.connected_account,
          expiresAt: dto.microsoft_teams.expires_at,
          needsReauth: dto.microsoft_teams.needs_reauth,
          message: dto.microsoft_teams.message,
          available: true,
          channelsCount: dto.microsoft_teams.channels_count ?? dto.teams_channels_count ?? undefined,
        },
        jira: dto.jira
          ? {
              connected: dto.jira.connected,
              connectedAccount: dto.jira.connected_account ?? null,
              expiresAt: null,
              needsReauth: false,
              message: dto.jira.message ?? null,
              available: true,
            }
          : undefined,
        teamsChannelsCount: dto.teams_channels_count ?? dto.microsoft_teams.channels_count ?? 0,
        projectTeamsDefaults: (dto.project_teams_defaults ?? []).map((d) => ({
          projectKey: d.project_key,
          teamId: d.team_id,
          teamName: d.team_name ?? undefined,
          channelId: d.channel_id,
          channelName: d.channel_name ?? undefined,
        })),
      };
    } catch (err) {
      if (err instanceof ApiClientError && (err.status === 404 || err.status === 405)) {
        // Fallback to /api/v1/wispr/status for Wispr Flow; mark Teams as unavailable/backend-blocked.
        let wispr: IntegrationConnectionStatus;
        try {
          wispr = await this.getWisprStatus();
        } catch {
          wispr = {
            connected: false,
            connectedAccount: null,
            expiresAt: null,
            needsReauth: false,
            message: 'Unable to reach Wispr Flow status endpoint.',
            available: false,
          };
        }

        return {
          wisprFlow: wispr,
          microsoftTeams: {
            connected: false,
            connectedAccount: null,
            expiresAt: null,
            needsReauth: false,
            message: 'Microsoft Teams backend routes (/api/v1/integrations, /api/v1/teams/*) are not implemented yet.',
            available: false,
          },
          projectTeamsDefaults: [],
        };
      }
      throw err;
    }
  }

  async getTeamsStatus(): Promise<IntegrationConnectionStatus> {
    const overview = await this.getIntegrationsOverview();
    return overview.microsoftTeams;
  }

  async listTeamsWebhookChannels(signal?: AbortSignal): Promise<TeamsWebhookChannel[]> {
    const items = await apiRequest<ApiTeamsChannelItem[]>('/api/v1/teams/channels', { signal });
    return items.map((c) => ({
      channelId: c.channel_id,
      teamId: c.team_id,
      teamName: c.team_name,
      channelName: c.channel_name,
      addedBy: c.added_by ?? null,
      addedAt: c.added_at,
    }));
  }

  async addTeamsWebhookChannel(
    teamName: string,
    channelName: string,
    webhookUrl: string,
  ): Promise<TeamsWebhookChannel> {
    const c = await apiRequest<ApiTeamsChannelItem>('/api/v1/teams/channels', {
      method: 'POST',
      body: {
        team_name: teamName.trim(),
        channel_name: channelName.trim(),
        webhook_url: webhookUrl.trim(),
      },
    });
    return {
      channelId: c.channel_id,
      teamId: c.team_id,
      teamName: c.team_name,
      channelName: c.channel_name,
      addedBy: c.added_by ?? null,
      addedAt: c.added_at,
    };
  }

  async deleteTeamsWebhookChannel(channelId: string): Promise<{ deleted: boolean; channel_id: string; message: string }> {
    return apiRequest<{ deleted: boolean; channel_id: string; message: string }>(
      `/api/v1/teams/channels/${encodeURIComponent(channelId)}`,
      { method: 'DELETE' },
    );
  }

  /** Sends a small [TEST] card to a saved channel (PM-150). Keeps no post record. */
  async testTeamsWebhookChannel(channelId: string): Promise<TeamsChannelTestResult> {
    const dto = await apiRequest<{ ok: boolean; channel_id: string; message_id?: string | null }>(
      `/api/v1/teams/channels/${encodeURIComponent(channelId)}/test`,
      { method: 'POST', timeoutMs: 30000 },
    );
    return { ok: dto.ok, channelId: dto.channel_id, messageId: dto.message_id ?? undefined };
  }

  /** Exact text of the card the backend would post, or null if the route is unavailable. */
  async getTeamsPreview(meetingId: string, signal?: AbortSignal): Promise<string | null> {
    try {
      const dto = await apiRequest<{ text: string }>(
        `/api/v1/meetings/${encodeURIComponent(meetingId)}/teams-preview`,
        { signal },
      );
      return dto.text;
    } catch {
      return null;
    }
  }

  async listTeamsTeams(signal?: AbortSignal): Promise<TeamsTeam[]> {
    try {
      const items = await apiRequest<ApiTeamsTeam[]>('/api/v1/teams/teams', { signal });
      return items.map((t) => ({ id: t.id, displayName: t.display_name }));
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 404) {
        throw new BackendEndpointUnavailableError('Microsoft Teams list', 'GET /api/v1/teams/teams');
      }
      throw err;
    }
  }

  async listTeamsChannels(teamId: string, signal?: AbortSignal): Promise<TeamsChannel[]> {
    try {
      const items = await apiRequest<ApiTeamsChannel[]>(
        `/api/v1/teams/${encodeURIComponent(teamId)}/channels`,
        { signal },
      );
      return items.map((c) => ({ id: c.id, displayName: c.display_name }));
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 404) {
        throw new BackendEndpointUnavailableError(
          'Microsoft Teams channels',
          'GET /api/v1/teams/{team_id}/channels',
        );
      }
      throw err;
    }
  }

  async getProjectTeamsDefault(projectKey: string): Promise<ProjectTeamsDefault | null> {
    const overview = await this.getIntegrationsOverview();
    return overview.projectTeamsDefaults.find((d) => d.projectKey === projectKey.toUpperCase()) ?? null;
  }

  async saveProjectTeamsDefault(
    projectKey: string,
    teamId: string,
    channelId: string,
    teamName?: string,
    channelName?: string,
  ): Promise<ProjectTeamsDefault> {
    try {
      const dto = await apiRequest<ApiProjectTeamsDefault>(
        `/api/v1/projects/${encodeURIComponent(projectKey.toUpperCase())}/teams-channel`,
        {
          method: 'PUT',
          body: {
            team_id: teamId,
            channel_id: channelId,
            team_name: teamName,
            channel_name: channelName,
          },
        },
      );
      return {
        projectKey: dto.project_key,
        teamId: dto.team_id,
        teamName: dto.team_name ?? teamName,
        channelId: dto.channel_id,
        channelName: dto.channel_name ?? channelName,
      };
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 404) {
        throw new BackendEndpointUnavailableError(
          'Saving project default Teams channel',
          'PUT /api/v1/projects/{key}/teams-channel',
        );
      }
      throw err;
    }
  }

  async postMeetingToTeams(
    meetingId: string,
    teamId: string,
    channelId: string,
    confirmRetry = false,
  ): Promise<TeamsPostInfo> {
    try {
      const dto = await apiRequest<ApiTeamsPostRecord>(
        `/api/v1/meetings/${encodeURIComponent(meetingId)}/teams-post`,
        {
          method: 'POST',
          body: { team_id: teamId, channel_id: channelId, confirm_retry: confirmRetry },
          timeoutMs: 30000,
        },
      );
      return {
        id: dto.id ?? undefined,
        meetingId: dto.meeting_id,
        teamId: dto.team_id,
        channelId: dto.channel_id,
        teamName: dto.team_name ?? undefined,
        channelName: dto.channel_name ?? undefined,
        messageId: dto.message_id ?? undefined,
        webUrl: dto.web_url ?? undefined,
        postedBy: dto.posted_by ?? undefined,
        postedAt: dto.posted_at ?? undefined,
        status: dto.status ?? 'sent',
        safeErrorCode: dto.safe_error_code ?? undefined,
        alreadyPosted: dto.already_posted ?? false,
      };
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 404) {
        throw new BackendEndpointUnavailableError(
          'Posting minutes to Microsoft Teams',
          'POST /api/v1/meetings/{id}/teams-post',
        );
      }
      throw err;
    }
  }

  async getShellConnectionStatus(): Promise<ShellConnectionStatus> {
    const [health, overview] = await Promise.all([
      this.getHealth(),
      this.getIntegrationsOverview().catch(() => null),
    ]);

    const wispr = overview?.wisprFlow;
    const teams = overview?.microsoftTeams;
    const jira = overview?.jira;

    return {
      mode: 'real',
      apiHealthy: health.healthy,
      jiraStatus: !health.healthy
        ? 'unknown'
        : jira?.available
          ? jira.connected
            ? 'connected'
            : 'disconnected'
          : 'unknown',
      jiraLabel: !health.healthy
        ? 'API unreachable'
        : jira?.available
          ? jira.connected
            ? jira.connectedAccount === 'mock'
              ? 'Jira (Mock mode)'
              : 'Jira configured'
            : 'Jira unconfigured'
          : 'API healthy (Jira unverified)',
      wisprStatus: !wispr?.available
        ? 'unknown'
        : wispr.needsReauth
          ? 'expired'
          : wispr.connected
            ? 'connected'
            : 'disconnected',
      wisprLabel: !wispr?.available
        ? 'Unavailable'
        : wispr.needsReauth
          ? 'Sign-in expired'
          : wispr.connected
            ? wispr.connectedAccount || 'Connected'
            : 'Not connected',
      teamsStatus: !teams?.available
        ? 'unknown'
        : teams.connected
          ? 'connected'
          : 'disconnected',
      teamsLabel: !teams?.available
        ? 'Unavailable'
        : teams.connected
          ? teams.connectedAccount || 'Channels saved'
          : 'No channels saved',
    };
  }
}

export const realAnalysisService = new RealAnalysisService();
