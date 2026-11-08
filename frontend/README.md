# Frontend: система моделирования динамического ценообразования

SPA на React 18 + TypeScript (strict) + Vite. Роли: ученик, преподаватель, аналитик.
Данные берутся только из API backend (`/api/v1`), access-токен хранится только в памяти,
refresh-токен приходит в httpOnly-cookie.

## Запуск

```bash
npm install
npm run dev        # http://localhost:5173, прокси /api -> http://localhost:8000
```

## Проверки и сборка

```bash
npm run lint       # ESLint (typescript-eslint, react-hooks)
npm run typecheck  # tsc --noEmit
npm test           # Vitest + Testing Library (jsdom)
npm run build      # проверка типов и сборка в dist/
npm run preview    # просмотр собранной версии
```

## Docker

`Dockerfile` — multi-stage: `node:20-alpine` (сборка) -> `nginx:alpine` (статика + SPA fallback из `nginx.conf`).
Проксирование `/api` выполняет внешний nginx из docker-compose.

## Структура

```
src/
  api/          клиент (client.ts: токен, refresh при 401), типы контракта (types.ts),
                AuthProvider (auth.tsx), хуки TanStack Query по областям
  components/   общие компоненты: layout, поля форм, модальные окна, toast, графики, состояния
  lib/          форматирование (ru-RU) и валидаторы форм
  pages/        страницы: общие, student/, teacher/, analyst/
  test/         настройка Vitest и вспомогательные функции
```
