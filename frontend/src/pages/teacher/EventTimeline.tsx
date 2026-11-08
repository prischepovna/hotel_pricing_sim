import { daysBetween, formatDate } from '../../lib/format';

export interface TimelineEvent {
  name: string;
  date_start: string;
  date_end: string;
}

/** Временная шкала событий внутри периода сценария. */
export function EventTimeline({ periodStart, periodEnd, events }: { periodStart: string; periodEnd: string; events: TimelineEvent[] }) {
  if (!periodStart || !periodEnd || periodStart > periodEnd) return null;
  const total = daysBetween(periodStart, periodEnd) + 1;
  const valid = events.filter((e) => e.date_start && e.date_end && e.date_start <= e.date_end);

  return (
    <div className="timeline" role="group" aria-label="Временная шкала событий">
      <div className="timeline-axis">
        <span>{formatDate(periodStart)}</span>
        <span>{formatDate(periodEnd)}</span>
      </div>
      {valid.length === 0 && <p className="muted small">События не добавлены.</p>}
      {valid.map((e, i) => {
        const left = Math.max(0, (daysBetween(periodStart, e.date_start) / total) * 100);
        const width = Math.max(1.5, Math.min(100 - left, ((daysBetween(e.date_start, e.date_end) + 1) / total) * 100));
        return (
          <div className="timeline-row" key={`${e.name}-${i}`}>
            <div className="timeline-bar" style={{ left: `${left}%`, width: `${width}%` }} title={`${e.name}: ${formatDate(e.date_start)} — ${formatDate(e.date_end)}`} />
            <span className="timeline-label" style={{ left: `${Math.min(left, 70)}%` }}>
              {e.name}
            </span>
          </div>
        );
      })}
    </div>
  );
}
