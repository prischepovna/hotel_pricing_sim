import { ApiError } from './client';
import type { FieldErrorDetail } from './types';

const MESSAGES: Record<string, string> = {
  ML_UNAVAILABLE: 'Сервис прогнозирования временно недоступен. Повторите попытку через минуту.',
  ML_BAD_RESPONSE: 'Сервис прогнозирования вернул некорректный ответ. Повторите попытку позже.',
  NO_ACTIVE_MODEL: 'Нет опубликованной модели прогнозирования. Обратитесь к аналитику.',
  STEP_ALREADY_DONE: 'Шаг за эту дату уже выполнен. Обновите страницу.',
  SESSION_NOT_ACTIVE: 'Сеанс не активен: отель не настроен или сценарий завершён.',
  HOTEL_NOT_CONFIGURED: 'Сначала настройте параметры отеля.',
  HOTEL_LOCKED: 'Параметры отеля нельзя менять после начала симуляции.',
  REPORT_NOT_READY: 'Итоговый отчёт доступен только после завершения периода сценария.',
  RATE_LIMITED: 'Слишком много попыток. Подождите и повторите.',
  ACCOUNT_LOCKED: 'Учётная запись временно заблокирована из-за неудачных попыток входа.',
  ACCOUNT_BLOCKED: 'Учётная запись заблокирована преподавателем.',
  INVALID_CREDENTIALS: 'Неверный логин или пароль.',
  NETWORK_ERROR: 'Не удалось связаться с сервером. Проверьте соединение.',
  FORBIDDEN: 'Недостаточно прав для этого действия.',
};

export interface ErrorView {
  title: string;
  message: string;
  details: string[];
  correlationId: string | null;
  code: string | null;
}

function isFieldDetail(value: unknown): value is FieldErrorDetail {
  return typeof value === 'object' && value !== null && 'field' in value && 'message' in value;
}

/** Строки для вывода details: поля валидации либо ошибки строк датасета. */
export function detailLines(details: unknown): string[] {
  if (!Array.isArray(details)) return [];
  return details.map((d: unknown) => {
    if (isFieldDetail(d)) return d.field ? `${d.field}: ${d.message}` : String(d.message);
    if (typeof d === 'object' && d !== null && 'message' in d) {
      const row = 'row' in d && d.row != null ? `строка ${String(d.row)}` : '';
      const col = 'column' in d && d.column != null ? `колонка «${String(d.column)}»` : '';
      const place = [row, col].filter(Boolean).join(', ');
      return place ? `${place}: ${String(d.message)}` : String(d.message);
    }
    return String(d);
  });
}

export function describeError(error: unknown): ErrorView {
  if (error instanceof ApiError) {
    return {
      title: error.status === 0 ? 'Нет связи' : `Ошибка ${error.status}`,
      message: MESSAGES[error.code] ?? error.message,
      details: detailLines(error.details),
      correlationId: error.correlationId,
      code: error.code,
    };
  }
  return {
    title: 'Ошибка',
    message: error instanceof Error ? error.message : 'Неизвестная ошибка',
    details: [],
    correlationId: null,
    code: null,
  };
}

/** Ошибки полей формы из ответа VALIDATION_ERROR: имя поля -> сообщение. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (
    !(error instanceof ApiError) ||
    error.code !== 'VALIDATION_ERROR' ||
    !Array.isArray(error.details)
  ) {
    return {};
  }
  const result: Record<string, string> = {};
  for (const d of error.details as unknown[]) {
    if (isFieldDetail(d)) result[d.field] = d.message;
  }
  return result;
}
