import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './theme/ThemeProvider';
import { AppShell } from './components/AppShell';
import { HomePage } from './pages/HomePage';
import { NewAnalysisPage } from './pages/NewAnalysisPage';
import { PagePlaceholder } from './components/PagePlaceholder';

const App: React.FC = () => {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<AppShell />}>
            {/* Week 1 Pages */}
            <Route index element={<HomePage />} />
            <Route path="analysis/new" element={<NewAnalysisPage />} />

            {/* Future week placeholders */}
            <Route
              path="analysis/:id/review"
              element={
                <PagePlaceholder
                  title="Review Proposed Changes"
                  subtitle="Verify automated ticket modifications extracted from meeting transcript before committing to Jira."
                  badge="Review Workflow"
                />
              }
            />
            <Route
              path="analysis/:id/results"
              element={
                <PagePlaceholder
                  title="Sync Results"
                  subtitle="Detailed summary of committed changes and actions synced to Jira."
                  badge="Results Workflow"
                />
              }
            />
            <Route
              path="history"
              element={
                <PagePlaceholder
                  title="Analysis History"
                  subtitle="Browse previous meeting transcripts, proposed changes, and approval records."
                  badge="History Log"
                />
              }
            />
            <Route
              path="settings"
              element={
                <PagePlaceholder
                  title="Workspace Settings"
                  subtitle="Configure Jira integration parameters, default projects, and AI validation preferences."
                  badge="Configuration"
                />
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  );
};

export default App;
