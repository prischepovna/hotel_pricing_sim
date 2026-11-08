import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './client';
import type { MarketEventIn, MarketEventOut, RoomTypeIn, RoomTypeOut } from './types';

export function useRoomTypes() {
  return useQuery({ queryKey: ['room-types'], queryFn: () => api.get<RoomTypeOut[]>('/room-types') });
}

export function useSaveRoomType() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id?: number; data: RoomTypeIn }) =>
      id === undefined
        ? api.post<RoomTypeOut>('/room-types', data)
        : api.put<RoomTypeOut>(`/room-types/${id}`, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['room-types'] }),
  });
}

export function useDeleteRoomType() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/room-types/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['room-types'] }),
  });
}

export function useMarketEvents() {
  return useQuery({
    queryKey: ['market-events'],
    queryFn: () => api.get<MarketEventOut[]>('/market-events'),
  });
}

export function useSaveMarketEvent() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id?: number; data: MarketEventIn }) =>
      id === undefined
        ? api.post<MarketEventOut>('/market-events', data)
        : api.put<MarketEventOut>(`/market-events/${id}`, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['market-events'] }),
  });
}

export function useDeleteMarketEvent() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/market-events/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['market-events'] }),
  });
}
