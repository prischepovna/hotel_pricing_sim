import { describe, expect, it } from 'vitest';
import {
  hasErrors,
  validateCapital,
  validateConstraint,
  validateEmail,
  validateLogin,
  validatePassword,
  validatePrice,
  validatePriceRange,
  validateRoom,
  validateScenario,
} from './validators';

describe('validatePassword', () => {
  it.each([
    ['abc123', 'не менее 8'],
    ['abcdefgh', 'цифру'],
    ['12345678', 'букву'],
  ])('отклоняет %s', (value, part) => {
    expect(validatePassword(value)).toContain(part);
  });
  it('принимает пароль с буквой и цифрой от 8 символов', () => {
    expect(validatePassword('Passw0rd')).toBeNull();
    expect(validatePassword('пароль123')).toBeNull();
  });
});

describe('логин и e-mail', () => {
  it('логин: длина и символы', () => {
    expect(validateLogin('ab')).not.toBeNull();
    expect(validateLogin('иван')).not.toBeNull();
    expect(validateLogin('ivan.petrov-1')).toBeNull();
  });
  it('e-mail необязателен, но проверяется формат', () => {
    expect(validateEmail('')).toBeNull();
    expect(validateEmail('a@b')).not.toBeNull();
    expect(validateEmail('a@b.ru')).toBeNull();
  });
});

describe('validatePrice', () => {
  it('цена должна быть положительной и конечной', () => {
    expect(validatePrice(Number.NaN)).toBe('Укажите цену');
    expect(validatePrice(0)).toContain('больше 0');
    expect(validatePrice(-5)).toContain('больше 0');
    expect(validatePrice(1_000_001)).not.toBeNull();
    expect(validatePrice(0.01)).toBeNull();
  });
  it('границы floor/ceiling включительно', () => {
    const bounds = { floor: 1000, ceiling: 5000 };
    expect(validatePrice(999.99, bounds)).not.toBeNull();
    expect(validatePrice(1000, bounds)).toBeNull();
    expect(validatePrice(5000, bounds)).toBeNull();
    expect(validatePrice(5000.01, bounds)).not.toBeNull();
  });
});

describe('validatePriceRange', () => {
  const base = { dateFrom: '2026-05-10', dateTo: '2026-05-12', price: 3000, minDate: '2026-05-10', maxDate: '2026-05-31' };
  it('корректный диапазон', () => {
    expect(hasErrors(validatePriceRange(base))).toBe(false);
  });
  it('конец раньше начала, прошедшие даты, выход за период', () => {
    expect(validatePriceRange({ ...base, dateTo: '2026-05-09' }).date_to).toBeDefined();
    expect(validatePriceRange({ ...base, dateFrom: '2026-05-09', dateTo: '2026-05-09' }).date_from).toContain('прошедшие');
    expect(validatePriceRange({ ...base, dateTo: '2026-06-01' }).date_to).toContain('период');
  });
  it('цена вне границ', () => {
    expect(validatePriceRange({ ...base, price: 100, bounds: { floor: 500, ceiling: 9000 } }).price).toBeDefined();
  });
});

describe('validateConstraint', () => {
  it('допускает floor == ceiling и MinLOS 1..30', () => {
    expect(hasErrors(validateConstraint({ min_los: 1, price_floor: 2000, price_ceiling: 2000 }))).toBe(false);
    expect(hasErrors(validateConstraint({ min_los: 30, price_floor: 1, price_ceiling: 2 }))).toBe(false);
  });
  it('MinLOS вне 1..30 или дробный', () => {
    expect(validateConstraint({ min_los: 0, price_floor: 1, price_ceiling: 2 }).min_los).toBeDefined();
    expect(validateConstraint({ min_los: 31, price_floor: 1, price_ceiling: 2 }).min_los).toBeDefined();
    expect(validateConstraint({ min_los: 1.5, price_floor: 1, price_ceiling: 2 }).min_los).toBeDefined();
  });
  it('floor > ceiling и нулевые границы', () => {
    expect(validateConstraint({ min_los: 1, price_floor: 3000, price_ceiling: 2000 }).price_ceiling).toContain('меньше нижней');
    expect(validateConstraint({ min_los: 1, price_floor: 0, price_ceiling: 2000 }).price_floor).toBeDefined();
  });
});

describe('отель и сценарий', () => {
  it('номерной фонд', () => {
    expect(hasErrors(validateRoom({ quantity: 10, fixed_cost: 0, variable_cost: 100 }))).toBe(false);
    expect(validateRoom({ quantity: 0, fixed_cost: 0, variable_cost: 0 }).quantity).toBeDefined();
    expect(validateRoom({ quantity: 5, fixed_cost: -1, variable_cost: 0 }).fixed_cost).toBeDefined();
    expect(validateCapital(-1)).not.toBeNull();
    expect(validateCapital(0)).toBeNull();
  });

  const scenario = {
    name: 'Лето',
    period_start: '2026-06-01',
    period_end: '2026-08-31',
    price_index: 1,
    sensitivity: 0.5,
    base_market_index: Number.NaN,
    events: [{ event_id: 1, date_start: '2026-07-01', date_end: '2026-07-05' }],
  };
  it('корректный сценарий', () => {
    expect(hasErrors(validateScenario(scenario))).toBe(false);
  });
  it('период и события', () => {
    expect(validateScenario({ ...scenario, period_end: '2026-05-01' }).period_end).toBeDefined();
    expect(validateScenario({ ...scenario, period_end: '2028-01-01' }).period_end).toContain('366');
    expect(validateScenario({ ...scenario, events: [{ event_id: 1, date_start: '2026-05-01', date_end: '2026-05-03' }] })['events.0']).toContain('за период');
    expect(validateScenario({ ...scenario, events: [{ event_id: 0, date_start: '', date_end: '' }] })['events.0']).toBeDefined();
  });
  it('параметры конкурентов', () => {
    expect(validateScenario({ ...scenario, price_index: 0 }).price_index).toBeDefined();
    expect(validateScenario({ ...scenario, price_index: 5.1 }).price_index).toBeDefined();
    expect(validateScenario({ ...scenario, sensitivity: 3.1 }).sensitivity).toBeDefined();
    expect(validateScenario({ ...scenario, base_market_index: 0 }).base_market_index).toBeDefined();
  });
});
