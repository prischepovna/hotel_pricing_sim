import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { fieldErrors } from '../../api/errors';
import { useMarketEvents } from '../../api/reference';
import { useAssign, useAssignments, useRemoveAssignment, useSaveScenario, useScenario } from '../../api/scenarios';
import { useGroups, useUsers } from '../../api/users';
import type { MarketEventOut, ScenarioOut } from '../../api/types';
import { ErrorMessage } from '../../components/ErrorMessage';
import { SelectField, TextAreaField, TextField } from '../../components/fields';
import { Spinner, EmptyState } from '../../components/states';
import { useToast } from '../../components/Toast';
import { Card, PageHeader } from '../../components/ui';
import { formatDate, toNumber } from '../../lib/format';
import { hasErrors, validateScenario } from '../../lib/validators';
import type { FormErrors } from '../../lib/validators';
import { EventTimeline } from './EventTimeline';

interface EventRow {
  event_id: string;
  date_start: string;
  date_end: string;
}

function ScenarioForm({ scenario, events }: { scenario: ScenarioOut | null; events: MarketEventOut[] }) {
  const navigate = useNavigate();
  const toast = useToast();
  const save = useSaveScenario();
  const [name, setName] = useState(scenario?.name ?? '');
  const [description, setDescription] = useState(scenario?.description ?? '');
  const [start, setStart] = useState(scenario?.period_start ?? '');
  const [end, setEnd] = useState(scenario?.period_end ?? '');
  const [priceIndex, setPriceIndex] = useState(String(scenario?.competitor_params?.price_index ?? 1));
  const [sensitivity, setSensitivity] = useState(String(scenario?.competitor_params?.sensitivity ?? 0.5));
  const [marketIndex, setMarketIndex] = useState(scenario?.base_market_index != null ? String(scenario.base_market_index) : '');
  const [rows, setRows] = useState<EventRow[]>(() => (scenario?.events ?? []).map((e) => ({ event_id: String(e.event_id), date_start: e.date_start, date_end: e.date_end })));
  const [errors, setErrors] = useState<FormErrors>({});

  const patchRow = (i: number, p: Partial<EventRow>) => setRows((cur) => cur.map((r, idx) => (idx === i ? { ...r, ...p } : r)));

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const input = {
      name,
      period_start: start,
      period_end: end,
      price_index: toNumber(priceIndex),
      sensitivity: toNumber(sensitivity),
      base_market_index: toNumber(marketIndex),
      events: rows.map((r) => ({ event_id: Number(r.event_id), date_start: r.date_start, date_end: r.date_end })),
    };
    const next = validateScenario(input);
    setErrors(next);
    if (hasErrors(next)) return;
    save.mutate(
      {
        id: scenario?.id,
        data: {
          name: name.trim(),
          description: description.trim() === '' ? null : description.trim(),
          period_start: start,
          period_end: end,
          competitor_params: { price_index: input.price_index, sensitivity: input.sensitivity },
          base_market_index: Number.isFinite(input.base_market_index) ? input.base_market_index : null,
          events: input.events,
        },
      },
      {
        onSuccess: (saved) => {
          toast.success('Сценарий сохранён');
          if (!scenario) navigate(`/teacher/scenarios/${saved.id}`, { replace: true });
        },
        onError: (err) => setErrors(fieldErrors(err)),
      },
    );
  };

  const timelineEvents = rows
    .filter((r) => r.event_id)
    .map((r) => ({ name: events.find((x) => x.id === Number(r.event_id))?.name ?? 'Событие', date_start: r.date_start, date_end: r.date_end }));

  return (
    <form className="stack" onSubmit={onSubmit} noValidate>
      <Card title="Основные параметры">
        <div className="form">
          <TextField label="Название" value={name} onChange={(e) => setName(e.target.value)} error={errors.name} />
          <TextAreaField label="Описание" rows={3} value={description} onChange={(e) => setDescription(e.target.value)} error={errors.description} />
          <div className="filters">
            <TextField label="Начало периода" type="date" value={start} onChange={(e) => setStart(e.target.value)} error={errors.period_start} />
            <TextField label="Конец периода" type="date" value={end} onChange={(e) => setEnd(e.target.value)} error={errors.period_end} hint="Не более 366 суток" />
          </div>
        </div>
      </Card>
      <Card title="Рынок и конкуренты">
        <div className="filters">
          <TextField label="Индекс цен конкурентов" inputMode="decimal" value={priceIndex} onChange={(e) => setPriceIndex(e.target.value)} error={errors.price_index ?? errors['competitor_params.price_index']} hint="1 = на уровне рынка; больше 0 и не более 5" />
          <TextField label="Чувствительность к цене" inputMode="decimal" value={sensitivity} onChange={(e) => setSensitivity(e.target.value)} error={errors.sensitivity ?? errors['competitor_params.sensitivity']} hint="От 0 до 3" />
          <TextField label="Базовый рыночный RevPAR, BYN" inputMode="decimal" value={marketIndex} onChange={(e) => setMarketIndex(e.target.value)} error={errors.base_market_index} hint="Необязательно; больше 0" />
        </div>
      </Card>
      <Card
        title="События"
        actions={
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setRows((cur) => [...cur, { event_id: '', date_start: start, date_end: start }])} disabled={events.length === 0}>
            Добавить событие
          </button>
        }
      >
        {events.length === 0 && <p className="muted">Справочник рыночных событий пуст — добавьте события в разделе «Справочники».</p>}
        <EventTimeline periodStart={start} periodEnd={end} events={timelineEvents} />
        {rows.map((r, i) => (
          <div className="filters event-row" key={i}>
            <SelectField label={`Событие ${i + 1}`} value={r.event_id} onChange={(e) => patchRow(i, { event_id: e.target.value })} placeholder="Выберите событие" options={events.map((x) => ({ value: x.id, label: `${x.name} (${x.type}, ${x.influence_coefficient})` }))} error={errors[`events.${i}`]} />
            <TextField label="Начало" type="date" value={r.date_start} min={start} max={end} onChange={(e) => patchRow(i, { date_start: e.target.value })} />
            <TextField label="Окончание" type="date" value={r.date_end} min={start} max={end} onChange={(e) => patchRow(i, { date_end: e.target.value })} />
            <div className="filters-action">
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setRows((cur) => cur.filter((_, idx) => idx !== i))}>
                Убрать
              </button>
            </div>
          </div>
        ))}
      </Card>
      {save.isError && Object.keys(errors).length === 0 && <ErrorMessage error={save.error} />}
      <div className="actions-row">
        <button type="submit" className="btn btn-primary" disabled={save.isPending}>
          {save.isPending ? 'Сохранение…' : 'Сохранить сценарий'}
        </button>
        <Link to="/teacher/scenarios" className="btn btn-secondary">
          К списку
        </Link>
      </div>
    </form>
  );
}

function Assignments({ scenarioId }: { scenarioId: number }) {
  const toast = useToast();
  const assignments = useAssignments(scenarioId);
  const students = useUsers({ role: 'student', limit: 100, offset: 0, sort: 'full_name' });
  const groups = useGroups();
  const assign = useAssign(scenarioId);
  const remove = useRemoveAssignment(scenarioId);
  const [kind, setKind] = useState<'user' | 'group'>('group');
  const [target, setTarget] = useState('');
  const [deadline, setDeadline] = useState('');
  const [error, setError] = useState<string | null>(null);

  const label = (userId: number | null, groupId: number | null): string =>
    userId !== null
      ? `Ученик: ${students.data?.find((u) => u.id === userId)?.full_name ?? `№${userId}`}`
      : `Группа: ${groups.data?.find((g) => g.id === groupId)?.name ?? `№${groupId}`}`;

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!target) {
      setError(kind === 'user' ? 'Выберите ученика' : 'Выберите группу');
      return;
    }
    setError(null);
    assign.mutate(
      { user_id: kind === 'user' ? Number(target) : null, group_id: kind === 'group' ? Number(target) : null, deadline: deadline || null },
      { onSuccess: () => toast.success('Сценарий назначен'), onError: (err) => toast.error(err) },
    );
  };

  const options = kind === 'user' ? (students.data ?? []).map((u) => ({ value: u.id, label: u.full_name })) : (groups.data ?? []).map((g) => ({ value: g.id, label: g.name }));

  return (
    <Card title="Назначения">
      <form className="filters" onSubmit={onSubmit} noValidate aria-label="Назначить сценарий">
        <SelectField label="Кому" value={kind} onChange={(e) => { setKind(e.target.value as 'user' | 'group'); setTarget(''); }} options={[{ value: 'group', label: 'Группе' }, { value: 'user', label: 'Ученику' }]} />
        <SelectField label={kind === 'user' ? 'Ученик' : 'Группа'} value={target} onChange={(e) => setTarget(e.target.value)} placeholder="Выберите" options={options} error={error} />
        <TextField label="Срок сдачи" type="date" value={deadline} onChange={(e) => setDeadline(e.target.value)} />
        <div className="filters-action">
          <button type="submit" className="btn btn-primary" disabled={assign.isPending}>Назначить</button>
        </div>
      </form>
      {assignments.isPending && <Spinner />}
      {assignments.isError && <ErrorMessage error={assignments.error} onRetry={() => void assignments.refetch()} />}
      {assignments.data && assignments.data.length === 0 && <EmptyState title="Сценарий пока никому не назначен" />}
      {assignments.data && assignments.data.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <caption className="sr-only">Назначения сценария</caption>
            <thead>
              <tr>
                <th scope="col">Получатель</th>
                <th scope="col">Срок сдачи</th>
                <th scope="col"><span className="sr-only">Действия</span></th>
              </tr>
            </thead>
            <tbody>
              {assignments.data.map((a) => (
                <tr key={a.id}>
                  <th scope="row">{label(a.user_id, a.group_id)}</th>
                  <td>{a.deadline ? formatDate(a.deadline) : '—'}</td>
                  <td className="actions">
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => remove.mutate(a.id, { onError: (err) => toast.error(err) })}>
                      Отозвать
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

export function ScenarioEditorPage() {
  const { scenarioId } = useParams();
  const id = scenarioId ? Number(scenarioId) : null;
  const scenario = useScenario(id);
  const events = useMarketEvents();

  if (scenario.isError) return <ErrorMessage error={scenario.error} onRetry={() => void scenario.refetch()} />;
  if (events.isError) return <ErrorMessage error={events.error} onRetry={() => void events.refetch()} />;
  if ((id !== null && !scenario.data) || !events.data) return <Spinner />;

  return (
    <>
      <PageHeader
        title={scenario.data ? `Сценарий: ${scenario.data.name}` : 'Новый сценарий'}
        actions={
          scenario.data && (
            <Link to={`/teacher/scenarios/${scenario.data.id}/leaderboard`} className="btn btn-secondary">
              Рейтинг учеников
            </Link>
          )
        }
      />
      <div className="stack">
        <ScenarioForm key={scenario.data?.id ?? 'new'} scenario={scenario.data ?? null} events={events.data} />
        {scenario.data && <Assignments scenarioId={scenario.data.id} />}
      </div>
    </>
  );
}
