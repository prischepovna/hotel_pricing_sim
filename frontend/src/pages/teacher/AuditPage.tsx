import { useDeferredValue, useState } from 'react';
import { useAudit } from '../../api/users';
import { TextField } from '../../components/fields';
import { QueryBoundary } from '../../components/states';
import { PageHeader, Pagination } from '../../components/ui';
import { formatDateTime } from '../../lib/format';

const LIMIT = 30;

export function AuditPage() {
  const [action, setAction] = useState('');
  const [userId, setUserId] = useState('');
  const [offset, setOffset] = useState(0);
  const deferredAction = useDeferredValue(action);
  const uid = Number(userId);
  const audit = useAudit({
    action: deferredAction.trim() || undefined,
    user_id: Number.isInteger(uid) && uid > 0 ? uid : undefined,
    limit: LIMIT,
    offset,
  });

  return (
    <>
      <PageHeader title="Журнал аудита" subtitle="Вход, блокировки, назначения, обучение и публикация моделей" />
      <div className="filters">
        <TextField
          label="Действие"
          placeholder="Например, user.block"
          value={action}
          onChange={(e) => {
            setAction(e.target.value);
            setOffset(0);
          }}
        />
        <TextField
          label="ID пользователя"
          inputMode="numeric"
          value={userId}
          onChange={(e) => {
            setUserId(e.target.value);
            setOffset(0);
          }}
        />
      </div>
      <QueryBoundary query={audit} isEmpty={(d) => d.length === 0 && offset === 0} emptyTitle="Записей не найдено">
        {(rows) => (
          <>
            <div className="table-wrap">
              <table className="table">
                <caption className="sr-only">Журнал аудита</caption>
                <thead>
                  <tr>
                    <th scope="col">Время</th>
                    <th scope="col">Пользователь</th>
                    <th scope="col">Действие</th>
                    <th scope="col">Объект</th>
                    <th scope="col">Подробности</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.id}>
                      <td>{formatDateTime(r.created_at)}</td>
                      <td>{r.user_id ?? '—'}</td>
                      <td><code>{r.action}</code></td>
                      <td>{r.entity_type ? `${r.entity_type} #${r.entity_id ?? '—'}` : '—'}</td>
                      <td className="small">{r.details ? JSON.stringify(r.details) : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination offset={offset} limit={LIMIT} count={rows.length} onChange={setOffset} />
          </>
        )}
      </QueryBoundary>
    </>
  );
}
