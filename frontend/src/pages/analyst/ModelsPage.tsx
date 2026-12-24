import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useActiveModel, useDatasets, useModelImportance, useModelMetrics, useModels, useModelsMetrics, usePublishModel, useTrainModel } from '../../api/analytics';
import type { Algorithm, ModelOut } from '../../api/types';
import { BarChartCard } from '../../components/charts';
import { ErrorMessage } from '../../components/ErrorMessage';
import { SelectField } from '../../components/fields';
import { ConfirmDialog } from '../../components/Modal';
import { QueryBoundary, Spinner } from '../../components/states';
import { useToast } from '../../components/Toast';
import { Badge, Card, KpiCard, PageHeader } from '../../components/ui';
import { formatDateTime, formatDecimal } from '../../lib/format';

export const ALGORITHMS: { value: Algorithm; label: string }[] = [
  { value: 'ridge', label: 'Ridge-регрессия' },
  { value: 'random_forest', label: 'Случайный лес' },
  { value: 'gradient_boosting', label: 'Градиентный бустинг' },
];
const algoLabel = (a: string): string => ALGORITHMS.find((x) => x.value === a)?.label ?? a;

const MODEL_STATUS: Record<string, string> = { training: 'Обучается', trained: 'Обучена', failed: 'Ошибка', cancelled: 'Отменена', retired: 'Выведена' };

function ActiveModelCard() {
  const active = useActiveModel();
  return (
    <Card title="Активная модель">
      <QueryBoundary query={active}>
        {(m) =>
          m ? (
            <p>
              <Badge tone="success">Используется в симуляции</Badge> версия <strong>{m.version}</strong> · {algoLabel(m.algorithm)} · обучена {m.train_date ? formatDateTime(m.train_date) : '—'}
            </p>
          ) : (
            <p>
              <Badge tone="warning">Нет активной модели</Badge> Ученики не смогут выполнять шаги, пока не опубликована ни одна версия.
            </p>
          )
        }
      </QueryBoundary>
    </Card>
  );
}

function TrainForm() {
  const toast = useToast();
  const datasets = useDatasets();
  const train = useTrainModel();
  const [datasetId, setDatasetId] = useState('');
  const [algorithm, setAlgorithm] = useState<Algorithm>('ridge');
  const [error, setError] = useState<string | null>(null);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!datasetId) {
      setError('Выберите набор данных');
      return;
    }
    setError(null);
    train.mutate(
      { dataset_id: Number(datasetId), algorithm },
      { onSuccess: (res) => toast.success(`Задача обучения №${res.job.id} поставлена в очередь`) },
    );
  };

  const valid = (datasets.data ?? []).filter((d) => d.status === 'validated');
  return (
    <Card title="Запуск обучения">
      <form className="filters" onSubmit={onSubmit} noValidate aria-label="Запуск обучения">
        <SelectField label="Набор данных" value={datasetId} onChange={(e) => setDatasetId(e.target.value)} placeholder="Выберите набор" options={valid.map((d) => ({ value: d.id, label: `${d.name} (${d.row_count} строк)` }))} error={error} />
        <SelectField label="Алгоритм" value={algorithm} onChange={(e) => setAlgorithm(e.target.value as Algorithm)} options={ALGORITHMS} />
        <div className="filters-action">
          <button type="submit" className="btn btn-primary" disabled={train.isPending}>
            {train.isPending ? 'Постановка…' : 'Обучить модель'}
          </button>
        </div>
      </form>
      {train.isError && <ErrorMessage error={train.error} compact />}
      {train.isSuccess && (
        <p className="muted">
          Ход обучения — на странице <Link to="/analyst/jobs">«Задачи обучения»</Link>.
        </p>
      )}
    </Card>
  );
}

function ModelDetails({ model }: { model: ModelOut }) {
  const metrics = useModelMetrics(model.id);
  const importance = useModelImportance(model.id);
  return (
    <Card title={`Версия ${model.version}`}>
      <div className="stack">
        {metrics.isPending ? (
          <Spinner />
        ) : metrics.isError ? (
          <ErrorMessage error={metrics.error} compact />
        ) : (
          <div className="kpis">
            <KpiCard label="MAE" value={formatDecimal(metrics.data.mae)} hint="Средняя абсолютная ошибка" />
            <KpiCard label="RMSE" value={formatDecimal(metrics.data.rmse)} hint="Среднеквадратичная ошибка" />
          </div>
        )}
        <QueryBoundary query={importance} isEmpty={(d) => d.length === 0} emptyTitle="Важность признаков недоступна">
          {(items) => {
            const rows = [...items].sort((a, b) => b.importance_value - a.importance_value).slice(0, 15).map((i) => ({ ...i }));
            return <BarChartCard title="Важность признаков" data={rows} xKey="feature_name" series={[{ key: 'importance_value', label: 'Важность' }]} horizontal height={Math.max(220, rows.length * 28)} yFormat={formatDecimal} />;
          }}
        </QueryBoundary>
      </div>
    </Card>
  );
}

function ModelsComparison({ models }: { models: ModelOut[] }) {
  const results = useModelsMetrics(models.map((m) => m.id));
  if (results.some((r) => r.isPending)) return <Spinner />;
  const rows = models.map((m, i) => {
    const r = results[i];
    return { version: m.version, algorithm: algoLabel(m.algorithm), mae: r?.data?.mae, rmse: r?.data?.rmse };
  });
  const chart = rows.filter((r) => r.mae !== undefined && r.rmse !== undefined).map((r) => ({ version: r.version, mae: r.mae as number, rmse: r.rmse as number }));
  return (
    <Card title="Сравнение версий">
      <div className="stack">
        <div className="table-wrap">
          <table className="table">
            <caption className="sr-only">Сравнение метрик версий моделей</caption>
            <thead>
              <tr>
                <th scope="col">Версия</th>
                <th scope="col">Алгоритм</th>
                <th scope="col" className="num">MAE</th>
                <th scope="col" className="num">RMSE</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.version}>
                  <th scope="row">{r.version}</th>
                  <td>{r.algorithm}</td>
                  <td className="num">{r.mae !== undefined ? formatDecimal(r.mae) : 'нет метрик'}</td>
                  <td className="num">{r.rmse !== undefined ? formatDecimal(r.rmse) : 'нет метрик'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {chart.length > 0 && <BarChartCard title="MAE и RMSE по версиям (меньше — лучше)" data={chart} xKey="version" series={[{ key: 'mae', label: 'MAE' }, { key: 'rmse', label: 'RMSE' }]} yFormat={formatDecimal} />}
      </div>
    </Card>
  );
}

export function ModelsPage() {
  const toast = useToast();
  const models = useModels();
  const publish = usePublishModel();
  const [detailId, setDetailId] = useState<number | null>(null);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [toPublish, setToPublish] = useState<ModelOut | null>(null);

  const toggleCompare = (id: number) => setCompareIds((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]));

  const confirmPublish = () => {
    if (!toPublish) return;
    publish.mutate(toPublish.id, {
      onSuccess: (m) => toast.success(`Версия ${m.version} опубликована и стала активной`),
      onError: (err) => toast.error(err),
      onSettled: () => setToPublish(null),
    });
  };

  return (
    <>
      <PageHeader title="Модели прогнозирования" subtitle="Версии, метрики качества и публикация" />
      <div className="stack">
        <ActiveModelCard />
        <TrainForm />
        <Card title="Версии моделей">
          <QueryBoundary query={models} isEmpty={(d) => d.length === 0} emptyTitle="Моделей пока нет" emptyText="Запустите обучение на загруженном наборе данных.">
            {(rows) => (
              <>
                <div className="table-wrap">
                  <table className="table">
                    <caption className="sr-only">Версии моделей</caption>
                    <thead>
                      <tr>
                        <th scope="col">Сравнить</th>
                        <th scope="col">Версия</th>
                        <th scope="col">Алгоритм</th>
                        <th scope="col">Статус</th>
                        <th scope="col">Обучена</th>
                        <th scope="col"><span className="sr-only">Действия</span></th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((m) => (
                        <tr key={m.id} className={m.is_active ? 'row-current' : undefined}>
                          <td>
                            <input type="checkbox" aria-label={`Сравнить версию ${m.version}`} checked={compareIds.includes(m.id)} onChange={() => toggleCompare(m.id)} />
                          </td>
                          <th scope="row">
                            {m.version} {m.is_active && <Badge tone="success">Активная</Badge>}
                          </th>
                          <td>{algoLabel(m.algorithm)}</td>
                          <td>{MODEL_STATUS[m.status] ?? m.status}</td>
                          <td>{m.train_date ? formatDateTime(m.train_date) : '—'}</td>
                          <td className="actions">
                            <button type="button" className="btn btn-secondary btn-sm" disabled={m.status !== 'trained' && m.status !== 'retired'} onClick={() => setDetailId(m.id)}>
                              Метрики
                            </button>
                            <button type="button" className="btn btn-primary btn-sm" disabled={(m.status !== 'trained' && m.status !== 'retired') || m.is_active} onClick={() => setToPublish(m)}>
                              {m.status === 'retired' ? 'Сделать активной' : 'Опубликовать'}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {compareIds.length === 1 && <p className="muted small">Отметьте ещё хотя бы одну версию для сравнения.</p>}
                {(() => {
                  const selected = rows.filter((m) => compareIds.includes(m.id));
                  const detail = rows.find((m) => m.id === detailId);
                  return (
                    <div className="stack">
                      {selected.length >= 2 && <ModelsComparison models={selected} />}
                      {detail && <ModelDetails model={detail} />}
                    </div>
                  );
                })()}
              </>
            )}
          </QueryBoundary>
        </Card>
      </div>
      {toPublish && (
        <ConfirmDialog
          title={toPublish.status === 'retired' ? 'Вернуть версию в работу?' : 'Опубликовать версию модели?'}
          message={`Версия ${toPublish.version} станет активной и будет использоваться во всех симуляциях. Текущая активная модель будет заменена. Опубликованная версия неизменяема.`}
          confirmLabel={toPublish.status === 'retired' ? 'Сделать активной' : 'Опубликовать'}
          busy={publish.isPending}
          onConfirm={confirmPublish}
          onCancel={() => setToPublish(null)}
        />
      )}
    </>
  );
}
