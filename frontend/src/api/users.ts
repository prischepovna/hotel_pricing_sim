import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './client';
import type {
  AuditOut,
  GroupIn,
  GroupOut,
  PasswordChange,
  ProfileUpdate,
  UserCreate,
  UserOut,
  UsersQuery,
  UserUpdate,
} from './types';

export function useUpdateProfile() {
  return useMutation({ mutationFn: (data: ProfileUpdate) => api.put<UserOut>('/me', data) });
}

export function useChangePassword() {
  return useMutation({ mutationFn: (data: PasswordChange) => api.post<void>('/me/password', data) });
}

export function useUsers(query: UsersQuery) {
  return useQuery({
    queryKey: ['users', query],
    queryFn: () => api.get<UserOut[]>('/users', { ...query }),
    placeholderData: keepPreviousData,
  });
}

export function useCreateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: UserCreate) => api.post<UserOut>('/users', data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }),
  });
}

export function useUpdateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: UserUpdate }) => api.put<UserOut>(`/users/${id}`, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }),
  });
}

export function useSetUserBlocked() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, blocked }: { id: number; blocked: boolean }) =>
      api.post<UserOut>(`/users/${id}/${blocked ? 'block' : 'unblock'}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }),
  });
}

export function useGroups() {
  return useQuery({ queryKey: ['groups'], queryFn: () => api.get<GroupOut[]>('/groups') });
}

export function useSaveGroup() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id?: number; data: GroupIn }) =>
      id === undefined ? api.post<GroupOut>('/groups', data) : api.put<GroupOut>(`/groups/${id}`, data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['groups'] }),
  });
}

export function useDeleteGroup() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/groups/${id}`),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['groups'] });
      void qc.invalidateQueries({ queryKey: ['users'] });
    },
  });
}

export interface AuditQuery {
  action?: string;
  user_id?: number;
  limit: number;
  offset: number;
}

export function useAudit(query: AuditQuery) {
  return useQuery({
    queryKey: ['audit', query],
    queryFn: () => api.get<AuditOut[]>('/audit', { ...query }),
    placeholderData: keepPreviousData,
  });
}
