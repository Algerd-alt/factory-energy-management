import client from './client';

export interface MeterReadingSummary {
  total_energy_kwh: number;
  total_cost_yuan: number;
  peak_demand_kw: number;
  avg_power_kw: number;
  load_factor_pct: number;
}

export interface PeriodBreakdown {
  name: string;
  energy_kwh: number;
  cost_yuan: number;
  peak_demand_kw: number;
}

export interface MeterReadingItem {
  meter_id: number;
  meter_name: string;
  workshop_name: string;
  section_name: string;
  status: string;
  yesterday_init_value: number;
  yesterday_end_value: number;
  yesterday_energy_kwh: number;
  current_reading: number;
  current_read_at: string | null;
  quality: string;
  day_before_energy_kwh: number;
  change_pct: number | null;
}

export interface MeterReadingsData {
  date: string;
  day_boundary: string;
  summary: MeterReadingSummary;
  period_breakdown: PeriodBreakdown[];
  meters: MeterReadingItem[];
}

// 获取抄表记录，可选指定日期（格式 YYYY-MM-DD）
export async function getMeterReadings(date?: string): Promise<{
  code: number;
  data: MeterReadingsData;
  message: string;
}> {
  const res = await client.get('/dashboard/meter-readings', { params: date ? { date } : {} });
  return res.data;
}
