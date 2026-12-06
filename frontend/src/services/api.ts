import axios from 'axios';
import {
  DatasetProfile,
  DatasetSummary,
  DatasetUploadResponse,
  Gate1ApprovalPayload,
  Gate1StatusResponse,
  HealthResponse,
  QualityReport,
  RepairPlan,
  RepairPlanExecutionSummary,
  DatasetRepairExecutionsResponse,
  ValidationReport,
  CriticReport,
  ValidationAndCriticResponse,
  ReadinessReport,
  Gate2ApprovalPayload,
  Gate2StatusResponse,
  FinalDatasetResponse,
  AuditReport,
  DatasetLineageResponse,
  AuditEventItem,
  EvaluationConfig,
  MLEvaluationResponse,
  ComparativeEvaluationResult,
} from '../types/syntera';

const API_BASE = '';

export const apiClient = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const apiService = {
  // Phase 1 Endpoints
  getHealth: async (): Promise<HealthResponse> => {
    const res = await apiClient.get<HealthResponse>('/health');
    return res.data;
  },

  getV1Health: async (): Promise<HealthResponse> => {
    const res = await apiClient.get<HealthResponse>('/api/v1/health');
    return res.data;
  },

  // Phase 2 Endpoints
  uploadDataset: async (file: File): Promise<DatasetUploadResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await apiClient.post<DatasetUploadResponse>('/api/v1/datasets/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return res.data;
  },

  listDatasets: async (): Promise<DatasetSummary[]> => {
    const res = await apiClient.get<DatasetSummary[]>('/api/v1/datasets');
    return res.data;
  },

  getDataset: async (datasetId: string): Promise<DatasetSummary> => {
    const res = await apiClient.get<DatasetSummary>(`/api/v1/datasets/${datasetId}`);
    return res.data;
  },

  getDatasetProfile: async (datasetId: string): Promise<DatasetProfile> => {
    const res = await apiClient.get<DatasetProfile>(`/api/v1/datasets/${datasetId}/profile`);
    return res.data;
  },

  getQualityReport: async (datasetId: string): Promise<QualityReport> => {
    const res = await apiClient.get<QualityReport>(`/api/v1/datasets/${datasetId}/quality`);
    return res.data;
  },

  // Phase 3 Endpoints: Repair Planning & Human Gate 1
  getRepairPlan: async (datasetId: string): Promise<RepairPlan> => {
    const res = await apiClient.get<RepairPlan>(`/api/v1/datasets/${datasetId}/repair-plan`);
    return res.data;
  },

  generateRepairPlan: async (datasetId: string): Promise<RepairPlan> => {
    const res = await apiClient.post<RepairPlan>(`/api/v1/datasets/${datasetId}/repair-plan`);
    return res.data;
  },

  submitGate1Decision: async (datasetId: string, payload: Gate1ApprovalPayload): Promise<any> => {
    const res = await apiClient.post(`/api/v1/datasets/${datasetId}/gate-1`, payload);
    return res.data;
  },

  getGate1Status: async (datasetId: string): Promise<Gate1StatusResponse> => {
    const res = await apiClient.get<Gate1StatusResponse>(`/api/v1/datasets/${datasetId}/gate-1`);
    return res.data;
  },

  // Phase 4 Endpoints: Specialized Agent Execution & Telemetry
  executeRepairPlan: async (datasetId: string): Promise<RepairPlanExecutionSummary> => {
    const res = await apiClient.post<RepairPlanExecutionSummary>(`/api/v1/datasets/${datasetId}/repair-execute`);
    return res.data;
  },

  getRepairExecutions: async (datasetId: string): Promise<DatasetRepairExecutionsResponse> => {
    const res = await apiClient.get<DatasetRepairExecutionsResponse>(`/api/v1/datasets/${datasetId}/repair-executions`);
    return res.data;
  },

  // Phase 5 Endpoints: Validation & Adversarial Critic
  validateDataset: async (datasetId: string, versionTag?: string): Promise<ValidationAndCriticResponse> => {
    const params = versionTag ? { version_tag: versionTag } : {};
    const res = await apiClient.post<ValidationAndCriticResponse>(`/api/v1/datasets/${datasetId}/validate`, null, { params });
    return res.data;
  },

  getValidationReport: async (datasetId: string, versionTag?: string): Promise<ValidationReport> => {
    const params = versionTag ? { target_version: versionTag } : {};
    const res = await apiClient.get<ValidationReport>(`/api/v1/datasets/${datasetId}/validation-report`, { params });
    return res.data;
  },

  getCriticReport: async (datasetId: string): Promise<CriticReport> => {
    const res = await apiClient.get<CriticReport>(`/api/v1/datasets/${datasetId}/critic-report`);
    return res.data;
  },

  // Phase 6 Endpoints: ML/DL Readiness Assessment & Human Gate 2
  assessReadiness: async (datasetId: string, versionTag?: string): Promise<ReadinessReport> => {
    const params = versionTag ? { version_tag: versionTag } : {};
    const res = await apiClient.post<ReadinessReport>(`/api/v1/datasets/${datasetId}/readiness`, null, { params });
    return res.data;
  },

  getReadinessReport: async (datasetId: string): Promise<ReadinessReport> => {
    const res = await apiClient.get<ReadinessReport>(`/api/v1/datasets/${datasetId}/readiness-report`);
    return res.data;
  },

  submitGate2Decision: async (datasetId: string, payload: Gate2ApprovalPayload): Promise<Gate2StatusResponse> => {
    const res = await apiClient.post<Gate2StatusResponse>(`/api/v1/datasets/${datasetId}/gate-2`, payload);
    return res.data;
  },

  getGate2Status: async (datasetId: string): Promise<Gate2StatusResponse> => {
    const res = await apiClient.get<Gate2StatusResponse>(`/api/v1/datasets/${datasetId}/gate-2`);
    return res.data;
  },

  getFinalDataset: async (datasetId: string): Promise<FinalDatasetResponse> => {
    const res = await apiClient.get<FinalDatasetResponse>(`/api/v1/datasets/${datasetId}/final`);
    return res.data;
  },

  // Phase 7 Endpoints: Lineage, Audit & PDF Reporting
  getAuditReport: async (datasetId: string): Promise<AuditReport> => {
    const res = await apiClient.get<AuditReport>(`/api/v1/datasets/${datasetId}/audit-report`);
    return res.data;
  },

  getAuditReportPdfUrl: (datasetId: string): string => {
    return `/api/v1/datasets/${datasetId}/audit-report/pdf`;
  },

  getDatasetLineage: async (datasetId: string): Promise<DatasetLineageResponse> => {
    const res = await apiClient.get<DatasetLineageResponse>(`/api/v1/datasets/${datasetId}/lineage`);
    return res.data;
  },

  getAuditEvents: async (datasetId: string): Promise<AuditEventItem[]> => {
    const res = await apiClient.get<AuditEventItem[]>(`/api/v1/datasets/${datasetId}/audit-events`);
    return res.data;
  },

  // Phase 8 Endpoints: Downstream ML Evaluation & Benchmarking
  runMLEvaluation: async (datasetId: string, payload: EvaluationConfig): Promise<MLEvaluationResponse> => {
    const res = await apiClient.post<MLEvaluationResponse>(`/api/v1/datasets/${datasetId}/ml-evaluation`, payload);
    return res.data;
  },

  getLatestMLEvaluation: async (datasetId: string): Promise<MLEvaluationResponse> => {
    const res = await apiClient.get<MLEvaluationResponse>(`/api/v1/datasets/${datasetId}/ml-evaluation`);
    return res.data;
  },

  getMLEvaluationById: async (datasetId: string, evaluationId: string): Promise<MLEvaluationResponse> => {
    const res = await apiClient.get<MLEvaluationResponse>(`/api/v1/datasets/${datasetId}/ml-evaluation/${evaluationId}`);
    return res.data;
  },

  getMLEvaluationComparison: async (datasetId: string, evaluationId: string): Promise<ComparativeEvaluationResult> => {
    const res = await apiClient.get<ComparativeEvaluationResult>(`/api/v1/datasets/${datasetId}/ml-evaluation/${evaluationId}/comparison`);
    return res.data;
  },
};
