import { useState } from 'react';
import type { FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { fieldErrors } from '../../api/errors';
import { useRoomTypes } from '../../api/reference';
import { useConfigureHotel, useHotel, useSession } from '../../api/sessions';
import type { RoomOut, RoomTypeOut } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { TextField } from '../../components/fields';
import { useToast } from '../../components/Toast';
import { Spinner } from '../../components/states';
import { Card, PageHeader } from '../../components/ui';
import { formatMoney, toNumber } from '../../lib/format';
import { hasErrors, validateCapital, validateRoom } from '../../lib/validators';
import type { FormErrors } from '../../lib/validators';

interface RowState {
  enabled: boolean;
  quantity: string;
  fixed: string;
  variable: string;
}

function initialRows(types: RoomTypeOut[], existing: RoomOut[]): Record<number, RowState> {
  const rows: Record<number, RowState> = {};
  for (const t of types) {
    const room = existing.find((r) => r.room_type_id === t.id);
    rows[t.id] = room
      ? { enabled: true, quantity: String(room.quantity), fixed: String(room.fixed_cost), variable: String(room.variable_cost) }
      : { enabled: false, quantity: '10', fixed: '1000', variable: '300' };
  }
  return rows;
}

function HotelForm({ sessionId, types, existing, capital }: { sessionId: number; types: RoomTypeOut[]; existing: RoomOut[]; capital: number | null }) {
  const navigate = useNavigate();
  const toast = useToast();
  const configure = useConfigureHotel(sessionId);
  const [startCapital, setStartCapital] = useState(capital !== null ? String(capital) : '1000000');
  const [rows, setRows] = useState(() => initialRows(types, existing));
  const [errors, setErrors] = useState<FormErrors>({});

  const patch = (id: number, p: Partial<RowState>) => setRows((cur) => ({ ...cur, [id]: { ...(cur[id] as RowState), ...p } }));

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const next: FormErrors = {};
    const capErr = validateCapital(toNumber(startCapital));
    if (capErr) next.starting_capital = capErr;
    const selected = types.filter((t) => rows[t.id]?.enabled);
    if (selected.length === 0) next.rooms = 'Выберите хотя бы одну категорию номеров';
    for (const t of selected) {
      const r = rows[t.id] as RowState;
      const roomErrors = validateRoom({ quantity: toNumber(r.quantity), fixed_cost: toNumber(r.fixed), variable_cost: toNumber(r.variable) });
      for (const [k, v] of Object.entries(roomErrors)) next[`${t.id}.${k}`] = v;
    }
    setErrors(next);
    if (hasErrors(next)) return;
    configure.mutate(
      {
        starting_capital: toNumber(startCapital),
        rooms: selected.map((t) => {
          const r = rows[t.id] as RowState;
          return { room_type_id: t.id, quantity: toNumber(r.quantity), fixed_cost: toNumber(r.fixed), variable_cost: toNumber(r.variable) };
        }),
      },
      {
        onSuccess: () => {
          toast.success('Параметры отеля сохранены');
          navigate(`/student/sessions/${sessionId}`);
        },
        onError: (err) => setErrors(fieldErrors(err)),
      },
    );
  };

  return (
    <form onSubmit={onSubmit} noValidate className="stack">
      <Card title="Стартовый капитал">
        <div className="form form-narrow">
          <TextField label="Капитал, BYN" inputMode="decimal" value={startCapital} onChange={(e) => setStartCapital(e.target.value)} error={errors.starting_capital} />
        </div>
      </Card>
      <Card title="Номерной фонд и издержки">
        {errors.rooms && <p className="field-error" role="alert">{errors.rooms}</p>}
        <div className="table-wrap">
          <table className="table">
            <caption className="sr-only">Категории номеров отеля</caption>
            <thead>
              <tr>
                <th scope="col">Использовать</th>
                <th scope="col">Категория</th>
                <th scope="col">Количество номеров</th>
                <th scope="col">Постоянные издержки, BYN/сут</th>
                <th scope="col">Переменные издержки, BYN/номер</th>
              </tr>
            </thead>
            <tbody>
              {types.map((t) => {
                const r = rows[t.id] as RowState;
                return (
                  <tr key={t.id}>
                    <td>
                      <input type="checkbox" aria-label={`Использовать категорию ${t.name}`} checked={r.enabled} onChange={(e) => patch(t.id, { enabled: e.target.checked })} />
                    </td>
                    <th scope="row">
                      {t.name}
                      <span className="muted small"> · {t.capacity} мест · базовая цена {formatMoney(t.base_price)}</span>
                    </th>
                    {(['quantity', 'fixed', 'variable'] as const).map((key) => {
                      const errKey = key === 'fixed' ? 'fixed_cost' : key === 'variable' ? 'variable_cost' : 'quantity';
                      const label = { quantity: 'Количество номеров', fixed: 'Постоянные издержки', variable: 'Переменные издержки' }[key];
                      const err = errors[`${t.id}.${errKey}`];
                      return (
                        <td key={key}>
                          <input
                            className="cell-input"
                            inputMode="decimal"
                            aria-label={`${label}, ${t.name}`}
                            aria-invalid={err ? true : undefined}
                            value={r[key]}
                            disabled={!r.enabled}
                            onChange={(e) => patch(t.id, { [key]: e.target.value })}
                          />
                          {err && r.enabled && <span className="field-error">{err}</span>}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
      {configure.isError && <ErrorMessage error={configure.error} />}
      <div>
        <button type="submit" className="btn btn-primary" disabled={configure.isPending}>
          {configure.isPending ? 'Сохранение…' : 'Сохранить и перейти к симуляции'}
        </button>
      </div>
    </form>
  );
}

export function HotelSetupPage() {
  const sessionId = Number(useParams().sessionId);
  const session = useSession(sessionId);
  const types = useRoomTypes();
  const hotel = useHotel(sessionId);

  const failed = [session, types, hotel].find((q) => q.isError);
  if (failed) return <ErrorMessage error={failed.error} onRetry={() => void failed.refetch()} />;
  if (!session.data || !types.data || !hotel.data) return <Spinner />;

  return (
    <>
      <PageHeader title="Настройка отеля" subtitle={`Сценарий «${session.data.scenario.name}»`} />
      {types.data.length === 0 ? (
        <ErrorMessage error={new Error('Справочник категорий номеров пуст. Обратитесь к преподавателю.')} />
      ) : (
        <HotelForm sessionId={sessionId} types={types.data} existing={hotel.data} capital={hotel.data.length > 0 ? session.data.initial_capital : null} />
      )}
    </>
  );
}
