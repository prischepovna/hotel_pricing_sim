import { useState } from 'react';
import type { ReactNode } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { ROLE_LABEL, useAuth } from '../api/auth';
import type { RoleCode } from '../api/types';
import { applyTheme, initialTheme } from '../lib/theme';
import type { Theme } from '../lib/theme';
import {
  IconBook,
  IconChip,
  IconDatabase,
  IconGroups,
  IconHotel,
  IconJobs,
  IconLogout,
  IconMoon,
  IconScenario,
  IconShield,
  IconSun,
  IconUsers,
} from './icons';

interface NavItem {
  to: string;
  label: string;
  icon: ReactNode;
}

const NAV: Record<RoleCode, NavItem[]> = {
  student: [{ to: '/student/scenarios', label: 'Мои сценарии', icon: <IconScenario /> }],
  teacher: [
    { to: '/teacher/users', label: 'Пользователи', icon: <IconUsers /> },
    { to: '/teacher/groups', label: 'Группы', icon: <IconGroups /> },
    { to: '/teacher/scenarios', label: 'Сценарии', icon: <IconScenario /> },
    { to: '/teacher/reference', label: 'Справочники', icon: <IconBook /> },
    { to: '/teacher/audit', label: 'Журнал аудита', icon: <IconShield /> },
  ],
  analyst: [
    { to: '/analyst/datasets', label: 'Датасеты', icon: <IconDatabase /> },
    { to: '/analyst/models', label: 'Модели', icon: <IconChip /> },
    { to: '/analyst/jobs', label: 'Задачи обучения', icon: <IconJobs /> },
  ],
};

export function AppLayout() {
  const { user, logout } = useAuth();
  const [theme, setTheme] = useState<Theme>(initialTheme);
  if (!user) return null;

  const toggleTheme = () => {
    const next: Theme = theme === 'dark' ? 'light' : 'dark';
    applyTheme(next);
    setTheme(next);
  };
  const initial = user.full_name.trim().charAt(0).toUpperCase() || '?';

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Перейти к содержимому
      </a>
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <IconHotel />
          </span>
          <span>
            Hotel Pricing Sim
            <small>Динамические цены</small>
          </span>
        </div>
        <nav aria-label="Основная навигация">
          <ul className="nav-list">
            {NAV[user.role_code].map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
                >
                  {item.icon}
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="sidebar-foot">
          <NavLink
            to="/profile"
            className={({ isActive }) => `nav-link profile-link${isActive ? ' active' : ''}`}
          >
            <span className="avatar" aria-hidden="true">
              {initial}
            </span>
            <span className="user-meta">
              <span className="user-name">{user.full_name}</span>
              <span className="user-role">{ROLE_LABEL[user.role_code]}</span>
            </span>
          </NavLink>
          <div className="foot-row">
            <button
              type="button"
              className="btn btn-secondary btn-block"
              onClick={() => void logout()}
            >
              <IconLogout />
              Выйти
            </button>
            <button
              type="button"
              className="btn btn-secondary theme-btn"
              onClick={toggleTheme}
              aria-label={theme === 'dark' ? 'Включить светлую тему' : 'Включить тёмную тему'}
              title={theme === 'dark' ? 'Светлая тема' : 'Тёмная тема'}
            >
              {theme === 'dark' ? <IconSun /> : <IconMoon />}
            </button>
          </div>
        </div>
      </aside>
      <main id="main" className="content" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}
