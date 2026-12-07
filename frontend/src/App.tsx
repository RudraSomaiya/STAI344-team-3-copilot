import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './theme/ThemeProvider';
import { AppShell } from './components/AppShell';
import { HomePage } from './pages/HomePage';
import { NewAnalysisPage } from './pages/NewAnalysisPage';
import { ReviewPage } from './pages/ReviewPage';
import { HistoryPage } from './pages/HistoryPage';
import { SettingsPage } from './pages/SettingsPage';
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

            {/* PM-128: Review Page */}
            <Route path="analysis/:id/review" element={<ReviewPage />} />

            {/* Future week placeholders */}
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
            {/* PM-130: History and Settings Pages */}
            <Route path="history" element={<HistoryPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  );
};

export default App;
