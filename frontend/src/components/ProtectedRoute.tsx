import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { ROLE_HOME, useAuth } from '../api/auth';
import type { RoleCode } from '../api/types';
import { Spinner } from './states';

/**
 * Защита маршрутов по роли. Это лишь удобство интерфейса:
 * реальная проверка прав выполняется на backend.
 */
export function ProtectedRoute({ roles }: { roles?: RoleCode[] }) {
  const { user, status } = useAuth();
  const location = useLocation();

  if (status === 'loading') return <Spinner label="Восстановление сеанса…" />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (roles && !roles.includes(user.role_code)) return <Navigate to={ROLE_HOME[user.role_code]} replace />;
  return <Outlet />;
}

/** Перенаправляет с корня на рабочее пространство роли. */
export function HomeRedirect() {
  const { user, status } = useAuth();
  if (status === 'loading') return <Spinner />;
  return <Navigate to={user ? ROLE_HOME[user.role_code] : '/login'} replace />;
}
