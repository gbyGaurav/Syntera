import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AppLayout } from './components/layout/AppLayout';
import { ErrorBoundary } from './components/common/ErrorBoundary';

// Dashboard & Guided 5-Step Workflow Pages
import { DashboardPage } from './pages/DashboardPage';
import { UploadPage } from './pages/UploadPage';
import { DatasetHealthPage } from './pages/DatasetHealthPage';
import { ReviewAndFixPage } from './pages/ReviewAndFixPage';
import { VerifyPage } from './pages/VerifyPage';
import { TrustedDatasetPage } from './pages/TrustedDatasetPage';

// Analytics & Reports Pages
import { MLEvaluationPage } from './pages/MLEvaluationPage';
import { LineagePage } from './pages/LineagePage';
import { ReportsPage } from './pages/ReportsPage';

// Detailed Engineering Stages (Under Advanced Details)
import { ProfilePage } from './pages/ProfilePage';
import { QualityPage } from './pages/QualityPage';
import { RepairPlanPage } from './pages/RepairPlanPage';
import { Gate1Page } from './pages/Gate1Page';
import { ExecutionPage } from './pages/ExecutionPage';
import { ValidationPage } from './pages/ValidationPage';
import { CriticPage } from './pages/CriticPage';
import { ReadinessPage } from './pages/ReadinessPage';
import { Gate2Page } from './pages/Gate2Page';

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <ErrorBoundary>
        <Routes>
          <Route path="/" element={<AppLayout />}>
            <Route index element={<DashboardPage />} />

            {/* Primary Guided 5-Step Workflow Routes */}
            <Route path="upload" element={<UploadPage />} />
            
            <Route path="health" element={<DatasetHealthPage />} />
            <Route path="health/:datasetId" element={<DatasetHealthPage />} />
            
            <Route path="review-fix" element={<ReviewAndFixPage />} />
            <Route path="review-fix/:datasetId" element={<ReviewAndFixPage />} />
            
            <Route path="verify" element={<VerifyPage />} />
            <Route path="verify/:datasetId" element={<VerifyPage />} />
            
            <Route path="trusted" element={<TrustedDatasetPage />} />
            <Route path="trusted/:datasetId" element={<TrustedDatasetPage />} />

            {/* Analytics & Reporting Routes with Friendly Aliases */}
            <Route path="evaluation" element={<MLEvaluationPage />} />
            <Route path="evaluation/:datasetId" element={<MLEvaluationPage />} />
            <Route path="ml-impact" element={<MLEvaluationPage />} />
            <Route path="ml-impact/:datasetId" element={<MLEvaluationPage />} />

            <Route path="lineage" element={<LineagePage />} />
            <Route path="lineage/:datasetId" element={<LineagePage />} />
            <Route path="history" element={<LineagePage />} />
            <Route path="history/:datasetId" element={<LineagePage />} />

            <Route path="reports" element={<ReportsPage />} />
            <Route path="reports/:datasetId" element={<ReportsPage />} />

            {/* Backward-Compatible Advanced Engineering Routes */}
            <Route path="profile" element={<ProfilePage />} />
            <Route path="profile/:datasetId" element={<ProfilePage />} />
            <Route path="quality" element={<QualityPage />} />
            <Route path="quality/:datasetId" element={<QualityPage />} />
            <Route path="repair-plan" element={<RepairPlanPage />} />
            <Route path="repair-plan/:datasetId" element={<RepairPlanPage />} />
            <Route path="gate1" element={<Gate1Page />} />
            <Route path="gate1/:datasetId" element={<Gate1Page />} />
            <Route path="execution" element={<ExecutionPage />} />
            <Route path="execution/:datasetId" element={<ExecutionPage />} />
            <Route path="validation" element={<ValidationPage />} />
            <Route path="validation/:datasetId" element={<ValidationPage />} />
            <Route path="critic" element={<CriticPage />} />
            <Route path="critic/:datasetId" element={<CriticPage />} />
            <Route path="readiness" element={<ReadinessPage />} />
            <Route path="readiness/:datasetId" element={<ReadinessPage />} />
            <Route path="gate2" element={<Gate2Page />} />
            <Route path="gate2/:datasetId" element={<Gate2Page />} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </ErrorBoundary>
    </BrowserRouter>
  );
};

export default App;
