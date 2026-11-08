import { daysBetween } from './format';

/** Ошибки формы: имя поля -> сообщение. Пустой объект — форма валидна. */
export type FormErrors = Record<string, string>;
export const hasErrors = (e: FormErrors): boolean => Object.keys(e).length > 0;

export const MAX_PRICE = 1_000_000;
export const MAX_SCENARIO_DAYS = 365;

export function validatePassword(value: string): string | null {
  if (value.length < 8) return 'Пароль должен содержать не менее 8 символов';
  if (!/[A-Za-zА-Яа-яЁё]/.test(value)) return 'Пароль должен содержать букву';
  if (!/\d/.test(value)) return 'Пароль должен содержать цифру';
  return null;
}

export function validateLogin(value: string): string | null {
  if (value.length < 3 || value.length > 50) return 'Логин: от 3 до 50 символов';
  if (!/^[A-Za-z0-9_.-]+$/.test(value)) return 'Логин: только латиница, цифры и символы _ . -';
  return null;
}

export function validateFullName(value: string): string | null {
  const v = value.trim();
  if (v.length < 2) return 'ФИО: не менее 2 символов';
  if (v.length > 150) return 'ФИО: не более 150 символов';
  return null;
}

export function validateEmail(value: string): string | null {
  if (value.trim() === '') return null;
  if (value.length > 150) return 'E-mail: не более 150 символов';
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value) ? null : 'Некорректный e-mail';
}

/** Цена: число > 0 и не больше предела; опционально в границах [floor; ceiling]. */
export function validatePrice(value: number, bounds?: { floor: number; ceiling: number }): string | null {
  if (!Number.isFinite(value)) return 'Укажите цену';
  if (value <= 0) return 'Цена должна быть больше 0';
  if (value > MAX_PRICE) return `Цена не может превышать ${MAX_PRICE}`;
  if (bounds && (value < bounds.floor || value > bounds.ceiling)) {
    return `Цена должна быть в границах от ${bounds.floor} до ${bounds.ceiling}`;
  }
  return null;
}

export interface PriceRangeInput {
  dateFrom: string;
  dateTo: string;
  price: number;
  minDate: string;
  maxDate: string;
  bounds?: { floor: number; ceiling: number };
}

export function validatePriceRange(i: PriceRangeInput): FormErrors {
  const errors: FormErrors = {};
  if (!i.dateFrom) errors.date_from = 'Укажите начальную дату';
  if (!i.dateTo) errors.date_to = 'Укажите конечную дату';
  if (i.dateFrom && i.dateTo && i.dateFrom > i.dateTo) errors.date_to = 'Конец диапазона раньше начала';
  if (i.dateFrom && i.dateFrom < i.minDate) errors.date_from = 'Нельзя менять цены на прошедшие даты';
  if (i.dateTo && i.dateTo > i.maxDate) errors.date_to = 'Дата выходит за период сценария';
  const priceError = validatePrice(i.price, i.bounds);
  if (priceError) errors.price = priceError;
  return errors;
}

export interface ConstraintInput {
  min_los: number;
  price_floor: number;
  price_ceiling: number;
}

export function validateConstraint(c: ConstraintInput): FormErrors {
  const errors: FormErrors = {};
  if (!Number.isInteger(c.min_los) || c.min_los < 1 || c.min_los > 30) {
    errors.min_los = 'MinLOS: целое число от 1 до 30';
  }
  if (!Number.isFinite(c.price_floor) || c.price_floor <= 0) errors.price_floor = 'Нижняя граница должна быть больше 0';
  if (!Number.isFinite(c.price_ceiling) || c.price_ceiling <= 0) {
    errors.price_ceiling = 'Верхняя граница должна быть больше 0';
  }
  if (!errors.price_floor && !errors.price_ceiling && c.price_floor > c.price_ceiling) {
    errors.price_ceiling = 'Верхняя граница не может быть меньше нижней';
  }
  return errors;
}

export interface RoomInput {
  quantity: number;
  fixed_cost: number;
  variable_cost: number;
}

export function validateRoom(r: RoomInput): FormErrors {
  const errors: FormErrors = {};
  if (!Number.isInteger(r.quantity) || r.quantity < 1 || r.quantity > 1000) {
    errors.quantity = 'Количество: целое от 1 до 1000';
  }
  if (!Number.isFinite(r.fixed_cost) || r.fixed_cost < 0 || r.fixed_cost > 100_000) {
    errors.fixed_cost = 'Постоянные издержки: от 0 до 100000';
  }
  if (!Number.isFinite(r.variable_cost) || r.variable_cost < 0 || r.variable_cost > 100_000) {
    errors.variable_cost = 'Переменные издержки: от 0 до 100000';
  }
  return errors;
}

export function validateCapital(value: number): string | null {
  if (!Number.isFinite(value) || value < 0) return 'Капитал не может быть отрицательным';
  if (value > 1_000_000_000) return 'Капитал не может превышать 1 000 000 000';
  return null;
}

export interface ScenarioEventInput {
  event_id: number;
  date_start: string;
  date_end: string;
}
export interface ScenarioInput {
  name: string;
  period_start: string;
  period_end: string;
  price_index: number;
  sensitivity: number;
  base_market_index: number;
  events: ScenarioEventInput[];
}

export function validateScenario(s: ScenarioInput): FormErrors {
  const errors: FormErrors = {};
  if (s.name.trim() === '') errors.name = 'Укажите название';
  else if (s.name.length > 150) errors.name = 'Название: не более 150 символов';
  if (!s.period_start) errors.period_start = 'Укажите начало периода';
  if (!s.period_end) errors.period_end = 'Укажите конец периода';
  if (s.period_start && s.period_end) {
    if (s.period_start > s.period_end) errors.period_end = 'Начало периода позже его окончания';
    else if (daysBetween(s.period_start, s.period_end) > MAX_SCENARIO_DAYS) {
      errors.period_end = 'Период сценария не может превышать 366 суток';
    }
  }
  if (!(s.price_index > 0 && s.price_index <= 5)) errors.price_index = 'Индекс цен конкурентов: больше 0 и не более 5';
  if (!(s.sensitivity >= 0 && s.sensitivity <= 3)) errors.sensitivity = 'Чувствительность: от 0 до 3';
  if (Number.isFinite(s.base_market_index) ? s.base_market_index <= 0 : false) {
    errors.base_market_index = 'Базовый RevPAR рынка должен быть больше 0';
  }
  s.events.forEach((ev, i) => {
    if (!ev.event_id) errors[`events.${i}`] = 'Выберите событие';
    else if (!ev.date_start || !ev.date_end) errors[`events.${i}`] = 'Укажите даты события';
    else if (ev.date_start > ev.date_end) errors[`events.${i}`] = 'Дата начала события позже даты окончания';
    else if (s.period_start && s.period_end && (ev.date_start < s.period_start || ev.date_end > s.period_end)) {
      errors[`events.${i}`] = 'Событие выходит за период сценария';
    }
  });
  return errors;
}

export function validateRoomType(name: string, capacity: number, basePrice: number): FormErrors {
  const errors: FormErrors = {};
  if (name.trim() === '' || name.length > 80) errors.name = 'Название: от 1 до 80 символов';
  if (!Number.isInteger(capacity) || capacity < 1 || capacity > 20) errors.capacity = 'Вместимость: целое от 1 до 20';
  if (!(basePrice > 0 && basePrice <= 100_000)) errors.base_price = 'Базовая цена: больше 0 и не более 100000';
  return errors;
}

export function validateMarketEvent(name: string, type: string, coef: number): FormErrors {
  const errors: FormErrors = {};
  if (name.trim() === '' || name.length > 100) errors.name = 'Название: от 1 до 100 символов';
  if (type.trim() === '' || type.length > 40) errors.type = 'Тип: от 1 до 40 символов';
  if (!(coef > -1 && coef <= 5)) errors.influence_coefficient = 'Коэффициент: больше -1 и не более 5';
  return errors;
}
