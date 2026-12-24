import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { ConstraintOut, RoomOut } from '../../api/types';
import { apiError, jsonResponse, renderWithProviders, stubFetch } from '../../test/utils';
import { PriceRangeForm } from './PriceRangeForm';

const rooms: RoomOut[] = [
  { room_type_id: 4, quantity: 10, fixed_cost: 100, variable_cost: 10, room_type: { id: 4, name: 'Стандарт', capacity: 2, base_price: 3000 } },
];
const constraints: ConstraintOut[] = [{ room_type_id: 4, min_los: 1, price_floor: 1500, price_ceiling: 9000 }];

const setup = () =>
  renderWithProviders(<PriceRangeForm sessionId={9} rooms={rooms} constraints={constraints} minDate="2026-06-10" maxDate="2026-06-30" />);

async function fill(price: string, from?: string, to?: string) {
  if (from) await userEvent.type(screen.getByLabelText('С даты'), from);
  if (to) await userEvent.type(screen.getByLabelText('По дату'), to);
  await userEvent.type(screen.getByLabelText('Цена, BYN'), price);
  await userEvent.click(screen.getByRole('button', { name: 'Назначить цену' }));
}

describe('форма массового назначения цены', () => {
  it('показывает допустимые границы из ограничений', () => {
    stubFetch(() => jsonResponse({}));
    setup();
    expect(screen.getByText(/Допустимо:/)).toBeInTheDocument();
  });

  it.each([['1499'], ['9001'], ['0'], ['-10'], ['abc']])('не отправляет цену %s вне границ', async (price) => {
    const fetchMock = stubFetch(() => jsonResponse({ updated_days: 1 }));
    setup();
    await fill(price);
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('границы допустимы включительно и уходят в PUT /prices', async () => {
    const fetchMock = stubFetch(() => jsonResponse({ updated_days: 1 }));
    setup();
    await fill('1500');
    await screen.findByText('Цена назначена на дней: 1');
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/sessions/9/prices');
    expect(init.method).toBe('PUT');
    expect(JSON.parse(String(init.body))).toEqual({ room_type_id: 4, date_from: '2026-06-10', date_to: '2026-06-10', price: 1500 });
  });

  it('отклоняет прошедшую дату', async () => {
    const fetchMock = stubFetch(() => jsonResponse({}));
    setup();
    const from = screen.getByLabelText('С даты');
    await userEvent.clear(from);
    await userEvent.type(from, '2026-06-01');
    await userEvent.type(screen.getByLabelText('Цена, BYN'), '3000');
    await userEvent.click(screen.getByRole('button', { name: 'Назначить цену' }));
    expect(await screen.findByText('Нельзя менять цены на прошедшие даты')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('показывает ошибку сервера', async () => {
    stubFetch(() => apiError(422, 'PRICE_OUT_OF_BOUNDS', 'Цена должна быть в границах [1500; 9000]'));
    setup();
    await fill('3000');
    expect(await screen.findByRole('alert')).toHaveTextContent('Цена должна быть в границах [1500; 9000]');
  });
});
