import { useState } from 'react';
import type { FormEvent } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { ROLE_HOME, useAuth } from '../api/auth';
import { fieldErrors } from '../api/errors';
import { ErrorMessage } from '../components/ErrorMessage';
import { IconChart, IconCheck, IconHotel, IconScenario } from '../components/icons';
import { TextField } from '../components/fields';
import type { FormErrors } from '../lib/validators';

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [loginName, setLoginName] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<FormErrors>({});
  const [apiError, setApiError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={ROLE_HOME[user.role_code]} replace />;

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const next: FormErrors = {};
    if (loginName.trim() === '') next.login = 'Введите логин';
    if (password === '') next.password = 'Введите пароль';
    setErrors(next);
    setApiError(null);
    if (Object.keys(next).length > 0) return;
    setBusy(true);
    try {
      const u = await login(loginName.trim(), password);
      const from = (location.state as { from?: string } | null)?.from;
      const allowed = from?.startsWith(`/${u.role_code}/`) || from === '/profile';
      navigate(allowed && from ? from : ROLE_HOME[u.role_code], { replace: true });
    } catch (err) {
      setErrors(fieldErrors(err));
      setApiError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-page">
      <section className="login-hero" aria-hidden="true">
        <div className="brand">
          <span className="brand-mark">
            <IconHotel />
          </span>
          <span>Hotel Pricing Sim</span>
        </div>
        <div>
          <h2 className="hero-title">
            Управляйте ценами <em>умнее</em>
          </h2>
          <p className="hero-text">
            Тренажёр динамического ценообразования отеля: прогноз спроса на основе машинного
            обучения и пошаговая симуляция решений.
          </p>
          <ul className="hero-points">
            <li>
              <IconChart /> Прогноз спроса от активной ML-модели
            </li>
            <li>
              <IconCheck /> Показатели OCC, ADR и RevPAR в динамике
            </li>
            <li>
              <IconScenario /> Сценарии с событиями рынка и конкурентами
            </li>
          </ul>
        </div>
        <span className="small" style={{ opacity: 0.6 }}>
          Курсовая работа · Интегрированные информационные системы и компоненты
        </span>
      </section>
      <div className="login-side">
        <form
          className="card login-card"
          onSubmit={(e) => void onSubmit(e)}
          noValidate
          aria-labelledby="login-title"
        >
          <h1 id="login-title">Вход в систему</h1>
          <p className="muted">
            Информационно-аналитическая система моделирования динамического ценообразования в
            гостиничном бизнесе
          </p>
          <TextField
            label="Логин"
            value={loginName}
            onChange={(e) => setLoginName(e.target.value)}
            error={errors.login}
            autoComplete="username"
            autoFocus
          />
          <TextField
            label="Пароль"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            error={errors.password}
            autoComplete="current-password"
          />
          {apiError !== null && <ErrorMessage error={apiError} compact />}
          <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
            {busy ? 'Вход…' : 'Войти'}
          </button>
          {import.meta.env.DEV && (
            <div className="demo-box">
              <b>Демо-режим.</b> Пароль для всех: Demo12345
              <div className="demo-chips">
                {['teacher', 'analyst', 'student1', 'student2'].map((l) => (
                  <button
                    key={l}
                    type="button"
                    onClick={() => {
                      setLoginName(l);
                      setPassword('Demo12345');
                    }}
                  >
                    {l}
                  </button>
                ))}
              </div>
            </div>
          )}
        </form>
      </div>
    </div>
  );
}
