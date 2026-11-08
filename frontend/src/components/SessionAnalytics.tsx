import { useMemo, useState } from 'react';
import { useDecisions, useHotel, useMetrics } from '../api/sessions';
import type { MetricsQuery } from '../api/types';
import { formatDate, formatDateShort, formatMoney, formatNumber, formatPercent } from '../lib/format';
import { LineChartCard } from './charts';
import { SelectField, TextField } from './fields';
import { EmptyState, QueryBoundary } from './states';

interface PanelProps {
  sessionId: number;
  periodStart: string;
  periodEnd: string;
}

/** Графики динамики OCC / ADR / RevPAR / прибыли с фильтрами по датам и категории. */
export function MetricsPanel({ sessionId, periodStart, periodEnd }: PanelProps) {
  const [roomTypeId, setRoomTypeId] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const hotel = useHotel(sessionId);

  const query = useMemo<MetricsQuery>(
    () => ({
      room_type_id: roomTypeId ? Number(roomTypeId) : undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
    }),
    [roomTypeId, dateFrom, dateTo],
  );
  const metrics = useMetrics(sessionId, query);

  return (
    <div className="stack">
      <div className="filters">
        <SelectField
          label="Категория номеров"
          value={roomTypeId}
          onChange={(e) => setRoomTypeId(e.target.value)}
          placeholder="Все категории"
          options={(hotel.data ?? []).map((r) => ({ value: r.room_type_id, label: r.room_type.name }))}
        />
        <TextField label="С даты" type="date" min={periodStart} max={periodEnd} value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        <TextField label="По дату" type="date" min={periodStart} max={periodEnd} value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
      </div>
      <QueryBoundary query={metrics} isEmpty={(d) => d.points.length === 0} emptyTitle="Нет данных для графиков" emptyText="Показатели появятся после выполнения первого шага симуляции.">
        {(data) => {
          const rows = data.points.map((p) => ({ ...p }));
          return (
            <div className="grid-2">
              <LineChartCard title="Загрузка (OCC)" data={rows} xKey="date" xFormat={formatDateShort} series={[{ key: 'occupancy', label: 'OCC' }]} yFormat={formatPercent} />
              <LineChartCard title="Средняя цена номера (ADR)" data={rows} xKey="date" xFormat={formatDateShort} series={[{ key: 'adr', label: 'ADR' }]} yFormat={formatMoney} />
              <LineChartCard title="Доход на доступный номер (RevPAR)" data={rows} xKey="date" xFormat={formatDateShort} series={[{ key: 'revpar', label: 'RevPAR' }]} yFormat={formatMoney} />
              <LineChartCard title="Прибыль за сутки" data={rows} xKey="date" xFormat={formatDateShort} series={[{ key: 'profit', label: 'Прибыль' }]} yFormat={formatMoney} />
            </div>
          );
        }}
      </QueryBoundary>
    </div>
  );
}

const PAGE = 50;

/** История решений: цена, спрос и результат по каждой дате и категории. */
export function DecisionsTable({ sessionId }: { sessionId: number }) {
  const decisions = useDecisions(sessionId);
  const [shown, setShown] = useState(PAGE);

  return (
    <QueryBoundary query={decisions} isEmpty={(d) => d.length === 0} emptyTitle="История решений пуста" emptyText="Решения появятся после выполнения шагов.">
      {(rows) => {
        const sorted = [...rows].sort((a, b) => (a.date === b.date ? a.room_type.localeCompare(b.room_type, 'ru') : b.date.localeCompare(a.date)));
        return (
          <>
            <div className="table-wrap">
              <table className="table">
                <caption className="sr-only">История ценовых решений</caption>
                <thead>
                  <tr>
                    <th scope="col">Дата</th>
                    <th scope="col">Категория</th>
                    <th scope="col" className="num">Цена</th>
                    <th scope="col" className="num">Прогноз спроса</th>
                    <th scope="col" className="num">Бронирования</th>
                    <th scope="col" className="num">Загрузка</th>
                    <th scope="col" className="num">Выручка</th>
                    <th scope="col" className="num">Прибыль</th>
                  </tr>
                </thead>
                <tbody>
                  {sorted.slice(0, shown).map((r) => (
                    <tr key={`${r.date}-${r.room_type_id}`}>
                      <td>{formatDate(r.date)}</td>
                      <td>{r.room_type}</td>
                      <td className="num">{formatMoney(r.price)}</td>
                      <td className="num">{formatNumber(r.forecast_demand)}</td>
                      <td className="num">{r.bookings}</td>
                      <td className="num">{formatPercent(r.occupancy)}</td>
                      <td className="num">{formatMoney(r.revenue)}</td>
                      <td className="num">{formatMoney(r.profit)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {shown < sorted.length ? (
              <button type="button" className="btn btn-secondary" onClick={() => setShown((n) => n + PAGE)}>
                Показать ещё ({sorted.length - shown})
              </button>
            ) : (
              sorted.length > PAGE && <EmptyState title="Показаны все записи" />
            )}
          </>
        );
      }}
    </QueryBoundary>
  );
}
