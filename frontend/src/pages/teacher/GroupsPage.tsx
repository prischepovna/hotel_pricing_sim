import { useState } from 'react';
import type { FormEvent } from 'react';
import { fieldErrors } from '../../api/errors';
import { useDeleteGroup, useGroups, useSaveGroup } from '../../api/users';
import type { GroupOut } from '../../api/types';
import { TextField } from '../../components/fields';
import { ConfirmDialog, Modal } from '../../components/Modal';
import { QueryBoundary } from '../../components/states';
import { useToast } from '../../components/Toast';
import { PageHeader } from '../../components/ui';
import { ErrorMessage } from '../../components/ErrorMessage';

function GroupModal({ group, onClose }: { group: GroupOut | null; onClose: () => void }) {
  const toast = useToast();
  const save = useSaveGroup();
  const [name, setName] = useState(group?.name ?? '');
  const [error, setError] = useState<string | null>(null);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = name.trim();
    if (trimmed === '' || trimmed.length > 100) {
      setError('Название: от 1 до 100 символов');
      return;
    }
    setError(null);
    save.mutate(
      { id: group?.id, data: { name: trimmed } },
      {
        onSuccess: () => {
          toast.success('Группа сохранена');
          onClose();
        },
        onError: (err) => setError(fieldErrors(err).name ?? null),
      },
    );
  };

  return (
    <Modal
      title={group ? 'Переименовать группу' : 'Новая группа'}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Отмена
          </button>
          <button type="submit" form="group-form" className="btn btn-primary" disabled={save.isPending}>
            Сохранить
          </button>
        </>
      }
    >
      <form id="group-form" className="form" onSubmit={onSubmit} noValidate>
        <TextField label="Название группы" value={name} onChange={(e) => setName(e.target.value)} error={error} />
        {save.isError && !error && <ErrorMessage error={save.error} compact />}
      </form>
    </Modal>
  );
}

export function GroupsPage() {
  const toast = useToast();
  const groups = useGroups();
  const remove = useDeleteGroup();
  const [editing, setEditing] = useState<GroupOut | 'new' | null>(null);
  const [toDelete, setToDelete] = useState<GroupOut | null>(null);

  const confirmDelete = () => {
    if (!toDelete) return;
    remove.mutate(toDelete.id, {
      onSuccess: () => toast.success('Группа удалена'),
      onError: (err) => toast.error(err),
      onSettled: () => setToDelete(null),
    });
  };

  return (
    <>
      <PageHeader
        title="Группы"
        subtitle="Учебные группы для массового назначения сценариев"
        actions={
          <button type="button" className="btn btn-primary" onClick={() => setEditing('new')}>
            Добавить группу
          </button>
        }
      />
      <QueryBoundary query={groups} isEmpty={(d) => d.length === 0} emptyTitle="Групп пока нет" emptyText="Создайте первую группу, чтобы распределить учеников.">
        {(rows) => (
          <div className="table-wrap">
            <table className="table">
              <caption className="sr-only">Список групп</caption>
              <thead>
                <tr>
                  <th scope="col">Название</th>
                  <th scope="col"><span className="sr-only">Действия</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((g) => (
                  <tr key={g.id}>
                    <th scope="row">{g.name}</th>
                    <td className="actions">
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => setEditing(g)}>
                        Переименовать
                      </button>
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => setToDelete(g)}>
                        Удалить
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </QueryBoundary>
      {editing && <GroupModal group={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />}
      {toDelete && (
        <ConfirmDialog title="Удалить группу?" message={`Группа «${toDelete.name}» будет удалена.`} confirmLabel="Удалить" danger busy={remove.isPending} onConfirm={confirmDelete} onCancel={() => setToDelete(null)} />
      )}
    </>
  );
}
