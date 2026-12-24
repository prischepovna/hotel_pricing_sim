import { useState } from 'react';
import type { FormEvent } from 'react';
import { fieldErrors } from '../../api/errors';
import { useDeleteMarketEvent, useDeleteRoomType, useMarketEvents, useRoomTypes, useSaveMarketEvent, useSaveRoomType } from '../../api/reference';
import type { MarketEventOut, RoomTypeOut } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { TextField } from '../../components/fields';
import { ConfirmDialog, Modal } from '../../components/Modal';
import { QueryBoundary } from '../../components/states';
import { useToast } from '../../components/Toast';
import { Card, PageHeader } from '../../components/ui';
import { formatDecimal, formatMoney, toNumber } from '../../lib/format';
import { hasErrors, validateMarketEvent, validateRoomType } from '../../lib/validators';
import type { FormErrors } from '../../lib/validators';

function RoomTypeModal({ item, onClose }: { item: RoomTypeOut | null; onClose: () => void }) {
  const toast = useToast();
  const save = useSaveRoomType();
  const [name, setName] = useState(item?.name ?? '');
  const [capacity, setCapacity] = useState(item ? String(item.capacity) : '2');
  const [price, setPrice] = useState(item ? String(item.base_price) : '');
  const [errors, setErrors] = useState<FormErrors>({});

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const next = validateRoomType(name, toNumber(capacity), toNumber(price));
    setErrors(next);
    if (hasErrors(next)) return;
    save.mutate(
      { id: item?.id, data: { name: name.trim(), capacity: toNumber(capacity), base_price: toNumber(price) } },
      {
        onSuccess: () => {
          toast.success('Категория сохранена');
          onClose();
        },
        onError: (err) => setErrors(fieldErrors(err)),
      },
    );
  };

  return (
    <Modal
      title={item ? 'Изменить категорию номеров' : 'Новая категория номеров'}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose}>Отмена</button>
          <button type="submit" form="rt-form" className="btn btn-primary" disabled={save.isPending}>Сохранить</button>
        </>
      }
    >
      <form id="rt-form" className="form" onSubmit={onSubmit} noValidate>
        <TextField label="Название" value={name} onChange={(e) => setName(e.target.value)} error={errors.name} />
        <TextField label="Вместимость, мест" inputMode="numeric" value={capacity} onChange={(e) => setCapacity(e.target.value)} error={errors.capacity} />
        <TextField label="Базовая цена, BYN" inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} error={errors.base_price} />
        {save.isError && Object.keys(errors).length === 0 && <ErrorMessage error={save.error} compact />}
      </form>
    </Modal>
  );
}

function MarketEventModal({ item, onClose }: { item: MarketEventOut | null; onClose: () => void }) {
  const toast = useToast();
  const save = useSaveMarketEvent();
  const [name, setName] = useState(item?.name ?? '');
  const [type, setType] = useState(item?.type ?? '');
  const [coef, setCoef] = useState(item ? String(item.influence_coefficient) : '0.2');
  const [errors, setErrors] = useState<FormErrors>({});

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const next = validateMarketEvent(name, type, toNumber(coef));
    setErrors(next);
    if (hasErrors(next)) return;
    save.mutate(
      { id: item?.id, data: { name: name.trim(), type: type.trim(), influence_coefficient: toNumber(coef) } },
      {
        onSuccess: () => {
          toast.success('Событие сохранено');
          onClose();
        },
        onError: (err) => setErrors(fieldErrors(err)),
      },
    );
  };

  return (
    <Modal
      title={item ? 'Изменить рыночное событие' : 'Новое рыночное событие'}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose}>Отмена</button>
          <button type="submit" form="ev-form" className="btn btn-primary" disabled={save.isPending}>Сохранить</button>
        </>
      }
    >
      <form id="ev-form" className="form" onSubmit={onSubmit} noValidate>
        <TextField label="Название" value={name} onChange={(e) => setName(e.target.value)} error={errors.name} />
        <TextField label="Тип" value={type} onChange={(e) => setType(e.target.value)} error={errors.type} hint="Например: праздник, конференция, сезон" />
        <TextField label="Коэффициент влияния на спрос" inputMode="decimal" value={coef} onChange={(e) => setCoef(e.target.value)} error={errors.influence_coefficient} hint="Больше -1 и не более 5; 0.2 = +20% к спросу" />
        {save.isError && Object.keys(errors).length === 0 && <ErrorMessage error={save.error} compact />}
      </form>
    </Modal>
  );
}

function RoomTypesSection() {
  const toast = useToast();
  const query = useRoomTypes();
  const remove = useDeleteRoomType();
  const [editing, setEditing] = useState<RoomTypeOut | 'new' | null>(null);
  const [toDelete, setToDelete] = useState<RoomTypeOut | null>(null);

  const confirm = () => {
    if (!toDelete) return;
    remove.mutate(toDelete.id, {
      onSuccess: () => toast.success('Категория удалена'),
      onError: (err) => toast.error(err),
      onSettled: () => setToDelete(null),
    });
  };

  return (
    <Card title="Категории номеров" actions={<button type="button" className="btn btn-primary btn-sm" onClick={() => setEditing('new')}>Добавить</button>}>
      <QueryBoundary query={query} isEmpty={(d) => d.length === 0} emptyTitle="Категорий пока нет">
        {(rows) => (
          <div className="table-wrap">
            <table className="table">
              <caption className="sr-only">Категории номеров</caption>
              <thead>
                <tr>
                  <th scope="col">Название</th>
                  <th scope="col" className="num">Вместимость</th>
                  <th scope="col" className="num">Базовая цена</th>
                  <th scope="col"><span className="sr-only">Действия</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <th scope="row">{r.name}</th>
                    <td className="num">{r.capacity}</td>
                    <td className="num">{formatMoney(r.base_price)}</td>
                    <td className="actions">
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => setEditing(r)}>Изменить</button>
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => setToDelete(r)}>Удалить</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </QueryBoundary>
      {editing && <RoomTypeModal item={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />}
      {toDelete && <ConfirmDialog title="Удалить категорию?" message={`Категория «${toDelete.name}» будет удалена, если на неё нет ссылок.`} confirmLabel="Удалить" danger busy={remove.isPending} onConfirm={confirm} onCancel={() => setToDelete(null)} />}
    </Card>
  );
}

function MarketEventsSection() {
  const toast = useToast();
  const query = useMarketEvents();
  const remove = useDeleteMarketEvent();
  const [editing, setEditing] = useState<MarketEventOut | 'new' | null>(null);
  const [toDelete, setToDelete] = useState<MarketEventOut | null>(null);

  const confirm = () => {
    if (!toDelete) return;
    remove.mutate(toDelete.id, {
      onSuccess: () => toast.success('Событие удалено'),
      onError: (err) => toast.error(err),
      onSettled: () => setToDelete(null),
    });
  };

  return (
    <Card title="Рыночные события" actions={<button type="button" className="btn btn-primary btn-sm" onClick={() => setEditing('new')}>Добавить</button>}>
      <QueryBoundary query={query} isEmpty={(d) => d.length === 0} emptyTitle="Событий пока нет">
        {(rows) => (
          <div className="table-wrap">
            <table className="table">
              <caption className="sr-only">Рыночные события</caption>
              <thead>
                <tr>
                  <th scope="col">Название</th>
                  <th scope="col">Тип</th>
                  <th scope="col" className="num">Коэффициент влияния</th>
                  <th scope="col"><span className="sr-only">Действия</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <th scope="row">{r.name}</th>
                    <td>{r.type}</td>
                    <td className="num">{formatDecimal(r.influence_coefficient)}</td>
                    <td className="actions">
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => setEditing(r)}>Изменить</button>
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => setToDelete(r)}>Удалить</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </QueryBoundary>
      {editing && <MarketEventModal item={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />}
      {toDelete && <ConfirmDialog title="Удалить событие?" message={`Событие «${toDelete.name}» будет удалено, если оно не используется в сценариях.`} confirmLabel="Удалить" danger busy={remove.isPending} onConfirm={confirm} onCancel={() => setToDelete(null)} />}
    </Card>
  );
}

export function ReferencePage() {
  return (
    <>
      <PageHeader title="Справочники" subtitle="Категории номеров и рыночные события для сценариев" />
      <div className="stack">
        <RoomTypesSection />
        <MarketEventsSection />
      </div>
    </>
  );
}
