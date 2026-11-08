import { Link, useLocation, useParams } from 'react-router-dom';
import { useSession } from '../../api/sessions';
import { ErrorMessage } from '../../components/ErrorMessage';
import { DecisionsTable, MetricsPanel } from '../../components/SessionAnalytics';
import { Spinner } from '../../components/states';
import { Card, PageHeader } from '../../components/ui';
import { formatDate, formatMoney } from '../../lib/format';

/** Детализация сеанса ученика для преподавателя: динамика показателей и история решений. */
export function StudentSessionPage() {
  const sessionId = Number(useParams().sessionId);
  const student = (useLocation().state as { student?: string } | null)?.student;
  const session = useSession(sessionId);

  if (session.isError) return <ErrorMessage error={session.error} onRetry={() => void session.refetch()} />;
  if (!session.data) return <Spinner />;
  const s = session.data;

  return (
    <>
      <PageHeader
        title={student ? `Решения ученика: ${student}` : 'Решения ученика'}
        subtitle={`${s.scenario.name} · ${formatDate(s.scenario.period_start)} — ${formatDate(s.scenario.period_end)} · текущая дата ${formatDate(s.current_date)} · капитал ${formatMoney(s.capital)}`}
        actions={
          <Link to={`/teacher/scenarios/${s.scenario_id}/leaderboard`} className="btn btn-secondary">
            ← К рейтингу
          </Link>
        }
      />
      <div className="stack">
        <Card title="Динамика показателей">
          <MetricsPanel sessionId={s.id} periodStart={s.scenario.period_start} periodEnd={s.scenario.period_end} />
        </Card>
        <Card title="История решений">
          <DecisionsTable sessionId={s.id} />
        </Card>
      </div>
    </>
  );
}
