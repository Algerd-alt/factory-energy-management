import client from './client';

export interface LoginParams {
  username: string;
  password: string;
}

export interface UserInfo {
  id: number;
  username: string;
  role: string;
  is_active: boolean;
}

export async function login(params: LoginParams) {
  const res = await client.post('/auth/login', params);
  return res.data;
}

export async function getCurrentUser() {
  const res = await client.get('/auth/me');
  return res.data;
}
