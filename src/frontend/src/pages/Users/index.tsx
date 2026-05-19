import { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, Select, Switch, Tag, message, Popconfirm, Space } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import client from '../../api/client';

const ROLE_OPTIONS = [
  { value: 'super_admin', label: '超级管理员' },
  { value: 'energy_admin', label: '能源管理员' },
  { value: 'workshop_director', label: '车间主任' },
  { value: 'visitor', label: '访客' },
];

const ROLE_COLORS: Record<string, string> = {
  super_admin: 'red',
  energy_admin: 'blue',
  workshop_director: 'green',
  visitor: 'default',
};

export default function UsersPage() {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await client.get('/users');
      if (res.data.code === 0) setData(res.data.data.items);
    } catch { /* ignore */ }
    setLoading(false);
  };

  useEffect(() => { loadData(); }, []);

  const handleAdd = () => {
    setEditing(null);
    form.resetFields();
    setModalOpen(true);
  };

  const handleEdit = (r: any) => {
    setEditing(r);
    form.setFieldsValue(r);
    setModalOpen(true);
  };

  const handleDelete = async (id: number) => {
    await client.delete(`/users/${id}`);
    message.success('已删除'); loadData();
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    if (editing) {
      const body: any = {};
      if (values.username !== editing.username) body.username = values.username;
      if (values.password) body.password = values.password;
      if (values.role !== editing.role) body.role = values.role;
      if (values.is_active !== editing.is_active) body.is_active = values.is_active;
      await client.put(`/users/${editing.id}`, body);
    } else {
      await client.post('/users', values);
    }
    message.success(editing ? '已更新' : '已创建');
    setModalOpen(false);
    loadData();
  };

  return (
    <div style={{ padding: 16 }}>
      <h3>账号管理</h3>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleAdd}>新增账号</Button>
      </Space>
      <Table
        rowKey="id"
        loading={loading}
        dataSource={data}
        size="small"
        pagination={false}
        columns={[
          { title: '用户名', dataIndex: 'username', width: 120 },
          {
            title: '角色', dataIndex: 'role', width: 100,
            render: (v: string) => <Tag color={ROLE_COLORS[v] || 'default'}>{ROLE_OPTIONS.find(o => o.value === v)?.label || v}</Tag>,
          },
          {
            title: '启用', dataIndex: 'is_active', width: 60,
            render: (v: boolean) => v ? <Tag color="green">是</Tag> : <Tag color="red">否</Tag>,
          },
          {
            title: '创建时间', dataIndex: 'created_at', width: 180,
            render: (v: string) => v?.slice(0, 16).replace('T', ' '),
          },
          {
            title: '操作', key: 'actions', width: 120,
            render: (_: any, r: any) => (
              <Space>
                <Button type="link" size="small" icon={<EditOutlined />} onClick={() => handleEdit(r)}>编辑</Button>
                <Popconfirm title="确定删除？" onConfirm={() => handleDelete(r.id)}>
                  <Button type="link" danger size="small" icon={<DeleteOutlined />}>删除</Button>
                </Popconfirm>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title={editing ? '编辑账号' : '新增账号'}
        open={modalOpen}
        onOk={handleSubmit}
        onCancel={() => setModalOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical">
          <Form.Item name="username" label="用户名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item
            name="password"
            label={editing ? '新密码（留空不修改）' : '密码'}
            rules={editing ? [] : [{ required: true }]}
          >
            <Input.Password />
          </Form.Item>
          <Form.Item name="role" label="角色" rules={[{ required: true }]}>
            <Select options={ROLE_OPTIONS} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
