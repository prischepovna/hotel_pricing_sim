import { useDeferredValue, useState } from 'react';
import type { FormEvent } from 'react';
import { fieldErrors } from '../../api/errors';
import { useCreateUser, useGroups, useSetUserBlocked, useUpdateUser, useUsers } from '../../api/users';
import { ROLE_LABEL, useAuth } from '../../api/auth';
import type { RoleCode, UserOut, UserStatus } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { SelectField, TextField } from '../../components/fields';
import { ConfirmDialog, Modal } from '../../components/Modal';
import { QueryBoundary } from '../../components/states';
import { useToast } from '../../components/Toast';
import { Badge, PageHeader, Pagination } from '../../components/ui';
import { hasErrors, validateEmail, validateFullName, validateLogin, validatePassword } from '../../lib/validators';
import type { FormErrors } from '../../lib/validators';

const LIMIT = 20;
const ROLE_OPTIONS = (Object.keys(ROLE_LABEL) as RoleCode[]).map((r) => ({ value: r, label: ROLE_LABEL[r] }));

function UserFormModal({ user, onClose }: { user: UserOut | null; onClose: () => void }) {
  const toast = useToast();
  const groups = useGroups();
  const create = useCreateUser();
  const update = useUpdateUser();
  const [login, setLogin] = useState(user?.login ?? '');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState(user?.full_name ?? '');
  const [email, setEmail] = useState(user?.email ?? '');
  const [role, setRole] = useState<RoleCode>(user?.role_code ?? 'student');
  const [groupId, setGroupId] = useState(user?.group_id ? String(user.group_id) : '');
  const [errors, setErrors] = useState<FormErrors>({});
  const mutation = user ? update : create;

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const next: FormErrors = {};
    const set = (k: string, v: string | null) => {
      if (v) next[k] = v;
    };
    if (!user) {
      set('login', validateLogin(login));
      set('password', validatePassword(password));
    }
    set('full_name', validateFullName(fullName));
    set('email', validateEmail(email));
    setErrors(next);
    if (hasErrors(next)) return;
    const common = { full_name: fullName.trim(), email: email.trim() === '' ? null : email.trim(), role_code: role, group_id: groupId ? Number(groupId) : null };
    const handlers = {
      onSuccess: () => {
        toast.success(user ? 'Пользователь обновлён' : 'Пользователь создан');
        onClose();
      },
      onError: (err: unknown) => setErrors(fieldErrors(err)),
    };
    if (user) update.mutate({ id: user.id, data: { ...common, role_code: role === user.role_code ? undefined : role } }, handlers);
    else create.mutate({ login, password, ...common }, handlers);
  };

  return (
    <Modal
      title={user ? `Редактирование: ${user.login}` : 'Новый пользователь'}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Отмена
          </button>
          <button type="submit" form="user-form" className="btn btn-primary" disabled={mutation.isPending}>
            Сохранить
          </button>
        </>
      }
    >
      <form id="user-form" className="form" onSubmit={onSubmit} noValidate>
        {!user && <TextField label="Логин" value={login} onChange={(e) => setLogin(e.target.value)} error={errors.login} autoComplete="off" />}
        {!user && <TextField label="Пароль" type="password" value={password} onChange={(e) => setPassword(e.target.value)} error={errors.password} hint="Не менее 8 символов, буква и цифра" autoComplete="new-password" />}
        <TextField label="ФИО" value={fullName} onChange={(e) => setFullName(e.target.value)} error={errors.full_name} />
        <TextField label="E-mail" type="email" value={email} onChange={(e) => setEmail(e.target.value)} error={errors.email} />
        <SelectField label="Роль" value={role} onChange={(e) => setRole(e.target.value as RoleCode)} options={ROLE_OPTIONS} error={errors.role_code} />
        <SelectField label="Группа" value={groupId} onChange={(e) => setGroupId(e.target.value)} placeholder="Без группы" options={(groups.data ?? []).map((g) => ({ value: g.id, label: g.name }))} error={errors.group_id} />
        {mutation.isError && Object.keys(errors).length === 0 && <ErrorMessage error={mutation.error} compact />}
      </form>
    </Modal>
  );
}

export function UsersPage() {
  const { user: me } = useAuth();
  const toast = useToast();
  const groups = useGroups();
  const setBlocked = useSetUserBlocked();
  const [q, setQ] = useState('');
  const [role, setRole] = useState('');
  const [status, setStatus] = useState('');
  const [groupId, setGroupId] = useState('');
  const [sort, setSort] = useState('login');
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState<UserOut | 'new' | null>(null);
  const [toBlock, setToBlock] = useState<UserOut | null>(null);
  const deferredQ = useDeferredValue(q);

  const users = useUsers({
    q: deferredQ.trim() || undefined,
    role: (role || undefined) as RoleCode | undefined,
    status: (status || undefined) as UserStatus | undefined,
    group_id: groupId ? Number(groupId) : undefined,
    sort,
    limit: LIMIT,
    offset,
  });
  const groupName = (id: number | null) => groups.data?.find((g) => g.id === id)?.name ?? '—';
  const reset = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setOffset(0);
  };

  const confirmBlock = () => {
    if (!toBlock) return;
    const blocked = toBlock.status === 'active';
    setBlocked.mutate(
      { id: toBlock.id, blocked },
      {
        onSuccess: () => toast.success(blocked ? 'Пользователь заблокирован' : 'Пользователь разблокирован'),
        onError: (err) => toast.error(err),
        onSettled: () => setToBlock(null),
      },
    );
  };

  return (
    <>
      <PageHeader
        title="Пользователи"
        subtitle="Учётные записи учеников, преподавателей и аналитиков"
        actions={
          <button type="button" className="btn btn-primary" onClick={() => setEditing('new')}>
            Добавить пользователя
          </button>
        }
      />
      <div className="filters">
        <TextField label="Поиск" type="search" placeholder="Логин или ФИО" value={q} onChange={(e) => reset(setQ)(e.target.value)} />
        <SelectField label="Роль" value={role} onChange={(e) => reset(setRole)(e.target.value)} placeholder="Все роли" options={ROLE_OPTIONS} />
        <SelectField label="Статус" value={status} onChange={(e) => reset(setStatus)(e.target.value)} placeholder="Любой" options={[{ value: 'active', label: 'Активен' }, { value: 'blocked', label: 'Заблокирован' }]} />
        <SelectField label="Группа" value={groupId} onChange={(e) => reset(setGroupId)(e.target.value)} placeholder="Все группы" options={(groups.data ?? []).map((g) => ({ value: g.id, label: g.name }))} />
        <SelectField label="Сортировка" value={sort} onChange={(e) => reset(setSort)(e.target.value)} options={[{ value: 'login', label: 'Логин А→Я' }, { value: '-login', label: 'Логин Я→А' }, { value: 'full_name', label: 'ФИО А→Я' }, { value: '-full_name', label: 'ФИО Я→А' }, { value: 'id', label: 'Сначала старые' }, { value: '-id', label: 'Сначала новые' }]} />
      </div>
      <QueryBoundary query={users} isEmpty={(d) => d.length === 0 && offset === 0} emptyTitle="Пользователи не найдены" emptyText="Измените условия поиска или добавьте пользователя.">
        {(rows) => (
          <>
            <div className="table-wrap">
              <table className="table">
                <caption className="sr-only">Список пользователей</caption>
                <thead>
                  <tr>
                    <th scope="col">Логин</th>
                    <th scope="col">ФИО</th>
                    <th scope="col">Роль</th>
                    <th scope="col">Группа</th>
                    <th scope="col">Статус</th>
                    <th scope="col"><span className="sr-only">Действия</span></th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((u) => (
                    <tr key={u.id}>
                      <th scope="row">{u.login}</th>
                      <td>{u.full_name}</td>
                      <td>{ROLE_LABEL[u.role_code]}</td>
                      <td>{groupName(u.group_id)}</td>
                      <td>{u.status === 'active' ? <Badge tone="success">Активен</Badge> : <Badge tone="danger">Заблокирован</Badge>}</td>
                      <td className="actions">
                        <button type="button" className="btn btn-secondary btn-sm" onClick={() => setEditing(u)}>
                          Изменить
                        </button>
                        <button type="button" className="btn btn-secondary btn-sm" disabled={u.id === me?.id} onClick={() => setToBlock(u)}>
                          {u.status === 'active' ? 'Заблокировать' : 'Разблокировать'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination offset={offset} limit={LIMIT} count={rows.length} onChange={setOffset} />
          </>
        )}
      </QueryBoundary>
      {editing && <UserFormModal user={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />}
      {toBlock && (
        <ConfirmDialog
          title={toBlock.status === 'active' ? 'Заблокировать пользователя?' : 'Разблокировать пользователя?'}
          message={toBlock.status === 'active' ? `Пользователь «${toBlock.full_name}» потеряет доступ к системе.` : `Пользователь «${toBlock.full_name}» снова сможет войти в систему.`}
          confirmLabel={toBlock.status === 'active' ? 'Заблокировать' : 'Разблокировать'}
          danger={toBlock.status === 'active'}
          busy={setBlocked.isPending}
          onConfirm={confirmBlock}
          onCancel={() => setToBlock(null)}
        />
      )}
    </>
  );
}
