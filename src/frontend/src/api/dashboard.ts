import client from './client';

export interface DashboardSummary {
  total_power: number;
  today_energy: number;
  month_energy: number;
  online_meters: number;
  offline_meters: number;
  total_meters: number;
  peak_power: number;
  power_trend: Array<{ time: string; value: number }>;
  workshop_ranking: Array<{ workshop: string; energy: number }>;
}

export async function getDashboardSummary(range?: string): Promise<{
  code: number;
  data: DashboardSummary;
  message: string;
}> {
  const res = await client.get('/dashboard/summary', { params: { trend_range: range || '1h' } });
  return res.data;
}

export interface PeakShiftSuggestion {
  from_period: string;
  to_period: string;
  from_price: number;
  to_price: number;
  shiftable_kw: number;
  daily_savings: number;
}

export interface DemandAlertData {
  current_peak: number;
  contract_limit: number;
  usage_pct: number;
  level: string;
}

export interface IdlePoint {
  point_name: string;
  avg_power: number;
  duration_minutes: number;
  wasted_kwh: number;
}

export async function getPeakShiftAdvice(): Promise<{
  code: number;
  data: { suggestions: PeakShiftSuggestion[] };
  message: string;
}> {
  const res = await client.get('/dashboard/peak-shift');
  return res.data;
}

export async function getDemandAlert(): Promise<{
  code: number;
  data: DemandAlertData;
  message: string;
}> {
  const res = await client.get('/dashboard/demand-alert');
  return res.data;
}

export async function getIdleCheck(): Promise<{
  code: number;
  data: { idle_points: IdlePoint[] };
  message: string;
}> {
  const res = await client.get('/dashboard/idle-check');
  return res.data;
}
