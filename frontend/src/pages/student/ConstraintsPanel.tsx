import { useState } from 'react';
import type { FormEvent } from 'react';
import { fieldErrors } from '../../api/errors';
import { useSetConstraint } from '../../api/sessions';
import type { ConstraintOut, RoomOut } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { useToast } from '../../components/Toast';
import { toNumber } from '../../lib/format';
import { hasErrors, validateConstraint } from '../../lib/validators';
import type { FormErrors } from '../../lib/validators';

interface RowProps {
  sessionId: number;
  room: RoomOut;
  constraint: ConstraintOut;
  editable: boolean;
}

function ConstraintRow({ sessionId, room, constraint, editable }: RowProps) {
  const toast = useToast();
  const save = useSetConstraint(sessionId);
  const [minLos, setMinLos] = useState(String(constraint.min_los));
  const [floor, setFloor] = useState(String(constraint.price_floor));
  const [ceiling, setCeiling] = useState(String(constraint.price_ceiling));
  const [errors, setErrors] = useState<FormErrors>({});

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const input = { min_los: toNumber(minLos), price_floor: toNumber(floor), price_ceiling: toNumber(ceiling) };
    const next = validateConstraint(input);
    setErrors(next);
    if (hasErrors(next)) return;
    save.mutate(
      { room_type_id: room.room_type_id, ...input },
      {
        onSuccess: () => toast.success(`Ограничения «${room.room_type.name}» сохранены`),
        onError: (err) => setErrors(fieldErrors(err)),
      },
    );
  };

  const name = room.room_type.name;
  const formId = `constraint-${room.room_type_id}`;
  const field = (key: string, label: string, value: string, set: (v: string) => void) => (
    <td>
      <input
        className="cell-input"
        inputMode="decimal"
        aria-label={`${label}, ${name}`}
        aria-invalid={errors[key] ? true : undefined}
        form={formId}
        value={value}
        disabled={!editable}
        onChange={(e) => set(e.target.value)}
      />
      {errors[key] && <span className="field-error" role="alert">{errors[key]}</span>}
    </td>
  );

  return (
    <tr>
      <th scope="row">{name}</th>
      {field('min_los', 'MinLOS', minLos, setMinLos)}
      {field('price_floor', 'Нижняя граница цены', floor, setFloor)}
      {field('price_ceiling', 'Верхняя граница цены', ceiling, setCeiling)}
      <td>
        <form id={formId} onSubmit={onSubmit} aria-label={`Сохранить ограничения ${name}`}>
          <button type="submit" className="btn btn-secondary btn-sm" disabled={!editable || save.isPending}>
            Сохранить
          </button>
        </form>
        {save.isError && Object.keys(errors).length === 0 && <ErrorMessage error={save.error} compact />}
      </td>
    </tr>
  );
}

/** Ограничения по категориям: MinLOS, нижняя и верхняя граница цены. */
export function ConstraintsPanel({ sessionId, rooms, constraints, editable }: { sessionId: number; rooms: RoomOut[]; constraints: ConstraintOut[]; editable: boolean }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <caption className="sr-only">Ограничения цен и минимального срока проживания</caption>
        <thead>
          <tr>
            <th scope="col">Категория</th>
            <th scope="col">MinLOS, суток</th>
            <th scope="col">Нижняя граница, BYN</th>
            <th scope="col">Верхняя граница, BYN</th>
            <th scope="col">
              <span className="sr-only">Действия</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rooms.map((room) => {
            const c = constraints.find((x) => x.room_type_id === room.room_type_id);
            return c ? <ConstraintRow key={`${room.room_type_id}-${c.min_los}-${c.price_floor}-${c.price_ceiling}`} sessionId={sessionId} room={room} constraint={c} editable={editable} /> : null;
          })}
        </tbody>
      </table>
    </div>
  );
}
