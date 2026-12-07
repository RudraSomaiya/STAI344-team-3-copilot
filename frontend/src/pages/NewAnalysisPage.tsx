import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  FileText,
  Calendar,
  ChevronDown,
  X,
  ShieldCheck,
  ArrowRight,
  Loader2,
  AlertCircle,
  Sparkles,
} from 'lucide-react';
import {
  mockAnalysisService,
  MOCK_JIRA_PROJECTS,
  SAMPLE_TRANSCRIPT,
} from '../services/mockAnalysisService';
import type { AnalysisFormData } from '../types/analysis';

const MAX_CHARS = 15000;

export const NewAnalysisPage: React.FC = () => {
  const navigate = useNavigate();

  // Form states
  const [meetingTitle, setMeetingTitle] = useState('Sprint 24 Daily Standup');
  const [meetingDate, setMeetingDate] = useState(() => {
    const today = new Date();
    return today.toISOString().split('T')[0];
  });
  const [jiraProject, setJiraProject] = useState('PM');
  const [inputMode, setInputMode] = useState<'paste' | 'upload'>('paste');
  const [pastedText, setPastedText] = useState('');
  const [uploadedFile, setUploadedFile] = useState<{
    name: string;
    size: number;
    text: string;
  } | null>(null);

  // Interaction states
  const [isDragging, setIsDragging] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [simulateFailure, setSimulateFailure] = useState(false);

  // Field validation errors
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  // Active transcript text depending on input mode
  const currentTranscript = inputMode === 'paste' ? pastedText : (uploadedFile?.text ?? '');
  const charCount = currentTranscript.length;
  const isOverCharLimit = charCount > MAX_CHARS;

  const validateForm = (): boolean => {
    const errors: Record<string, string> = {};

    if (!meetingTitle.trim()) {
      errors.meetingTitle = 'Meeting title is required.';
    }

    if (!meetingDate.trim()) {
      errors.meetingDate = 'Meeting date is required.';
    }

    if (!jiraProject.trim()) {
      errors.jiraProject = 'Please select a Jira project.';
    }

    if (inputMode === 'paste') {
      if (!pastedText.trim()) {
        errors.transcript = 'Please paste transcript text or switch to Upload .txt.';
      } else if (pastedText.length > MAX_CHARS) {
        errors.transcript = `Transcript exceeds the maximum limit of ${MAX_CHARS.toLocaleString()} characters (${pastedText.length.toLocaleString()} characters entered).`;
      }
    } else {
      if (!uploadedFile) {
        errors.transcript = 'Please select or drop a valid .txt transcript file.';
      } else if (!uploadedFile.text.trim()) {
        errors.transcript = 'The uploaded file is empty or contains only whitespace.';
      } else if (uploadedFile.text.length > MAX_CHARS) {
        errors.transcript = `The uploaded file exceeds the limit of ${MAX_CHARS.toLocaleString()} characters (${uploadedFile.text.length.toLocaleString()} characters).`;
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

    // Validate extension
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
      setUploadedFile({
        name: file.name,
        size: file.size,
        text,
      });

      if (text.length > MAX_CHARS) {
        setFieldErrors((prev) => ({
          ...prev,
          file: `File transcript exceeds ${MAX_CHARS.toLocaleString()} characters (${text.length.toLocaleString()} characters found).`,
        }));
      }
    };
    reader.onerror = () => {
      setFieldErrors((prev) => ({
        ...prev,
        file: 'Unable to read the selected file. Please verify it is a valid text file.',
      }));
    };
    reader.readAsText(file);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileUpload(e.dataTransfer.files[0]);
    }
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      handleFileUpload(e.target.files[0]);
    }
  };

  const handleRemoveFile = () => {
    setUploadedFile(null);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.file;
      delete next.transcript;
      return next;
    });
  };

  const handleInsertSample = () => {
    setInputMode('paste');
    setPastedText(SAMPLE_TRANSCRIPT);
    setMeetingTitle('Sprint 24 Daily Standup');
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.transcript;
      return next;
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);

    if (!validateForm()) {
      return;
    }

    setIsSubmitting(true);

    const submissionData: AnalysisFormData = {
      meetingTitle,
      meetingDate,
      jiraProject,
      inputMode,
      transcriptText: currentTranscript,
      fileName: uploadedFile?.name,
      fileSize: uploadedFile?.size,
    };

    try {
      const result = await mockAnalysisService.submitAnalysis(submissionData, simulateFailure);
      // Navigate to review screen
      navigate(`/analysis/${result.id}/review`);
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : 'An unexpected error occurred during analysis extraction. Please try again.',
      );
      setIsSubmitting(false);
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
          Paste meeting notes or upload a .txt transcript to convert them into reviewable Jira actions.
        </p>
      </div>

      {/* Main Grid: Form (8 cols) and Context Rail (4 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left Form Card */}
        <div className="lg:col-span-8 bg-[var(--color-card)] rounded-xl border border-[var(--color-border-default)] p-6 sm:p-8 shadow-xs">
          <form onSubmit={handleSubmit} className="flex flex-col gap-6" noValidate>
            {/* Meeting Title Field */}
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
                className={`w-full h-11 px-4 rounded-lg bg-[var(--color-canvas)] border text-[var(--color-text-primary)] font-body-md text-body-md placeholder:text-[var(--color-text-disabled)] focus:outline-none transition-colors ${
                  fieldErrors.meetingTitle
                    ? 'border-[var(--color-status-error)] ring-1 ring-[var(--color-status-error)]'
                    : 'border-[var(--color-border-default)] focus:border-[var(--color-brand-plum)]'
                }`}
              />
              {fieldErrors.meetingTitle && (
                <span className="font-body-sm text-body-sm text-[var(--color-status-error)] flex items-center gap-1">
                  <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                  {fieldErrors.meetingTitle}
                </span>
              )}
            </div>

            {/* Row: Date and Jira Project Dropdown */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {/* Meeting Date Field */}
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
                    onChange={(e) => {
                      setMeetingDate(e.target.value);
                      if (fieldErrors.meetingDate) {
                        setFieldErrors((prev) => {
                          const next = { ...prev };
                          delete next.meetingDate;
                          return next;
                        });
                      }
                    }}
                    className={`w-full h-11 pl-10 pr-4 rounded-lg bg-[var(--color-canvas)] border text-[var(--color-text-primary)] font-mono-md text-mono-md focus:outline-none transition-colors ${
                      fieldErrors.meetingDate
                        ? 'border-[var(--color-status-error)] ring-1 ring-[var(--color-status-error)]'
                        : 'border-[var(--color-border-default)] focus:border-[var(--color-brand-plum)]'
                    }`}
                  />
                </div>
                {fieldErrors.meetingDate && (
                  <span className="font-body-sm text-body-sm text-[var(--color-status-error)] flex items-center gap-1">
                    <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                    {fieldErrors.meetingDate}
                  </span>
                )}
              </div>

              {/* Jira Project Field */}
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
                    disabled={isSubmitting}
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
                    className={`w-full h-11 pl-4 pr-10 rounded-lg bg-[var(--color-canvas)] border text-[var(--color-text-primary)] font-body-md text-body-md appearance-none focus:outline-none transition-colors cursor-pointer ${
                      fieldErrors.jiraProject
                        ? 'border-[var(--color-status-error)] ring-1 ring-[var(--color-status-error)]'
                        : 'border-[var(--color-border-default)] focus:border-[var(--color-brand-plum)]'
                    }`}
                  >
                    {MOCK_JIRA_PROJECTS.map((proj) => (
                      <option key={proj.key} value={proj.key}>
                        {proj.label}
                      </option>
                    ))}
                  </select>
                  <ChevronDown className="w-4 h-4 text-[var(--color-text-secondary)] absolute right-3 pointer-events-none" />
                </div>
                {fieldErrors.jiraProject && (
                  <span className="font-body-sm text-body-sm text-[var(--color-status-error)] flex items-center gap-1">
                    <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                    {fieldErrors.jiraProject}
                  </span>
                )}
              </div>
            </div>

            {/* Mutually Exclusive Input Methods (Paste Notes vs Upload .txt) */}
            <div className="flex flex-col gap-2 pt-2">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-1">
                <label className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold">
                  Meeting notes <span className="text-[var(--color-status-error)]">*</span>
                </label>

                {/* Segmented Tab Control */}
                <div
                  className="inline-flex p-1 rounded-lg bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)]"
                  role="tablist"
                  aria-label="Input method"
                >
                  <button
                    type="button"
                    role="tab"
                    disabled={isSubmitting}
                    aria-selected={inputMode === 'paste'}
                    onClick={() => setInputMode('paste')}
                    className={`px-3.5 py-1.5 rounded-md font-label-lg text-label-lg transition-all ${
                      inputMode === 'paste'
                        ? 'bg-[var(--color-card)] text-[var(--color-text-primary)] font-semibold shadow-xs border border-[var(--color-border-subtle)]'
                        : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]'
                    }`}
                  >
                    Paste Notes
                  </button>
                  <button
                    type="button"
                    role="tab"
                    disabled={isSubmitting}
                    aria-selected={inputMode === 'upload'}
                    onClick={() => setInputMode('upload')}
                    className={`px-3.5 py-1.5 rounded-md font-label-lg text-label-lg transition-all ${
                      inputMode === 'upload'
                        ? 'bg-[var(--color-card)] text-[var(--color-text-primary)] font-semibold shadow-xs border border-[var(--color-border-subtle)]'
                        : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]'
                    }`}
                  >
                    Upload .txt
                  </button>
                </div>
              </div>

              {/* Paste Notes Panel */}
              {inputMode === 'paste' && (
                <div className="flex flex-col gap-2">
                  <textarea
                    id="meeting-notes"
                    disabled={isSubmitting}
                    value={pastedText}
                    onChange={(e) => {
                      setPastedText(e.target.value);
                      if (fieldErrors.transcript) {
                        setFieldErrors((prev) => {
                          const next = { ...prev };
                          delete next.transcript;
                          return next;
                        });
                      }
                    }}
                    rows={8}
                    placeholder="Paste raw meeting notes, discussions, blockers, decisions, and action items here..."
                    className={`w-full p-4 rounded-xl bg-[var(--color-canvas)] border text-[var(--color-text-primary)] font-body-md text-body-md placeholder:text-[var(--color-text-disabled)] resize-y focus:outline-none transition-colors ${
                      fieldErrors.transcript || isOverCharLimit
                        ? 'border-[var(--color-status-error)] ring-1 ring-[var(--color-status-error)]'
                        : 'border-[var(--color-border-default)] focus:border-[var(--color-brand-plum)]'
                    }`}
                  />
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1 font-body-sm text-body-sm">
                    <span className="text-[var(--color-text-secondary)]">
                      Plain text or markdown notes supported.
                    </span>
                  </div>
                </div>
              )}

              {/* Upload .txt Panel */}
              {inputMode === 'upload' && (
                <div className="flex flex-col gap-3">
                  {!uploadedFile ? (
                    <div
                      onDragOver={(e) => {
                        e.preventDefault();
                        if (!isSubmitting) setIsDragging(true);
                      }}
                      onDragLeave={() => setIsDragging(false)}
                      onDrop={handleDrop}
                      className={`relative flex flex-col items-center justify-center w-full h-56 rounded-xl border-2 border-dashed transition-colors p-6 text-center cursor-pointer ${
                        isDragging
                          ? 'bg-[var(--color-surface-container)] border-[var(--color-primary-accent)]'
                          : 'bg-[var(--color-canvas)] border-[var(--color-border-default)] hover:bg-[var(--color-surface-subtle)] hover:border-[var(--color-border-strong)]'
                      }`}
                    >
                      <input
                        id="transcript-file"
                        type="file"
                        accept=".txt,text/plain"
                        disabled={isSubmitting}
                        onChange={handleFileInputChange}
                        className="absolute inset-0 opacity-0 cursor-pointer w-full h-full"
                      />
                      <div className="w-12 h-12 rounded-full bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] flex items-center justify-center mb-3 border border-[var(--color-border-subtle)]">
                        <UploadCloud className="w-6 h-6" aria-hidden="true" />
                      </div>
                      <div className="font-title-md text-title-md text-[var(--color-text-primary)] font-semibold mb-1">
                        Drop your .txt transcript here, or click to browse
                      </div>
                      <div className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                        Supports UTF-8 plain text files up to {MAX_CHARS.toLocaleString()} characters
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-center justify-between p-4 rounded-xl bg-[var(--color-canvas)] border border-[var(--color-border-default)]">
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="w-9 h-9 rounded-lg bg-[var(--color-surface-container)] text-[var(--color-brand-plum)] flex items-center justify-center shrink-0">
                          <FileText className="w-5 h-5" />
                        </div>
                        <div className="flex flex-col min-w-0">
                          <span className="font-title-md text-body-md text-[var(--color-text-primary)] font-medium truncate">
                            {uploadedFile.name}
                          </span>
                          <span className="font-mono-sm text-mono-sm text-[var(--color-text-secondary)]">
                            {(uploadedFile.size / 1024).toFixed(1)} KB • {uploadedFile.text.length.toLocaleString()} characters
                          </span>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={handleRemoveFile}
                        disabled={isSubmitting}
                        aria-label="Remove uploaded file"
                        className="p-1.5 rounded-lg text-[var(--color-text-secondary)] hover:bg-[var(--color-hover)] hover:text-[var(--color-status-error)] transition-colors"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  )}

                  {fieldErrors.file && (
                    <span className="font-body-sm text-body-sm text-[var(--color-status-error)] flex items-center gap-1">
                      <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                      {fieldErrors.file}
                    </span>
                  )}
                </div>
              )}

              {fieldErrors.transcript && (
                <span className="font-body-sm text-body-sm text-[var(--color-status-error)] flex items-center gap-1">
                  <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                  {fieldErrors.transcript}
                </span>
              )}
            </div>

            {/* Test Simulation Option: Failure & Retry */}
            {import.meta.env.DEV && (
              <div className="p-3 rounded-lg bg-[var(--color-surface-subtle)] border border-[var(--color-border-subtle)] flex items-center justify-between text-xs font-mono-sm">
                <span className="text-[var(--color-text-secondary)]">Mock Test Mode:</span>
                <label className="flex items-center gap-2 cursor-pointer text-[var(--color-text-primary)]">
                  <input
                    type="checkbox"
                    checked={simulateFailure}
                    disabled={isSubmitting}
                    onChange={(e) => setSimulateFailure(e.target.checked)}
                    className="rounded border-[var(--color-border-default)] accent-[var(--color-primary-accent)]"
                  />
                  <span>Simulate pipeline validation failure</span>
                </label>
              </div>
            )}

            {/* Processing Banner */}
            {isSubmitting && (
              <div className="rounded-xl bg-[var(--color-surface-container)] border border-[var(--color-border-default)] p-4 flex items-start gap-3 shadow-xs">
                <Loader2 className="w-5 h-5 text-[var(--color-brand-plum)] animate-spin shrink-0 mt-0.5" />
                <div className="flex flex-col gap-1">
                  <span className="font-title-md text-body-md text-[var(--color-text-primary)] font-semibold">
                    Extracting and validating Jira actions...
                  </span>
                  <span className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                    Running AST checks and schema validation against your selected Jira project.
                  </span>
                </div>
              </div>
            )}

            {/* Submission Error Banner */}
            {submitError && (
              <div className="rounded-xl bg-[var(--color-status-error-bg)] border border-[var(--color-status-error)]/30 p-4 flex items-start gap-3 text-[var(--color-status-error-text)] shadow-xs">
                <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
                <div className="flex-1">
                  <div className="font-title-md font-semibold">Analysis Extraction Failed</div>
                  <p className="font-body-sm mt-1">{submitError}</p>
                  <button
                    type="button"
                    onClick={handleSubmit}
                    className="mt-3 px-3 py-1.5 rounded-lg bg-[var(--color-card)] border border-[var(--color-status-error)]/30 text-[var(--color-status-error-text)] font-label-lg text-label-lg hover:bg-[var(--color-hover)] transition-colors inline-flex items-center gap-1.5"
                  >
                    <span>Retry Extraction</span>
                  </button>
                </div>
              </div>
            )}

            {/* Bottom Action Row */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-4 border-t border-[var(--color-border-subtle)]">
              <div className="flex items-center gap-2 text-[var(--color-text-secondary)] font-body-sm text-body-sm">
                <ShieldCheck className="w-4 h-4 text-[var(--color-primary-accent)] shrink-0" />
                <span>No Jira changes are made without your approval.</span>
              </div>

              <button
                type="submit"
                disabled={isSubmitting || isOverCharLimit}
                className="inline-flex items-center justify-center gap-2 px-6 h-11 rounded-lg bg-[var(--color-primary-accent)] text-[var(--color-primary-accent-text)] font-label-lg text-label-lg font-bold shadow-sm hover:brightness-105 active:scale-[0.99] transition-all cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed shrink-0"
              >
                {isSubmitting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Analyzing...</span>
                  </>
                ) : (
                  <>
                    <span>Analyze Meeting</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          </form>
        </div>

        {/* Right Editorial Context & Pipeline Rail */}
        <div className="lg:col-span-4 flex flex-col gap-6">
          {/* Validation Pipeline Card */}
          <div className="bg-[var(--color-card)] border border-[var(--color-border-default)] rounded-xl p-6 shadow-xs">
            <div className="flex items-center justify-between mb-4">
              <span className="font-mono-sm text-mono-sm text-[var(--color-brand-plum)] uppercase tracking-wider font-semibold">
                VALIDATION PIPELINE
              </span>
              <span className="w-2 h-2 rounded-full bg-[var(--color-primary-accent)]" />
            </div>

            <h2 className="font-headline-sm text-headline-sm text-[var(--color-text-primary)] mb-4 font-semibold">
              AI proposes. Code validates. Humans decide.
            </h2>

            <div className="flex flex-col gap-4">
              <div className="flex items-start gap-3">
                <span className="font-mono-sm text-mono-sm text-[var(--color-text-primary)] bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)] px-2 py-0.5 rounded-md shrink-0 font-bold">
                  01
                </span>
                <div>
                  <div className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold">
                    Extract Actions
                  </div>
                  <div className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                    Identifies owners, blockers, and acceptance criteria from notes.
                  </div>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <span className="font-mono-sm text-mono-sm text-[var(--color-text-primary)] bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)] px-2 py-0.5 rounded-md shrink-0 font-bold">
                  02
                </span>
                <div>
                  <div className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold">
                    Schema Check
                  </div>
                  <div className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                    Validates issue types, fields, and project keys deterministically.
                  </div>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <span className="font-mono-sm text-mono-sm text-[var(--color-text-primary)] bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)] px-2 py-0.5 rounded-md shrink-0 font-bold">
                  03
                </span>
                <div>
                  <div className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold">
                    Human Review
                  </div>
                  <div className="font-body-sm text-body-sm text-[var(--color-text-secondary)]">
                    Approve, edit, or dismiss each proposal before pushing to Jira.
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Quick Sample Prompt Card */}
          {import.meta.env.DEV && (
            <div className="bg-[var(--color-surface-container)] border border-[var(--color-border-subtle)] rounded-xl p-6 shadow-xs">
              <div className="flex items-center gap-2 mb-2">
                <Sparkles className="w-4 h-4 text-[var(--color-brand-plum)]" />
                <span className="font-label-lg text-label-lg text-[var(--color-text-primary)] font-semibold">
                  Need a quick test?
                </span>
              </div>
              <p className="font-body-sm text-body-sm text-[var(--color-text-secondary)] mb-4">
                Load a realistic Sprint 24 standup transcript to preview how Jira Copilot structures issues.
              </p>
              <button
                type="button"
                onClick={handleInsertSample}
                disabled={isSubmitting}
                className="w-full h-9 rounded-lg bg-[var(--color-card)] border border-[var(--color-border-default)] text-[var(--color-text-primary)] font-label-lg text-label-lg font-medium shadow-xs hover:bg-[var(--color-hover)] transition-colors cursor-pointer"
              >
                Insert sample standup notes
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
