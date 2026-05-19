import { useState, useEffect, useCallback } from 'react';
import {
  Layout, Tree, Button, Modal, Form, Input, InputNumber, Select,
  Descriptions, Tag, message, Popconfirm, Space, Empty, Spin, Table, Row, Col,
} from 'antd';
import {
  PlusOutlined, EditOutlined, DeleteOutlined, ApartmentOutlined,
  BuildOutlined, ToolOutlined, ThunderboltOutlined,
  ExpandOutlined, CompressOutlined, FolderOpenOutlined,
} from '@ant-design/icons';
import type { DataNode } from 'antd/es/tree';
import {
  getHierarchyTree, deleteFactory, deleteWorkshop, deleteSection, deleteMeter,
  createFactory, updateFactory,
  createWorkshop, updateWorkshop,
  createSection, updateSection,
  createMeter, updateMeter,
  listFactories, listWorkshops, listSections, listMeters,
  scanOpcServers, getOpcTopology,
} from '../../api/hierarchy';
import type { Factory, Workshop, Section, Meter, OpcDevice, OpcPlcInfo, OpcTopology } from '../../api/hierarchy';
import { listPoints } from '../../api/points';
import type { Point } from '../../api/points';

const { Sider, Content } = Layout;

type NodeType = 'factory' | 'workshop' | 'section' | 'meter';

/* 将后端树转换为 Ant Design Tree 格式 */
function toTreeData(nodes: any[], parentId = 0): DataNode[] {
  return nodes.map((n) => ({
    key: `${n.type}:${n.id}:${parentId}`,
    title: (
      <span>
        {n.type === 'factory' && <BuildOutlined style={{ marginRight: 6, color: '#1890ff' }} />}
        {n.type === 'workshop' && <ApartmentOutlined style={{ marginRight: 6, color: '#52c41a' }} />}
        {n.type === 'section' && <ToolOutlined style={{ marginRight: 6, color: '#faad14' }} />}
        {n.type === 'meter' && <ThunderboltOutlined style={{ marginRight: 6, color: n.status === 'active' ? '#52c41a' : '#ff4d4f' }} />}
        {n.name}
        {n.code ? <span style={{ color: '#999', marginLeft: 6, fontSize: 12 }}>({n.code})</span> : null}
      </span>
    ),
    icon: undefined,
    children: n.children?.length ? toTreeData(n.children, n.id) : [],
    isLeaf: n.type === 'meter',
  }));
}

/* 从 key 解析类型、ID 和父级 ID */
function parseKey(key: string): { type: NodeType; id: number; parentId: number } {
  const parts = key.split(':');
  return { type: parts[0] as NodeType, id: parseInt(parts[1]), parentId: parseInt(parts[2]) || 0 };
}

/* 将协议相关字段打包进 connection_config */
function packConnectionConfig(values: Record<string, unknown>, protocol: string): Record<string, unknown> | undefined {
  if (protocol === 'modbus_tcp') {
    const { connect_ip, connect_port, slave_id } = values;
    if (!connect_ip && !connect_port && !slave_id) return undefined;
    return { connect_ip, connect_port, slave_id };
  }
  if (protocol === 'opc_da') {
    const { opc_server, prog_id, channel_name, device_name } = values;
    if (!opc_server && !prog_id && !channel_name && !device_name) return undefined;
    return { opc_server, prog_id, channel_name, device_name };
  }
  if (protocol === 's7') {
    const { ip, rack, slot } = values;
    if (!ip && !rack && !slot) return undefined;
    return { ip, rack: rack ?? 0, slot: slot ?? 1 };
  }
  return undefined;
}

export default function HierarchyPage({ userRole = 'visitor' }: { userRole?: string }) {
  const canEdit = userRole === 'super_admin' || userRole === 'energy_admin';
  const [treeData, setTreeData] = useState<DataNode[]>([]);
  const [selectedKey, setSelectedKey] = useState<string>('');
  const [expandedKeys, setExpandedKeys] = useState<React.Key[]>([]);

  // 详情状态
  const [detail, setDetail] = useState<any>(null);
  const [detailType, setDetailType] = useState<NodeType | ''>('');
  const [loading, setLoading] = useState(false);

  // Modal 状态
  const [modalOpen, setModalOpen] = useState(false);
  const [modalTitle, setModalTitle] = useState('');
  const [editing, setEditing] = useState<any>(null);
  const [parentInfo, setParentInfo] = useState<{ type: NodeType; id: number } | null>(null);
  const [form] = Form.useForm();
  const [initialLoad, setInitialLoad] = useState(true);
  const [scanningOpc, setScanningOpc] = useState(false);
  const [opcServerList, setOpcServerList] = useState<Array<{ prog_id: string; description: string }>>([]);

  const [deviceBrowserOpen, setDeviceBrowserOpen] = useState(false);
  const [deviceTreeData, setDeviceTreeData] = useState<DataNode[]>([]);
  const [deviceTreeLoading, setDeviceTreeLoading] = useState(false);
  const [meterPoints, setMeterPoints] = useState<Point[]>([]);
  const [meterPointsLoading, setMeterPointsLoading] = useState(false);

  const currentNodeType: NodeType | null = editing
    ? (detailType as NodeType)
    : parentInfo?.type ?? null;
  const isMeterForm = currentNodeType === 'meter';
  const isAddMode = !editing;

  const watchedProtocol = Form.useWatch('protocol', form);

  /* 收集树中所有节点的 key */
  const collectAllKeys = useCallback((nodes: DataNode[]): React.Key[] => {
    const keys: React.Key[] = [];
    for (const node of nodes) {
      keys.push(node.key);
      if (node.children?.length) {
        keys.push(...collectAllKeys(node.children));
      }
    }
    return keys;
  }, []);

  /* 首次加载时只展开根级（工厂），下级逐级手动展开 */
  useEffect(() => {
    if (initialLoad && treeData.length > 0) {
      setExpandedKeys(treeData.map((n) => n.key));
      setInitialLoad(false);
    }
  }, [treeData, initialLoad]);

  /* 协议切换时清除对应字段（编辑模式下不清除） */
  useEffect(() => {
    if (!isMeterForm || editing) return;
    form.setFieldsValue({
      connect_ip: undefined,
      slave_id: undefined,
      opc_server: undefined,
      prog_id: undefined,
      channel_name: undefined,
      device_name: undefined,
      ip: undefined,
      rack: undefined,
      slot: undefined,
      connect_port: watchedProtocol === 'modbus_tcp' ? 502 : undefined,
    });
  }, [watchedProtocol, isMeterForm, form, editing]);

  const loadTree = async () => {
    setLoading(true);
    try {
      const res = await getHierarchyTree();
      if (res.code === 0) {
        setTreeData(toTreeData(res.data));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTree();
  }, []);

  /* Modal 打开且有编辑数据时回填表单 */
  useEffect(() => {
    if (!modalOpen || !editing) return;
    if (detailType === 'meter' && editing.connection_config) {
      form.setFieldsValue({ ...editing, ...editing.connection_config });
    } else {
      form.setFieldsValue(editing);
    }
  }, [modalOpen, editing, detailType, form]);

  /* 选中节点时加载详情 */
  const handleSelect = async (keys: React.Key[]) => {
    if (!keys.length) {
      setSelectedKey('');
      setDetail(null);
      setDetailType('');
      return;
    }
    const key = keys[0] as string;
    setSelectedKey(key);
    const { type, id, parentId } = parseKey(key);

    try {
      switch (type) {
        case 'factory': {
          const res = await listFactories();
          const item = res.data.items.find((f: Factory) => f.id === id);
          setDetail(item);
          break;
        }
        case 'workshop': {
          const res = await listWorkshops(parentId);
          const item = res.data.find((w: Workshop) => w.id === id);
          setDetail(item);
          break;
        }
        case 'section': {
          const res = await listSections(parentId);
          const item = res.data.find((s: Section) => s.id === id);
          setDetail(item);
          break;
        }
        case 'meter': {
          const res = await listMeters(parentId);
          let item = res.data.find((m: Meter) => m.id === id);
          if (item?.connection_config) {
            item = { ...item, ...item.connection_config };
          }
          setDetail(item);
          // 加载该电表下的点位数据
          setMeterPointsLoading(true);
          try {
            const pres = await listPoints(id);
            if (pres.code === 0) setMeterPoints(pres.data);
          } catch { setMeterPoints([]); }
          setMeterPointsLoading(false);
          break;
        }
      }
      setDetailType(type);
    } catch {
      setDetail(null);
      setDetailType('');
    }
  };

  /* 打开新增 Modal */
  const handleAdd = (type: NodeType, parentId: number) => {
    setEditing(null);
    setParentInfo({ type, id: parentId });
    setModalTitle(`新增${type === 'factory' ? '工厂' : type === 'workshop' ? '车间' : type === 'section' ? '工段' : '电表'}`);
    form.resetFields();
    if (type === 'meter') {
      form.setFieldsValue({ protocol: 'modbus_tcp', connect_port: 502 });
    }
    setModalOpen(true);
  };

  /* 打开编辑 Modal */
  const handleEdit = (record: any) => {
    setEditing(record);
    setParentInfo(null);
    setModalTitle('编辑');
    setModalOpen(true);
  };

  /* 提交表单 */
  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      let res;
      if (editing) {
        switch (detailType) {
          case 'factory':
            res = await updateFactory(editing.id, values);
            break;
          case 'workshop':
            res = await updateWorkshop(editing.id, values);
            break;
          case 'section':
            res = await updateSection(editing.id, values);
            break;
          case 'meter': {
            const protocol = values.protocol;
            const connection_config = packConnectionConfig(values, protocol);
            delete values.connect_ip; delete values.connect_port; delete values.slave_id;
            delete values.opc_server; delete values.prog_id; delete values.channel_name; delete values.device_name;
            delete values.ip; delete values.rack; delete values.slot;
            res = await updateMeter(editing.id, { ...values, connection_config });
            break;
          }
        }
      } else {
        if (currentNodeType === 'workshop') {
          res = await createWorkshop({ ...values, factory_id: parentInfo!.id });
        } else if (currentNodeType === 'section') {
          res = await createSection({ ...values, workshop_id: parentInfo!.id });
        } else if (currentNodeType === 'meter') {
          const protocol = values.protocol;
          const connection_config = packConnectionConfig(values, protocol);
          delete values.connect_ip; delete values.connect_port; delete values.slave_id;
          delete values.opc_server; delete values.prog_id; delete values.channel_name; delete values.device_name;
          delete values.ip; delete values.rack; delete values.slot;
          res = await createMeter({ ...values, connection_config, section_id: parentInfo!.id });
        } else {
          res = await createFactory(values);
        }
      }
      if (res && res.code === 0) {
        message.success('操作成功');
        setModalOpen(false);
        loadTree();
        if (selectedKey) handleSelect([selectedKey]);
      } else {
        message.error(res?.message || '操作失败');
      }
    } catch (err: any) {
      if (err.response?.data?.detail) {
        message.error(err.response.data.detail);
      }
    }
  };

  /* 删除 */
  const handleDelete = async (type: NodeType, id: number) => {
    try {
      let res;
      switch (type) {
        case 'factory':
          res = await deleteFactory(id);
          break;
        case 'workshop':
          res = await deleteWorkshop(id);
          break;
        case 'section':
          res = await deleteSection(id);
          break;
        case 'meter':
          res = await deleteMeter(id);
          break;
      }
      if (res!.code === 0) {
        message.success('删除成功');
        setSelectedKey('');
        setDetail(null);
        loadTree();
      } else {
        message.error(res!.message);
      }
    } catch (err: any) {
      message.error(err.response?.data?.detail || '删除失败');
    }
  };

  /* 扫描本地 OPC 服务器 */
  const handleScanOpcServers = async () => {
    setScanningOpc(true);
    try {
      const res = await scanOpcServers();
      if (res.code === 0 && res.data?.length) {
        setOpcServerList(res.data);
        message.success(`发现 ${res.data.length} 个 OPC 服务器`);
      } else {
        message.warning('未发现本地 OPC 服务器');
      }
    } catch {
      message.error('扫描 OPC 服务器失败');
    } finally {
      setScanningOpc(false);
    }
  };

  /* 打开 OPC 设备拓扑浏览器 */
  const handleOpenDeviceBrowser = () => {
    const progId = form.getFieldValue('prog_id');
    if (!progId) {
      message.warning('请先选择或输入 OPC 服务器 ProgID');
      return;
    }
    setDeviceBrowserOpen(true);
    setDeviceTreeData([]);
    setDeviceTreeLoading(true);
    getOpcTopology(progId)
      .then((res) => {
        if (res.code === 0 && res.data?.devices) {
          const nodes: DataNode[] = res.data.devices.map((device: OpcDevice) => {
            const totalTags = device.plcs.reduce((sum: number, plc: OpcPlcInfo) => sum + plc.point_count, 0);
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
              children: device.plcs.map((plc: OpcPlcInfo) => ({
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
          setDeviceTreeData(nodes);
        } else {
          message.warning(res.message || '未获取到设备拓扑');
        }
      })
      .catch(() => {
        message.error('获取设备拓扑失败');
      })
      .finally(() => {
        setDeviceTreeLoading(false);
      });
  };

  /* 设备树节点选择 */
  const handleDeviceSelect = (keys: React.Key[]) => {
    if (!keys.length) return;
    const key = keys[0] as string;
    const dotIndex = key.indexOf('.');
    if (dotIndex === -1) {
      // 选了通道节点，设置通道名称
      form.setFieldsValue({ channel_name: key, device_name: undefined });
      setDeviceBrowserOpen(false);
      return;
    }
    const channelName = key.substring(0, dotIndex);
    const deviceName = key.substring(dotIndex + 1);
    form.setFieldsValue({ channel_name: channelName, device_name: deviceName });
    setDeviceBrowserOpen(false);
  };

  const typeLabel = (t: NodeType) =>
    t === 'factory' ? '工厂' : t === 'workshop' ? '车间' : t === 'section' ? '工段' : '电表';

  return (
    <Layout style={{ height: '100%', background: '#fff' }}>
      <Sider width={320} style={{ background: '#fff', borderRight: '1px solid #f0f0f0', overflow: 'auto' }}>
        <div style={{ padding: '12px 16px', borderBottom: '1px solid #f0f0f0' }}>
          {canEdit && <Button type="primary" icon={<PlusOutlined />} onClick={() => handleAdd('factory', 0)} block>
            新增工厂
          </Button>}
        </div>
        {treeData.length > 0 && (
          <div style={{ padding: '8px 16px', display: 'flex', gap: 8, borderBottom: '1px solid #f0f0f0' }}>
            <Button size="small" icon={<ExpandOutlined />} onClick={() => setExpandedKeys(collectAllKeys(treeData))}>
              展开
            </Button>
            <Button size="small" icon={<CompressOutlined />} onClick={() => setExpandedKeys([])}>
              收起
            </Button>
          </div>
        )}
        <Spin spinning={loading}>
          {treeData.length ? (
            <Tree
              treeData={treeData}
              selectedKeys={[selectedKey]}
              expandedKeys={expandedKeys}
              onSelect={handleSelect}
              onExpand={(keys) => setExpandedKeys(keys)}
              style={{ padding: '12px 0' }}
              showLine
              switcherIcon={({ expanded }) => (
                <span style={{
                  color: '#1677ff',
                  fontSize: 14,
                  fontWeight: 'bold',
                  display: 'inline-block',
                  width: 16,
                  textAlign: 'center',
                  lineHeight: '24px',
                }}>
                  {expanded ? '▾' : '▸'}
                </span>
              )}
            />
          ) : (
            <Empty description="暂无数据" style={{ marginTop: 40 }} />
          )}
        </Spin>
      </Sider>

      <Content style={{ padding: 24, overflow: 'auto' }}>
        {!detail ? (
          <Empty description="请从左侧选择一个节点" />
        ) : (
          <>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
              <h2>{detail.name}</h2>
              <Space>
                {canEdit && <Button icon={<EditOutlined />} onClick={() => handleEdit(detail)}>编辑</Button>}
                {canEdit && <Popconfirm title={`确定删除此${typeLabel(detailType as NodeType)}？`} onConfirm={() => handleDelete(detailType as NodeType, detail.id)}>
                  <Button danger icon={<DeleteOutlined />}>删除</Button>
                </Popconfirm>}
                {canEdit && detailType === 'factory' && (
                  <Button icon={<PlusOutlined />} onClick={() => handleAdd('workshop', detail.id)}>
                    新增车间
                  </Button>
                )}
                {canEdit && detailType === 'workshop' && (
                  <Button icon={<PlusOutlined />} onClick={() => handleAdd('section', detail.id)}>
                    新增工段
                  </Button>
                )}
                {canEdit && detailType === 'section' && (
                  <Button icon={<PlusOutlined />} onClick={() => handleAdd('meter', detail.id)}>
                    新增电表
                  </Button>
                )}
              </Space>
            </div>

            <Descriptions bordered column={1} size="small">
              <Descriptions.Item label="名称">{detail.name}</Descriptions.Item>
              {detail.code && <Descriptions.Item label="编号">{detail.code}</Descriptions.Item>}
              {detail.address !== undefined && <Descriptions.Item label="地址">{detail.address || '-'}</Descriptions.Item>}
              {detail.area !== undefined && <Descriptions.Item label="面积">{detail.area ? `${detail.area} m²` : '-'}</Descriptions.Item>}
              {detail.remarks !== undefined && <Descriptions.Item label="备注">{detail.remarks || '-'}</Descriptions.Item>}
              {detail.workshop_count !== undefined && (
                <Descriptions.Item label="车间数"><Tag color="blue">{detail.workshop_count}</Tag></Descriptions.Item>
              )}
              {detail.section_count !== undefined && (
                <Descriptions.Item label="工段数"><Tag color="green">{detail.section_count}</Tag></Descriptions.Item>
              )}
              {detail.meter_count !== undefined && (
                <Descriptions.Item label="电表数"><Tag color="orange">{detail.meter_count}</Tag></Descriptions.Item>
              )}
              {detail.model && <Descriptions.Item label="型号">{detail.model}</Descriptions.Item>}
              {detail.protocol && (
                <Descriptions.Item label="协议">
                  <Tag>{detail.protocol === 'modbus_tcp' ? 'Modbus TCP' : detail.protocol === 'opc_da' ? 'OPC DA' : detail.protocol === 's7' ? 'Siemens S7' : detail.protocol}</Tag>
                </Descriptions.Item>
              )}
              {detail.status && (
                <Descriptions.Item label="状态">
                  <Tag color={detail.status === 'active' ? 'green' : 'default'}>
                    {detail.status === 'active' ? '在线' : '离线'}
                  </Tag>
                </Descriptions.Item>
              )}
              {detail.install_location && <Descriptions.Item label="安装位置">{detail.install_location}</Descriptions.Item>}
              {detail.connection_config && (
                <Descriptions.Item label="连接配置">
                  <pre style={{ margin: 0, fontSize: 12 }}>{JSON.stringify(detail.connection_config, null, 2)}</pre>
                </Descriptions.Item>
              )}
              <Descriptions.Item label={detailType === 'factory' ? '下级数量' : detailType === 'workshop' ? '工段数' : detailType === 'section' ? '电表数' : '点位数量'}>
                {detailType === 'factory' ? detail.workshop_count : detailType === 'workshop' ? detail.section_count : detailType === 'section' ? detail.meter_count : detail.point_count ?? 0}
              </Descriptions.Item>
            </Descriptions>

            {/* 电表点位实时数据 */}
            {detailType === 'meter' && (
              <div style={{ marginTop: 16 }}>
                <div style={{ fontWeight: 500, marginBottom: 8 }}>点位实时数据</div>
                <Table
                  dataSource={meterPoints}
                  rowKey="id"
                  loading={meterPointsLoading}
                  size="small"
                  pagination={false}
                  scroll={{ y: 300 }}
                  locale={{ emptyText: '暂无点位' }}
                  columns={[
                    { title: '名称', dataIndex: 'name', width: 100, ellipsis: true },
                    {
                      title: '类型', dataIndex: 'measure_type', width: 72,
                      render: (mt: string) => (
                        <Tag color={mt === 'voltage' ? 'blue' : mt === 'current' ? 'green' : mt === 'power' ? 'orange' : mt === 'energy' ? 'red' : mt === 'factor' ? 'purple' : 'cyan'}>
                          {{voltage:'电压',current:'电流',power:'功率',energy:'电能',factor:'因数',frequency:'频率'}[mt] || mt}
                        </Tag>
                      ),
                    },
                    {
                      title: '实时值', width: 130,
                      render: (_: unknown, r: Point) => {
                        const q = r.last_quality;
                        if (r.last_value != null && q === 'Good') {
                          return <span><span style={{ color: '#1890ff', fontWeight: 500 }}>{r.last_value}</span><span style={{ color: '#999', fontSize: 11 }}> {r.unit}</span></span>;
                        }
                        if (q === 'No Response') return <span style={{ color: '#ff4d4f' }}>No Response</span>;
                        if (q === 'Bad') return <span style={{ color: '#ff4d4f' }}>Bad</span>;
                        if (q === 'Not Found') return <span style={{ color: '#faad14' }}>Not Found</span>;
                        return <span style={{ color: '#ccc' }}>--</span>;
                      },
                    },
                  ]}
                />
              </div>
            )}

            {/* 子级列表 */}
            {detailType === 'factory' && detail.workshop_count > 0 && <SubList type="workshop" parentId={detail.id} />}
            {detailType === 'workshop' && detail.section_count > 0 && <SubList type="section" parentId={detail.id} />}
            {detailType === 'section' && detail.meter_count > 0 && <SubList type="meter" parentId={detail.id} />}
          </>
        )}
      </Content>

      {/* 新增/编辑 Modal */}
      <Modal
        title={modalTitle}
        open={modalOpen}
        onOk={handleSubmit}
        onCancel={() => setModalOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input />
          </Form.Item>

          {isMeterForm && (
            <>
              <Form.Item name="code" label="编号" rules={[{ required: true, message: '请输入编号' }]}>
                <Input />
              </Form.Item>
              <Form.Item name="model" label="型号" rules={[{ required: true, message: '请输入型号' }]}>
                <Input />
              </Form.Item>
              <Form.Item name="protocol" label="协议" rules={[{ required: true, message: '请选择协议' }]}>
                <Select>
                  <Select.Option value="modbus_tcp">Modbus TCP</Select.Option>
                  <Select.Option value="opc_da">OPC DA</Select.Option>
                  <Select.Option value="s7">Siemens S7</Select.Option>
                </Select>
              </Form.Item>

              {watchedProtocol === 'modbus_tcp' && (
                <>
                  <Form.Item name="connect_ip" label="IP 地址" rules={[{ required: true, message: '请输入IP地址' }]}>
                    <Input placeholder="192.168.1.100" />
                  </Form.Item>
                  <Form.Item name="connect_port" label="端口">
                    <InputNumber min={1} max={65535} />
                  </Form.Item>
                  <Form.Item name="slave_id" label="从站地址">
                    <InputNumber min={1} max={255} />
                  </Form.Item>
                </>
              )}

              {watchedProtocol === 'opc_da' && (
                <>
                  <Form.Item name="opc_server" label="OPC 服务器">
                    <Select
                      showSearch
                      placeholder="选择或输入 ProgID"
                      allowClear
                      loading={scanningOpc}
                      onChange={(value) => {
                        if (value) form.setFieldsValue({ prog_id: value });
                      }}
                      notFoundContent={
                        <Button type="link" loading={scanningOpc} onClick={handleScanOpcServers}>
                          扫描本地 OPC 服务器
                        </Button>
                      }
                    >
                      {opcServerList.map((s) => (
                        <Select.Option key={s.prog_id} value={s.prog_id}>
                          {s.description} ({s.prog_id})
                        </Select.Option>
                      ))}
                    </Select>
                  </Form.Item>
                  <Form.Item name="prog_id" label="ProgID">
                    <Input placeholder="KEPware.KEPServerEx.V6" />
                  </Form.Item>
                  <Form.Item name="channel_name" label="通道名称">
                    <Input.Search
                      placeholder="点击浏览按钮从拓扑中选择"
                      enterButton={<><FolderOpenOutlined /> 浏览</>}
                      onSearch={() => handleOpenDeviceBrowser()}
                      readOnly
                    />
                  </Form.Item>
                  <Form.Item name="device_name" label="设备名称">
                    <Input.Search
                      placeholder="点击浏览按钮选择设备"
                      enterButton={<><FolderOpenOutlined /> 浏览设备</>}
                      onSearch={() => handleOpenDeviceBrowser()}
                      readOnly
                    />
                  </Form.Item>
                </>
              )}

              {watchedProtocol === 's7' && (
                <>
                  <Form.Item name="ip" label="IP 地址" rules={[{ required: true, message: '请输入S7 PLC IP地址' }]}>
                    <Input placeholder="192.168.1.100" />
                  </Form.Item>
                  <Row gutter={12}>
                    <Col span={12}>
                      <Form.Item name="rack" label="Rack">
                        <InputNumber min={0} max={31} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                    <Col span={12}>
                      <Form.Item name="slot" label="Slot">
                        <InputNumber min={0} max={31} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                  </Row>
                </>
              )}

              <Form.Item name="install_location" label="安装位置">
                <Input />
              </Form.Item>

            </>
          )}

          {currentNodeType === 'factory' && (
            <>
              <Form.Item name="address" label="地址">
                <Input />
              </Form.Item>
              <Form.Item name="remarks" label="备注">
                <Input.TextArea rows={3} />
              </Form.Item>
            </>
          )}

          {currentNodeType === 'workshop' && (
            <>
              <Form.Item name="area" label="面积 (m²)">
                <InputNumber min={0} />
              </Form.Item>
              <Form.Item name="remarks" label="备注">
                <Input.TextArea rows={3} />
              </Form.Item>
            </>
          )}

          {currentNodeType === 'section' && (
            <Form.Item name="remarks" label="备注">
              <Input.TextArea rows={3} />
            </Form.Item>
          )}
        </Form>
      </Modal>

      {/* OPC 设备拓扑浏览器 Modal */}
      <Modal
        title="浏览 OPC 设备拓扑"
        open={deviceBrowserOpen}
        onCancel={() => setDeviceBrowserOpen(false)}
        footer={null}
        width={500}
        destroyOnHidden
      >
        <Spin spinning={deviceTreeLoading}>
          {deviceTreeData.length > 0 ? (
            <Tree
              treeData={deviceTreeData}
              onSelect={(keys) => handleDeviceSelect(keys)}
              defaultExpandAll
              style={{ maxHeight: '60vh', overflow: 'auto' }}
            />
          ) : (
            !deviceTreeLoading && <Empty description="未加载设备拓扑" />
          )}
        </Spin>
      </Modal>
    </Layout>
  );
}

/** 子级列表组件 */
function SubList({ type, parentId }: { type: NodeType; parentId: number }) {
  const [items, setItems] = useState<any[]>([]);

  useEffect(() => {
    (async () => {
      try {
        if (type === 'workshop') {
          const res = await listWorkshops(parentId);
          if (res.code === 0) setItems(res.data);
        } else if (type === 'section') {
          const res = await listSections(parentId);
          if (res.code === 0) setItems(res.data);
        } else if (type === 'meter') {
          const res = await listMeters(parentId);
          if (res.code === 0) setItems(res.data);
        }
      } catch { /* ignore */ }
    })();
  }, [type, parentId]);

  if (!items.length) return null;

  return (
    <div style={{ marginTop: 24 }}>
      <h3>{type === 'workshop' ? '下属车间' : type === 'section' ? '下属工段' : '下属电表'}</h3>
      {items.map((item) => (
        <Tag key={item.id} style={{ marginTop: 4, padding: '2px 8px' }}>
          {item.name} ({item.code || item.model})
        </Tag>
      ))}
    </div>
  );
}
