import { useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { useConstraints, useHotel, useMetrics, useSession } from '../../api/sessions';
import type { SessionOut } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { DecisionsTable, MetricsPanel } from '../../components/SessionAnalytics';
import { Spinner } from '../../components/states';
import { Badge, Card, KpiCard, PageHeader, TabPanel, Tabs } from '../../components/ui';
import { formatDate, formatMoney, formatPercent } from '../../lib/format';
import { ConstraintsPanel } from './ConstraintsPanel';
import { ForecastPanel } from './ForecastPanel';
import { PriceCalendar } from './PriceCalendar';
import { PriceRangeForm } from './PriceRangeForm';
import { StepPanel } from './StepPanel';

const TABS = [
  { id: 'overview', label: 'Динамика' },
  { id: 'prices', label: 'Цены и ограничения' },
  { id: 'forecast', label: 'Прогноз спроса' },
  { id: 'history', label: 'История решений' },
];

function Kpis({ session }: { session: SessionOut }) {
  const metrics = useMetrics(session.id);
  const t = metrics.data?.totals;
  const noSteps = !t || t.days === 0;
  return (
    <div className="kpis" aria-label="Ключевые показатели">
      <KpiCard label="Текущая дата" value={formatDate(session.current_date)} hint={`Период до ${formatDate(session.scenario.period_end)}`} />
      <KpiCard label="OCC, загрузка" value={noSteps ? '—' : formatPercent(t.occupancy)} />
      <KpiCard label="ADR" value={noSteps ? '—' : formatMoney(t.adr)} />
      <KpiCard label="RevPAR" value={noSteps ? '—' : formatMoney(t.revpar)} />
      <KpiCard label="Прибыль" value={noSteps ? '—' : formatMoney(t.profit)} hint={noSteps ? 'Пока нет выполненных шагов' : `За ${t.days} сут.`} />
      <KpiCard label="Капитал" value={formatMoney(session.capital)} hint={`Начальный: ${formatMoney(session.initial_capital)}`} />
    </div>
  );
}

function PricesTab({ session }: { session: SessionOut }) {
  const hotel = useHotel(session.id);
  const constraints = useConstraints(session.id);
  const failed = [hotel, constraints].find((q) => q.isError);
  if (failed) return <ErrorMessage error={failed.error} onRetry={() => void failed.refetch()} />;
  if (!hotel.data || !constraints.data) return <Spinner />;
  const editable = session.status === 'active';
  return (
    <div className="stack">
      <Card title="Ограничения">
        <ConstraintsPanel sessionId={session.id} rooms={hotel.data} constraints={constraints.data} editable={editable} />
      </Card>
      {editable && (
        <Card title="Массовое назначение цены">
          <PriceRangeForm sessionId={session.id} rooms={hotel.data} constraints={constraints.data} minDate={session.current_date} maxDate={session.scenario.period_end} />
        </Card>
      )}
      <Card title="Календарь цен">
        <PriceCalendar session={session} rooms={hotel.data} constraints={constraints.data} />
      </Card>
    </div>
  );
}

function ForecastTab({ session }: { session: SessionOut }) {
  const hotel = useHotel(session.id);
  if (hotel.isError) return <ErrorMessage error={hotel.error} onRetry={() => void hotel.refetch()} />;
  if (!hotel.data) return <Spinner />;
  return <ForecastPanel session={session} rooms={hotel.data} />;
}

export function SessionPage() {
  const sessionId = Number(useParams().sessionId);
  const session = useSession(sessionId);
  const hotel = useHotel(sessionId);
  const [tab, setTab] = useState('overview');

  if (session.isError) return <ErrorMessage error={session.error} onRetry={() => void session.refetch()} />;
  if (!session.data) return <Spinner />;
  const s = session.data;
  if (s.status === 'setup') return <Navigate to={`/student/sessions/${s.id}/setup`} replace />;
  const roomNames = new Map((hotel.data ?? []).map((r) => [r.room_type_id, r.room_type.name]));

  return (
    <>
      <PageHeader
        title={s.scenario.name}
        subtitle={`${formatDate(s.scenario.period_start)} — ${formatDate(s.scenario.period_end)}`}
        actions={
          <>
            <Badge tone={s.status === 'completed' ? 'success' : 'info'}>{s.status === 'completed' ? 'Завершён' : 'В процессе'}</Badge>
            <Link to={`/student/sessions/${s.id}/report`} className="btn btn-secondary">
              Итоговый отчёт
            </Link>
          </>
        }
      />
      <div className="stack">
        <Kpis session={s} />
        <StepPanel session={s} roomNames={roomNames} />
        <Tabs items={TABS} active={tab} onChange={setTab} />
        <TabPanel id={tab}>
          {tab === 'overview' && <MetricsPanel sessionId={s.id} periodStart={s.scenario.period_start} periodEnd={s.scenario.period_end} />}
          {tab === 'prices' && <PricesTab session={s} />}
          {tab === 'forecast' && <ForecastTab session={s} />}
          {tab === 'history' && <DecisionsTable sessionId={s.id} />}
        </TabPanel>
      </div>
    </>
  );
}
