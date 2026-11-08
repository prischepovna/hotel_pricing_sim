import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useLeaderboard, useScenario } from '../../api/scenarios';
import { useGroups } from '../../api/users';
import type { SessionStatus } from '../../api/types';
import { SelectField } from '../../components/fields';
import { QueryBoundary } from '../../components/states';
import { Badge, PageHeader } from '../../components/ui';
import { formatMoney, formatPercent } from '../../lib/format';

const STATUS: Record<SessionStatus, string> = { setup: 'Настройка', active: 'В процессе', completed: 'Завершён' };

export function LeaderboardPage() {
  const scenarioId = Number(useParams().scenarioId);
  const [groupId, setGroupId] = useState('');
  const scenario = useScenario(scenarioId);
  const groups = useGroups();
  const board = useLeaderboard(scenarioId, groupId ? Number(groupId) : undefined);

  return (
    <>
      <PageHeader
        title="Рейтинг учеников"
        subtitle={scenario.data ? `Сценарий «${scenario.data.name}»` : undefined}
        actions={
          <Link to={`/teacher/scenarios/${scenarioId}`} className="btn btn-secondary">
            К сценарию
          </Link>
        }
      />
      <div className="filters">
        <SelectField label="Группа" value={groupId} onChange={(e) => setGroupId(e.target.value)} placeholder="Все группы" options={(groups.data ?? []).map((g) => ({ value: g.id, label: g.name }))} />
      </div>
      <QueryBoundary query={board} isEmpty={(d) => d.length === 0} emptyTitle="Данных пока нет" emptyText="Ученики ещё не начали проходить этот сценарий.">
        {(rows) => (
          <div className="table-wrap">
            <table className="table">
              <caption className="sr-only">Рейтинг по прибыли</caption>
              <thead>
                <tr>
                  <th scope="col" className="num">№</th>
                  <th scope="col">Ученик</th>
                  <th scope="col">Статус</th>
                  <th scope="col" className="num">Дней сыграно</th>
                  <th scope="col" className="num">Прибыль</th>
                  <th scope="col" className="num">RevPAR</th>
                  <th scope="col" className="num">OCC</th>
                  <th scope="col"><span className="sr-only">Действия</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.session_id}>
                    <td className="num">{r.rank}</td>
                    <th scope="row">{r.full_name}</th>
                    <td><Badge tone={r.status === 'completed' ? 'success' : r.status === 'active' ? 'info' : 'warning'}>{STATUS[r.status]}</Badge></td>
                    <td className="num">{r.days_played}</td>
                    <td className="num">{formatMoney(r.profit)}</td>
                    <td className="num">{formatMoney(r.revpar)}</td>
                    <td className="num">{formatPercent(r.occupancy)}</td>
                    <td className="actions">
                      <Link to={`/teacher/sessions/${r.session_id}`} state={{ student: r.full_name, scenarioId }} className="btn btn-secondary btn-sm">
                        История решений
                      </Link>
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
