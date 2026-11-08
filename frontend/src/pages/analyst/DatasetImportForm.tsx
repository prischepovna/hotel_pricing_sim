import { useRef, useState } from 'react';
import type { DragEvent, FormEvent } from 'react';
import { fieldErrors } from '../../api/errors';
import { useImportDataset } from '../../api/analytics';
import { ErrorMessage } from '../../components/ErrorMessage';
import { TextField } from '../../components/fields';
import { useToast } from '../../components/Toast';
import { hasErrors } from '../../lib/validators';
import type { FormErrors } from '../../lib/validators';

export const MAX_UPLOAD_MB = 20;
const ALLOWED = /\.(csv|xlsx)$/i;

export function validateDatasetFile(name: string, file: File | null): FormErrors {
  const errors: FormErrors = {};
  if (name.trim() === '') errors.name = 'Укажите название набора данных';
  else if (name.length > 150) errors.name = 'Название: не более 150 символов';
  if (!file) errors.file = 'Выберите файл .csv или .xlsx';
  else if (!ALLOWED.test(file.name)) errors.file = 'Допустимы только файлы .csv и .xlsx';
  else if (file.size > MAX_UPLOAD_MB * 1024 * 1024) errors.file = `Размер файла превышает ${MAX_UPLOAD_MB} МБ`;
  return errors;
}

/** Импорт датасета: drag-and-drop, клиентская проверка и показ построчных ошибок сервера (422 DATASET_INVALID). */
export function DatasetImportForm() {
  const toast = useToast();
  const importer = useImportDataset();
  const inputRef = useRef<HTMLInputElement>(null);
  const [name, setName] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [errors, setErrors] = useState<FormErrors>({});

  const pick = (f: File | undefined) => {
    if (f) {
      setFile(f);
      if (name === '') setName(f.name.replace(/\.[^.]+$/, ''));
    }
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    pick(e.dataTransfer.files[0]);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const next = validateDatasetFile(name, file);
    setErrors(next);
    if (hasErrors(next) || !file) return;
    importer.mutate(
      { name: name.trim(), file },
      {
        onSuccess: (ds) => {
          toast.success(`Набор «${ds.name}» импортирован: ${ds.row_count} строк`);
          setName('');
          setFile(null);
        },
        onError: (err) => setErrors(fieldErrors(err)),
      },
    );
  };

  return (
    <form className="form" onSubmit={onSubmit} noValidate aria-label="Импорт датасета">
      <TextField label="Название набора данных" value={name} onChange={(e) => setName(e.target.value)} error={errors.name} />
      <div
        className={`dropzone${dragging ? ' dropzone-active' : ''}${errors.file ? ' dropzone-invalid' : ''}`}
        role="button"
        tabIndex={0}
        aria-label="Область загрузки файла: перетащите файл или нажмите Enter для выбора"
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), inputRef.current?.click())}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <input ref={inputRef} type="file" accept=".csv,.xlsx" hidden data-testid="file-input" onChange={(e) => pick(e.target.files?.[0])} />
        {file ? (
          <span>
            Выбран файл: <strong>{file.name}</strong> ({Math.max(1, Math.round(file.size / 1024))} КБ)
          </span>
        ) : (
          <span>Перетащите файл .csv или .xlsx сюда или нажмите для выбора (до {MAX_UPLOAD_MB} МБ)</span>
        )}
      </div>
      {errors.file && <span className="field-error" role="alert">{errors.file}</span>}
      {importer.isError && Object.keys(errors).length === 0 && <ErrorMessage error={importer.error} />}
      <div>
        <button type="submit" className="btn btn-primary" disabled={importer.isPending}>
          {importer.isPending ? 'Загрузка и проверка…' : 'Импортировать'}
        </button>
      </div>
    </form>
  );
}
