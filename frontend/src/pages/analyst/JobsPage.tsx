import { useState } from 'react';
import { isJobPending, useJobAction, useJobs } from '../../api/analytics';
import type { JobOut, JobStatus } from '../../api/types';
import { SelectField } from '../../components/fields';
import { QueryBoundary } from '../../components/states';
import { useToast } from '../../components/Toast';
import { Badge, PageHeader } from '../../components/ui';
import { formatDateTime } from '../../lib/format';

const STATUS: Record<JobStatus, { label: string; tone: 'neutral' | 'info' | 'success' | 'danger' | 'warning' }> = {
  queued: { label: 'В очереди', tone: 'warning' },
  running: { label: 'Выполняется', tone: 'info' },
  completed: { label: 'Завершена', tone: 'success' },
  failed: { label: 'Ошибка', tone: 'danger' },
  cancelled: { label: 'Отменена', tone: 'neutral' },
};

function JobActions({ job }: { job: JobOut }) {
  const toast = useToast();
  const cancel = useJobAction('cancel');
  const retry = useJobAction('retry');
  const run = (m: typeof cancel, text: string) =>
    m.mutate(job.id, { onSuccess: () => toast.success(text), onError: (err) => toast.error(err) });
  return (
    <>
      {isJobPending(job.status) && (
        <button type="button" className="btn btn-secondary btn-sm" disabled={cancel.isPending} onClick={() => run(cancel, `Задача №${job.id} отменена`)}>
          Отменить
        </button>
      )}
      {(job.status === 'failed' || job.status === 'cancelled') && (
        <button type="button" className="btn btn-secondary btn-sm" disabled={retry.isPending} onClick={() => run(retry, `Задача №${job.id} запущена повторно`)}>
          Повторить
        </button>
      )}
    </>
  );
}

export function JobsPage() {
  const [status, setStatus] = useState('');
  const jobs = useJobs((status || undefined) as JobStatus | undefined);

  return (
    <>
      <PageHeader title="Задачи обучения" subtitle="Статус обновляется автоматически, пока есть задачи в очереди или в работе" />
      <div className="filters">
        <SelectField label="Статус" value={status} onChange={(e) => setStatus(e.target.value)} placeholder="Все" options={(Object.keys(STATUS) as JobStatus[]).map((s) => ({ value: s, label: STATUS[s].label }))} />
      </div>
      <QueryBoundary query={jobs} isEmpty={(d) => d.length === 0} emptyTitle="Задач нет" emptyText="Запустите обучение на странице «Модели».">
        {(rows) => (
          <div className="table-wrap" aria-live="polite">
            <table className="table">
              <caption className="sr-only">Задачи обучения моделей</caption>
              <thead>
                <tr>
                  <th scope="col" className="num">№</th>
                  <th scope="col">Статус</th>
                  <th scope="col" className="num">Датасет</th>
                  <th scope="col" className="num">Модель</th>
                  <th scope="col" className="num">Попытка</th>
                  <th scope="col">Создана</th>
                  <th scope="col">Завершена</th>
                  <th scope="col">Ошибка</th>
                  <th scope="col"><span className="sr-only">Действия</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((j) => (
                  <tr key={j.id}>
                    <td className="num">{j.id}</td>
                    <td>
                      <Badge tone={STATUS[j.status].tone}>{STATUS[j.status].label}</Badge>
                      {isJobPending(j.status) && <span className="spinner spinner-inline" aria-hidden="true" />}
                    </td>
                    <td className="num">{j.dataset_id ?? '—'}</td>
                    <td className="num">{j.model_id ?? '—'}</td>
                    <td className="num">{j.attempt}</td>
                    <td>{formatDateTime(j.created_at)}</td>
                    <td>{j.finished_at ? formatDateTime(j.finished_at) : '—'}</td>
                    <td className="small">{j.error_message ?? '—'}</td>
                    <td className="actions">
                      <JobActions job={j} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </QueryBoundary>
    </>
  );
}
