import { fireEvent, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { apiError, jsonResponse, renderWithProviders, stubFetch } from '../../test/utils';
import { DatasetImportForm, validateDatasetFile } from './DatasetImportForm';

const csv = (name = 'hotel.csv') => new File(['a,b\n1,2'], name, { type: 'text/csv' });

describe('validateDatasetFile', () => {
  it('проверяет название, тип и размер', () => {
    expect(validateDatasetFile('', csv()).name).toBeDefined();
    expect(validateDatasetFile('x', null).file).toBeDefined();
    expect(validateDatasetFile('x', csv('virus.exe')).file).toContain('.csv');
    const big = new File([new Uint8Array(21 * 1024 * 1024)], 'big.csv');
    expect(validateDatasetFile('x', big).file).toContain('20');
    expect(validateDatasetFile('x', csv())).toEqual({});
  });
});

describe('форма импорта датасета', () => {
  it('принимает файл через drag-and-drop и отправляет multipart', async () => {
    const fetchMock = stubFetch(() => jsonResponse({ id: 1, name: 'hotel', uploader_id: 1, upload_date: '2026-01-01T00:00:00Z', status: 'validated', row_count: 120, error_report: null }, 201));
    renderWithProviders(<DatasetImportForm />);
    const zone = screen.getByRole('button', { name: /Область загрузки файла/ });
    fireEvent.drop(zone, { dataTransfer: { files: [csv()] } });
    expect(await screen.findByText('hotel.csv')).toBeInTheDocument();
    expect(screen.getByLabelText('Название набора данных')).toHaveValue('hotel');
    await userEvent.click(screen.getByRole('button', { name: 'Импортировать' }));
    await screen.findByText(/импортирован: 120 строк/);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/datasets/import');
    const body = init.body as FormData;
    expect(body.get('name')).toBe('hotel');
    expect((body.get('file') as File).name).toBe('hotel.csv');
  });

  it('не отправляет форму без файла', async () => {
    const fetchMock = stubFetch(() => jsonResponse({}));
    renderWithProviders(<DatasetImportForm />);
    await userEvent.type(screen.getByLabelText('Название набора данных'), 'Набор');
    await userEvent.click(screen.getByRole('button', { name: 'Импортировать' }));
    expect(await screen.findByText('Выберите файл .csv или .xlsx')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('показывает построчные ошибки при 422 DATASET_INVALID', async () => {
    stubFetch(() =>
      apiError(422, 'DATASET_INVALID', 'Файл содержит ошибки, набор данных не сохранён', [
        { row: 3, column: 'price', message: 'значение не является числом' },
        { row: 17, column: 'lead_time', message: 'отрицательное значение' },
      ]),
    );
    renderWithProviders(<DatasetImportForm />);
    fireEvent.drop(screen.getByRole('button', { name: /Область загрузки файла/ }), { dataTransfer: { files: [csv('bad.csv')] } });
    await userEvent.click(screen.getByRole('button', { name: 'Импортировать' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Файл содержит ошибки');
    expect(screen.getByText('строка 3, колонка «price»: значение не является числом')).toBeInTheDocument();
    expect(screen.getByText('строка 17, колонка «lead_time»: отрицательное значение')).toBeInTheDocument();
  });
});
