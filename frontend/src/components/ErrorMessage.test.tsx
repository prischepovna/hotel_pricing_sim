import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../api/client';
import { describeError, fieldErrors } from '../api/errors';
import { ErrorMessage } from './ErrorMessage';

describe('ErrorMessage', () => {
  it('показывает сообщение, детали валидации и код обращения', () => {
    const err = new ApiError(422, 'VALIDATION_ERROR', 'Ошибка валидации данных', [{ field: 'price', message: 'должно быть больше 0' }], 'abc123');
    render(<ErrorMessage error={err} />);
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('Ошибка валидации данных');
    expect(alert).toHaveTextContent('price: должно быть больше 0');
    expect(alert).toHaveTextContent('Код обращения: abc123');
  });

  it('понятно описывает недоступность ML-сервиса (503)', () => {
    render(<ErrorMessage error={new ApiError(503, 'ML_UNAVAILABLE', 'ml down')} />);
    expect(screen.getByRole('alert')).toHaveTextContent('Сервис прогнозирования временно недоступен');
  });

  it('выводит построчные ошибки датасета', () => {
    const err = new ApiError(422, 'DATASET_INVALID', 'Файл содержит ошибки', [
      { row: 5, column: 'price', message: 'не число' },
      { row: null, column: null, message: 'Показаны первые 50 ошибок' },
    ]);
    render(<ErrorMessage error={err} />);
    expect(screen.getByText('строка 5, колонка «price»: не число')).toBeInTheDocument();
    expect(screen.getByText('Показаны первые 50 ошибок')).toBeInTheDocument();
  });

  it('кнопка «Повторить» вызывает обработчик', async () => {
    const retry = vi.fn();
    render(<ErrorMessage error={new Error('сбой')} onRetry={retry} />);
    await userEvent.click(screen.getByRole('button', { name: 'Повторить' }));
    expect(retry).toHaveBeenCalledOnce();
  });
});

describe('describeError / fieldErrors', () => {
  it('обычное исключение', () => {
    expect(describeError(new Error('oops')).message).toBe('oops');
    expect(describeError('строка').message).toBe('Неизвестная ошибка');
  });
  it('fieldErrors берёт только VALIDATION_ERROR', () => {
    const v = new ApiError(422, 'VALIDATION_ERROR', 'm', [{ field: 'email', message: 'bad' }]);
    expect(fieldErrors(v)).toEqual({ email: 'bad' });
    expect(fieldErrors(new ApiError(409, 'LOGIN_TAKEN', 'm'))).toEqual({});
    expect(fieldErrors(null)).toEqual({});
  });
});
