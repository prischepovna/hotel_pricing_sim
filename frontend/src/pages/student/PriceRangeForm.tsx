import { useState } from 'react';
import type { FormEvent } from 'react';
import { fieldErrors } from '../../api/errors';
import { useSetPrices } from '../../api/sessions';
import type { ConstraintOut, RoomOut } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { SelectField, TextField } from '../../components/fields';
import { useToast } from '../../components/Toast';
import { formatMoney, toNumber } from '../../lib/format';
import { hasErrors, validatePriceRange } from '../../lib/validators';
import type { FormErrors } from '../../lib/validators';

interface Props {
  sessionId: number;
  rooms: RoomOut[];
  constraints: ConstraintOut[];
  /** Первая дата, на которую ещё можно менять цену (текущая дата сеанса). */
  minDate: string;
  maxDate: string;
}

/** Массовое назначение цены на диапазон дат для одной категории номеров. */
export function PriceRangeForm({ sessionId, rooms, constraints, minDate, maxDate }: Props) {
  const toast = useToast();
  const setPrices = useSetPrices(sessionId);
  const [roomId, setRoomId] = useState(String(rooms[0]?.room_type_id ?? ''));
  const [dateFrom, setDateFrom] = useState(minDate);
  const [dateTo, setDateTo] = useState(minDate);
  const [price, setPrice] = useState('');
  const [errors, setErrors] = useState<FormErrors>({});

  const bounds = constraints.find((c) => c.room_type_id === Number(roomId));
  const boundsRange = bounds ? { floor: bounds.price_floor, ceiling: bounds.price_ceiling } : undefined;

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const next = validatePriceRange({ dateFrom, dateTo, price: toNumber(price), minDate, maxDate, bounds: boundsRange });
    if (!roomId) next.room_type_id = 'Выберите категорию';
    setErrors(next);
    if (hasErrors(next)) return;
    setPrices.mutate(
      { room_type_id: Number(roomId), date_from: dateFrom, date_to: dateTo, price: toNumber(price) },
      {
        onSuccess: (res) => toast.success(`Цена назначена на дней: ${res.updated_days}`),
        onError: (err) => setErrors(fieldErrors(err)),
      },
    );
  };

  return (
    <form className="filters" onSubmit={onSubmit} noValidate aria-label="Массовое назначение цены">
      <SelectField
        label="Категория"
        value={roomId}
        onChange={(e) => setRoomId(e.target.value)}
        options={rooms.map((r) => ({ value: r.room_type_id, label: r.room_type.name }))}
        error={errors.room_type_id}
      />
      <TextField label="С даты" type="date" min={minDate} max={maxDate} value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} error={errors.date_from} />
      <TextField label="По дату" type="date" min={minDate} max={maxDate} value={dateTo} onChange={(e) => setDateTo(e.target.value)} error={errors.date_to} />
      <TextField
        label="Цена, BYN"
        inputMode="decimal"
        value={price}
        onChange={(e) => setPrice(e.target.value)}
        error={errors.price}
        hint={bounds ? `Допустимо: ${formatMoney(bounds.price_floor)} — ${formatMoney(bounds.price_ceiling)}` : undefined}
      />
      <div className="filters-action">
        <button type="submit" className="btn btn-primary" disabled={setPrices.isPending}>
          {setPrices.isPending ? 'Сохранение…' : 'Назначить цену'}
        </button>
      </div>
      {setPrices.isError && Object.keys(errors).length === 0 && <ErrorMessage error={setPrices.error} compact />}
    </form>
  );
}
