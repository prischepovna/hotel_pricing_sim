import { describeError } from '../api/errors';

interface Props {
  error: unknown;
  onRetry?: () => void;
  compact?: boolean;
}

/** Отображает ошибку API: сообщение, построчные детали и идентификатор корреляции. */
export function ErrorMessage({ error, onRetry, compact = false }: Props) {
  const view = describeError(error);
  return (
    <div className={`alert alert-error${compact ? ' alert-compact' : ''}`} role="alert">
      <div className="alert-body">
        {!compact && <strong className="alert-title">{view.title}</strong>}
        <p>{view.message}</p>
        {view.details.length > 0 && (
          <ul className="alert-details">
            {view.details.slice(0, 50).map((line, i) => (
              <li key={`${i}-${line}`}>{line}</li>
            ))}
            {view.details.length > 50 && <li>…и ещё {view.details.length - 50}</li>}
          </ul>
        )}
        {view.correlationId && (
          <p className="muted small">Код обращения: {view.correlationId}</p>
        )}
      </div>
      {onRetry && (
        <button type="button" className="btn btn-secondary btn-sm" onClick={onRetry}>
          Повторить
        </button>
      )}
    </div>
  );
}
