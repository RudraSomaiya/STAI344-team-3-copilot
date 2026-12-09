import React, { useEffect, useState } from 'react';
import { AlertCircle, ChevronDown, Loader2, RefreshCw } from 'lucide-react';
import { analysisService } from '../services/analysisService';
import type { TeamsChannel, TeamsTeam } from '../types/analysis';

interface TeamsChannelSelectorProps {
  selectedTeamId: string;
  selectedChannelId: string;
  defaultTeamId?: string;
  defaultChannelId?: string;
  disabled?: boolean;
  onChange: (selection: {
    teamId: string;
    teamName: string;
    channelId: string;
    channelName: string;
  }) => void;
}

export const TeamsChannelSelector: React.FC<TeamsChannelSelectorProps> = ({
  selectedTeamId,
  selectedChannelId,
  defaultTeamId,
  defaultChannelId,
  disabled = false,
  onChange,
}) => {
  const [teams, setTeams] = useState<TeamsTeam[]>([]);
  const [channels, setChannels] = useState<TeamsChannel[]>([]);
  const [teamsLoading, setTeamsLoading] = useState(true);
  const [channelsLoading, setChannelsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [defaultWarning, setDefaultWarning] = useState<string | null>(null);

  const loadTeams = async (signal?: AbortSignal) => {
    setTeamsLoading(true);
    setError(null);
    try {
      const list = await analysisService.listTeamsTeams(signal);
      if (signal?.aborted) return;
      setTeams(list);

      if (list.length === 0) {
        onChange({ teamId: '', teamName: '', channelId: '', channelName: '' });
        return;
      }

      const preferredTeam =
        list.find((t) => t.id === selectedTeamId) ||
        (defaultTeamId ? list.find((t) => t.id === defaultTeamId) : undefined) ||
        list[0];

      if (defaultTeamId && !list.some((t) => t.id === defaultTeamId)) {
        setDefaultWarning('Saved default team is no longer accessible. Please pick a team.');
      } else {
        setDefaultWarning(null);
      }

      if (preferredTeam && preferredTeam.id !== selectedTeamId) {
        onChange({
          teamId: preferredTeam.id,
          teamName: preferredTeam.displayName,
          channelId: '',
          channelName: '',
        });
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Unable to load Microsoft Teams.');
    } finally {
      if (!signal?.aborted) setTeamsLoading(false);
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    Promise.resolve().then(() => {
      if (!controller.signal.aborted) {
        void loadTeams(controller.signal);
      }
    });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [defaultTeamId]);

  const loadChannels = async (teamId: string, signal?: AbortSignal) => {
    if (!teamId) {
      setChannels([]);
      return;
    }
    setChannelsLoading(true);
    setError(null);
    try {
      const list = await analysisService.listTeamsChannels(teamId, signal);
      if (signal?.aborted) return;
      setChannels(list);

      if (list.length === 0) {
        onChange({
          teamId,
          teamName: teams.find((t) => t.id === teamId)?.displayName ?? '',
          channelId: '',
          channelName: '',
        });
        return;
      }

      const preferredChannel =
        list.find((c) => c.id === selectedChannelId) ||
        (defaultChannelId && teamId === defaultTeamId
          ? list.find((c) => c.id === defaultChannelId)
          : undefined) ||
        list.find((c) => c.displayName.toLowerCase() === 'minutes of meeting') ||
        list[0];

      if (
        defaultChannelId &&
        teamId === defaultTeamId &&
        !list.some((c) => c.id === defaultChannelId)
      ) {
        setDefaultWarning('Saved default channel was deleted or is inaccessible. Please choose another channel.');
      }

      if (preferredChannel && preferredChannel.id !== selectedChannelId) {
        onChange({
          teamId,
          teamName: teams.find((t) => t.id === teamId)?.displayName ?? '',
          channelId: preferredChannel.id,
          channelName: preferredChannel.displayName,
        });
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Unable to load channels for this team.');
    } finally {
      if (!signal?.aborted) setChannelsLoading(false);
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    Promise.resolve().then(() => {
      if (controller.signal.aborted) return;
      if (!selectedTeamId) {
        setChannels([]);
        return;
      }
      void loadChannels(selectedTeamId, controller.signal);
    });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedTeamId, defaultChannelId]);

  return (
    <div className="flex flex-col gap-3">
      {error && (
        <div className="p-3 rounded-lg bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] font-body-sm flex items-start justify-between gap-2">
          <div className="flex items-start gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadTeams()}
            className="shrink-0 inline-flex items-center gap-1 font-label-sm underline cursor-pointer"
          >
            <RefreshCw className="w-3 h-3" />
            <span>Refresh</span>
          </button>
        </div>
      )}

      {defaultWarning && (
        <div className="p-2.5 rounded-lg bg-[var(--color-status-warning-bg)] border border-[var(--color-status-warning)]/30 text-[var(--color-status-warning-text)] font-body-sm">
          {defaultWarning}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {/* Team Dropdown */}
        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="teams-team-select"
            className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)] font-semibold"
          >
            Microsoft Team
          </label>
          <div className="relative flex items-center">
            <select
              id="teams-team-select"
              disabled={disabled || teamsLoading || teams.length === 0}
              value={selectedTeamId}
              onChange={(e) => {
                const nextTeamId = e.target.value;
                const nextTeamName = teams.find((t) => t.id === nextTeamId)?.displayName ?? '';
                onChange({
                  teamId: nextTeamId,
                  teamName: nextTeamName,
                  channelId: '',
                  channelName: '',
                });
              }}
              className="w-full h-10 pl-3 pr-9 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-body-md appearance-none focus:outline-none focus:border-[var(--color-brand-plum)] disabled:opacity-60 cursor-pointer"
            >
              {teamsLoading ? (
                <option value="">Loading teams...</option>
              ) : teams.length === 0 ? (
                <option value="">No accessible teams</option>
              ) : (
                teams.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.displayName}
                  </option>
                ))
              )}
            </select>
            {teamsLoading ? (
              <Loader2 className="w-4 h-4 text-[var(--color-brand-plum)] animate-spin absolute right-3 pointer-events-none" />
            ) : (
              <ChevronDown className="w-4 h-4 text-[var(--color-text-secondary)] absolute right-3 pointer-events-none" />
            )}
          </div>
        </div>

        {/* Channel Dropdown */}
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <label
              htmlFor="teams-channel-select"
              className="font-label-sm text-label-sm uppercase tracking-wider text-[var(--color-text-secondary)] font-semibold"
            >
              Channel
            </label>
            {selectedTeamId && (
              <button
                type="button"
                disabled={channelsLoading || disabled}
                onClick={() => void loadChannels(selectedTeamId)}
                className="inline-flex items-center gap-1 text-[11px] font-mono-sm text-[var(--color-brand-plum)] hover:underline cursor-pointer disabled:opacity-50"
              >
                <RefreshCw className={`w-3 h-3 ${channelsLoading ? 'animate-spin' : ''}`} />
                <span>Refresh</span>
              </button>
            )}
          </div>
          <div className="relative flex items-center">
            <select
              id="teams-channel-select"
              disabled={disabled || channelsLoading || !selectedTeamId || channels.length === 0}
              value={selectedChannelId}
              onChange={(e) => {
                const nextChanId = e.target.value;
                const nextChanName = channels.find((c) => c.id === nextChanId)?.displayName ?? '';
                onChange({
                  teamId: selectedTeamId,
                  teamName: teams.find((t) => t.id === selectedTeamId)?.displayName ?? '',
                  channelId: nextChanId,
                  channelName: nextChanName,
                });
              }}
              className="w-full h-10 pl-3 pr-9 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-body-md appearance-none focus:outline-none focus:border-[var(--color-brand-plum)] disabled:opacity-60 cursor-pointer"
            >
              {channelsLoading ? (
                <option value="">Loading channels...</option>
              ) : !selectedTeamId ? (
                <option value="">Select a team first</option>
              ) : channels.length === 0 ? (
                <option value="">No accessible channels</option>
              ) : (
                channels.map((c) => (
                  <option key={c.id} value={c.id}>
                    #{c.displayName}
                  </option>
                ))
              )}
            </select>
            {channelsLoading ? (
              <Loader2 className="w-4 h-4 text-[var(--color-brand-plum)] animate-spin absolute right-3 pointer-events-none" />
            ) : (
              <ChevronDown className="w-4 h-4 text-[var(--color-text-secondary)] absolute right-3 pointer-events-none" />
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
