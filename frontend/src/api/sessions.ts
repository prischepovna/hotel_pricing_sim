import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { QueryClient } from '@tanstack/react-query';
import { api } from './client';
import type {
  ConstraintIn,
  ConstraintOut,
  DecisionRow,
  ForecastIn,
  ForecastOut,
  HotelIn,
  MetricsOut,
  MetricsQuery,
  PriceOut,
  PriceSetIn,
  ReportOut,
  RoomOut,
  SessionOut,
  StepOut,
} from './types';

export function useSession(id: number) {
  return useQuery({ queryKey: ['session', id], queryFn: () => api.get<SessionOut>(`/sessions/${id}`) });
}

export function useCreateSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (scenarioId: number) => api.post<SessionOut>('/sessions', { scenario_id: scenarioId }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['my-scenarios'] }),
  });
}

export function useHotel(sessionId: number) {
  return useQuery({
    queryKey: ['hotel', sessionId],
    queryFn: () => api.get<RoomOut[]>(`/sessions/${sessionId}/hotel`),
  });
}

function invalidateSession(qc: QueryClient, sessionId: number): void {
  for (const key of ['session', 'hotel', 'prices', 'constraints', 'metrics', 'decisions', 'my-scenarios']) {
    void qc.invalidateQueries({ queryKey: [key] });
  }
  void qc.invalidateQueries({ queryKey: ['report', sessionId] });
}

export function useConfigureHotel(sessionId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: HotelIn) => api.put<RoomOut[]>(`/sessions/${sessionId}/hotel`, data),
    onSuccess: () => invalidateSession(qc, sessionId),
  });
}

export function usePrices(sessionId: number, dateFrom: string, dateTo: string) {
  return useQuery({
    queryKey: ['prices', sessionId, dateFrom, dateTo],
    queryFn: () =>
      api.get<PriceOut[]>(`/sessions/${sessionId}/prices`, { date_from: dateFrom, date_to: dateTo }),
    enabled: Boolean(dateFrom && dateTo),
  });
}

export function useSetPrices(sessionId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: PriceSetIn) =>
      api.put<{ updated_days: number }>(`/sessions/${sessionId}/prices`, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['prices', sessionId] }),
  });
}

export function useConstraints(sessionId: number) {
  return useQuery({
    queryKey: ['constraints', sessionId],
    queryFn: () => api.get<ConstraintOut[]>(`/sessions/${sessionId}/constraints`),
  });
}

export function useSetConstraint(sessionId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: ConstraintIn) =>
      api.put<ConstraintOut>(`/sessions/${sessionId}/constraints`, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['constraints', sessionId] }),
  });
}

export function useForecast(sessionId: number) {
  return useMutation({
    mutationFn: (data: ForecastIn) => api.post<ForecastOut>(`/sessions/${sessionId}/forecast`, data),
  });
}

export function useStep(sessionId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post<StepOut>(`/sessions/${sessionId}/step`),
    onSuccess: () => invalidateSession(qc, sessionId),
  });
}

export function useMetrics(sessionId: number, query: MetricsQuery = {}) {
  return useQuery({
    queryKey: ['metrics', sessionId, query],
    queryFn: () => api.get<MetricsOut>(`/sessions/${sessionId}/metrics`, { ...query }),
  });
}

export function useReport(sessionId: number, enabled: boolean) {
  return useQuery({
    queryKey: ['report', sessionId],
    queryFn: () => api.get<ReportOut>(`/sessions/${sessionId}/report`),
    enabled,
    retry: false,
  });
}

export function useDecisions(sessionId: number) {
  return useQuery({
    queryKey: ['decisions', sessionId],
    queryFn: () => api.get<DecisionRow[]>(`/sessions/${sessionId}/decisions`),
  });
}

/** Скачивает отчёт CSV через авторизованный запрос и сохраняет файл. */
export async function downloadReportCsv(sessionId: number): Promise<void> {
  const blob = await api.blob(`/sessions/${sessionId}/report.csv`);
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `report_${sessionId}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
