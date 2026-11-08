import { useState } from 'react';
import type { KeyboardEvent } from 'react';
import { usePrices, useSetPrices } from '../../api/sessions';
import type { ConstraintOut, RoomOut, SessionOut } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { useToast } from '../../components/Toast';
import { Spinner } from '../../components/states';
import { addDays, dateRange, formatDate, formatMoney, formatWeekday, toNumber } from '../../lib/format';
import { validatePrice } from '../../lib/validators';

const WINDOW_DAYS = 14;

interface CellProps {
  sessionId: number;
  room: RoomOut;
  date: string;
  price: number;
  isDefault: boolean;
  editable: boolean;
  bounds?: ConstraintOut;
}

function PriceCell({ sessionId, room, date, price, isDefault, editable, bounds }: CellProps) {
  const toast = useToast();
  const setPrices = useSetPrices(sessionId);
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState('');
  const [error, setError] = useState<string | null>(null);

  const outOfBounds = bounds ? price < bounds.price_floor || price > bounds.price_ceiling : false;
  const label = `${room.room_type.name}, ${formatDate(date)}: ${formatMoney(price)}`;

  const commit = () => {
    const num = toNumber(value);
    const err = validatePrice(num, bounds ? { floor: bounds.price_floor, ceiling: bounds.price_ceiling } : undefined);
    if (err) {
      setError(err);
      return;
    }
    setEditing(false);
    setError(null);
    if (num === price) return;
    setPrices.mutate(
      { room_type_id: room.room_type_id, date_from: date, date_to: date, price: num },
      { onError: (e) => toast.error(e) },
    );
  };

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') commit();
    if (e.key === 'Escape') {
      setEditing(false);
      setError(null);
    }
  };

  if (!editable) {
    return <span className="price-static" title="Дата уже прошла">{formatMoney(price)}</span>;
  }
  if (editing) {
    return (
      <>
        <input
          className="cell-input"
          autoFocus
          inputMode="decimal"
          aria-label={`Новая цена: ${room.room_type.name}, ${formatDate(date)}`}
          aria-invalid={error ? true : undefined}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={onKeyDown}
          onBlur={() => (error ? undefined : commit())}
        />
        {error && <span className="field-error" role="alert">{error}</span>}
      </>
    );
  }
  return (
    <button
      type="button"
      className={`price-btn${isDefault ? ' price-default' : ''}${outOfBounds ? ' price-warn' : ''}`}
      aria-label={`${label}. Изменить`}
      title={isDefault ? 'Цена по умолчанию (базовая). Нажмите, чтобы изменить' : 'Нажмите, чтобы изменить'}
      onClick={() => {
        setValue(String(price));
        setEditing(true);
      }}
    >
      {formatMoney(price)}
    </button>
  );
}

interface Props {
  session: SessionOut;
  rooms: RoomOut[];
  constraints: ConstraintOut[];
}

/** Календарь цен: таблица «дата × категория» с инлайн-редактированием. */
export function PriceCalendar({ session, rooms, constraints }: Props) {
  const { period_start: periodStart, period_end: periodEnd } = session.scenario;
  const [start, setStart] = useState(() => (session.current_date > periodEnd ? periodStart : session.current_date));
  const end = addDays(start, WINDOW_DAYS - 1) > periodEnd ? periodEnd : addDays(start, WINDOW_DAYS - 1);
  const prices = usePrices(session.id, start, end);
  const dates = dateRange(start, end);

  if (prices.isError) return <ErrorMessage error={prices.error} onRetry={() => void prices.refetch()} />;

  const priceMap = new Map((prices.data ?? []).map((p) => [`${p.date}|${p.room_type_id}`, p.price]));
  const canEdit = session.status === 'active';

  return (
    <div>
      <div className="calendar-nav">
        <button type="button" className="btn btn-secondary btn-sm" disabled={start <= periodStart} onClick={() => setStart(addDays(start, -WINDOW_DAYS) < periodStart ? periodStart : addDays(start, -WINDOW_DAYS))}>
          ← Раньше
        </button>
        <span aria-live="polite">
          {formatDate(start)} — {formatDate(end)}
        </span>
        <button type="button" className="btn btn-secondary btn-sm" disabled={end >= periodEnd} onClick={() => setStart(addDays(start, WINDOW_DAYS))}>
          Позже →
        </button>
      </div>
      {prices.isPending && <Spinner />}
      <div className="table-wrap">
        <table className="table calendar" aria-label="Календарь цен: дата и категория номеров">
          <thead>
            <tr>
              <th scope="col">Дата</th>
              {rooms.map((r) => {
                const c = constraints.find((x) => x.room_type_id === r.room_type_id);
                return (
                  <th scope="col" key={r.room_type_id} className="num">
                    {r.room_type.name}
                    {c && (
                      <span className="th-sub">
                        MinLOS {c.min_los} · {formatMoney(c.price_floor)}–{formatMoney(c.price_ceiling)}
                      </span>
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {dates.map((d) => (
              <tr key={d} className={d === session.current_date ? 'row-current' : undefined}>
                <th scope="row">
                  {formatDate(d)} <span className="muted small">{formatWeekday(d)}</span>
                </th>
                {rooms.map((r) => {
                  const set = priceMap.get(`${d}|${r.room_type_id}`);
                  return (
                    <td key={r.room_type_id} className="num">
                      <PriceCell
                        sessionId={session.id}
                        room={r}
                        date={d}
                        price={set ?? r.room_type.base_price}
                        isDefault={set === undefined}
                        editable={canEdit && d >= session.current_date}
                        bounds={constraints.find((x) => x.room_type_id === r.room_type_id)}
                      />
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">Курсивом показана базовая цена категории (цена не назначалась). Прошедшие даты недоступны для изменения.</p>
    </div>
  );
}
