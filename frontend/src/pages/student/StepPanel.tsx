import { useStep } from '../../api/sessions';
import type { SessionOut } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { useToast } from '../../components/Toast';
import { Card } from '../../components/ui';
import { formatDate, formatMoney, formatNumber, formatPercent } from '../../lib/format';

/** Кнопка «Выполнить шаг» и результат последнего шага. Ошибки (503/409/422) выводятся понятным текстом. */
export function StepPanel({ session, roomNames }: { session: SessionOut; roomNames: Map<number, string> }) {
  const toast = useToast();
  const step = useStep(session.id);
  const active = session.status === 'active';

  const run = () =>
    step.mutate(undefined, {
      onSuccess: (res) =>
        toast.success(res.status === 'completed' ? 'Последний шаг выполнен, сценарий завершён' : `Шаг за ${formatDate(res.date)} выполнен`),
    });

  return (
    <Card
      title="Шаг симуляции"
      actions={
        <button type="button" className="btn btn-primary" onClick={run} disabled={!active || step.isPending} aria-busy={step.isPending}>
          {step.isPending ? 'Выполняется…' : `Выполнить шаг за ${formatDate(session.current_date)}`}
        </button>
      }
    >
      {session.status === 'completed' && <p>Период сценария завершён. Доступен итоговый отчёт.</p>}
      {session.status === 'active' && !step.data && !step.isError && <p className="muted">Проверьте цены и ограничения, затем выполните шаг: система запросит прогноз спроса и рассчитает бронирования.</p>}
      {step.isPending && (
        <div className="state state-loading" role="status">
          <span className="spinner" aria-hidden="true" />
          <span>Идёт расчёт шага, ожидайте ответа модели…</span>
        </div>
      )}
      {step.isError && <ErrorMessage error={step.error} onRetry={active ? run : undefined} />}
      {step.data && (
        <div className="table-wrap">
          <table className="table">
            <caption>Результаты шага за {formatDate(step.data.date)}</caption>
            <thead>
              <tr>
                <th scope="col">Категория</th>
                <th scope="col" className="num">Цена</th>
                <th scope="col" className="num">Прогноз</th>
                <th scope="col" className="num">Бронирования</th>
                <th scope="col" className="num">Загрузка</th>
                <th scope="col" className="num">Выручка</th>
                <th scope="col" className="num">Прибыль</th>
              </tr>
            </thead>
            <tbody>
              {step.data.results.map((r) => (
                <tr key={r.room_type_id}>
                  <th scope="row">{roomNames.get(r.room_type_id) ?? `Категория ${r.room_type_id}`}</th>
                  <td className="num">{formatMoney(r.price)}</td>
                  <td className="num">{formatNumber(r.forecast_demand)}</td>
                  <td className="num">
                    {r.bookings} / {r.capacity}
                  </td>
                  <td className="num">{formatPercent(r.occupancy)}</td>
                  <td className="num">{formatMoney(r.revenue)}</td>
                  <td className="num">{formatMoney(r.profit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
