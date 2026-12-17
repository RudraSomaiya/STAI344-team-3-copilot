import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  ChevronDown,
  ExternalLink,
  Info,
  Loader2,
  MessageSquare,
  Mic,
  Moon,
  Plus,
  RefreshCw,
  Save,
  Send,
  Sun,
  Trash2,
  Unlink,
} from 'lucide-react';
import { TeamsChannelSelector } from '../components/TeamsChannelSelector';
import { analysisService } from '../services/analysisService';
import { useTheme } from '../theme/useTheme';
import type {
  IntegrationsOverview,
  JiraProjectOption,
  ProjectTeamsDefault,
  TeamsWebhookChannel,
} from '../types/analysis';

export const SettingsPage: React.FC = () => {
  const { theme, setTheme } = useTheme();
  const isLight = theme === 'light';
  const isDark = theme === 'dark';

  // Integrations & Project Defaults state
  const [overview, setOverview] = useState<IntegrationsOverview | null>(null);
  const [integrationsLoading, setIntegrationsLoading] = useState(true);
  const [integrationsError, setIntegrationsError] = useState<string | null>(null);

  const [wisprBusy, setWisprBusy] = useState(false);
  const [wisprError, setWisprError] = useState<string | null>(null);

  // Teams Workflows Webhook Channels state
  const [webhookChannels, setWebhookChannels] = useState<TeamsWebhookChannel[]>([]);
  const [newTeamName, setNewTeamName] = useState('');
  const [newChannelName, setNewChannelName] = useState('');
  const [newWebhookUrl, setNewWebhookUrl] = useState('');
  const [addingChannel, setAddingChannel] = useState(false);
  const [deletingChannelId, setDeletingChannelId] = useState<string | null>(null);
  const [testingChannelId, setTestingChannelId] = useState<string | null>(null);
  const [testedChannelId, setTestedChannelId] = useState<string | null>(null);
  const [teamsError, setTeamsError] = useState<string | null>(null);
  const [channelReloadKey, setChannelReloadKey] = useState(0);

  // Project Default Teams Channel state
  const [projects, setProjects] = useState<JiraProjectOption[]>([]);
  const [selectedProject, setSelectedProject] = useState('');
  const [selectedTeamId, setSelectedTeamId] = useState('');
  const [selectedTeamName, setSelectedTeamName] = useState('');
  const [selectedChannelId, setSelectedChannelId] = useState('');
  const [selectedChannelName, setSelectedChannelName] = useState('');
  const [savingDefault, setSavingDefault] = useState(false);
  const [defaultSaveMessage, setDefaultSaveMessage] = useState<string | null>(null);
  const [defaultSaveError, setDefaultSaveError] = useState<string | null>(null);

  const loadIntegrations = useCallback(async () => {
    setIntegrationsLoading(true);
    setIntegrationsError(null);
    try {
      const [ov, projList, chans] = await Promise.all([
        analysisService.getIntegrationsOverview(),
        analysisService.getProjects().catch(() => [] as JiraProjectOption[]),
        analysisService.listTeamsWebhookChannels().catch(() => [] as TeamsWebhookChannel[]),
      ]);
      setOverview(ov);
      setProjects(projList);
      setWebhookChannels(chans);
      if (projList.length > 0) {
        setSelectedProject((prev) => prev || projList[0].key);
      }
    } catch (err) {
      setIntegrationsError(
        err instanceof Error ? err.message : 'Unable to load integration settings.',
      );
    } finally {
      setIntegrationsLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) void loadIntegrations();
    });
    return () => {
      cancelled = true;
    };
  }, [loadIntegrations]);

  const currentSavedDefault: ProjectTeamsDefault | undefined = overview?.projectTeamsDefaults.find(
    (d) => d.projectKey === selectedProject,
  );

  const handleSelectTheme = (
    target: 'light' | 'dark',
    e: React.MouseEvent<HTMLElement>,
  ) => {
    if (theme === target) return;
    const rect = e.currentTarget.getBoundingClientRect();
    setTheme(target, {
      x: rect.left + rect.width / 2,
      y: rect.top + rect.height / 2,
    });
  };

  const handleConnectWispr = async () => {
    setWisprBusy(true);
    setWisprError(null);
    try {
      const res = await analysisService.connectWispr();
      if (res.authorizationUrl && res.authorizationUrl.startsWith('http')) {
        window.open(res.authorizationUrl, '_blank', 'noopener,noreferrer');
      }
      await loadIntegrations();
    } catch (err) {
      setWisprError(err instanceof Error ? err.message : 'Failed to connect Wispr Flow.');
    } finally {
      setWisprBusy(false);
    }
  };

  const handleDisconnectWispr = async () => {
    setWisprBusy(true);
    setWisprError(null);
    try {
      await analysisService.disconnectWispr();
      await loadIntegrations();
    } catch (err) {
      setWisprError(err instanceof Error ? err.message : 'Failed to disconnect Wispr Flow.');
    } finally {
      setWisprBusy(false);
    }
  };

  const handleAddTeamsChannel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTeamName.trim() || !newChannelName.trim() || !newWebhookUrl.trim() || addingChannel) return;
    setAddingChannel(true);
    setTeamsError(null);
    try {
      await analysisService.addTeamsWebhookChannel(
        newTeamName,
        newChannelName,
        newWebhookUrl,
      );
      setNewTeamName('');
      setNewChannelName('');
      setNewWebhookUrl('');
      setChannelReloadKey((k) => k + 1);
      await loadIntegrations();
    } catch (err) {
      setTeamsError(err instanceof Error ? err.message : 'Failed to save Teams webhook channel.');
    } finally {
      setAddingChannel(false);
    }
  };

  const handleDeleteTeamsChannel = async (channelId: string) => {
    setDeletingChannelId(channelId);
    setTeamsError(null);
    try {
      await analysisService.deleteTeamsWebhookChannel(channelId);
      setChannelReloadKey((k) => k + 1);
      await loadIntegrations();
    } catch (err) {
      setTeamsError(err instanceof Error ? err.message : 'Failed to remove Teams channel.');
    } finally {
      setDeletingChannelId(null);
    }
  };

  // Sends a small [TEST] card so the user can check a saved webhook still works (PM-150).
  const handleTestTeamsChannel = async (channelId: string) => {
    if (testingChannelId) return;
    setTestingChannelId(channelId);
    setTestedChannelId(null);
    setTeamsError(null);
    try {
      await analysisService.testTeamsWebhookChannel(channelId);
      setTestedChannelId(channelId);
      window.setTimeout(() => setTestedChannelId((cur) => (cur === channelId ? null : cur)), 4000);
    } catch (err) {
      setTeamsError(err instanceof Error ? err.message : 'The test message could not be sent.');
    } finally {
      setTestingChannelId(null);
    }
  };

  const handleSaveDefaultChannel = async () => {
    if (!selectedProject || !selectedTeamId || !selectedChannelId || savingDefault) return;
    setSavingDefault(true);
    setDefaultSaveMessage(null);
    setDefaultSaveError(null);
    try {
      const saved = await analysisService.saveProjectTeamsDefault(
        selectedProject,
        selectedTeamId,
        selectedChannelId,
        selectedTeamName,
        selectedChannelName,
      );
      setDefaultSaveMessage(
        `Saved default for ${saved.projectKey}: ${saved.teamName ?? saved.teamId} → #${saved.channelName ?? saved.channelId}`,
      );
      await loadIntegrations();
    } catch (err) {
      setDefaultSaveError(
        err instanceof Error ? err.message : 'Failed to save default Teams channel.',
      );
    } finally {
      setSavingDefault(false);
    }
  };

  const wispr = overview?.wisprFlow;
  const teams = overview?.microsoftTeams;

  return (
    <div className="w-full max-w-[1200px] mx-auto py-8 flex flex-col gap-10">
      {/* Title Area */}
      <div className="flex flex-col gap-1">
        <h1 className="font-headline-lg text-headline-lg text-[var(--color-text-primary)] tracking-tight">
          Settings
        </h1>
        <p className="font-body-md text-body-md text-[var(--color-text-secondary)] max-w-xl">
          Manage interface appearance, connected integrations, and default Microsoft Teams channels per Jira project.
        </p>
      </div>

      {/* ===================================================================== */}
      {/* Section 1: Connections                                                */}
      {/* ===================================================================== */}
      <section className="flex flex-col gap-5" aria-labelledby="connections-heading">
        <div className="flex items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <span
              id="connections-heading"
              className="font-label-sm text-label-sm text-[var(--color-brand-plum)] uppercase tracking-widest font-semibold"
            >
              Connections
            </span>
            <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] max-w-2xl">
              Tokens are stored encrypted on the backend server and never kept in browser storage.
            </p>
          </div>
          <button
            type="button"
            disabled={integrationsLoading}
            onClick={() => void loadIntegrations()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-surface-container)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-sm hover:bg-[var(--color-hover)] cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${integrationsLoading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>

        {integrationsError && (
          <div className="p-4 rounded-xl bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] font-body-sm flex items-start gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{integrationsError}</span>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-stretch">
          {/* Wispr Flow Notetaker Card */}
          <div className="rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] p-6 shadow-xs flex flex-col justify-between gap-4">
            <div className="flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-lg bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] flex items-center justify-center border border-[var(--color-border-subtle)]">
                    <Mic className="w-4 h-4" />
                  </div>
                  <div>
                    <h2 className="font-title-md text-title-md text-[var(--color-text-primary)] font-semibold">
                      Wispr Flow Notetaker
                    </h2>
                    <span className="font-mono-sm text-xs text-[var(--color-text-secondary)]">
                      Read-only meeting import
                    </span>
                  </div>
                </div>

                {wispr && (
                  <span
                    className={`px-2.5 py-0.5 rounded-full font-mono-sm text-xs border ${
                      !wispr.available
                        ? 'bg-[var(--color-surface-container)] text-[var(--color-text-secondary)] border-[var(--color-border-subtle)]'
                        : wispr.needsReauth
                          ? 'bg-[var(--color-status-warning-bg)] text-[var(--color-status-warning-text)] border-[var(--color-status-warning)]/30'
                          : wispr.connected
                            ? 'bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] border-[var(--color-status-success)]/30'
                            : 'bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)] border-[var(--color-border-default)]'
                    }`}
                  >
                    {!wispr.available
                      ? 'Unavailable'
                      : wispr.needsReauth
                        ? 'Expired'
                        : wispr.connected
                          ? 'Connected'
                          : 'Disconnected'}
                  </span>
                )}
              </div>

              <p className="font-body-sm text-[var(--color-text-secondary)]">
                Make sure <strong>Notetaker</strong> and <strong>Cloud Sync</strong> are enabled in
                your Wispr Flow app so recent meeting summaries reach the MCP server.
              </p>

              {wispr?.connected && wispr.connectedAccount && (
                <div className="p-2.5 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] font-mono-sm text-xs text-[var(--color-text-primary)]">
                  Signed in as: <strong>{wispr.connectedAccount}</strong>
                </div>
              )}

              {wisprError && (
                <div className="p-2.5 rounded-lg bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] font-body-sm text-xs flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{wisprError}</span>
                </div>
              )}
            </div>

            <div className="pt-3 border-t border-[var(--color-border-subtle)] flex items-center justify-end gap-2">
              {wispr?.connected && !wispr.needsReauth ? (
                <button
                  type="button"
                  disabled={wisprBusy || integrationsLoading}
                  onClick={() => void handleDisconnectWispr()}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--color-card)] border border-[var(--color-status-error)]/40 text-[var(--color-status-error)] hover:bg-[var(--color-status-error-bg)] font-label-lg cursor-pointer disabled:opacity-50"
                >
                  {wisprBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Unlink className="w-4 h-4" />}
                  <span>{wisprBusy ? 'Disconnecting...' : 'Disconnect'}</span>
                </button>
              ) : (
                <button
                  type="button"
                  disabled={wisprBusy || integrationsLoading || (wispr !== undefined && !wispr.available)}
                  onClick={() => void handleConnectWispr()}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg font-semibold hover:brightness-105 cursor-pointer disabled:opacity-50"
                >
                  {wisprBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <ExternalLink className="w-4 h-4" />}
                  <span>{wisprBusy ? 'Connecting...' : wispr?.needsReauth ? 'Reconnect' : 'Connect'}</span>
                </button>
              )}
            </div>
          </div>

          {/* Teams Channels (Workflows Webhook) Card */}
          <div className="rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] p-6 shadow-xs flex flex-col justify-between gap-4">
            <div className="flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-lg bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] flex items-center justify-center border border-[var(--color-border-subtle)]">
                    <MessageSquare className="w-4 h-4" />
                  </div>
                  <div>
                    <h2 className="font-title-md text-title-md text-[var(--color-text-primary)] font-semibold">
                      Teams channels
                    </h2>
                    <span className="font-mono-sm text-xs text-[var(--color-text-secondary)]">
                      Microsoft Teams Workflows webhook
                    </span>
                  </div>
                </div>

                {teams && (
                  <span
                    className={`px-2.5 py-0.5 rounded-full font-mono-sm text-xs border ${
                      webhookChannels.length > 0
                        ? 'bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] border-[var(--color-status-success)]/30'
                        : 'bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)] border-[var(--color-border-default)]'
                    }`}
                  >
                    {webhookChannels.length > 0
                      ? `${webhookChannels.length} saved`
                      : 'No channels'}
                  </span>
                )}
              </div>

              <p className="font-body-sm text-[var(--color-text-secondary)]">
                Add a channel&apos;s Teams Workflows webhook URL (<strong>*.powerplatform.com</strong> or <strong>*.logic.azure.com</strong>). Webhook URLs are encrypted server-side.
              </p>

              {webhookChannels.length > 0 && (
                <div className="flex flex-col gap-2 max-h-40 overflow-y-auto">
                  {webhookChannels.map((ch) => (
                    <div
                      key={ch.channelId}
                      className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] text-xs"
                    >
                      <div className="min-w-0">
                        <span className="font-semibold text-[var(--color-text-primary)]">
                          {ch.teamName}
                        </span>
                        <span className="text-[var(--color-text-secondary)]"> → #{ch.channelName}</span>
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                      <button
                        type="button"
                        disabled={testingChannelId !== null}
                        onClick={() => void handleTestTeamsChannel(ch.channelId)}
                        aria-label={`Send a test message to ${ch.teamName} #${ch.channelName}`}
                        className="inline-flex items-center gap-1 px-2 py-1 rounded text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-surface-container)] cursor-pointer disabled:opacity-50"
                      >
                        {testingChannelId === ch.channelId ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        ) : testedChannelId === ch.channelId ? (
                          <Check className="w-3.5 h-3.5 text-[var(--color-status-success)]" />
                        ) : (
                          <Send className="w-3.5 h-3.5" />
                        )}
                        <span>{testedChannelId === ch.channelId ? 'Test sent' : 'Send test'}</span>
                      </button>
                      <button
                        type="button"
                        disabled={deletingChannelId === ch.channelId}
                        onClick={() => void handleDeleteTeamsChannel(ch.channelId)}
                        aria-label={`Remove ${ch.teamName} #${ch.channelName}`}
                        className="p-1 rounded text-[var(--color-text-secondary)] hover:text-[var(--color-status-error)] hover:bg-[var(--color-status-error-bg)] cursor-pointer disabled:opacity-50"
                      >
                        {deletingChannelId === ch.channelId ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        ) : (
                          <Trash2 className="w-3.5 h-3.5" />
                        )}
                      </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {teamsError && (
                <div className="p-2.5 rounded-lg bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] font-body-sm text-xs flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{teamsError}</span>
                </div>
              )}
            </div>

            <form
              onSubmit={(e) => void handleAddTeamsChannel(e)}
              className="pt-3 border-t border-[var(--color-border-subtle)] flex flex-col gap-2.5"
            >
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <input
                  type="text"
                  value={newTeamName}
                  onChange={(e) => setNewTeamName(e.target.value)}
                  placeholder="Team name (e.g. DARN)"
                  aria-label="Team name"
                  required
                  className="px-3 py-2 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] text-xs text-[var(--color-text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--color-primary-accent)]"
                />
                <input
                  type="text"
                  value={newChannelName}
                  onChange={(e) => setNewChannelName(e.target.value)}
                  placeholder="Channel (e.g. Minutes of Meetings)"
                  aria-label="Channel name"
                  required
                  className="px-3 py-2 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] text-xs text-[var(--color-text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--color-primary-accent)]"
                />
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="url"
                  value={newWebhookUrl}
                  onChange={(e) => setNewWebhookUrl(e.target.value)}
                  placeholder="https://...powerplatform.com/... or ...logic.azure.com/..."
                  aria-label="Teams Workflows webhook URL"
                  required
                  className="flex-1 px-3 py-2 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] text-xs text-[var(--color-text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--color-primary-accent)]"
                />
                <button
                  type="submit"
                  disabled={addingChannel}
                  className="shrink-0 inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-sm font-semibold hover:brightness-105 cursor-pointer disabled:opacity-50"
                >
                  {addingChannel ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Plus className="w-3.5 h-3.5" />}
                  <span>{addingChannel ? 'Saving...' : 'Add'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      </section>

      {/* ===================================================================== */}
      {/* Section 2: Default Teams Channel per Project                          */}
      {/* ===================================================================== */}
      <section className="flex flex-col gap-5" aria-labelledby="defaults-heading">
        <div className="flex flex-col gap-1">
          <span
            id="defaults-heading"
            className="font-label-sm text-label-sm text-[var(--color-brand-plum)] uppercase tracking-widest font-semibold"
          >
            Default Teams Channel Per Project
          </span>
          <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] max-w-2xl">
            Preselect a destination channel (such as Minutes of Meeting) when posting minutes for an
            allowlisted Jira project.
          </p>
        </div>

        <div className="rounded-xl bg-[var(--color-card)] border border-[var(--color-border-default)] p-6 shadow-xs flex flex-col gap-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end">
            <div className="flex flex-col gap-1.5">
              <label
                htmlFor="default-project-select"
                className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)] font-semibold"
              >
                Allowlisted Jira Project
              </label>
              <div className="relative flex items-center">
                <select
                  id="default-project-select"
                  disabled={projects.length === 0}
                  value={selectedProject}
                  onChange={(e) => {
                    setSelectedProject(e.target.value);
                    setDefaultSaveMessage(null);
                    setDefaultSaveError(null);
                  }}
                  className="w-full h-10 pl-3 pr-9 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-body-md appearance-none focus:outline-none focus:border-[var(--color-brand-plum)] cursor-pointer"
                >
                  {projects.length === 0 ? (
                    <option value="">No allowlisted projects</option>
                  ) : (
                    projects.map((p) => (
                      <option key={p.key} value={p.key}>
                        {p.label}
                      </option>
                    ))
                  )}
                </select>
                <ChevronDown className="w-4 h-4 text-[var(--color-text-secondary)] absolute right-3 pointer-events-none" />
              </div>
            </div>

            <div className="p-2.5 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] font-body-sm text-xs text-[var(--color-text-secondary)]">
              <span className="font-semibold text-[var(--color-text-primary)]">Saved default: </span>
              {currentSavedDefault
                ? `${currentSavedDefault.teamName ?? currentSavedDefault.teamId} → #${currentSavedDefault.channelName ?? currentSavedDefault.channelId}`
                : 'None configured for this project'}
            </div>
          </div>

          {webhookChannels.length === 0 ? (
            <div className="p-3.5 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] font-body-sm text-[var(--color-text-secondary)]">
              Add at least one Teams Workflows webhook channel above to configure a project default.
            </div>
          ) : (
            <TeamsChannelSelector
              key={channelReloadKey}
              selectedTeamId={selectedTeamId}
              selectedChannelId={selectedChannelId}
              defaultTeamId={currentSavedDefault?.teamId}
              defaultChannelId={currentSavedDefault?.channelId}
              disabled={savingDefault}
              onChange={(sel) => {
                setSelectedTeamId(sel.teamId);
                setSelectedTeamName(sel.teamName);
                setSelectedChannelId(sel.channelId);
                setSelectedChannelName(sel.channelName);
                setDefaultSaveMessage(null);
                setDefaultSaveError(null);
              }}
            />
          )}

          {defaultSaveMessage && (
            <div className="p-3 rounded-lg bg-[var(--color-status-success-bg)] text-[var(--color-status-success-text)] font-body-sm flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{defaultSaveMessage}</span>
            </div>
          )}

          {defaultSaveError && (
            <div className="p-3 rounded-lg bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] font-body-sm flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{defaultSaveError}</span>
            </div>
          )}

          <div className="flex justify-end">
            <button
              type="button"
              disabled={
                savingDefault ||
                !selectedProject ||
                !selectedTeamId ||
                !selectedChannelId ||
                !teams?.available ||
                !teams?.connected
              }
              onClick={() => void handleSaveDefaultChannel()}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg font-semibold hover:brightness-105 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
            >
              {savingDefault ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
              <span>{savingDefault ? 'Saving...' : 'Save Default Channel'}</span>
            </button>
          </div>
        </div>
      </section>

      {/* ===================================================================== */}
      {/* Section 3: Appearance (Alabaster Plum / Void Aubergine)               */}
      {/* ===================================================================== */}
      <div className="flex flex-col gap-5">
        <div className="flex flex-col gap-1">
          <span className="font-label-sm text-label-sm text-[var(--color-brand-plum)] uppercase tracking-widest font-semibold">
            Appearance
          </span>
          <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] max-w-2xl">
            Choose how Jira Copilot renders surfaces, contrast levels, and interactive elements across your workspace.
          </p>
        </div>

        {/* Theme Selector Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-stretch">
          {/* Card 1: Alabaster Plum (Light Theme) */}
          <div
            role="radio"
            aria-checked={isLight}
            tabIndex={0}
            onClick={(e) => handleSelectTheme('light', e)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                if (!isLight) {
                  const rect = e.currentTarget.getBoundingClientRect();
                  setTheme('light', {
                    x: rect.left + rect.width / 2,
                    y: rect.top + rect.height / 2,
                  });
                }
              }
            }}
            className={`group relative flex flex-col justify-between rounded-xl p-6 transition-all duration-200 cursor-pointer ${
              isLight
                ? 'bg-[var(--color-card)] border-2 border-[var(--color-primary-accent)] ring-2 ring-[var(--color-primary-accent)]/20 shadow-md'
                : 'bg-[var(--color-card)] border border-[var(--color-border-default)] hover:bg-[var(--color-hover)]/40 shadow-xs'
            }`}
          >
            <div className="flex flex-col gap-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]">
                    Alabaster Plum
                  </span>
                  {isLight ? (
                    <span className="font-mono-sm text-mono-sm px-2.5 py-0.5 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-semibold">
                      Active Theme
                    </span>
                  ) : (
                    <span className="font-mono-sm text-mono-sm px-2 py-0.5 rounded-full bg-[var(--color-surface-container)] text-[var(--color-text-secondary)] border border-[var(--color-border-subtle)]">
                      Light
                    </span>
                  )}
                </div>

                {isLight ? (
                  <div className="w-5 h-5 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] flex items-center justify-center shadow-xs">
                    <Check className="w-3.5 h-3.5" strokeWidth={2.5} aria-hidden="true" />
                  </div>
                ) : (
                  <div className="w-5 h-5 rounded-full border border-[var(--color-border-strong)] group-hover:border-[var(--color-brand-plum)] transition-colors" />
                )}
              </div>

              <div className="w-full h-36 rounded-lg bg-[#FFF7FC] p-3 flex gap-2.5 overflow-hidden shadow-inner border border-[#E8DCE8] select-none pointer-events-none">
                <div className="w-16 h-full rounded bg-[#FDEFFF] p-1.5 flex flex-col justify-between border-r border-[#E8DCE8]/60">
                  <div className="flex flex-col gap-1.5">
                    <div className="w-4 h-4 rounded bg-[#C5DE3D]" />
                    <div className="w-10 h-1.5 rounded-full bg-[#E7D4EC]" />
                    <div className="w-8 h-1.5 rounded-full bg-[#E7D4EC]" />
                    <div className="w-9 h-1.5 rounded-full bg-[#E7D4EC]" />
                  </div>
                  <div className="w-full h-2 rounded bg-[#EFDCF4]" />
                </div>
                <div className="flex-1 h-full flex flex-col gap-2">
                  <div className="w-full h-3 rounded bg-[#FFFFFF] flex items-center justify-between px-1.5 border border-[#E8DCE8]">
                    <div className="w-12 h-1 rounded-full bg-[#E7D4EC]" />
                    <div className="w-2 h-2 rounded-full bg-[#576500]" />
                  </div>
                  <div className="flex-1 flex flex-col gap-1.5">
                    <div className="w-full bg-[#FFFFFF] rounded p-1.5 flex flex-col gap-1 shadow-xs border border-[#E8DCE8]/60">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[8px] leading-tight text-[#201325] font-bold">
                          CORE-104
                        </span>
                        <div className="w-8 h-1.5 rounded-full bg-[#C5DE3D]" />
                      </div>
                      <div className="w-3/4 h-1 rounded-full bg-[#EFDCF4]" />
                    </div>
                    <div className="w-full bg-[#FFFFFF] rounded p-1.5 flex flex-col gap-1 shadow-xs border border-[#E8DCE8]/60">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[8px] leading-tight text-[#201325] font-bold">
                          CORE-105
                        </span>
                        <div className="w-6 h-1.5 rounded-full bg-[#EFDCF4]" />
                      </div>
                      <div className="w-1/2 h-1 rounded-full bg-[#EFDCF4]" />
                    </div>
                  </div>
                </div>
              </div>

              <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                Crisp alabaster surfaces with plum typography and high-clarity contrast for daytime sprint planning.
              </p>
            </div>

            <div className="pt-4 mt-4 flex items-center justify-between border-t border-[var(--color-border-subtle)]">
              <span className="font-label-sm text-label-sm text-[var(--color-text-secondary)]">
                Mode 01
              </span>
              {isLight ? (
                <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-semibold shadow-xs">
                  <Check className="w-4 h-4" aria-hidden="true" />
                  <span>Selected</span>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleSelectTheme('light', e);
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-surface-container)] hover:bg-[var(--color-hover)] text-[var(--color-text-primary)] font-label-lg text-label-lg font-medium transition-colors border border-[var(--color-border-default)] cursor-pointer"
                >
                  <Sun className="w-4 h-4 text-[var(--color-brand-plum)]" aria-hidden="true" />
                  <span>Switch to Alabaster Plum</span>
                </button>
              )}
            </div>
          </div>

          {/* Card 2: Void Aubergine (Dark Theme) */}
          <div
            role="radio"
            aria-checked={isDark}
            tabIndex={0}
            onClick={(e) => handleSelectTheme('dark', e)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                if (!isDark) {
                  const rect = e.currentTarget.getBoundingClientRect();
                  setTheme('dark', {
                    x: rect.left + rect.width / 2,
                    y: rect.top + rect.height / 2,
                  });
                }
              }
            }}
            className={`group relative flex flex-col justify-between rounded-xl p-6 transition-all duration-200 cursor-pointer ${
              isDark
                ? 'bg-[var(--color-card)] border-2 border-[var(--color-primary-accent)] ring-2 ring-[var(--color-primary-accent)]/20 shadow-md'
                : 'bg-[var(--color-card)] border border-[var(--color-border-default)] hover:bg-[var(--color-hover)]/40 shadow-xs'
            }`}
          >
            <div className="flex flex-col gap-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-headline-sm text-headline-sm text-[var(--color-text-primary)]">
                    Void Aubergine
                  </span>
                  {isDark ? (
                    <span className="font-mono-sm text-mono-sm px-2.5 py-0.5 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-semibold">
                      Active Theme
                    </span>
                  ) : (
                    <span className="font-mono-sm text-mono-sm px-2 py-0.5 rounded-full bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] border border-[var(--color-border-subtle)]">
                      Dark
                    </span>
                  )}
                </div>

                {isDark ? (
                  <div className="w-5 h-5 rounded-full bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] flex items-center justify-center shadow-xs">
                    <Check className="w-3.5 h-3.5" strokeWidth={2.5} aria-hidden="true" />
                  </div>
                ) : (
                  <div className="w-5 h-5 rounded-full border border-[var(--color-border-strong)] group-hover:border-[var(--color-brand-plum)] transition-colors" />
                )}
              </div>

              <div className="w-full h-36 rounded-lg bg-[#0E0712] p-3 flex gap-2.5 overflow-hidden shadow-inner border border-[#2C1D36] select-none pointer-events-none">
                <div className="w-16 h-full rounded bg-[#160D1E] p-1.5 flex flex-col justify-between border-r border-[#2C1D36]/60">
                  <div className="flex flex-col gap-1.5">
                    <div className="w-4 h-4 rounded bg-[#C5DE3D]" />
                    <div className="w-10 h-1.5 rounded-full bg-[#352344]" />
                    <div className="w-8 h-1.5 rounded-full bg-[#352344]" />
                    <div className="w-9 h-1.5 rounded-full bg-[#352344]" />
                  </div>
                  <div className="w-full h-2 rounded bg-[#2C1D36]" />
                </div>
                <div className="flex-1 h-full flex flex-col gap-2">
                  <div className="w-full h-3 rounded bg-[#1C1224] flex items-center justify-between px-1.5 border border-[#2C1D36]">
                    <div className="w-12 h-1 rounded-full bg-[#352344]" />
                    <div className="w-2 h-2 rounded-full bg-[#C5DE3D]" />
                  </div>
                  <div className="flex-1 flex flex-col gap-1.5">
                    <div className="w-full bg-[#1C1224] rounded p-1.5 flex flex-col gap-1 shadow-xs border border-[#2C1D36]">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[8px] leading-tight text-[#F6EDF8] font-bold">
                          CORE-412
                        </span>
                        <div className="w-8 h-1.5 rounded-full bg-[#C5DE3D]" />
                      </div>
                      <div className="w-3/4 h-1 rounded-full bg-[#352344]" />
                    </div>
                    <div className="w-full bg-[#1C1224] rounded p-1.5 flex flex-col gap-1 shadow-xs border border-[#2C1D36]">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[8px] leading-tight text-[#F6EDF8] font-bold">
                          CORE-413
                        </span>
                        <div className="w-6 h-1.5 rounded-full bg-[#352344]" />
                      </div>
                      <div className="w-1/2 h-1 rounded-full bg-[#352344]" />
                    </div>
                  </div>
                </div>
              </div>

              <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                Deep void tones engineered for low-light environments and extended review sessions.
              </p>
            </div>

            <div className="pt-4 mt-4 flex items-center justify-between border-t border-[var(--color-border-subtle)]">
              <span className="font-label-sm text-label-sm text-[var(--color-text-secondary)]">
                Mode 02
              </span>
              {isDark ? (
                <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-semibold shadow-xs">
                  <Check className="w-4 h-4" aria-hidden="true" />
                  <span>Selected</span>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleSelectTheme('dark', e);
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--color-surface-container)] hover:bg-[var(--color-hover)] text-[var(--color-text-primary)] font-label-lg text-label-lg font-medium transition-colors border border-[var(--color-border-default)] cursor-pointer"
                >
                  <Moon className="w-4 h-4 text-[var(--color-brand-plum)]" aria-hidden="true" />
                  <span>Switch to Void Aubergine</span>
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Quiet Reassurance Footer Note */}
      <div className="p-4 rounded-xl bg-[var(--color-surface-container)] border border-[var(--color-border-default)] flex items-start gap-3 max-w-3xl shadow-xs">
        <Info className="w-5 h-5 text-[var(--color-brand-plum)] mt-0.5 shrink-0" aria-hidden="true" />
        <div className="flex flex-col gap-0.5">
          <span className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold">
            Local Environment Persistence
          </span>
          <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
            Only theme preference is saved locally; meeting transcripts and integration tokens are never stored in browser storage.
          </p>
        </div>
      </div>
    </div>
  );
};
