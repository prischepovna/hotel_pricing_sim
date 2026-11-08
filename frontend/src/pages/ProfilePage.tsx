import { useState } from 'react';
import type { FormEvent } from 'react';
import { ROLE_LABEL, useAuth } from '../api/auth';
import { fieldErrors } from '../api/errors';
import { useChangePassword, useUpdateProfile } from '../api/users';
import { ErrorMessage } from '../components/ErrorMessage';
import { TextField } from '../components/fields';
import { useToast } from '../components/Toast';
import { Card, PageHeader } from '../components/ui';
import { hasErrors, validateEmail, validateFullName, validatePassword } from '../lib/validators';
import type { FormErrors } from '../lib/validators';

function ProfileForm() {
  const { user, setUser } = useAuth();
  const toast = useToast();
  const update = useUpdateProfile();
  const [fullName, setFullName] = useState(user?.full_name ?? '');
  const [email, setEmail] = useState(user?.email ?? '');
  const [errors, setErrors] = useState<FormErrors>({});

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const next: FormErrors = {};
    const nameErr = validateFullName(fullName);
    const mailErr = validateEmail(email);
    if (nameErr) next.full_name = nameErr;
    if (mailErr) next.email = mailErr;
    setErrors(next);
    if (hasErrors(next)) return;
    update.mutate(
      { full_name: fullName.trim(), email: email.trim() === '' ? null : email.trim() },
      {
        onSuccess: (u) => {
          setUser(u);
          toast.success('Профиль сохранён');
        },
        onError: (err) => setErrors(fieldErrors(err)),
      },
    );
  };

  return (
    <Card title="Данные профиля">
      <form className="form" onSubmit={onSubmit} noValidate>
        <TextField label="Логин" value={user?.login ?? ''} readOnly />
        <TextField label="Роль" value={user ? ROLE_LABEL[user.role_code] : ''} readOnly />
        <TextField label="ФИО" value={fullName} onChange={(e) => setFullName(e.target.value)} error={errors.full_name} />
        <TextField label="E-mail" type="email" value={email} onChange={(e) => setEmail(e.target.value)} error={errors.email} />
        {update.isError && <ErrorMessage error={update.error} compact />}
        <div>
          <button type="submit" className="btn btn-primary" disabled={update.isPending}>
            Сохранить
          </button>
        </div>
      </form>
    </Card>
  );
}

function PasswordForm() {
  const toast = useToast();
  const change = useChangePassword();
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [repeat, setRepeat] = useState('');
  const [errors, setErrors] = useState<FormErrors>({});

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const next: FormErrors = {};
    if (oldPassword === '') next.old_password = 'Введите текущий пароль';
    const weak = validatePassword(newPassword);
    if (weak) next.new_password = weak;
    if (repeat !== newPassword) next.repeat = 'Пароли не совпадают';
    setErrors(next);
    if (hasErrors(next)) return;
    change.mutate(
      { old_password: oldPassword, new_password: newPassword },
      {
        onSuccess: () => {
          toast.success('Пароль изменён');
          setOldPassword('');
          setNewPassword('');
          setRepeat('');
        },
        onError: (err) => setErrors(fieldErrors(err)),
      },
    );
  };

  return (
    <Card title="Смена пароля">
      <form className="form" onSubmit={onSubmit} noValidate>
        <TextField label="Текущий пароль" type="password" autoComplete="current-password" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} error={errors.old_password} />
        <TextField label="Новый пароль" type="password" autoComplete="new-password" hint="Не менее 8 символов, буква и цифра" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} error={errors.new_password} />
        <TextField label="Повторите новый пароль" type="password" autoComplete="new-password" value={repeat} onChange={(e) => setRepeat(e.target.value)} error={errors.repeat} />
        {change.isError && <ErrorMessage error={change.error} compact />}
        <div>
          <button type="submit" className="btn btn-primary" disabled={change.isPending}>
            Сменить пароль
          </button>
        </div>
      </form>
    </Card>
  );
}

export function ProfilePage() {
  return (
    <>
      <PageHeader title="Профиль" />
      <div className="grid-2">
        <ProfileForm />
        <PasswordForm />
      </div>
    </>
  );
}
