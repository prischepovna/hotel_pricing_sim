import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './client';
import type {
  DatasetOut,
  DatasetStats,
  ImportanceOut,
  JobOut,
  JobStatus,
  ModelMetricOut,
  ModelOut,
  TrainIn,
  TrainOut,
} from './types';

export function useDatasets() {
  return useQuery({
    queryKey: ['datasets'],
    queryFn: () => api.get<DatasetOut[]>('/datasets', { limit: 100 }),
  });
}

export function useDatasetStats(id: number | null) {
  return useQuery({
    queryKey: ['dataset-stats', id],
    queryFn: () => api.get<DatasetStats>(`/datasets/${id}/stats`),
    enabled: id !== null,
  });
}

export function useImportDataset() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ name, file }: { name: string; file: File }) => {
      const form = new FormData();
      form.append('name', name);
      form.append('file', file);
      return api.upload<DatasetOut>('/datasets/import', form);
    },
    onSettled: () => qc.invalidateQueries({ queryKey: ['datasets'] }),
  });
}

export function useModels() {
  return useQuery({ queryKey: ['models'], queryFn: () => api.get<ModelOut[]>('/models', { limit: 100 }) });
}

export function useActiveModel() {
  return useQuery({
    queryKey: ['active-model'],
    queryFn: () => api.get<ModelOut | null>('/models/active'),
  });
}

export function useModelMetrics(id: number | null) {
  return useQuery({
    queryKey: ['model-metrics', id],
    queryFn: () => api.get<ModelMetricOut>(`/models/${id}/metrics`),
    enabled: id !== null,
    retry: false,
  });
}

/** Метрики нескольких версий для сравнения (общий кэш с useModelMetrics). */
export function useModelsMetrics(ids: number[]) {
  return useQueries({
    queries: ids.map((id) => ({
      queryKey: ['model-metrics', id],
      queryFn: () => api.get<ModelMetricOut>(`/models/${id}/metrics`),
      retry: false,
    })),
  });
}

export function useModelImportance(id: number | null) {
  return useQuery({
    queryKey: ['model-importance', id],
    queryFn: () => api.get<ImportanceOut[]>(`/models/${id}/importance`),
    enabled: id !== null,
    retry: false,
  });
}

export function useTrainModel() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: TrainIn) => api.post<TrainOut>('/models/train', data),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['jobs'] });
      void qc.invalidateQueries({ queryKey: ['models'] });
    },
  });
}

export function usePublishModel() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.post<ModelOut>(`/models/${id}/publish`),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['models'] });
      void qc.invalidateQueries({ queryKey: ['active-model'] });
    },
  });
}

export const POLL_INTERVAL_MS = 2500;
export const isJobPending = (status: JobStatus): boolean => status === 'queued' || status === 'running';

/** Список задач; опрашивается каждые 2,5 с, пока есть задачи в статусах queued/running. */
export function useJobs(status?: JobStatus) {
  return useQuery({
    queryKey: ['jobs', status ?? null],
    queryFn: () => api.get<JobOut[]>('/jobs', { status, limit: 100 }),
    refetchInterval: (query) =>
      query.state.data?.some((j) => isJobPending(j.status)) ? POLL_INTERVAL_MS : false,
  });
}

export function useJobAction(action: 'cancel' | 'retry') {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.post<JobOut>(`/jobs/${id}/${action}`),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['jobs'] });
      void qc.invalidateQueries({ queryKey: ['models'] });
    },
  });
}
