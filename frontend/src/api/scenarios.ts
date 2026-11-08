import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './client';
import type {
  AssignIn,
  AssignmentOut,
  LeaderboardRow,
  MyScenarioOut,
  ScenarioIn,
  ScenarioOut,
} from './types';

export interface ScenariosQuery {
  q?: string;
  limit: number;
  offset: number;
}

export function useScenarios(query: ScenariosQuery) {
  return useQuery({
    queryKey: ['scenarios', query],
    queryFn: () => api.get<ScenarioOut[]>('/scenarios', { ...query }),
    placeholderData: keepPreviousData,
  });
}

export function useScenario(id: number | null) {
  return useQuery({
    queryKey: ['scenario', id],
    queryFn: () => api.get<ScenarioOut>(`/scenarios/${id}`),
    enabled: id !== null,
  });
}

export function useSaveScenario() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id?: number; data: ScenarioIn }) =>
      id === undefined
        ? api.post<ScenarioOut>('/scenarios', data)
        : api.put<ScenarioOut>(`/scenarios/${id}`, data),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['scenarios'] });
      void qc.invalidateQueries({ queryKey: ['scenario'] });
    },
  });
}

export function useDeleteScenario() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/scenarios/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['scenarios'] }),
  });
}

export function useAssignments(scenarioId: number | null) {
  return useQuery({
    queryKey: ['assignments', scenarioId],
    queryFn: () => api.get<AssignmentOut[]>(`/scenarios/${scenarioId}/assignments`),
    enabled: scenarioId !== null,
  });
}

export function useAssign(scenarioId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: AssignIn) => api.post<AssignmentOut>(`/scenarios/${scenarioId}/assign`, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['assignments', scenarioId] }),
  });
}

export function useRemoveAssignment(scenarioId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (assignmentId: number) =>
      api.delete(`/scenarios/${scenarioId}/assignments/${assignmentId}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['assignments', scenarioId] }),
  });
}

export function useLeaderboard(scenarioId: number, groupId?: number) {
  return useQuery({
    queryKey: ['leaderboard', scenarioId, groupId ?? null],
    queryFn: () =>
      api.get<LeaderboardRow[]>(`/scenarios/${scenarioId}/leaderboard`, { group_id: groupId }),
  });
}

export function useMyScenarios() {
  return useQuery({ queryKey: ['my-scenarios'], queryFn: () => api.get<MyScenarioOut[]>('/me/scenarios') });
}
