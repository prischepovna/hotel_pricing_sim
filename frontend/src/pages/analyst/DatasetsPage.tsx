import { useState } from 'react';
import { useDatasets, useDatasetStats } from '../../api/analytics';
import type { DatasetOut } from '../../api/types';
import { BarChartCard, LineChartCard } from '../../components/charts';
import { QueryBoundary } from '../../components/states';
import { Badge, Card, KpiCard, PageHeader } from '../../components/ui';
import { formatDate, formatDateTime, formatMoney, formatNumber, formatPercent, monthName } from '../../lib/format';
import { DatasetImportForm } from './DatasetImportForm';

function DatasetStatsCard({ dataset, onClose }: { dataset: DatasetOut; onClose: () => void }) {
  const stats = useDatasetStats(dataset.id);
  return (
    <Card
      title={`Статистика: ${dataset.name}`}
      actions={
        <button type="button" className="btn btn-secondary btn-sm" onClick={onClose}>
          Закрыть
        </button>
      }
    >
      <QueryBoundary query={stats}>
        {(s) => {
          const rows = s.by_month.map((m) => ({ ...m, monthLabel: monthName(m.month) }));
          return (
            <div className="stack">
              <div className="kpis">
                <KpiCard label="Строк" value={formatNumber(s.rows)} />
                <KpiCard label="Доля отмен" value={formatPercent(s.cancel_rate)} />
                <KpiCard label="Период данных" value={s.date_from && s.date_to ? `${formatDate(s.date_from)} — ${formatDate(s.date_to)}` : '—'} />
              </div>
              <div className="grid-2">
                <BarChartCard title="Бронирования по месяцам" data={rows} xKey="monthLabel" series={[{ key: 'bookings', label: 'Бронирования' }]} yFormat={formatNumber} />
                <LineChartCard title="Средняя цена по месяцам" data={rows} xKey="monthLabel" series={[{ key: 'avg_price', label: 'Средняя цена' }]} yFormat={formatMoney} />
              </div>
            </div>
          );
        }}
      </QueryBoundary>
    </Card>
  );
}

export function DatasetsPage() {
  const datasets = useDatasets();
  const [selected, setSelected] = useState<DatasetOut | null>(null);

  return (
    <>
      <PageHeader title="Датасеты" subtitle="Исторические данные бронирований для обучения моделей" />
      <div className="stack">
        <Card title="Импорт данных">
          <DatasetImportForm />
        </Card>
        {selected && <DatasetStatsCard dataset={selected} onClose={() => setSelected(null)} />}
        <Card title="Загруженные наборы">
          <QueryBoundary query={datasets} isEmpty={(d) => d.length === 0} emptyTitle="Наборов данных пока нет" emptyText="Загрузите первый файл выше.">
            {(rows) => (
              <div className="table-wrap">
                <table className="table">
                  <caption className="sr-only">Список датасетов</caption>
                  <thead>
                    <tr>
                      <th scope="col">Название</th>
                      <th scope="col">Загружен</th>
                      <th scope="col" className="num">Строк</th>
                      <th scope="col">Статус</th>
                      <th scope="col"><span className="sr-only">Действия</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((d) => (
                      <tr key={d.id}>
                        <th scope="row">{d.name}</th>
                        <td>{formatDateTime(d.upload_date)}</td>
                        <td className="num">{formatNumber(d.row_count)}</td>
                        <td>{d.status === 'validated' ? <Badge tone="success">Проверен</Badge> : <Badge tone="danger">Отклонён</Badge>}</td>
                        <td className="actions">
                          <button type="button" className="btn btn-secondary btn-sm" disabled={d.status !== 'validated'} onClick={() => setSelected(d)}>
                            Статистика
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </QueryBoundary>
        </Card>
      </div>
    </>
  );
}
