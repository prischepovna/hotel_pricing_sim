const money = new Intl.NumberFormat('ru-RU', {
  style: 'currency',
  currency: 'BYN',
  maximumFractionDigits: 2,
  minimumFractionDigits: 0,
});
const number1 = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 1 });
const number2 = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 3 });
const percent = new Intl.NumberFormat('ru-RU', { style: 'percent', maximumFractionDigits: 1 });
const dateFmt = new Intl.DateTimeFormat('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric' });
const dateShortFmt = new Intl.DateTimeFormat('ru-RU', { day: '2-digit', month: '2-digit' });
const weekdayFmt = new Intl.DateTimeFormat('ru-RU', { weekday: 'short' });
const dateTimeFmt = new Intl.DateTimeFormat('ru-RU', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});

export const formatMoney = (v: number): string => money.format(v);
export const formatNumber = (v: number): string => number1.format(v);
export const formatDecimal = (v: number): string => number2.format(v);
/** Доля (0..1) в процентах. */
export const formatPercent = (v: number): string => percent.format(v);

/** Разбирает YYYY-MM-DD как локальную дату без сдвига часового пояса. */
export function parseISODate(iso: string): Date {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  return new Date(y ?? 1970, (m ?? 1) - 1, d ?? 1);
}

export function toISODate(date: Date): string {
  const y = String(date.getFullYear()).padStart(4, '0');
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export const formatDate = (iso: string): string => dateFmt.format(parseISODate(iso));
export const formatDateShort = (iso: string): string => dateShortFmt.format(parseISODate(iso));
export const formatWeekday = (iso: string): string => weekdayFmt.format(parseISODate(iso));
export const formatDateTime = (iso: string): string => dateTimeFmt.format(new Date(iso));

export function addDays(iso: string, days: number): string {
  const d = parseISODate(iso);
  d.setDate(d.getDate() + days);
  return toISODate(d);
}

/** Число суток между датами (включая обе границы не учитывается: разница). */
export function daysBetween(fromIso: string, toIso: string): number {
  const ms = parseISODate(toIso).getTime() - parseISODate(fromIso).getTime();
  return Math.round(ms / 86_400_000);
}

export function dateRange(fromIso: string, toIso: string): string[] {
  const out: string[] = [];
  const n = daysBetween(fromIso, toIso);
  for (let i = 0; i <= n; i += 1) out.push(addDays(fromIso, i));
  return out;
}

const MONTHS = [
  'январь',
  'февраль',
  'март',
  'апрель',
  'май',
  'июнь',
  'июль',
  'август',
  'сентябрь',
  'октябрь',
  'ноябрь',
  'декабрь',
];
export const monthName = (month: number): string => MONTHS[month - 1] ?? String(month);

/** Разбор числа из поля ввода (допускает запятую). Пустая строка -> NaN. */
export function toNumber(value: string): number {
  const s = value.trim().replace(',', '.');
  return s === '' ? Number.NaN : Number(s);
}
