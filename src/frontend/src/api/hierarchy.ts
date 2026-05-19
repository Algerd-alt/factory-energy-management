import client from './client';

export interface Factory {
  id: number;
  name: string;
  address?: string;
  remarks?: string;
  workshop_count: number;
  created_at: string;
  updated_at: string;
}

export interface Workshop {
  id: number;
  factory_id: number;
  name: string;
  code: string;
  area?: number;
  remarks?: string;
  section_count: number;
}

export interface Section {
  id: number;
  workshop_id: number;
  name: string;
  code: string;
  remarks?: string;
  meter_count: number;
}

export interface Meter {
  id: number;
  section_id: number;
  name: string;
  code: string;
  model: string;
  protocol: string;
  connection_config?: Record<string, unknown>;
  install_location?: string;
  status: string;
  point_count: number;
}

export interface OpcDevice {
  name: string;
  plcs: OpcPlcInfo[];
}

export interface OpcPlcInfo {
  name: string;
  point_count: number;
  sample_tags: string[];
}

export interface OpcTopology {
  server: string;
  version: string;
  devices: OpcDevice[];
}

export interface OpcTagsData {
  device: string;
  point_count: number;
  tags: string[];
}

export interface TreeNode {
  id: number;
  name: string;
  code?: string;
  type: 'factory' | 'workshop' | 'section' | 'meter';
  status?: string;
  children: TreeNode[];
}

// 工厂
export async function listFactories(params?: { keyword?: string; page?: number; page_size?: number }) {
  const res = await client.get('/factories', { params });
  return res.data;
}

export async function createFactory(data: { name: string; address?: string; remarks?: string }) {
  const res = await client.post('/factories', data);
  return res.data;
}

export async function updateFactory(id: number, data: { name?: string; address?: string; remarks?: string }) {
  const res = await client.put(`/factories/${id}`, data);
  return res.data;
}

export async function deleteFactory(id: number) {
  const res = await client.delete(`/factories/${id}`);
  return res.data;
}

// 车间
export async function listWorkshops(factoryId: number) {
  const res = await client.get(`/factories/${factoryId}/workshops`);
  return res.data;
}

export async function createWorkshop(data: { factory_id: number; name: string; area?: number; remarks?: string }) {
  const res = await client.post('/workshops', data);
  return res.data;
}

export async function updateWorkshop(id: number, data: { name?: string; area?: number; remarks?: string }) {
  const res = await client.put(`/workshops/${id}`, data);
  return res.data;
}

export async function deleteWorkshop(id: number) {
  const res = await client.delete(`/workshops/${id}`);
  return res.data;
}

// 工段
export async function listSections(workshopId: number) {
  const res = await client.get(`/workshops/${workshopId}/sections`);
  return res.data;
}

export async function createSection(data: { workshop_id: number; name: string; remarks?: string }) {
  const res = await client.post('/sections', data);
  return res.data;
}

export async function updateSection(id: number, data: { name?: string; remarks?: string }) {
  const res = await client.put(`/sections/${id}`, data);
  return res.data;
}

export async function deleteSection(id: number) {
  const res = await client.delete(`/sections/${id}`);
  return res.data;
}

// 电表
export async function listMeters(sectionId: number) {
  const res = await client.get(`/sections/${sectionId}/meters`);
  return res.data;
}

export async function createMeter(data: {
  section_id: number;
  name: string;
  code: string;
  model: string;
  protocol: string;
  connection_config?: Record<string, unknown>;
  install_location?: string;
}) {
  const res = await client.post('/meters', data);
  return res.data;
}

export async function updateMeter(id: number, data: Record<string, unknown>) {
  const res = await client.put(`/meters/${id}`, data);
  return res.data;
}

export async function deleteMeter(id: number) {
  const res = await client.delete(`/meters/${id}`);
  return res.data;
}

// 全局电表列表
export interface MeterSummary {
  id: number;
  name: string;
  code: string;
  protocol: string;
  connection_config?: Record<string, unknown>;
  hierarchy_path: string;
  point_count: number;
}

export async function listAllMeters() {
  const res = await client.get('/meters/all');
  return res.data;
}

// 树
export async function getHierarchyTree() {
  const res = await client.get('/hierarchy/tree');
  return res.data;
}

// OPC 扫描
export async function scanOpcServers(): Promise<{ code: number; data: Array<{ prog_id: string; description: string }>; message: string }> {
  const res = await client.get('/opc/servers');
  return res.data;
}

export async function getOpcTopology(progId: string): Promise<{
  code: number;
  data: OpcTopology;
  message: string;
}> {
  const res = await client.get(
    `/opc/servers/${encodeURIComponent(progId)}/topology`,
    { timeout: 120000 }
  );
  return res.data;
}

export async function getOpcTags(
  progId: string,
  devicePath: string
): Promise<{
  code: number;
  data: OpcTagsData;
  message: string;
}> {
  const res = await client.get(
    `/opc/servers/${encodeURIComponent(progId)}/devices/${encodeURIComponent(devicePath)}/tags`,
    { timeout: 120000 }
  );
  return res.data;
}
