import { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, Select, Space, Tag, message, Popconfirm, DatePicker, Card, Statistic, Row, Col } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, CalculatorOutlined } from '@ant-design/icons';
import client from '../../api/client';
import type { ColumnsType } from 'antd/es/table';
import dayjs from 'dayjs';

interface TariffRule {
  id: number;
  name: string;
  start_time: string;
  end_time: string;
  price: number;
  demand_price: number;
  enabled: boolean;
}

interface CostDetail {
  name: string;
  time_range: string;
  price: number;
  demand_price: number;
  energy: number;
  energy_cost: number;
  peak_demand: number;
  demand_cost: number;
}

export default function TariffPage({ userRole = 'visitor' }: { userRole?: string }) {
  const canEdit = userRole === 'super_admin' || userRole === 'energy_admin';
  const [data, setData] = useState<TariffRule[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<TariffRule | null>(null);
  const [form] = Form.useForm();

  const [calcFrom, setCalcFrom] = useState<string>(dayjs().startOf('day').toISOString());
  const [calcTo, setCalcTo] = useState<string>(dayjs().toISOString());
  const [calcResult, setCalcResult] = useState<{ total_cost: number; total_energy: number; total_energy_cost: number; total_demand_cost: number; details: CostDetail[] } | null>(null);
  const [calcLoading, setCalcLoading] = useState(false);

  // 削峰填谷模拟
  const [shiftKw, setShiftKw] = useState<number>(0);
  const [shiftFrom, setShiftFrom] = useState<string>('');
  const [shiftTo, setShiftTo] = useState<string>('');
  const [shiftResult, setShiftResult] = useState<{ daily_savings: number; monthly_savings: number; demand_reduction: number } | null>(null);
  const [shiftLoading, setShiftLoading] = useState(false);

  const handleSimulateShift = async () => {
    if (!shiftKw || !shiftFrom || !shiftTo) {
      message.warning('请填写转移功率并选择时段');
      return;
    }
    setShiftLoading(true);
    try {
      const res = await client.post('/tariff/simulate-shift', {
        shift_kw: shiftKw,
        from_period: shiftFrom,
        to_period: shiftTo,
      });
      if (res.data.code === 0) setShiftResult(res.data.data);
      else message.error(res.data.message);
    } finally { setShiftLoading(false); }
  };

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await client.get('/tariff/rules');
      if (res.data.code === 0) setData(res.data.data);
    } catch { /* ignore */ }
    setLoading(false);
  };

  useEffect(() => { loadData(); }, []);

  const handleAdd = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ enabled: true });
    setModalOpen(true);
  };

  const handleEdit = (r: TariffRule) => {
    setEditing(r);
    form.setFieldsValue(r);
    setModalOpen(true);
  };

  const handleDelete = async (id: number) => {
    const res = await client.delete(`/tariff/rules/${id}`);
    if (res.data.code === 0) { message.success('删除成功'); loadData(); }
    else message.error(res.data.message);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    if (editing) {
      await client.put(`/tariff/rules/${editing.id}`, values);
    } else {
      await client.post('/tariff/rules', values);
    }
    message.success(editing ? '更新成功' : '创建成功');
    setModalOpen(false);
    loadData();
  };

  const handleCalculate = async () => {
    setCalcLoading(true);
    try {
      const res = await client.get('/tariff/calculate', { params: { from: calcFrom, to: calcTo } });
      if (res.data.code === 0) setCalcResult(res.data.data);
    } finally { setCalcLoading(false); }
  };

  const columns: ColumnsType<TariffRule> = [
    { title: '时段名', dataIndex: 'name', width: 80 },
    { title: '开始', dataIndex: 'start_time', width: 80 },
    { title: '结束', dataIndex: 'end_time', width: 80 },
    { title: '电度电价', dataIndex: 'price', width: 90, render: (v: number) => v.toFixed(2) },
    { title: '需量电价', dataIndex: 'demand_price', width: 90, render: (v: number) => (v || 0).toFixed(2) },
    { title: '启用', dataIndex: 'enabled', width: 60, render: (v: boolean) => v ? <Tag color="green">是</Tag> : <Tag color="default">否</Tag> },
    {
      title: '操作', key: 'actions', width: 120,
      render: (_, r) => (
        <Space>
          {canEdit && <Button type="link" size="small" icon={<EditOutlined />} onClick={() => handleEdit(r)}>编辑</Button>}
          {canEdit && <Popconfirm title="确定删除？" onConfirm={() => handleDelete(r.id)}>
            <Button type="link" danger size="small" icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>}
        </Space>
      ),
    },
  ];

  return (
    <div style={{ padding: 16 }}>
      <h3>分时电价管理</h3>
      <Space style={{ marginBottom: 16 }}>
        {canEdit && <Button type="primary" icon={<PlusOutlined />} onClick={handleAdd}>新增规则</Button>}
      </Space>
      <Table rowKey="id" columns={columns} dataSource={data} loading={loading} pagination={false} size="small" />

      <Card title="电费计算" style={{ marginTop: 24 }}>
        <Space style={{ marginBottom: 16 }}>
          <DatePicker.RangePicker
            showTime
            onChange={(dates) => {
              if (dates?.[0]) setCalcFrom(dates[0].toISOString());
              if (dates?.[1]) setCalcTo(dates[1].toISOString());
            }}
          />
          <Button type="primary" icon={<CalculatorOutlined />} loading={calcLoading} onClick={handleCalculate}>计算</Button>
        </Space>
        {calcResult && (
          <>
            <Space size="large" style={{ marginBottom: 16 }}>
              <Statistic title="总能耗" value={calcResult.total_energy} suffix="kWh" precision={2} />
              <Statistic title="电度电费" value={calcResult.total_energy_cost} suffix="元" precision={2} />
              <Statistic title="需量电费" value={calcResult.total_demand_cost} suffix="元" precision={2} />
              <Statistic title="总电费" value={calcResult.total_cost} suffix="元" precision={2} valueStyle={{ color: '#cf1322' }} />
            </Space>
            <Table
              dataSource={calcResult.details}
              rowKey="name"
              pagination={false}
              size="small"
              columns={[
                { title: '时段', dataIndex: 'name' },
                { title: '时间', dataIndex: 'time_range' },
                { title: '电度电价', dataIndex: 'price', render: (v: number) => `${v.toFixed(2)} 元/kWh` },
                { title: '需量电价', dataIndex: 'demand_price', render: (v: number) => `${(v || 0).toFixed(2)} 元/kW` },
                { title: '用电量', dataIndex: 'energy', render: (v: number) => `${(v || 0).toFixed(2)} kWh` },
                { title: '电度电费', dataIndex: 'energy_cost', render: (v: number) => `${(v || 0).toFixed(2)} 元` },
                { title: '最大需量', dataIndex: 'peak_demand', render: (v: number) => `${(v || 0).toFixed(2)} kW` },
                { title: '需量电费', dataIndex: 'demand_cost', render: (v: number) => `${(v || 0).toFixed(2)} 元` },
              ]}
            />
          </>
        )}
      </Card>

      <Card title="削峰填谷模拟" style={{ marginTop: 24 }}>
        <Row gutter={[16, 16]} align="middle">
          <Col>
            <span>转移功率:</span>
            <InputNumber min={0} value={shiftKw} onChange={(v) => setShiftKw(v ?? 0)} style={{ width: 120, marginLeft: 8 }} suffix="kW" />
          </Col>
          <Col>
            <span>源时段:</span>
            <Select
              value={shiftFrom || undefined}
              onChange={(v) => setShiftFrom(v)}
              placeholder="选择"
              style={{ width: 120, marginLeft: 8 }}
              options={data.map((r) => ({ value: r.name, label: r.name }))}
            />
          </Col>
          <Col>
            <span>目标时段:</span>
            <Select
              value={shiftTo || undefined}
              onChange={(v) => setShiftTo(v)}
              placeholder="选择"
              style={{ width: 120, marginLeft: 8 }}
              options={data.map((r) => ({ value: r.name, label: r.name }))}
            />
          </Col>
          <Col>
            <Button type="primary" loading={shiftLoading} onClick={handleSimulateShift}>计算</Button>
          </Col>
        </Row>
        {shiftResult && (
          <Row gutter={[32, 16]} style={{ marginTop: 16 }}>
            <Col>
              <Statistic title="日节约电费" value={shiftResult.daily_savings} suffix="元" precision={2} valueStyle={{ color: '#52c41a' }} />
            </Col>
            <Col>
              <Statistic title="月节约电费" value={shiftResult.monthly_savings} suffix="元" precision={2} valueStyle={{ color: '#52c41a' }} />
            </Col>
            <Col>
              <Statistic title="需量削减" value={shiftResult.demand_reduction} suffix="kW" precision={2} valueStyle={{ color: '#1677ff' }} />
            </Col>
          </Row>
        )}
      </Card>

      <Modal title={editing ? '编辑规则' : '新增规则'} open={modalOpen} onOk={handleSubmit} onCancel={() => setModalOpen(false)} destroyOnHidden>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="时段名" rules={[{ required: true }]}>
            <Select options={[{ value: '尖峰', label: '尖峰' }, { value: '高峰', label: '高峰' }, { value: '平段', label: '平段' }, { value: '低谷', label: '低谷' }]} />
          </Form.Item>
          <Space>
            <Form.Item name="start_time" label="开始" rules={[{ required: true }]}>
              <Input placeholder="08:00" />
            </Form.Item>
            <Form.Item name="end_time" label="结束" rules={[{ required: true }]}>
              <Input placeholder="11:00" />
            </Form.Item>
          </Space>
          <Form.Item name="price" label="电度电价 (元/kWh)" rules={[{ required: true }]}>
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="demand_price" label="需量电价 (元/kW/月)">
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="enabled" label="启用">
            <Select options={[{ value: true, label: '是' }, { value: false, label: '否' }]} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
