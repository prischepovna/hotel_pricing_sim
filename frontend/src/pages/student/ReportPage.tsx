import { Link, useParams } from 'react-router-dom';
import { downloadReportCsv, useReport, useSession } from '../../api/sessions';
import { ErrorMessage } from '../../components/ErrorMessage';
import { Spinner } from '../../components/states';
import { Card, KpiCard, PageHeader } from '../../components/ui';
import { useToast } from '../../components/Toast';
import { formatDate, formatMoney, formatNumber, formatPercent } from '../../lib/format';

export function ReportPage() {
  const sessionId = Number(useParams().sessionId);
  const toast = useToast();
  const session = useSession(sessionId);
  const completed = session.data?.status === 'completed';
  const report = useReport(sessionId, completed);

  if (session.isError) return <ErrorMessage error={session.error} onRetry={() => void session.refetch()} />;
  if (!session.data) return <Spinner />;

  const back = (
    <Link to={`/student/sessions/${sessionId}`} className="btn btn-secondary">
      ← К дашборду
    </Link>
  );

  if (!completed) {
    return (
      <>
        <PageHeader title="Итоговый отчёт" actions={back} />
        <div className="alert alert-info" role="status">
          <div className="alert-body">
            <strong>Отчёт пока недоступен</strong>
            <p>
              Итоговый отчёт формируется после завершения периода сценария. Текущая дата: {formatDate(session.data.current_date)}, конец периода: {formatDate(session.data.scenario.period_end)}.
            </p>
          </div>
        </div>
      </>
    );
  }
  if (report.isError) return <ErrorMessage error={report.error} onRetry={() => void report.refetch()} />;
  if (!report.data) return <Spinner />;
  const r = report.data;
  const diff = r.revpar_vs_market;

  return (
    <>
      <PageHeader
        title={`Итоговый отчёт: ${r.scenario_name}`}
        subtitle={`${formatDate(r.period_start)} — ${formatDate(r.period_end)}`}
        actions={
          <>
            {back}
            <button type="button" className="btn btn-primary" onClick={() => void downloadReportCsv(sessionId).catch((e: unknown) => toast.error(e))}>
              Скачать CSV
            </button>
          </>
        }
      />
      <div className="stack">
        <div className="kpis">
          <KpiCard label="Прибыль" value={formatMoney(r.totals.profit)} />
          <KpiCard label="Выручка" value={formatMoney(r.totals.revenue)} />
          <KpiCard label="OCC" value={formatPercent(r.totals.occupancy)} />
          <KpiCard label="ADR" value={formatMoney(r.totals.adr)} />
          <KpiCard label="RevPAR" value={formatMoney(r.totals.revpar)} hint={`Рынок: ${formatMoney(r.market_revpar)}`} />
          <KpiCard label="RevPAR к рынку" value={`${diff > 0 ? '+' : ''}${formatPercent(diff)}`} hint={diff >= 0 ? 'Лучше рынка' : 'Хуже рынка'} />
          <KpiCard label="Ошибка прогноза (MAE)" value={formatNumber(r.forecast_mae)} />
          <KpiCard label="Капитал" value={formatMoney(r.final_capital)} hint={`Начальный: ${formatMoney(r.initial_capital)}`} />
        </div>
        <Card title="Результаты по категориям номеров">
          <div className="table-wrap">
            <table className="table">
              <caption className="sr-only">Итоги по категориям</caption>
              <thead>
                <tr>
                  <th scope="col">Категория</th>
                  <th scope="col" className="num">Бронирования</th>
                  <th scope="col" className="num">OCC</th>
                  <th scope="col" className="num">ADR</th>
                  <th scope="col" className="num">RevPAR</th>
                  <th scope="col" className="num">Выручка</th>
                  <th scope="col" className="num">Прибыль</th>
                </tr>
              </thead>
              <tbody>
                {r.by_room_type.map((b) => (
                  <tr key={b.room_type_id}>
                    <th scope="row">{b.room_type}</th>
                    <td className="num">{b.totals.bookings}</td>
                    <td className="num">{formatPercent(b.totals.occupancy)}</td>
                    <td className="num">{formatMoney(b.totals.adr)}</td>
                    <td className="num">{formatMoney(b.totals.revpar)}</td>
                    <td className="num">{formatMoney(b.totals.revenue)}</td>
                    <td className="num">{formatMoney(b.totals.profit)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </>
  );
}
