import { useDeferredValue, useState } from 'react';
import { Link } from 'react-router-dom';
import { useDeleteScenario, useScenarios } from '../../api/scenarios';
import type { ScenarioOut } from '../../api/types';
import { TextField } from '../../components/fields';
import { ConfirmDialog } from '../../components/Modal';
import { QueryBoundary } from '../../components/states';
import { useToast } from '../../components/Toast';
import { PageHeader, Pagination } from '../../components/ui';
import { formatDate } from '../../lib/format';

const LIMIT = 20;

export function TeacherScenariosPage() {
  const toast = useToast();
  const remove = useDeleteScenario();
  const [q, setQ] = useState('');
  const [offset, setOffset] = useState(0);
  const [toDelete, setToDelete] = useState<ScenarioOut | null>(null);
  const deferredQ = useDeferredValue(q);
  const scenarios = useScenarios({ q: deferredQ.trim() || undefined, limit: LIMIT, offset });

  const confirm = () => {
    if (!toDelete) return;
    remove.mutate(toDelete.id, {
      onSuccess: () => toast.success('Сценарий удалён'),
      onError: (err) => toast.error(err),
      onSettled: () => setToDelete(null),
    });
  };

  return (
    <>
      <PageHeader
        title="Сценарии"
        subtitle="Конструктор сценариев, назначения и рейтинг учеников"
        actions={
          <Link to="/teacher/scenarios/new" className="btn btn-primary">
            Создать сценарий
          </Link>
        }
      />
      <div className="filters">
        <TextField
          label="Поиск по названию"
          type="search"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOffset(0);
          }}
        />
      </div>
      <QueryBoundary query={scenarios} isEmpty={(d) => d.length === 0 && offset === 0} emptyTitle="Сценариев пока нет" emptyText="Создайте первый сценарий в конструкторе.">
        {(rows) => (
          <>
            <div className="table-wrap">
              <table className="table">
                <caption className="sr-only">Список сценариев</caption>
                <thead>
                  <tr>
                    <th scope="col">Название</th>
                    <th scope="col">Период</th>
                    <th scope="col" className="num">Событий</th>
                    <th scope="col"><span className="sr-only">Действия</span></th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((s) => (
                    <tr key={s.id}>
                      <th scope="row">{s.name}</th>
                      <td>
                        {formatDate(s.period_start)} — {formatDate(s.period_end)}
                      </td>
                      <td className="num">{s.events.length}</td>
                      <td className="actions">
                        <Link to={`/teacher/scenarios/${s.id}`} className="btn btn-secondary btn-sm">
                          Изменить и назначить
                        </Link>
                        <Link to={`/teacher/scenarios/${s.id}/leaderboard`} className="btn btn-secondary btn-sm">
                          Рейтинг
                        </Link>
                        <button type="button" className="btn btn-secondary btn-sm" onClick={() => setToDelete(s)}>
                          Удалить
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination offset={offset} limit={LIMIT} count={rows.length} onChange={setOffset} />
          </>
        )}
      </QueryBoundary>
      {toDelete && <ConfirmDialog title="Удалить сценарий?" message={`Сценарий «${toDelete.name}» будет удалён вместе с назначениями.`} confirmLabel="Удалить" danger busy={remove.isPending} onConfirm={confirm} onCancel={() => setToDelete(null)} />}
    </>
  );
}
