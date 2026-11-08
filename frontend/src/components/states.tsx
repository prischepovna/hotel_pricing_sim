import type { ReactNode } from 'react';
import type { UseQueryResult } from '@tanstack/react-query';
import { ErrorMessage } from './ErrorMessage';

export function Spinner({ label = 'Загрузка…' }: { label?: string }) {
  return (
    <div className="state state-loading" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="state state-empty">
      <strong>{title}</strong>
      {children && <p className="muted">{children}</p>}
    </div>
  );
}

interface BoundaryProps<T> {
  query: UseQueryResult<T>;
  children: (data: T) => ReactNode;
  isEmpty?: (data: T) => boolean;
  emptyTitle?: string;
  emptyText?: string;
}

/** Единая обработка состояний запроса: загрузка, ошибка, пусто, данные. */
export function QueryBoundary<T>({ query, children, isEmpty, emptyTitle, emptyText }: BoundaryProps<T>) {
  if (query.isPending) return <Spinner />;
  if (query.isError) return <ErrorMessage error={query.error} onRetry={() => void query.refetch()} />;
  if (isEmpty?.(query.data)) {
    return <EmptyState title={emptyTitle ?? 'Нет данных'}>{emptyText}</EmptyState>;
  }
  return <>{children(query.data)}</>;
}
