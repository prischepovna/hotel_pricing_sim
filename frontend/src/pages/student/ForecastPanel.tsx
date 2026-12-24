import { useState } from 'react';
import type { FormEvent } from 'react';
import { useForecast } from '../../api/sessions';
import type { RoomOut, SessionOut } from '../../api/types';
import { LineChartCard } from '../../components/charts';
import { ErrorMessage } from '../../components/ErrorMessage';
import { SelectField, TextField } from '../../components/fields';
import { Spinner } from '../../components/states';
import { Pill } from '../../components/ui';
import { addDays, formatDate, formatDateShort, formatDecimal, formatMoney, formatNumber, formatPercent, toNumber } from '../../lib/format';
import { hasErrors, validatePrice } from '../../lib/validators';
import type { FormErrors } from '../../lib/validators';

/** Панель прогноза спроса: запрос к ML через backend, график спроса и загрузки. */
export function ForecastPanel({ session, rooms }: { session: SessionOut; rooms: RoomOut[] }) {
  const { period_start: periodStart, period_end: periodEnd } = session.scenario;
  const minDate = session.current_date < periodStart ? periodStart : session.current_date > periodEnd ? periodEnd : session.current_date;
  const defaultTo = addDays(minDate, 6) > periodEnd ? periodEnd : addDays(minDate, 6);
  const forecast = useForecast(session.id);
  const [roomId, setRoomId] = useState(String(rooms[0]?.room_type_id ?? ''));
  const [dateFrom, setDateFrom] = useState(minDate);
  const [dateTo, setDateTo] = useState(defaultTo);
  const [price, setPrice] = useState('');
  const [errors, setErrors] = useState<FormErrors>({});

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const next: FormErrors = {};
    if (!roomId) next.room_type_id = 'Выберите категорию';
    if (!dateFrom || !dateTo) next.date_to = 'Укажите даты';
    else if (dateFrom > dateTo) next.date_to = 'Конец диапазона раньше начала';
    else if (dateFrom < periodStart || dateTo > periodEnd) next.date_to = 'Даты выходят за период сценария';
    if (price.trim() !== '') {
      const err = validatePrice(toNumber(price));
      if (err) next.price = err;
    }
    setErrors(next);
    if (hasErrors(next)) return;
    forecast.mutate({ room_type_id: Number(roomId), date_from: dateFrom, date_to: dateTo, price: price.trim() === '' ? null : toNumber(price) });
  };

  const points = forecast.data?.points ?? [];
  const rows = points.map((p) => ({ ...p }));

  return (
    <div className="stack">
      <form className="filters" onSubmit={onSubmit} noValidate aria-label="Параметры прогноза">
        <SelectField label="Категория" value={roomId} onChange={(e) => setRoomId(e.target.value)} options={rooms.map((r) => ({ value: r.room_type_id, label: r.room_type.name }))} error={errors.room_type_id} />
        <TextField label="С даты" type="date" min={periodStart} max={periodEnd} value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        <TextField label="По дату" type="date" min={periodStart} max={periodEnd} value={dateTo} onChange={(e) => setDateTo(e.target.value)} error={errors.date_to} />
        <TextField label="Тестовая цена, BYN" inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} error={errors.price} hint="Пусто — по назначенным ценам" />
        <div className="filters-action">
          <button type="submit" className="btn btn-primary" disabled={forecast.isPending}>
            Построить прогноз
          </button>
        </div>
      </form>
      {forecast.isPending && <Spinner label="Запрос к модели прогнозирования…" />}
      {forecast.isError && <ErrorMessage error={forecast.error} />}
      {forecast.data && (
        <>
          <p>
            Модель: <Pill>{forecast.data.model_version}</Pill>
          </p>
          <div className="grid-2">
            <LineChartCard title="Ожидаемый спрос, номеров" data={rows} xKey="date" xFormat={formatDateShort} series={[{ key: 'expected_demand', label: 'Спрос' }]} yFormat={formatNumber} />
            <LineChartCard title="Ожидаемая загрузка" data={rows} xKey="date" xFormat={formatDateShort} series={[{ key: 'expected_occupancy', label: 'Загрузка' }]} yFormat={formatPercent} />
          </div>
          <div className="table-wrap">
            <table className="table">
              <caption className="sr-only">Таблица прогноза спроса</caption>
              <thead>
                <tr>
                  <th scope="col">Дата</th>
                  <th scope="col" className="num">Цена</th>
                  <th scope="col" className="num">Ожидаемый спрос</th>
                  <th scope="col" className="num">Ожидаемая загрузка</th>
                  <th scope="col" className="num">Эластичность</th>
                </tr>
              </thead>
              <tbody>
                {points.map((p) => (
                  <tr key={p.date}>
                    <td>{formatDate(p.date)}</td>
                    <td className="num">{formatMoney(p.price)}</td>
                    <td className="num">{formatNumber(p.expected_demand)}</td>
                    <td className="num">{formatPercent(p.expected_occupancy)}</td>
                    <td className="num">{formatDecimal(p.elasticity)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
