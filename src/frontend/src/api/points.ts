import client from './client';

export interface Point {
  id: number;
  meter_id: number;
  name: string;
  measure_type: string;
  unit: string;
  collect_interval: number;
  data_multiplier: number;
  enabled: boolean;
  register_address?: number;
  data_type?: string;
  byte_order?: string;
  tag_group?: string;
  tag_name?: string;
  db_number?: number | null;
  byte_offset?: number | null;
  bit_offset?: number | null;
  last_value?: number | null;
  last_read_at?: string | null;
  last_quality?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PointWithPath extends Point {
  meter_name: string;
  meter_code: string;
  hierarchy_path: string;
}

export interface PointTemplate {
  name: string;
  measure_type: string;
  unit: string;
  register_address?: number;
  data_type?: string;
  byte_order?: string;
  data_multiplier?: number;
  tag_group?: string;
  tag_name?: string;
  db_number?: number;
  byte_offset?: number;
  bit_offset?: number;
}

// 获取电表下的点位列表
export async function listPoints(meterId: number) {
  const res = await client.get(`/meters/${meterId}/points`);
  return res.data;
}

// 创建点位
export async function createPoint(meterId: number, data: {
  name: string;
  measure_type: string;
  unit?: string;
  collect_interval?: number;
  data_multiplier?: number;
  enabled?: boolean;
  register_address?: number;
  data_type?: string;
  byte_order?: string;
  tag_group?: string;
  tag_name?: string;
  db_number?: number;
  byte_offset?: number;
  bit_offset?: number;
}) {
  const res = await client.post(`/meters/${meterId}/points`, data);
  return res.data;
}

// 更新点位
export async function updatePoint(pointId: number, data: Record<string, unknown>) {
  const res = await client.put(`/points/${pointId}`, data);
  return res.data;
}

// 删除点位
export async function deletePoint(pointId: number) {
  const res = await client.delete(`/points/${pointId}`);
  return res.data;
}

// 全局点位列表
export async function listPointsGlobal(params?: {
  meter_id?: number;
  measure_type?: string;
  enabled?: boolean;
  keyword?: string;
  page?: number;
  page_size?: number;
}) {
  const res = await client.get('/points', { params });
  return res.data;
}

// 获取默认模板
export async function getPointTemplates(protocol: string) {
  const res = await client.get('/point-templates', { params: { protocol } });
  return res.data;
}

// 批量创建点位
export async function batchCreatePoints(meterId: number, points: Array<{
  name: string;
  measure_type: string;
  unit?: string;
  collect_interval?: number;
  data_multiplier?: number;
  enabled?: boolean;
  register_address?: number;
  data_type?: string;
  byte_order?: string;
  tag_group?: string;
  tag_name?: string;
  db_number?: number;
  byte_offset?: number;
  bit_offset?: number;
}>) {
  const res = await client.post(`/meters/${meterId}/points/batch`, { points });
  return res.data;
}

// 批量启用/禁用
export async function batchTogglePoints(pointIds: number[], enabled: boolean) {
  const res = await client.put('/points/batch/toggle', { point_ids: pointIds, enabled });
  return res.data;
}

// 查询点位历史数据
export interface HistoryParams {
  from?: string;
  to?: string;
  aggregation?: 'raw' | 'hour' | 'day';
}

export interface HistoryValue {
  time: string;
  value: number;
}

export interface HistoryData {
  point_name: string;
  unit: string;
  aggregation: string;
  values: HistoryValue[];
}

export async function getPointHistory(pointId: number, params?: HistoryParams): Promise<{
  code: number;
  data: HistoryData;
  message: string;
}> {
  const res = await client.get(`/points/${pointId}/history`, { params });
  return res.data;
}

// 读取电表点位实时值
export async function readMeterPointValues(meterId: number): Promise<{
  code: number;
  data: { values: Array<{ point_id: number; point_name: string; tag: string; value: number | null; quality: string; last_read_at: string | null }>; updated: number };
  message: string;
}> {
  const res = await client.post(`/meters/${meterId}/read-values`, {}, { timeout: 120000 });
  return res.data;
}
