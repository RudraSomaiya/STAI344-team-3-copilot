import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './theme/ThemeProvider';
import { AppShell } from './components/AppShell';
import { HomePage } from './pages/HomePage';
import { NewAnalysisPage } from './pages/NewAnalysisPage';
import { ReviewPage } from './pages/ReviewPage';
import { ResultsPage } from './pages/ResultsPage';
import { HistoryPage } from './pages/HistoryPage';
import { SettingsPage } from './pages/SettingsPage';

const App: React.FC = () => {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<AppShell />}>
            {/* Week 1 Pages */}
            <Route index element={<HomePage />} />
            <Route path="analysis/new" element={<NewAnalysisPage />} />

            {/* Week 2 Pages */}
            <Route path="analysis/:id/review" element={<ReviewPage />} />
            <Route path="analysis/:id/results" element={<ResultsPage />} />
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
