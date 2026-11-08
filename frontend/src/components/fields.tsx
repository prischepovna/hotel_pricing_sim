import { useId } from 'react';
import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react';

interface FieldShellProps {
  label: string;
  error?: string | null;
  hint?: string;
  inputId: string;
  children: ReactNode;
}

function FieldShell({ label, error, hint, inputId, children }: FieldShellProps) {
  return (
    <div className={`field${error ? ' field-invalid' : ''}`}>
      <label htmlFor={inputId}>{label}</label>
      {children}
      {hint && !error && (
        <span id={`${inputId}-hint`} className="field-hint">
          {hint}
        </span>
      )}
      {error && (
        <span id={`${inputId}-err`} className="field-error" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

const describedBy = (id: string, error?: string | null, hint?: string): string | undefined =>
  error ? `${id}-err` : hint ? `${id}-hint` : undefined;

interface CommonProps {
  label: string;
  error?: string | null;
  hint?: string;
}

export function TextField({ label, error, hint, ...rest }: CommonProps & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <FieldShell label={label} error={error} hint={hint} inputId={id}>
      <input id={id} aria-invalid={error ? true : undefined} aria-describedby={describedBy(id, error, hint)} {...rest} />
    </FieldShell>
  );
}

export function TextAreaField({ label, error, hint, ...rest }: CommonProps & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const id = useId();
  return (
    <FieldShell label={label} error={error} hint={hint} inputId={id}>
      <textarea id={id} aria-invalid={error ? true : undefined} aria-describedby={describedBy(id, error, hint)} {...rest} />
    </FieldShell>
  );
}

export interface Option {
  value: string | number;
  label: string;
}

export function SelectField({
  label,
  error,
  hint,
  options,
  placeholder,
  ...rest
}: CommonProps & SelectHTMLAttributes<HTMLSelectElement> & { options: Option[]; placeholder?: string }) {
  const id = useId();
  return (
    <FieldShell label={label} error={error} hint={hint} inputId={id}>
      <select id={id} aria-invalid={error ? true : undefined} aria-describedby={describedBy(id, error, hint)} {...rest}>
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </FieldShell>
  );
}
