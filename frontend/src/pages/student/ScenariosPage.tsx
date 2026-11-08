import { Link, useNavigate } from 'react-router-dom';
import { useCreateSession } from '../../api/sessions';
import { useMyScenarios } from '../../api/scenarios';
import type { MyScenarioOut, SessionStatus } from '../../api/types';
import { useToast } from '../../components/Toast';
import { QueryBoundary } from '../../components/states';
import { Badge, PageHeader } from '../../components/ui';
import { formatDate } from '../../lib/format';

const STATUS_LABEL: Record<SessionStatus, string> = {
  setup: 'Настройка отеля',
  active: 'В процессе',
  completed: 'Завершён',
};

function ScenarioCard({ item }: { item: MyScenarioOut }) {
  const navigate = useNavigate();
  const toast = useToast();
  const create = useCreateSession();
  const { scenario, deadline, session_id: sessionId, session_status: status } = item;

  const start = () =>
    create.mutate(scenario.id, {
      onSuccess: (s) => navigate(`/student/sessions/${s.id}/setup`),
      onError: (err) => toast.error(err),
    });

  const target = sessionId === null ? null : status === 'setup' ? `/student/sessions/${sessionId}/setup` : `/student/sessions/${sessionId}`;

  return (
    <article className="card scenario-card">
      <div className="card-head">
        <h2>{scenario.name}</h2>
        {status ? <Badge tone={status === 'completed' ? 'success' : status === 'active' ? 'info' : 'warning'}>{STATUS_LABEL[status]}</Badge> : <Badge>Не начат</Badge>}
      </div>
      {scenario.description && <p>{scenario.description}</p>}
      <dl className="meta">
        <div>
          <dt>Период</dt>
          <dd>
            {formatDate(scenario.period_start)} — {formatDate(scenario.period_end)}
          </dd>
        </div>
        <div>
          <dt>Срок сдачи</dt>
          <dd>{deadline ? formatDate(deadline) : 'не задан'}</dd>
        </div>
        <div>
          <dt>События</dt>
          <dd>{scenario.events.length}</dd>
        </div>
      </dl>
      {target ? (
        <Link to={target} className="btn btn-primary">
          {status === 'completed' ? 'Открыть результаты' : 'Продолжить'}
        </Link>
      ) : (
        <button type="button" className="btn btn-primary" onClick={start} disabled={create.isPending}>
          {create.isPending ? 'Создание…' : 'Начать сценарий'}
        </button>
      )}
    </article>
  );
}

export function StudentScenariosPage() {
  const scenarios = useMyScenarios();
  return (
    <>
      <PageHeader title="Мои сценарии" subtitle="Сценарии, назначенные вам преподавателем" />
      <QueryBoundary query={scenarios} isEmpty={(d) => d.length === 0} emptyTitle="Сценариев пока нет" emptyText="Преподаватель ещё не назначил вам ни одного сценария.">
        {(items) => (
          <div className="cards">
            {items.map((item) => (
              <ScenarioCard key={item.scenario.id} item={item} />
            ))}
          </div>
        )}
      </QueryBoundary>
    </>
  );
}
