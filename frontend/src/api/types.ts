/** Типы контракта API (docs/openapi.json), описаны вручную. Даты — строки ISO (YYYY-MM-DD). */

export type RoleCode = 'student' | 'teacher' | 'analyst';
export type UserStatus = 'active' | 'blocked';
export type SessionStatus = 'setup' | 'active' | 'completed';
export type JobStatus = 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
export type Algorithm = 'ridge' | 'random_forest' | 'gradient_boosting';

export interface UserOut {
  id: number;
  login: string;
  full_name: string;
  email: string | null;
  status: UserStatus;
  role_code: RoleCode;
  group_id: number | null;
}
export interface TokenOut {
  access_token: string;
  token_type?: string;
  expires_in: number;
  user: UserOut;
}
export interface LoginIn {
  login: string;
  password: string;
}
export interface ProfileUpdate {
  full_name?: string | null;
  email?: string | null;
}
export interface PasswordChange {
  old_password: string;
  new_password: string;
}
export interface UserCreate {
  login: string;
  password: string;
  full_name: string;
  email?: string | null;
  role_code: RoleCode;
  group_id?: number | null;
}
export interface UserUpdate {
  full_name?: string | null;
  email?: string | null;
  group_id?: number | null;
  role_code?: RoleCode | null;
}
export interface UsersQuery {
  role?: RoleCode;
  group_id?: number;
  status?: UserStatus;
  q?: string;
  sort?: string;
  limit: number;
  offset: number;
}
export interface GroupOut {
  id: number;
  name: string;
  teacher_id: number;
}
export interface GroupIn {
  name: string;
}
export interface AuditOut {
  id: number;
  user_id: number | null;
  action: string;
  entity_type: string | null;
  entity_id: number | null;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface RoomTypeIn {
  name: string;
  capacity: number;
  base_price: number;
}
export interface RoomTypeOut extends RoomTypeIn {
  id: number;
}
export interface MarketEventIn {
  name: string;
  type: string;
  influence_coefficient: number;
}
export interface MarketEventOut extends MarketEventIn {
  id: number;
}

export interface CompetitorParams {
  price_index?: number;
  sensitivity?: number;
}
export interface ScenarioEventIn {
  event_id: number;
  date_start: string;
  date_end: string;
}
export interface ScenarioEventOut {
  id: number;
  event_id: number;
  date_start: string;
  date_end: string;
  event: MarketEventOut;
}
export interface ScenarioIn {
  name: string;
  description?: string | null;
  period_start: string;
  period_end: string;
  competitor_params?: CompetitorParams | null;
  base_market_index?: number | null;
  events?: ScenarioEventIn[];
}
export interface ScenarioOut {
  id: number;
  name: string;
  description: string | null;
  period_start: string;
  period_end: string;
  author_id: number;
  competitor_params: CompetitorParams | null;
  base_market_index: number | null;
  events: ScenarioEventOut[];
}
export interface AssignIn {
  user_id?: number | null;
  group_id?: number | null;
  deadline?: string | null;
}
export interface AssignmentOut {
  id: number;
  scenario_id: number;
  user_id: number | null;
  group_id: number | null;
  deadline: string | null;
}
export interface MyScenarioOut {
  scenario: ScenarioOut;
  deadline: string | null;
  session_id: number | null;
  session_status: SessionStatus | null;
}
export interface LeaderboardRow {
  rank: number;
  student_id: number;
  full_name: string;
  session_id: number;
  status: SessionStatus;
  days_played: number;
  profit: number;
  revpar: number;
  occupancy: number;
}

export interface SessionOut {
  id: number;
  student_id: number;
  scenario_id: number;
  status: SessionStatus;
  current_date: string;
  capital: number;
  initial_capital: number;
  scenario: ScenarioOut;
}
export interface RoomIn {
  room_type_id: number;
  quantity: number;
  fixed_cost: number;
  variable_cost: number;
}
export interface HotelIn {
  starting_capital: number;
  rooms: RoomIn[];
}
export interface RoomOut extends RoomIn {
  room_type: RoomTypeOut;
}
export interface PriceOut {
  room_type_id: number;
  date: string;
  price: number;
}
export interface PriceSetIn {
  room_type_id: number;
  date_from: string;
  date_to: string;
  price: number;
}
export interface ConstraintIn {
  room_type_id: number;
  min_los: number;
  price_floor: number;
  price_ceiling: number;
}
export type ConstraintOut = ConstraintIn;
export interface ForecastIn {
  room_type_id: number;
  date_from: string;
  date_to: string;
  price?: number | null;
}
export interface ForecastPoint {
  date: string;
  price: number;
  expected_demand: number;
  expected_occupancy: number;
  elasticity: number;
}
export interface ForecastOut {
  model_id: number;
  model_version: string;
  points: ForecastPoint[];
}
export interface StepResultOut {
  date: string;
  room_type_id: number;
  price: number;
  bookings: number;
  capacity: number;
  forecast_demand: number;
  occupancy: number;
  revenue: number;
  adr: number;
  revpar: number;
  profit: number;
  model_id: number;
}
export interface StepOut {
  date: string;
  status: SessionStatus;
  next_date: string;
  capital: number;
  results: StepResultOut[];
}
export interface MetricsPoint {
  date: string;
  bookings: number;
  capacity: number;
  occupancy: number;
  adr: number;
  revpar: number;
  revenue: number;
  profit: number;
}
export interface Totals {
  days: number;
  bookings: number;
  revenue: number;
  profit: number;
  occupancy: number;
  adr: number;
  revpar: number;
}
export interface MetricsOut {
  points: MetricsPoint[];
  totals: Totals;
}
export interface MetricsQuery {
  date_from?: string;
  date_to?: string;
  room_type_id?: number;
}
export interface RoomBreakdown {
  room_type_id: number;
  room_type: string;
  totals: Totals;
}
export interface ReportOut {
  session_id: number;
  scenario_name: string;
  period_start: string;
  period_end: string;
  totals: Totals;
  market_revpar: number;
  revpar_vs_market: number;
  forecast_mae: number;
  by_room_type: RoomBreakdown[];
  final_capital: number;
  initial_capital: number;
}
export interface DecisionRow {
  date: string;
  room_type_id: number;
  room_type: string;
  price: number;
  bookings: number;
  occupancy: number;
  revenue: number;
  profit: number;
  forecast_demand: number;
}

export interface DatasetImportError {
  row: number | null;
  column: string | null;
  message: string;
}
export interface DatasetOut {
  id: number;
  name: string;
  uploader_id: number;
  upload_date: string;
  status: string;
  row_count: number;
  error_report: DatasetImportError[] | null;
}
export interface MonthStat {
  month: number;
  bookings: number;
  cancel_rate: number;
  avg_lead_time: number;
  avg_price: number;
}
export interface DatasetStats {
  dataset_id: number;
  rows: number;
  cancel_rate: number;
  date_from: string | null;
  date_to: string | null;
  by_month: MonthStat[];
}
export interface ModelOut {
  id: number;
  version: string;
  algorithm: string;
  dataset_id: number;
  train_date: string | null;
  is_active: boolean;
  status: string;
  feature_schema: Record<string, unknown> | null;
  hyperparams: Record<string, unknown> | null;
  artifact_sha256: string | null;
}
export interface ModelMetricOut {
  model_id: number;
  mae: number;
  rmse: number;
  calc_date: string;
}
export interface ImportanceOut {
  feature_name: string;
  importance_value: number;
}
export interface TrainIn {
  dataset_id: number;
  algorithm: Algorithm;
  hyperparams?: Record<string, unknown> | null;
}
export interface JobOut {
  id: number;
  type: string;
  status: JobStatus;
  created_by: number;
  dataset_id: number | null;
  model_id: number | null;
  attempt: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  error_code: string | null;
  error_message: string | null;
}
export interface TrainOut {
  job: JobOut;
  model: ModelOut;
}

/** Единый формат ошибки API. */
export interface ApiErrorBody {
  code: string;
  message: string;
  details: unknown;
  correlation_id: string;
}
export interface FieldErrorDetail {
  field: string;
  message: string;
}
