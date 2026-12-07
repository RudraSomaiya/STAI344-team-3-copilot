import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './theme/ThemeProvider';
import { AppShell } from './components/AppShell';
import { HomePage } from './pages/HomePage';
import { NewAnalysisPage } from './pages/NewAnalysisPage';
import { ReviewPage } from './pages/ReviewPage';
import { ResultsPage } from './pages/ResultsPage';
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

            {/* PM-129: Results Page */}
            <Route path="analysis/:id/results" element={<ResultsPage />} />

            {/* Future week placeholders */}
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
