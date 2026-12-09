import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Calendar,
  ChevronDown,
  ExternalLink,
  FileText,
  Link2,
  Loader2,
  Mic,
  RefreshCw,
  Sparkles,
  UploadCloud,
  X,
} from 'lucide-react';
import {
  analysisService,
  MEETING_TYPE_OPTIONS,
} from '../services/analysisService';
import { SAMPLE_TRANSCRIPT } from '../services/mockAnalysisService';
import type {
  AnalysisFormData,
  IntegrationConnectionStatus,
  JiraProjectOption,
  MeetingType,
  WisprNoteSummary,
} from '../types/analysis';

const MAX_CHARS = 15000;
const POLL_INTERVAL_MS = 1500;
const MAX_POLL_WAIT_MS = 210000; // 3.5 minutes to accommodate cloud backup & 180s laptop fallback

type SourceTab = 'wispr_flow' | 'manual';

export const NewAnalysisPage: React.FC = () => {
  const navigate = useNavigate();

  // Form states
  const [sourceTab, setSourceTab] = useState<SourceTab>('manual');
  const [meetingTitle, setMeetingTitle] = useState('');
  const [meetingType, setMeetingType] = useState<MeetingType>('standup');
  const [meetingDate, setMeetingDate] = useState(() => new Date().toISOString().split('T')[0]);
  const [jiraProject, setJiraProject] = useState('');
  const [projects, setProjects] = useState<JiraProjectOption[]>([]);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const [projectsError, setProjectsError] = useState<string | null>(null);

  // Manual input states
  const [manualMode, setManualMode] = useState<'paste' | 'upload'>('paste');
  const [pastedText, setPastedText] = useState('');
  const [uploadedFile, setUploadedFile] = useState<{
    name: string;
    size: number;
    text: string;
  } | null>(null);

  // Wispr Flow states
  const [wisprStatus, setWisprStatus] = useState<IntegrationConnectionStatus | null>(null);
  const [wisprStatusLoading, setWisprStatusLoading] = useState(false);
  const [wisprConnecting, setWisprConnecting] = useState(false);
  const [wisprNotes, setWisprNotes] = useState<WisprNoteSummary[]>([]);
  const [wisprNotesLoading, setWisprNotesLoading] = useState(false);
  const [wisprNotesError, setWisprNotesError] = useState<string | null>(null);
  const [wisprEmptyHint, setWisprEmptyHint] = useState<string | null>(null);
  const [selectedNoteId, setSelectedNoteId] = useState('');
  const [wisprNoteLoading, setWisprNoteLoading] = useState(false);
  const [wisprNoteError, setWisprNoteError] = useState<string | null>(null);
  const [wisprImportedText, setWisprImportedText] = useState('');
  const [duplicateWarning, setDuplicateWarning] = useState<{
    message: string;
    meetingId: string | null;
  } | null>(null);
  const [pendingOverwrite, setPendingOverwrite] = useState<{
    type: 'tab' | 'note';
    targetTab?: SourceTab;
    noteId?: string;
  } | null>(null);

  // Interaction states
  const [isDragging, setIsDragging] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [processingMessage, setProcessingMessage] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [simulateFailure, setSimulateFailure] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  // Abort controllers for Wispr note fetching & polling cleanup
  const noteFetchAbortRef = useRef<AbortController | null>(null);
  const pollCancelRef = useRef(false);

  useEffect(() => {
    pollCancelRef.current = false;
    return () => {
      pollCancelRef.current = true;
      noteFetchAbortRef.current?.abort();
    };
  }, []);

  // Load allowlisted Jira projects
  useEffect(() => {
    let ignore = false;
    analysisService
      .getProjects()
      .then((list) => {
        if (ignore) return;
        setProjects(list);
        setProjectsError(null);
        if (list.length > 0) {
          setJiraProject((prev) => prev || list[0].key);
        }
      })
      .catch((err) => {
        if (ignore) return;
        setProjectsError(err instanceof Error ? err.message : 'Unable to load Jira projects.');
      })
      .finally(() => {
        if (!ignore) setProjectsLoading(false);
      });
    return () => {
      ignore = true;
    };
  }, []);

  // Load Wispr Flow status & notes when Wispr tab is opened
  const loadWisprNotes = async () => {
    setWisprStatusLoading(true);
    setWisprNotesError(null);
    setWisprEmptyHint(null);
    try {
      const status = await analysisService.getWisprStatus();
      setWisprStatus(status);
      if (status.connected && !status.needsReauth) {
        setWisprNotesLoading(true);
        const listRes = await analysisService.listWisprNotes();
        setWisprNotes(listRes.notes);
        setWisprEmptyHint(listRes.emptyHint);
      } else {
        setWisprNotes([]);
      }
    } catch (err) {
      setWisprNotesError(err instanceof Error ? err.message : 'Failed to load Wispr Flow notes.');
    } finally {
      setWisprStatusLoading(false);
      setWisprNotesLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    if (sourceTab === 'wispr_flow' && wisprStatus === null && !wisprStatusLoading) {
      Promise.resolve().then(() => {
        if (!cancelled) void loadWisprNotes();
      });
    }
    return () => {
      cancelled = true;
    };
  }, [sourceTab, wisprStatus, wisprStatusLoading]);

  const currentTranscript =
    sourceTab === 'wispr_flow'
      ? wisprImportedText
      : manualMode === 'paste'
        ? pastedText
        : (uploadedFile?.text ?? '');

  const charCount = currentTranscript.length;
  const isOverCharLimit = charCount > MAX_CHARS;

  const hasUnsavedContent = Boolean(
    meetingTitle.trim() || currentTranscript.trim(),
  );

  const handleRequestTabSwitch = (nextTab: SourceTab) => {
    if (nextTab === sourceTab || isSubmitting) return;
    if (hasUnsavedContent) {
      setPendingOverwrite({ type: 'tab', targetTab: nextTab });
      return;
    }
    applyTabSwitch(nextTab);
  };

  const applyTabSwitch = (nextTab: SourceTab) => {
    setSourceTab(nextTab);
    setPendingOverwrite(null);
    setFieldErrors({});
    setSubmitError(null);
    if (nextTab === 'manual') {
      setSelectedNoteId('');
      setDuplicateWarning(null);
      setWisprNoteError(null);
    }
  };

  const handleConnectWispr = async () => {
    setWisprConnecting(true);
    setWisprNotesError(null);
    try {
      const redirectUri = `${window.location.origin}/settings`;
      const res = await analysisService.connectWispr(redirectUri);
      if (res.authorizationUrl && res.authorizationUrl.startsWith('http')) {
        window.open(res.authorizationUrl, '_blank', 'noopener,noreferrer');
      }
      await loadWisprNotes();
    } catch (err) {
      setWisprNotesError(
        err instanceof Error ? err.message : 'Unable to start Wispr Flow sign-in.',
      );
    } finally {
      setWisprConnecting(false);
    }
  };

  const handleSelectWisprNote = (noteId: string) => {
    if (!noteId) {
      setSelectedNoteId('');
      setWisprImportedText('');
      setDuplicateWarning(null);
      setWisprNoteError(null);
      return;
    }

    if (selectedNoteId && selectedNoteId !== noteId && hasUnsavedContent) {
      setPendingOverwrite({ type: 'note', noteId });
      return;
    }

    void fetchWisprNote(noteId);
  };

  const fetchWisprNote = async (noteId: string) => {
    noteFetchAbortRef.current?.abort();
    const controller = new AbortController();
    noteFetchAbortRef.current = controller;

    setSelectedNoteId(noteId);
    setPendingOverwrite(null);
    setWisprNoteLoading(true);
    setWisprNoteError(null);
    setDuplicateWarning(null);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.transcript;
      return next;
    });

    try {
      const detail = await analysisService.getWisprNote(noteId, controller.signal);
      if (controller.signal.aborted) return;

      setMeetingTitle(detail.title || '');
      if (detail.date) {
        setMeetingDate(detail.date.slice(0, 10));
      }
      setWisprImportedText(detail.summary ?? '');

      if (!detail.summary || !detail.summary.trim()) {
        setWisprNoteError('Imported Wispr Flow note is empty and cannot be analysed.');
      } else if (detail.summary.length > MAX_CHARS) {
        setWisprNoteError(
          `Imported note is ${detail.summary.length.toLocaleString()} characters, exceeding the ${MAX_CHARS.toLocaleString()} character limit. You can edit or shorten it below before analyzing.`,
        );
      }

      if (detail.alreadyImported) {
        setDuplicateWarning({
          message:
            detail.reimportWarning ||
            'This Wispr Flow note was already imported in an earlier analysis.',
          meetingId: detail.alreadyImportedMeetingId,
        });
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setWisprNoteError(
        err instanceof Error ? err.message : 'Failed to retrieve the selected Wispr Flow note.',
      );
    } finally {
      if (!controller.signal.aborted) {
        setWisprNoteLoading(false);
      }
    }
  };

  const validateForm = (): boolean => {
    const errors: Record<string, string> = {};

    if (!meetingTitle.trim() || meetingTitle.trim().length < 3) {
      errors.meetingTitle = 'Meeting title must be at least 3 characters.';
    }
    if (!meetingDate.trim()) {
      errors.meetingDate = 'Meeting date is required.';
    }
    if (!jiraProject.trim()) {
      errors.jiraProject = 'Please select an allowlisted Jira project.';
    }

    if (sourceTab === 'wispr_flow') {
      if (!selectedNoteId) {
        errors.transcript = 'Please select a Wispr Flow meeting or switch to Paste or upload.';
      } else if (!wisprImportedText.trim()) {
        errors.transcript = 'Imported meeting summary cannot be empty.';
      } else if (wisprImportedText.length > MAX_CHARS) {
        errors.transcript = `Summary exceeds ${MAX_CHARS.toLocaleString()} characters (${wisprImportedText.length.toLocaleString()} characters).`;
      }
    } else if (manualMode === 'paste') {
      if (!pastedText.trim()) {
        errors.transcript = 'Please paste meeting notes or switch to Upload .txt.';
      } else if (pastedText.length > MAX_CHARS) {
        errors.transcript = `Notes exceed ${MAX_CHARS.toLocaleString()} characters (${pastedText.length.toLocaleString()} characters).`;
      }
    } else {
      if (!uploadedFile) {
        errors.transcript = 'Please select or drop a valid .txt file.';
      } else if (!uploadedFile.text.trim()) {
        errors.transcript = 'The uploaded file is empty or contains only whitespace.';
      } else if (uploadedFile.text.length > MAX_CHARS) {
        errors.transcript = `The uploaded file exceeds ${MAX_CHARS.toLocaleString()} characters (${uploadedFile.text.length.toLocaleString()} characters).`;
      }
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleFileUpload = (file: File) => {
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.transcript;
      delete next.file;
      return next;
    });
    setSubmitError(null);

    const isTxt = file.name.toLowerCase().endsWith('.txt') || file.type === 'text/plain';
    if (!isTxt) {
      setFieldErrors((prev) => ({
        ...prev,
        file: 'Unsupported file format. Please upload a plain text (.txt) file.',
      }));
      return;
    }

    const reader = new FileReader();
    reader.onload = (e) => {
      const text = (e.target?.result as string) || '';
      setUploadedFile({ name: file.name, size: file.size, text });
      if (!text.trim()) {
        setFieldErrors((prev) => ({
          ...prev,
          file: 'The uploaded file is empty or contains only whitespace.',
        }));
      } else if (text.length > MAX_CHARS) {
        setFieldErrors((prev) => ({
          ...prev,
          file: `File exceeds ${MAX_CHARS.toLocaleString()} characters (${text.length.toLocaleString()} characters found).`,
        }));
      }
    };
    reader.onerror = () => {
      setFieldErrors((prev) => ({
        ...prev,
        file: 'Unable to read the selected file.',
      }));
    };
    reader.readAsText(file);
  };

  const handleInsertSample = () => {
    setSourceTab('manual');
    setManualMode('paste');
    setPastedText(SAMPLE_TRANSCRIPT);
    if (!meetingTitle.trim()) {
      setMeetingTitle('Sprint 24 Daily Standup');
    }
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.transcript;
      return next;
    });
  };

  const pollUntilReady = async (meetingId: string): Promise<void> => {
    const start = Date.now();
    while (!pollCancelRef.current) {
      const elapsed = Date.now() - start;
      if (elapsed > MAX_POLL_WAIT_MS) {
        throw new Error(
          'Analysis is taking longer than expected. You can check its status in History.',
        );
      }

      if (elapsed > 15000) {
        setProcessingMessage(
          'Running AI extraction and fallback checks (this can take up to 30s+ on fallback models)...',
        );
      } else {
        setProcessingMessage('Analyzing meeting notes and validating against open Jira tickets...');
      }

      const detail = await analysisService.getAnalysisById(meetingId);
      if (pollCancelRef.current) return;

      if (detail) {
        if (detail.status === 'ready') {
          navigate(`/analysis/${meetingId}/review`);
          return;
        }
        if (detail.status === 'applied') {
          navigate(`/analysis/${meetingId}/results`);
          return;
        }
        if (detail.status === 'failed') {
          throw new Error(
            detail.error || 'AI processing failed for this meeting. Please review your notes and try again.',
          );
        }
      }

      await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isSubmitting) return;
    setSubmitError(null);

    if (!validateForm()) return;

    setIsSubmitting(true);
    setProcessingMessage('Submitting meeting notes...');

    const submissionData: AnalysisFormData = {
      meetingTitle: meetingTitle.trim(),
      meetingType,
      meetingDate,
      jiraProject,
      inputMode: sourceTab === 'wispr_flow' ? 'wispr_flow' : manualMode,
      source: sourceTab === 'wispr_flow' ? 'wispr_flow' : 'manual',
      sourceNoteId: sourceTab === 'wispr_flow' ? selectedNoteId : null,
      transcriptText: currentTranscript,
      fileName: uploadedFile?.name,
      fileSize: uploadedFile?.size,
    };

    try {
      const accepted = await analysisService.submitAnalysis(submissionData, simulateFailure);
      if (accepted.status === 'ready') {
        navigate(`/analysis/${accepted.id}/review`);
        return;
      }
      await pollUntilReady(accepted.id);
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : 'An unexpected error occurred during analysis. Please try again.',
      );
      setIsSubmitting(false);
      setProcessingMessage(null);
    }
  };

  return (
    <div className="w-full max-w-[1200px] mx-auto py-8">
      {/* Top Editorial Header */}
      <div className="max-w-2xl mb-8">
        <div className="font-mono-sm text-mono-sm text-[var(--color-primary-accent)] font-semibold uppercase tracking-widest mb-2">
          01 / NEW ANALYSIS
        </div>
        <h1 className="font-headline-lg text-headline-lg text-[var(--color-text-primary)] mb-2 font-medium tracking-tight">
          Start a new analysis
        </h1>
        <p className="font-body-lg text-body-lg text-[var(--color-text-secondary)]">
          Import a meeting from Wispr Flow Notetaker or paste/upload notes to propose reviewable Jira changes.
        </p>
      </div>

      {/* Unsaved Overwrite Confirmation Banner */}
      {pendingOverwrite && (
        <div
          role="alert"
          className="mb-6 p-4 rounded-xl bg-[var(--color-status-warning-bg)] border border-[var(--color-status-warning)]/40 text-[var(--color-status-warning-text)] flex flex-col sm:flex-row sm:items-center justify-between gap-3"
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
            <div className="font-body-sm">
              <strong>Replace current form content?</strong> Switching source or importing another
              note will overwrite your current title and meeting notes.
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setPendingOverwrite(null)}
              className="px-3 py-1.5 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-sm cursor-pointer"
            >
              Keep Current
            </button>
            <button
              type="button"
              onClick={() => {
                if (pendingOverwrite.type === 'tab' && pendingOverwrite.targetTab) {
                  applyTabSwitch(pendingOverwrite.targetTab);
                } else if (pendingOverwrite.type === 'note' && pendingOverwrite.noteId) {
                  void fetchWisprNote(pendingOverwrite.noteId);
                }
              }}
              className="px-3 py-1.5 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-sm font-semibold cursor-pointer"
            >
              Overwrite &amp; Continue
            </button>
          </div>
        </div>
      )}

      {/* Form Card */}
      <div className="max-w-4xl bg-[var(--color-card)] rounded-xl border border-[var(--color-border-default)] p-6 sm:p-8 shadow-xs">
          <form onSubmit={handleSubmit} className="flex flex-col gap-6" noValidate>
            {/* Source Selection Tabs */}
            <div className="flex flex-col gap-2">
              <span className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold">
                Meeting source
              </span>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <button
                  type="button"
                  disabled={isSubmitting}
                  onClick={() => handleRequestTabSwitch('wispr_flow')}
                  className={`flex items-center gap-3 p-3.5 rounded-xl border text-left transition-all cursor-pointer ${
                    sourceTab === 'wispr_flow'
                      ? 'bg-[var(--color-surface-container)] border-[var(--color-brand-plum)] ring-1 ring-[var(--color-brand-plum)]'
                      : 'bg-[var(--color-canvas)] border-[var(--color-border-default)] hover:bg-[var(--color-hover)]'
                  }`}
                >
                  <div className="w-9 h-9 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-subtle)] flex items-center justify-center text-[var(--color-brand-plum)] shrink-0">
                    <Mic className="w-4 h-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="font-title-md text-body-md text-[var(--color-text-primary)] font-semibold">
                      Import from Wispr Flow
                    </div>
                    <div className="font-body-sm text-[var(--color-text-secondary)] truncate">
                      Pick a recent Notetaker summary
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={isSubmitting}
                  onClick={() => handleRequestTabSwitch('manual')}
                  className={`flex items-center gap-3 p-3.5 rounded-xl border text-left transition-all cursor-pointer ${
                    sourceTab === 'manual'
                      ? 'bg-[var(--color-surface-container)] border-[var(--color-brand-plum)] ring-1 ring-[var(--color-brand-plum)]'
                      : 'bg-[var(--color-canvas)] border-[var(--color-border-default)] hover:bg-[var(--color-hover)]'
                  }`}
                >
                  <div className="w-9 h-9 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-subtle)] flex items-center justify-center text-[var(--color-brand-plum)] shrink-0">
                    <FileText className="w-4 h-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="font-title-md text-body-md text-[var(--color-text-primary)] font-semibold">
                      Paste or upload
                    </div>
                    <div className="font-body-sm text-[var(--color-text-secondary)] truncate">
                      Paste notes or upload a .txt file
                    </div>
                  </div>
                </button>
              </div>
            </div>

            {/* Wispr Flow Import Section */}
            {sourceTab === 'wispr_flow' && (
              <div className="p-4 rounded-xl bg-[var(--color-surface-subtle)] border border-[var(--color-border-default)] flex flex-col gap-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold">
                    Wispr Flow Notetaker
                  </span>
                  <button
                    type="button"
                    onClick={() => void loadWisprNotes()}
                    disabled={wisprStatusLoading || wisprNotesLoading}
                    className="inline-flex items-center gap-1.5 text-xs font-mono-sm text-[var(--color-brand-plum)] hover:underline cursor-pointer disabled:opacity-50"
                  >
                    <RefreshCw
                      className={`w-3.5 h-3.5 ${wisprStatusLoading || wisprNotesLoading ? 'animate-spin' : ''}`}
                    />
                    <span>Refresh</span>
                  </button>
                </div>

                {wisprStatusLoading && (
                  <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)] py-2">
                    <Loader2 className="w-4 h-4 animate-spin text-[var(--color-brand-plum)]" />
                    <span>Checking Wispr Flow connection...</span>
                  </div>
                )}

                {!wisprStatusLoading && wisprStatus && (!wisprStatus.connected || wisprStatus.needsReauth) && (
                  <div className="p-4 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="flex items-start gap-2.5">
                      <Link2 className="w-4 h-4 text-[var(--color-brand-plum)] shrink-0 mt-0.5" />
                      <div className="font-body-sm text-[var(--color-text-secondary)]">
                        {wisprStatus.needsReauth
                          ? 'Your Wispr Flow sign-in has expired. Reconnect to import meetings.'
                          : 'Wispr Flow is not connected. Connect your account to import Notetaker summaries, or switch to Paste or upload.'}
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={wisprConnecting}
                      onClick={() => void handleConnectWispr()}
                      className="shrink-0 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg font-semibold cursor-pointer disabled:opacity-60"
                    >
                      {wisprConnecting ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <ExternalLink className="w-4 h-4" />
                      )}
                      <span>{wisprConnecting ? 'Connecting...' : 'Connect Wispr Flow'}</span>
                    </button>
                  </div>
                )}

                {!wisprStatusLoading && wisprStatus?.connected && !wisprStatus.needsReauth && (
                  <>
                    {wisprNotesLoading ? (
                      <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)] py-2">
                        <Loader2 className="w-4 h-4 animate-spin text-[var(--color-brand-plum)]" />
                        <span>Loading recent Wispr Flow meetings...</span>
                      </div>
                    ) : wisprNotesError ? (
                      <div className="p-3 rounded-lg bg-[var(--color-status-error-bg)] text-[var(--color-status-error-text)] font-body-sm flex items-start gap-2">
                        <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                        <span>{wisprNotesError}</span>
                      </div>
                    ) : wisprNotes.length === 0 ? (
                      <div className="p-3 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-subtle)] font-body-sm text-[var(--color-text-secondary)]">
                        {wisprEmptyHint ||
                          'No recent meetings found in Wispr Flow. Make sure Notetaker and Cloud Sync are turned on in your Wispr Flow app.'}
                      </div>
                    ) : (
                      <div className="flex flex-col gap-2">
                        <label
                          htmlFor="wispr-note-select"
                          className="font-body-sm text-[var(--color-text-secondary)]"
                        >
                          Select a recent meeting (title • date • duration)
                        </label>
                        <div className="relative">
                          <select
                            id="wispr-note-select"
                            disabled={isSubmitting || wisprNoteLoading}
                            value={selectedNoteId}
                            onChange={(e) => handleSelectWisprNote(e.target.value)}
                            className="w-full h-11 pl-3.5 pr-10 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-body-md appearance-none focus:outline-none focus:border-[var(--color-brand-plum)] cursor-pointer"
                          >
                            <option value="">Choose a Wispr Flow meeting...</option>
                            {wisprNotes.map((note) => {
                              const meta = [note.date, note.duration].filter(Boolean).join(' • ');
                              const importedTag = note.alreadyImported ? ' [Already imported]' : '';
                              return (
                                <option key={note.noteId} value={note.noteId}>
                                  {note.title}
                                  {meta ? ` (${meta})` : ''}
                                  {importedTag}
                                </option>
                              );
                            })}
                          </select>
                          <ChevronDown className="w-4 h-4 text-[var(--color-text-secondary)] absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                        </div>
                      </div>
                    )}

                    {wisprNoteLoading && (
                      <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)]">
                        <Loader2 className="w-4 h-4 animate-spin text-[var(--color-brand-plum)]" />
                        <span>Fetching selected meeting summary...</span>
                      </div>
                    )}

                    {wisprNoteError && (
                      <div className="p-3 rounded-lg bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] font-body-sm flex items-start gap-2">
                        <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                        <span>{wisprNoteError}</span>
                      </div>
                    )}

                    {duplicateWarning && (
                      <div className="p-3 rounded-lg bg-[var(--color-status-warning-bg)] border border-[var(--color-status-warning)]/30 text-[var(--color-status-warning-text)] font-body-sm flex items-start justify-between gap-3">
                        <div className="flex items-start gap-2">
                          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                          <span>{duplicateWarning.message}</span>
                        </div>
                        {duplicateWarning.meetingId && (
                          <Link
                            to={`/analysis/${duplicateWarning.meetingId}/review`}
                            className="shrink-0 font-label-sm font-semibold underline"
                          >
                            View earlier analysis
                          </Link>
                        )}
                      </div>
                    )}
                  </>
                )}
              </div>
            )}

            {/* Meeting Title */}
            <div className="flex flex-col gap-2">
              <label
                htmlFor="meeting-title"
                className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold"
              >
                Meeting title <span className="text-[var(--color-status-error)]">*</span>
              </label>
              <input
                id="meeting-title"
                type="text"
                disabled={isSubmitting}
                value={meetingTitle}
                onChange={(e) => {
                  setMeetingTitle(e.target.value);
                  if (fieldErrors.meetingTitle) {
                    setFieldErrors((prev) => {
                      const next = { ...prev };
                      delete next.meetingTitle;
                      return next;
                    });
                  }
                }}
                placeholder="e.g. Sprint 24 Daily Standup"
                className={`w-full h-11 px-4 rounded-lg bg-[var(--color-canvas)] border text-[var(--color-text-primary)] font-body-md placeholder:text-[var(--color-text-disabled)] focus:outline-none transition-colors ${
                  fieldErrors.meetingTitle
                    ? 'border-[var(--color-status-error)] ring-1 ring-[var(--color-status-error)]'
                    : 'border-[var(--color-border-default)] focus:border-[var(--color-brand-plum)]'
                }`}
              />
              {fieldErrors.meetingTitle && (
                <span className="font-body-sm text-[var(--color-status-error)] flex items-center gap-1">
                  <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                  {fieldErrors.meetingTitle}
                </span>
              )}
            </div>

            {/* Row: Meeting Type, Meeting Date, Jira Project */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              {/* Meeting Type */}
              <div className="flex flex-col gap-2">
                <label
                  htmlFor="meeting-type"
                  className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold"
                >
                  Meeting type <span className="text-[var(--color-status-error)]">*</span>
                </label>
                <div className="relative flex items-center">
                  <select
                    id="meeting-type"
                    disabled={isSubmitting}
                    value={meetingType}
                    onChange={(e) => setMeetingType(e.target.value as MeetingType)}
                    className="w-full h-11 pl-3.5 pr-9 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-body-md appearance-none focus:outline-none focus:border-[var(--color-brand-plum)] cursor-pointer"
                  >
                    {MEETING_TYPE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                  <ChevronDown className="w-4 h-4 text-[var(--color-text-secondary)] absolute right-3 pointer-events-none" />
                </div>
              </div>

              {/* Meeting Date */}
              <div className="flex flex-col gap-2">
                <label
                  htmlFor="meeting-date"
                  className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold"
                >
                  Meeting date <span className="text-[var(--color-status-error)]">*</span>
                </label>
                <div className="relative flex items-center">
                  <Calendar className="w-4 h-4 text-[var(--color-text-secondary)] absolute left-3 pointer-events-none" />
                  <input
                    id="meeting-date"
                    type="date"
                    disabled={isSubmitting}
                    value={meetingDate}
                    onChange={(e) => setMeetingDate(e.target.value)}
                    className="w-full h-11 pl-10 pr-3 rounded-lg bg-[var(--color-canvas)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-mono-md focus:outline-none focus:border-[var(--color-brand-plum)]"
                  />
                </div>
              </div>

              {/* Jira Project */}
              <div className="flex flex-col gap-2">
                <label
                  htmlFor="jira-project"
                  className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold"
                >
                  Jira project <span className="text-[var(--color-status-error)]">*</span>
                </label>
                <div className="relative flex items-center">
                  <select
                    id="jira-project"
                    disabled={isSubmitting || projectsLoading}
                    value={jiraProject}
                    onChange={(e) => {
                      setJiraProject(e.target.value);
                      if (fieldErrors.jiraProject) {
                        setFieldErrors((prev) => {
                          const next = { ...prev };
                          delete next.jiraProject;
                          return next;
                        });
                      }
                    }}
                    className={`w-full h-11 pl-3.5 pr-9 rounded-lg bg-[var(--color-canvas)] border text-[var(--color-text-primary)] font-body-md appearance-none focus:outline-none cursor-pointer ${
                      fieldErrors.jiraProject
                        ? 'border-[var(--color-status-error)]'
                        : 'border-[var(--color-border-default)] focus:border-[var(--color-brand-plum)]'
                    }`}
                  >
                    {projectsLoading ? (
                      <option value="">Loading projects...</option>
                    ) : projects.length === 0 ? (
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
                {projectsError && (
                  <span className="font-body-sm text-[var(--color-status-error)]">
                    {projectsError}
                  </span>
                )}
              </div>
            </div>

            {/* Notes / Summary Area */}
            <div className="flex flex-col gap-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label
                  htmlFor="transcript-textarea"
                  className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold"
                >
                  {sourceTab === 'wispr_flow' ? 'Imported meeting summary' : 'Meeting notes'}{' '}
                  <span className="text-[var(--color-status-error)]">*</span>
                </label>

                {sourceTab === 'manual' && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={handleInsertSample}
                      disabled={isSubmitting}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] font-mono-sm text-xs hover:bg-[var(--color-hover)] cursor-pointer"
                    >
                      <Sparkles className="w-3 h-3" />
                      <span>Sample</span>
                    </button>
                    <div className="inline-flex rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] p-0.5">
                      <button
                        type="button"
                        onClick={() => setManualMode('paste')}
                        className={`px-3 py-1 rounded-md font-label-sm text-xs cursor-pointer ${
                          manualMode === 'paste'
                            ? 'bg-[var(--color-card)] text-[var(--color-text-primary)] font-semibold shadow-xs'
                            : 'text-[var(--color-text-secondary)]'
                        }`}
                      >
                        Paste text
                      </button>
                      <button
                        type="button"
                        onClick={() => setManualMode('upload')}
                        className={`px-3 py-1 rounded-md font-label-sm text-xs cursor-pointer ${
                          manualMode === 'upload'
                            ? 'bg-[var(--color-card)] text-[var(--color-text-primary)] font-semibold shadow-xs'
                            : 'text-[var(--color-text-secondary)]'
                        }`}
                      >
                        Upload .txt
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {(sourceTab === 'wispr_flow' || manualMode === 'paste') && (
                <>
                  <textarea
                    id="transcript-textarea"
                    rows={10}
                    disabled={isSubmitting}
                    value={sourceTab === 'wispr_flow' ? wisprImportedText : pastedText}
                    onChange={(e) => {
                      if (sourceTab === 'wispr_flow') {
                        setWisprImportedText(e.target.value);
                      } else {
                        setPastedText(e.target.value);
                      }
                      if (fieldErrors.transcript) {
                        setFieldErrors((prev) => {
                          const next = { ...prev };
                          delete next.transcript;
                          return next;
                        });
                      }
                    }}
                    placeholder={
                      sourceTab === 'wispr_flow'
                        ? 'Select a Wispr Flow meeting above to prefill its summary (remains editable)...'
                        : 'Paste standup or sprint planning notes here...'
                    }
                    className={`w-full p-4 rounded-xl bg-[var(--color-canvas)] border text-[var(--color-text-primary)] font-body-md placeholder:text-[var(--color-text-disabled)] focus:outline-none transition-colors resize-y ${
                      fieldErrors.transcript || isOverCharLimit
                        ? 'border-[var(--color-status-error)] ring-1 ring-[var(--color-status-error)]'
                        : 'border-[var(--color-border-default)] focus:border-[var(--color-brand-plum)]'
                    }`}
                  />
                  <div className="flex items-center justify-between text-xs font-mono-sm">
                    <span className="text-[var(--color-text-secondary)]">
                      {sourceTab === 'wispr_flow'
                        ? 'Edits stay in Jira Copilot only; Wispr Flow is never modified.'
                        : 'Exact text is preserved for Teams minutes posting.'}
                    </span>
                    <span
                      className={
                        isOverCharLimit
                          ? 'text-[var(--color-status-error)] font-semibold'
                          : 'text-[var(--color-text-secondary)]'
                      }
                    >
                      {charCount.toLocaleString()} / {MAX_CHARS.toLocaleString()} chars
                    </span>
                  </div>
                </>
              )}

              {sourceTab === 'manual' && manualMode === 'upload' && (
                <div
                  onDragOver={(e) => {
                    e.preventDefault();
                    setIsDragging(true);
                  }}
                  onDragLeave={() => setIsDragging(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setIsDragging(false);
                    if (e.dataTransfer.files?.[0]) {
                      handleFileUpload(e.dataTransfer.files[0]);
                    }
                  }}
                  className={`rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
                    isDragging
                      ? 'border-[var(--color-brand-plum)] bg-[var(--color-surface-container)]'
                      : 'border-[var(--color-border-default)] bg-[var(--color-canvas)]'
                  }`}
                >
                  {!uploadedFile ? (
                    <div className="flex flex-col items-center gap-3">
                      <UploadCloud className="w-8 h-8 text-[var(--color-brand-plum)]" />
                      <div>
                        <p className="font-title-md text-body-md text-[var(--color-text-primary)]">
                          Drop a <span className="font-mono-sm">.txt</span> file here, or browse
                        </p>
                        <p className="font-body-sm text-[var(--color-text-secondary)] mt-0.5">
                          Plain text only, up to {MAX_CHARS.toLocaleString()} characters
                        </p>
                      </div>
                      <label className="px-4 py-2 rounded-lg bg-[var(--color-surface-container)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-lg cursor-pointer hover:bg-[var(--color-hover)]">
                        <span>Choose .txt file</span>
                        <input
                          type="file"
                          accept=".txt,text/plain"
                          className="sr-only"
                          onChange={(e) => {
                            if (e.target.files?.[0]) handleFileUpload(e.target.files[0]);
                          }}
                        />
                      </label>
                    </div>
                  ) : (
                    <div className="flex items-center justify-between gap-4 text-left">
                      <div className="flex items-center gap-3 min-w-0">
                        <FileText className="w-6 h-6 text-[var(--color-brand-plum)] shrink-0" />
                        <div className="min-w-0">
                          <div className="font-title-md text-body-md text-[var(--color-text-primary)] truncate">
                            {uploadedFile.name}
                          </div>
                          <div className="font-mono-sm text-xs text-[var(--color-text-secondary)]">
                            {uploadedFile.text.length.toLocaleString()} / {MAX_CHARS.toLocaleString()} chars
                          </div>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => setUploadedFile(null)}
                        aria-label="Remove uploaded file"
                        className="p-1.5 rounded-lg hover:bg-[var(--color-hover)] text-[var(--color-text-secondary)] cursor-pointer"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  )}
                </div>
              )}

              {(fieldErrors.transcript || fieldErrors.file) && (
                <span className="font-body-sm text-[var(--color-status-error)] flex items-center gap-1">
                  <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                  {fieldErrors.file || fieldErrors.transcript}
                </span>
              )}
            </div>

            {/* Dev-only Mock failure toggle */}
            {analysisService.isMockMode && (
              <label className="inline-flex items-center gap-2 text-xs font-mono-sm text-[var(--color-text-secondary)] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={simulateFailure}
                  onChange={(e) => setSimulateFailure(e.target.checked)}
                />
                <span>Simulate pipeline / guardrail rejection (Mock dev only)</span>
              </label>
            )}

            {/* Submit Error */}
            {submitError && (
              <div
                role="alert"
                className="p-4 rounded-xl bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/40 text-[var(--color-status-error-text)] flex items-start gap-2.5"
              >
                <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
                <div className="font-body-sm">{submitError}</div>
              </div>
            )}

            {/* Processing Banner */}
            {isSubmitting && processingMessage && (
              <div className="p-4 rounded-xl bg-[var(--color-surface-container)] border border-[var(--color-brand-plum)]/30 flex items-center gap-3">
                <Loader2 className="w-5 h-5 text-[var(--color-brand-plum)] animate-spin shrink-0" />
                <span className="font-body-sm text-[var(--color-text-primary)]">
                  {processingMessage}
                </span>
              </div>
            )}

            {/* Submit Button */}
            <div className="flex items-center justify-end pt-2 border-t border-[var(--color-border-subtle)]">
              <button
                type="submit"
                disabled={isSubmitting || isOverCharLimit || projectsLoading}
                className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-semibold font-title-md shadow-sm hover:brightness-105 disabled:opacity-50 disabled:cursor-not-allowed transition-all cursor-pointer"
              >
                {isSubmitting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Analyzing...</span>
                  </>
                ) : (
                  <>
                    <span>Analyze</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          </form>
      </div>
    </div>
  );
};
