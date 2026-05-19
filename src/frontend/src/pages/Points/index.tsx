import { useState, useEffect, useCallback } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, Select,
  Tag, message, Popconfirm, Space, Switch, Tooltip, Empty, Row, Col,
  Tree, Spin,
} from 'antd';
import {
  PlusOutlined, EditOutlined, DeleteOutlined, ImportOutlined,
  ThunderboltOutlined, SearchOutlined, ReloadOutlined,
  FolderOpenOutlined, ApartmentOutlined,
} from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import type { TableRowSelection } from 'antd/es/table';
import {
  listPointsGlobal, deletePoint, updatePoint, createPoint,
  getPointTemplates, batchCreatePoints, batchTogglePoints,
  getPointHistory,
} from '../../api/points';
import type { PointWithPath } from '../../api/points';
import { type PointTemplate } from '../../api/points';
import { listAllMeters, getOpcTopology, getOpcTags } from '../../api/hierarchy';
import type { MeterSummary, OpcTopology } from '../../api/hierarchy';
import type { DataNode } from 'antd/es/tree';

const MEASURE_TYPE_OPTIONS = [
  { value: 'voltage', label: '电压' },
  { value: 'current', label: '电流' },
  { value: 'power', label: '功率' },
  { value: 'energy', label: '电能' },
  { value: 'factor', label: '功率因数' },
  { value: 'frequency', label: '频率' },
];

const MEASURE_TYPE_COLORS: Record<string, string> = {
  voltage: 'blue', current: 'green', power: 'orange',
  energy: 'red', factor: 'purple', frequency: 'cyan',
};

const UNIT_MAP: Record<string, string> = {
  voltage: 'V', current: 'A', power: 'kW', energy: 'kWh', factor: '', frequency: 'Hz',
};

export default function PointsPage({ userRole = 'visitor' }: { userRole?: string }) {
  const canEdit = userRole === 'super_admin' || userRole === 'energy_admin';
  // 列表状态
  const [data, setData] = useState<PointWithPath[]>([]);
  const [loading, setLoading] = useState(false);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [selectedRowKeys, setSelectedRowKeys] = useState<React.Key[]>([]);

  // 筛选状态
  const [filterMeterId, setFilterMeterId] = useState<number | undefined>();
  const [filterMeasureType, setFilterMeasureType] = useState<string | undefined>();
  const [filterEnabled, setFilterEnabled] = useState<boolean | undefined>();
  const [filterKeyword, setFilterKeyword] = useState('');

  // 电表列表（下拉选择器用）
  const [meters, setMeters] = useState<MeterSummary[]>([]);

  // Modal 状态
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<PointWithPath | null>(null);
  const [selectedMeter, setSelectedMeter] = useState<MeterSummary | null>(null);
  const [form] = Form.useForm();

  // 批量导入 Modal
  const [batchModalOpen, setBatchModalOpen] = useState(false);
  const [batchMeterId, setBatchMeterId] = useState<number | undefined>();
  const [batchTemplates, setBatchTemplates] = useState<PointTemplate[]>([]);
  const [batchSelectedKeys, setBatchSelectedKeys] = useState<React.Key[]>([]);
  const [batchMeterProtocol, setBatchMeterProtocol] = useState('');
  const [batchLoading, setBatchLoading] = useState(false);

  const [tagBrowserOpen, setTagBrowserOpen] = useState(false);
  const [tagBrowserStep, setTagBrowserStep] = useState<'device' | 'tags'>('device');
  const [tagDeviceTree, setTagDeviceTree] = useState<DataNode[]>([]);
  const [tagList, setTagList] = useState<string[]>([]);
  const [tagListLoading, setTagListLoading] = useState(false);
  const [tagListFiltered, setTagListFiltered] = useState<string[]>([]);
  const [tagSearchText, setTagSearchText] = useState('');
  const [selectedDevicePath, setSelectedDevicePath] = useState('');
  const [tagBrowserOpcServer, setTagBrowserOpcServer] = useState('');

  // 历史数据 Modal 状态
  const [historyModalOpen, setHistoryModalOpen] = useState(false);
  const [historyPointName, setHistoryPointName] = useState('');
  const [historyPointUnit, setHistoryPointUnit] = useState('');
  const [historyPointId, setHistoryPointId] = useState(0);
  const [historyData, setHistoryData] = useState<{ time: string; value: number }[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const loadMeters = useCallback(async () => {
    try {
      const res = await listAllMeters();
      if (res.code === 0) setMeters(res.data);
    } catch { /* ignore */ }
  }, []);

  const loadData = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const res = await listPointsGlobal({
        meter_id: filterMeterId,
        measure_type: filterMeasureType,
        enabled: filterEnabled,
        keyword: filterKeyword || undefined,
        page,
        page_size: pageSize,
      });
      if (res.code === 0) {
        setData(res.data.items);
        setTotal(res.data.total);
      }
    } finally {
      if (!silent) setLoading(false);
    }
  }, [filterMeterId, filterMeasureType, filterEnabled, filterKeyword, page, pageSize]);

  useEffect(() => {
    loadMeters();
  }, [loadMeters]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // 10 秒静默刷新（不触发 loading 遮罩）
  useEffect(() => {
    const timer = setInterval(() => loadData(true), 10000);
    return () => clearInterval(timer);
  }, [loadData]);

  // 切换启用状态
  const handleToggleEnabled = async (record: PointWithPath, checked: boolean) => {
    try {
      const res = await updatePoint(record.id, { enabled: checked });
      if (res.code === 0) {
        message.success(checked ? '已启用' : '已禁用');
        loadData();
      } else {
        message.error(res.message);
      }
    } catch {
      message.error('操作失败');
    }
  };

  // 删除
  const handleDelete = async (id: number) => {
    try {
      const res = await deletePoint(id);
      if (res.code === 0) {
        message.success('删除成功');
        loadData();
      } else {
        message.error(res.message);
      }
    } catch {
      message.error('删除失败');
    }
  };

  // 编辑
  const handleEdit = (record: PointWithPath) => {
    setEditing(record);
    const meter = meters.find((m) => m.id === record.meter_id);
    setSelectedMeter(meter || null);
    form.setFieldsValue(record);
    setModalOpen(true);
  };

  // 新增
  const handleAdd = () => {
    setEditing(null);
    setSelectedMeter(null);
    form.resetFields();
    form.setFieldsValue({ collect_interval: 15, data_multiplier: 1.0, enabled: true });
    setModalOpen(true);
  };

  // 提交表单
  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editing) {
        const res = await updatePoint(editing.id, values);
        if (res.code === 0) {
          message.success('更新成功');
          setModalOpen(false);
          loadData();
        } else {
          message.error(res.message);
        }
      } else {
        if (!values.meter_id) {
          message.error('请选择电表');
          return;
        }
        const { meter_id, ...pointData } = values;
        const res = await createPoint(meter_id, pointData);
        if (res.code === 0) {
          message.success('创建成功');
          setModalOpen(false);
          loadData();
        } else {
          message.error(res.message);
        }
      }
    } catch (err: any) {
      if (err.response?.data?.detail) {
        message.error(err.response.data.detail);
      }
    }
  };

  // 电表变更时更新协议
  const handleMeterChange = (meterId: number) => {
    const meter = meters.find((m) => m.id === meterId);
    setSelectedMeter(meter || null);
  };

  // 测量类型变更时自动填充单位
  const handleMeasureTypeChange = (mt: string) => {
    form.setFieldsValue({ unit: UNIT_MAP[mt] || '' });
  };

  // 批量启用/禁用
  const handleBatchToggle = async (enabled: boolean) => {
    if (!selectedRowKeys.length) {
      message.warning('请先选择点位');
      return;
    }
    try {
      const res = await batchTogglePoints(selectedRowKeys as number[], enabled);
      if (res.code === 0) {
        message.success(`已${enabled ? '启用' : '禁用'} ${res.data.updated_count} 个点位`);
        setSelectedRowKeys([]);
        loadData();
      } else {
        message.error(res.message);
      }
    } catch {
      message.error('操作失败');
    }
  };

  // 打开批量导入
  const handleOpenBatchImport = () => {
    setBatchMeterId(undefined);
    setBatchTemplates([]);
    setBatchSelectedKeys([]);
    setBatchMeterProtocol('');
    setBatchModalOpen(true);
  };

  // 加载模板
  const handleLoadTemplates = async () => {
    if (!batchMeterId) {
      message.warning('请先选择电表');
      return;
    }
    const meter = meters.find((m) => m.id === batchMeterId);
    if (!meter) return;
    setBatchLoading(true);
    try {
      const res = await getPointTemplates(meter.protocol);
      if (res.code === 0) {
        setBatchTemplates(res.data);
        setBatchMeterProtocol(meter.protocol);
        setBatchSelectedKeys(res.data.map((_: PointTemplate, idx: number) => idx));
      }
    } finally {
      setBatchLoading(false);
    }
  };

  // 确认批量导入
  const handleBatchSubmit = async () => {
    if (!batchMeterId || !batchSelectedKeys.length) {
      message.warning('请选择电表和点位');
      return;
    }
    const selectedPoints = batchSelectedKeys.map((k) => batchTemplates[k as number]);
    try {
      const res = await batchCreatePoints(batchMeterId, selectedPoints);
      if (res.code === 0) {
        message.success(`成功导入 ${res.data.count} 个点位`);
        setBatchModalOpen(false);
        loadData();
      } else {
        message.error(res.message);
      }
    } catch (err: any) {
      message.error(err.response?.data?.detail || '导入失败');
    }
  };

  /* 加载 OPC 标签列表 */
  const loadTagsForDevice = async (opcServer: string, devicePath: string) => {
    setTagListLoading(true);
    try {
      const res = await getOpcTags(opcServer, devicePath);
      if (res.code === 0) {
        setTagList(res.data.tags);
        setTagListFiltered(res.data.tags);
        setTagBrowserStep('tags');
      } else {
        message.error(res.message || '获取标签列表失败');
      }
    } catch {
      message.error('获取标签列表失败');
    } finally {
      setTagListLoading(false);
    }
  };

  /* 打开标签浏览器 */
  const handleOpenTagBrowser = () => {
    const meterId = editing ? editing.meter_id : form.getFieldValue('meter_id');
    if (!meterId) {
      message.warning('请先选择所属电表');
      return;
    }
    const meter = meters.find((m) => m.id === meterId);
    if (!meter) {
      message.warning('未找到所选电表');
      return;
    }
    if (meter.protocol !== 'opc_da') {
      message.warning('仅 OPC DA 协议支持标签浏览');
      return;
    }
    // 从电表连接配置中获取 ProgID
    const connConfig = meter.connection_config;
    const progId = connConfig?.prog_id as string | undefined;
    if (!progId) {
      message.warning('请先在电表表单中配置 OPC 服务器 ProgID');
      return;
    }
    setTagBrowserOpcServer(progId);
    setTagBrowserOpen(true);
    setTagBrowserStep('device');
    setTagDeviceTree([]);
    setTagList([]);
    setTagListFiltered([]);
    setTagSearchText('');
    setSelectedDevicePath('');
    setTagListLoading(true);

    getOpcTopology(progId)
      .then((res) => {
        if (res.code === 0 && res.data?.devices) {
          const nodes: DataNode[] = res.data.devices.map((device) => {
            const totalTags = device.plcs.reduce((sum, plc) => sum + plc.point_count, 0);
            return {
              key: device.name,
              title: (
                <span>
                  <ApartmentOutlined style={{ marginRight: 6, color: '#1890ff' }} />
                  {device.name}
                  <span style={{ color: '#999', marginLeft: 6, fontSize: 12 }}>
                    ({totalTags} 个标签)
                  </span>
                </span>
              ),
              children: device.plcs.map((plc) => ({
                key: `${device.name}.${plc.name}`,
                title: (
                  <span>
                    <ThunderboltOutlined style={{ marginRight: 6, color: '#faad14' }} />
                    {plc.name}
                    <span style={{ color: '#999', marginLeft: 6, fontSize: 12 }}>
                      ({plc.point_count} 个点位)
                    </span>
                  </span>
                ),
                isLeaf: true,
              })),
            };
          });
          setTagDeviceTree(nodes);
        } else {
          message.warning(res.message || '未获取到设备拓扑，请检查 OPC 服务器连接');
        }
        setTagListLoading(false);
      })
      .catch(() => {
        message.error('获取设备拓扑失败');
        setTagListLoading(false);
      });
  };

  /* 设备树节点选择 */
  const handleTagDeviceSelect = (selectedKeys: React.Key[]) => {
    if (!selectedKeys.length) return;
    const key = selectedKeys[0] as string;
    const dotIndex = key.indexOf('.');
    if (dotIndex === -1) {
      // 选了设备节点，不是 PLC 叶子节点
      return;
    }
    setSelectedDevicePath(key);
    loadTagsForDevice(tagBrowserOpcServer, key);
  };

  /* 标签选择 */
  const handleTagSelect = (tagName: string) => {
    form.setFieldsValue({ tag_name: tagName });
    // 将标签所在的设备路径存入 tag_group，采集时用于构造正确的 OPC ItemID
    if (selectedDevicePath) {
      form.setFieldsValue({ tag_group: selectedDevicePath });
    }
    setTagBrowserOpen(false);
  };

  /* 标签搜索过滤 */
  const handleTagSearch = (value: string) => {
    setTagSearchText(value);
    if (!value.trim()) {
      setTagListFiltered(tagList);
    } else {
      const lower = value.toLowerCase();
      setTagListFiltered(tagList.filter((tag) => tag.toLowerCase().includes(lower)));
    }
  };

  // 打开历史数据弹窗
  const handleOpenHistory = async (record: PointWithPath) => {
    setHistoryPointName(record.name);
    setHistoryPointUnit(record.unit);
    setHistoryPointId(record.id);
    setHistoryModalOpen(true);
    setHistoryData([]);
    setHistoryLoading(true);
    try {
      const res = await getPointHistory(record.id, { aggregation: 'raw' });
      if (res.code === 0) {
        setHistoryData(res.data.values);
      } else {
        message.error(res.message || '获取历史数据失败');
      }
    } catch {
      message.error('获取历史数据失败');
    } finally {
      setHistoryLoading(false);
    }
  };

  // 表格列定义
  const columns: ColumnsType<PointWithPath> = [
    {
      title: '点位名称', dataIndex: 'name', width: 110, ellipsis: true,
      render: (text) => <strong>{text}</strong>,
    },
    {
      title: '类型', dataIndex: 'measure_type', width: 60,
      render: (mt: string) => (
        <Tag color={MEASURE_TYPE_COLORS[mt] || 'default'}>
          {MEASURE_TYPE_OPTIONS.find((o) => o.value === mt)?.label || mt}
        </Tag>
      ),
    },
    { title: '单位', dataIndex: 'unit', width: 45 },
    {
      title: '间隔', dataIndex: 'collect_interval', width: 55,
      render: (v: number) => `${v}s`,
    },
    {
      title: '乘数', dataIndex: 'data_multiplier', width: 50,
      render: (v: number) => v === 1 ? '1' : String(v),
    },
    {
      title: '启用', dataIndex: 'enabled', width: 55,
      render: (enabled: boolean, record) => (
        <Switch
          size="small"
          checked={enabled}
          onChange={(checked) => handleToggleEnabled(record, checked)}
        />
      ),
    },
    {
      title: '实时数据', dataIndex: 'last_value', width: 100,
      render: (value: number | null | undefined, record) => (
        value != null
          ? <span><span style={{ color: '#1890ff', fontWeight: 500 }}>{value}</span> <span style={{ color: '#999', fontSize: 12 }}>{record.unit}</span></span>
          : <span style={{ color: '#ccc' }}>--</span>
      ),
    },
    {
      title: '质量', dataIndex: 'last_quality', width: 65,
      render: (q: string) => {
        if (q === 'Good') return <Tag color="green">正常</Tag>;
        if (q === 'No Response') return <Tag color="red">无响应</Tag>;
        if (q === 'Bad') return <Tag color="orange">异常</Tag>;
        if (q === 'Not Found') return <Tag color="gold">未找到</Tag>;
        return <span style={{ color: '#ccc' }}>--</span>;
      },
    },
    {
      title: '所属电表', dataIndex: 'meter_name', width: 100, ellipsis: true,
      render: (text) => <span style={{ color: '#1890ff' }}>{text}</span>,
    },
    {
      title: '层级路径', dataIndex: 'hierarchy_path', width: 130, ellipsis: true,
      render: (text) => (
        <Tooltip title={text}>
          <span style={{ color: '#999', fontSize: 12 }}>{text}</span>
        </Tooltip>
      ),
    },
    {
      title: '操作', key: 'actions', width: 135,
      render: (_, record) => (
        <Space>
          {canEdit && <Button type="link" size="small" icon={<EditOutlined />} onClick={() => handleEdit(record)}>编辑</Button>}
          {canEdit && <Popconfirm title="确定删除？" onConfirm={() => handleDelete(record.id)}>
            <Button type="link" danger size="small" icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>}
          <Button type="link" size="small" onClick={() => handleOpenHistory(record)}>历史</Button>
        </Space>
      ),
    },
  ];

  const rowSelection: TableRowSelection<PointWithPath> = {
    selectedRowKeys,
    onChange: setSelectedRowKeys,
  };

  return (
    <div style={{ padding: 16, background: '#fff', height: '100%', display: 'flex', flexDirection: 'column' }}>
      {/* 顶部操作栏 */}
      <Row gutter={[8, 8]} style={{ marginBottom: 16 }}>
        <Col>
          <Select
            placeholder="选择电表"
            allowClear
            showSearch
            style={{ width: 200 }}
            value={filterMeterId}
            onChange={(v) => { setFilterMeterId(v); setPage(1); }}
            filterOption={(input, option) => (option?.label as string || '').includes(input)}
            options={meters.map((m) => ({
              value: m.id,
              label: `${m.name} (${m.code})`,
            }))}
          />
        </Col>
        <Col>
          <Select
            placeholder="测量类型"
            allowClear
            style={{ width: 120 }}
            value={filterMeasureType}
            onChange={(v) => { setFilterMeasureType(v); setPage(1); }}
            options={MEASURE_TYPE_OPTIONS}
          />
        </Col>
        <Col>
          <Select
            placeholder="状态"
            allowClear
            style={{ width: 100 }}
            value={filterEnabled}
            onChange={(v) => { setFilterEnabled(v); setPage(1); }}
            options={[
              { value: true, label: '启用' },
              { value: false, label: '禁用' },
            ]}
          />
        </Col>
        <Col>
          <Input.Search
            placeholder="搜索点位名称"
            style={{ width: 200 }}
            value={filterKeyword}
            onChange={(e) => setFilterKeyword(e.target.value)}
            onSearch={() => { setPage(1); loadData(); }}
          />
        </Col>
        <Col flex="auto" />
        <Col>
          <Space>
            {selectedRowKeys.length > 0 && (
              <>
                <Button size="small" onClick={() => handleBatchToggle(true)}>批量启用</Button>
                <Button size="small" onClick={() => handleBatchToggle(false)}>批量禁用</Button>
              </>
            )}
            <Button icon={<ReloadOutlined />} onClick={loadData}>刷新</Button>
            {canEdit && <Button icon={<ImportOutlined />} onClick={handleOpenBatchImport}>批量导入</Button>}
            {canEdit && <Button type="primary" icon={<PlusOutlined />} onClick={handleAdd}>新增点位</Button>}
          </Space>
        </Col>
      </Row>

      {/* 数据表格 */}
      <div style={{ flex: 1, overflow: 'auto' }}>
        {data.length === 0 && !loading ? (
          <Empty description="暂无点位数据，请先创建电表后添加点位" style={{ marginTop: 120 }} />
        ) : (
          <Table<PointWithPath>
            rowKey="id"
            columns={columns}
            dataSource={data}
            loading={loading}
            rowSelection={rowSelection}
            scroll={{ x: 960 }}
            pagination={{
              current: page,
              pageSize,
              total,
              showSizeChanger: true,
              showTotal: (t) => `共 ${t} 条`,
              onChange: (p, ps) => { setPage(p); setPageSize(ps); },
            }}
            size="middle"
          />
        )}
      </div>

      {/* 新增/编辑 Modal */}
      <Modal
        title={editing ? '编辑点位' : '新增点位'}
        open={modalOpen}
        onOk={handleSubmit}
        onCancel={() => setModalOpen(false)}
        destroyOnClose
        width={520}
      >
        <Form form={form} layout="vertical">
          {!editing && (
            <Form.Item name="meter_id" label="所属电表" rules={[{ required: true, message: '请选择电表' }]}>
              <Select
                showSearch
                placeholder="选择电表"
                onChange={(v) => handleMeterChange(v as number)}
                filterOption={(input, option) => (option?.label as string || '').includes(input)}
                options={meters.map((m) => ({
                  value: m.id,
                  label: `${m.name} (${m.code}) - ${m.protocol === 'modbus_tcp' ? 'Modbus' : m.protocol === 'opc_da' ? 'OPC DA' : 'S7'}`,
                }))}
              />
            </Form.Item>
          )}
          <Form.Item name="name" label="点位名称" rules={[{ required: true, message: '请输入点位名称' }]}>
            <Input placeholder="如：A相电压" />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="measure_type" label="测量类型" rules={[{ required: true, message: '请选择' }]}>
                <Select options={MEASURE_TYPE_OPTIONS} onChange={handleMeasureTypeChange} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="unit" label="单位">
                <Input placeholder="V / A / kW / kWh" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={12}>
            <Col span={8}>
              <Form.Item name="collect_interval" label="采集间隔(秒)">
                <InputNumber min={1} max={3600} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="data_multiplier" label="数据乘数">
                <InputNumber min={0.000001} step={0.1} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="enabled" label="启用" valuePropName="checked">
                <Switch />
              </Form.Item>
            </Col>
          </Row>

          {/* Modbus 字段 */}
          {selectedMeter?.protocol === 'modbus_tcp' && (
            <>
              <div style={{ marginBottom: 8, fontWeight: 500, color: '#1890ff' }}>
                <ThunderboltOutlined /> Modbus 配置
              </div>
              <Row gutter={12}>
                <Col span={8}>
                  <Form.Item name="register_address" label="寄存器地址">
                    <InputNumber min={0} max={65535} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name="data_type" label="数据类型">
                    <Select allowClear options={[
                      { value: 'int16', label: 'int16' },
                      { value: 'uint16', label: 'uint16' },
                      { value: 'int32', label: 'int32' },
                      { value: 'float32', label: 'float32' },
                    ]} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name="byte_order" label="字节序">
                    <Select allowClear options={[
                      { value: 'big_endian', label: 'Big Endian' },
                      { value: 'little_endian', label: 'Little Endian' },
                      { value: 'middle_endian', label: 'Middle Endian' },
                    ]} />
                  </Form.Item>
                </Col>
              </Row>
            </>
          )}

          {/* OPC 字段 */}
          {selectedMeter?.protocol === 'opc_da' && (
            <>
              <div style={{ marginBottom: 8, fontWeight: 500, color: '#faad14' }}>
                <ThunderboltOutlined /> OPC DA 配置
              </div>
              <Form.Item label="OPC 标签">
                <Button
                  icon={<FolderOpenOutlined />}
                  onClick={handleOpenTagBrowser}
                  block
                >
                  浏览 OPC 标签
                </Button>
              </Form.Item>
              <Form.Item name="tag_name" label="OPC 标签名">
                <Input placeholder="选择标签后自动填充" readOnly />
              </Form.Item>
              {editing?.tag_name && editing?.last_value == null && (
                <span style={{ color: '#faad14', fontSize: 12 }}>
                  该标签可能不存在于 OPC 服务器，请点击"浏览 OPC 标签"重新选择有效标签
                </span>
              )}
            </>
          )}

          {/* S7 字段 */}
          {selectedMeter?.protocol === 's7' && (
            <>
              <div style={{ marginBottom: 8, fontWeight: 500, color: '#1890ff' }}>
                <ThunderboltOutlined /> S7 配置
              </div>
              <Row gutter={12}>
                <Col span={8}>
                  <Form.Item name="db_number" label="DB 块号">
                    <InputNumber min={1} max={65535} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name="byte_offset" label="字节偏移">
                    <InputNumber min={0} max={65535} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name="bit_offset" label="位偏移">
                    <InputNumber min={0} max={7} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
              </Row>
              <Row gutter={12}>
                <Col span={12}>
                  <Form.Item name="data_type" label="数据类型">
                    <Select allowClear options={[
                      { value: 'int16', label: 'int16' },
                      { value: 'uint16', label: 'uint16' },
                      { value: 'int32', label: 'int32' },
                      { value: 'float32', label: 'float32' },
                    ]} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="byte_order" label="字节序">
                    <Select allowClear options={[
                      { value: 'big_endian', label: 'Big Endian' },
                      { value: 'little_endian', label: 'Little Endian' },
                      { value: 'middle_endian', label: 'Middle Endian' },
                    ]} />
                  </Form.Item>
                </Col>
              </Row>
            </>
          )}
        </Form>
      </Modal>

      {/* 批量导入 Modal */}
      <Modal
        title="批量导入点位"
        open={batchModalOpen}
        onOk={handleBatchSubmit}
        onCancel={() => setBatchModalOpen(false)}
        width={640}
        okText="导入选中点位"
        confirmLoading={batchLoading}
      >
        <Space style={{ marginBottom: 16 }}>
          <Select
            placeholder="选择电表"
            showSearch
            style={{ width: 300 }}
            value={batchMeterId}
            onChange={(v) => setBatchMeterId(v as number)}
            filterOption={(input, option) => (option?.label as string || '').includes(input)}
            options={meters.map((m) => ({
              value: m.id,
              label: `${m.name} (${m.code}) - ${m.protocol === 'modbus_tcp' ? 'Modbus' : m.protocol === 'opc_da' ? 'OPC DA' : 'S7'}`,
            }))}
          />
          <Button type="primary" onClick={handleLoadTemplates} icon={<SearchOutlined />}>
            加载模板
          </Button>
        </Space>

        {batchTemplates.length > 0 && (
          <Table<PointTemplate & { key: number }>
            rowKey={(_, idx) => String(idx)}
            dataSource={batchTemplates.map((t, idx) => ({ ...t, key: idx }))}
            rowSelection={{
              selectedRowKeys: batchSelectedKeys,
              onChange: setBatchSelectedKeys,
            }}
            columns={[
              { title: '名称', dataIndex: 'name' },
              {
                title: '类型', dataIndex: 'measure_type', width: 100,
                render: (mt: string) => (
                  <Tag color={MEASURE_TYPE_COLORS[mt]}>{MEASURE_TYPE_OPTIONS.find((o) => o.value === mt)?.label || mt}</Tag>
                ),
              },
              { title: '单位', dataIndex: 'unit', width: 60 },
              batchMeterProtocol === 'modbus_tcp'
                ? { title: '寄存器', dataIndex: 'register_address', width: 80 }
                : batchMeterProtocol === 's7'
                ? { title: 'DB/偏移', width: 120, render: (_: unknown, r: PointTemplate) => <span>DB{r.db_number}.{r.byte_offset}</span> }
                : { title: '标签名', dataIndex: 'tag_name', width: 140 },
              { title: '乘数', dataIndex: 'data_multiplier', width: 70 },
            ]}
            pagination={false}
            size="small"
            scroll={{ y: 300 }}
          />
        )}
      </Modal>

      {/* OPC 标签浏览器 Modal */}
      <Modal
        title="浏览 OPC 标签"
        open={tagBrowserOpen}
        onCancel={() => setTagBrowserOpen(false)}
        footer={null}
        width={600}
        destroyOnClose
      >
        {tagBrowserStep === 'device' && (
          <Spin spinning={tagListLoading}>
            {tagDeviceTree.length > 0 ? (
              <Tree
                treeData={tagDeviceTree}
                onSelect={(keys) => handleTagDeviceSelect(keys)}
                defaultExpandAll
                style={{ maxHeight: '60vh', overflow: 'auto' }}
              />
            ) : (
              !tagListLoading && <Empty description="未加载设备拓扑" />
            )}
          </Spin>
        )}

        {tagBrowserStep === 'tags' && (
          <Spin spinning={tagListLoading}>
            <Input.Search
              placeholder="搜索标签名称"
              value={tagSearchText}
              onChange={(e) => setTagSearchText(e.target.value)}
              onSearch={handleTagSearch}
              allowClear
              style={{ marginBottom: 12 }}
            />
            <div style={{ maxHeight: '60vh', overflow: 'auto' }}>
              <Table<string>
                dataSource={tagListFiltered.slice(0, 500)}
                rowKey={(tag) => tag}
                showHeader={false}
                pagination={tagListFiltered.length > 100 ? { pageSize: 50, showSizeChanger: false } : false}
                size="small"
                locale={{
                  emptyText: tagSearchText
                    ? `未找到匹配 "${tagSearchText}" 的标签`
                    : '该设备无标签数据',
                }}
                columns={[
                  {
                    title: '标签名',
                    render: (tag: string) => (
                      <Button
                        type="link"
                        onClick={() => handleTagSelect(tag)}
                        style={{ fontFamily: 'monospace', padding: 0 }}
                      >
                        {tag}
                      </Button>
                    ),
                  },
                ]}
              />
            </div>
            <div style={{ marginTop: 12, textAlign: 'left' }}>
              <Button onClick={() => setTagBrowserStep('device')}>
                返回设备选择
              </Button>
            </div>
          </Spin>
        )}
      </Modal>

      {/* 历史数据 Modal */}
      <Modal
        title={`${historyPointName} - 历史数据`}
        open={historyModalOpen}
        onCancel={() => setHistoryModalOpen(false)}
        footer={
          <Button
            icon={<ImportOutlined />}
            onClick={() => window.open(`/api/points/${historyPointId}/history?aggregation=raw&format=csv`, '_blank')}
          >
            导出 CSV
          </Button>
        }
        width={700}
      >
        <Table
          dataSource={historyData}
          rowKey="time"
          loading={historyLoading}
          pagination={{ pageSize: 50, showSizeChanger: false, showTotal: (t) => `共 ${t} 条` }}
          size="small"
          scroll={{ y: 400 }}
          columns={[
            { title: '时间', dataIndex: 'time', width: 200 },
            {
              title: '值',
              dataIndex: 'value',
              width: 120,
              render: (v: number) => <span style={{ fontWeight: 500 }}>{v}</span>,
            },
            { title: '单位', dataIndex: 'unit', width: 80, render: () => historyPointUnit },
          ]}
          locale={{ emptyText: '暂无历史数据' }}
        />
      </Modal>
    </div>
  );
}
