import { useState, useEffect, useRef } from 'react';
import { Card, Col, DatePicker, Empty, Row, Spin, Statistic, Table, Tag, Typography, message } from 'antd';
import { ThunderboltOutlined, DollarOutlined, RiseOutlined, DashboardOutlined } from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import type { EChartsOption } from 'echarts';
import dayjs from 'dayjs';
import type { MeterReadingItem, MeterReadingsData } from '../../api/meterReading';
import { getMeterReadings } from '../../api/meterReading';

const { Title } = Typography;

// 环比变化渲染：>20% 红色上涨箭头，<-20% 绿色下跌箭头，其余灰色水平箭头，null 显示 "-"
function renderChangePct(pct: number | null) {
  if (pct === null) return <span>-</span>;
  const v = pct.toFixed(1);
  if (pct > 20) return <span style={{ color: '#ff4d4f' }}>↑ {v}%</span>;
  if (pct < -20) return <span style={{ color: '#52c41a' }}>↓ {v}%</span>;
  return <span style={{ color: '#999' }}>→ {v}%</span>;
}

// 数据质量 Tag 颜色映射
function renderQualityTag(q: string) {
  if (q === 'Good') return <Tag color="green">Good</Tag>;
  if (q === 'Bad') return <Tag color="red">Bad</Tag>;
  return <Tag>No Data</Tag>;
}

// 电表状态 Tag 颜色映射
function renderStatusTag(s: string) {
  if (s === 'active') return <Tag color="green">运行中</Tag>;
  if (s === 'inactive') return <Tag color="orange">离线</Tag>;
  if (s === 'fault') return <Tag color="red">故障</Tag>;
  return <Tag>{s}</Tag>;
}

export default function MeterReadingPage() {
  const [data, setData] = useState<MeterReadingsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [date, setDate] = useState<string>(dayjs().format('YYYY-MM-DD'));
  const firstLoad = useRef(true);

  const loadData = async (showLoading: boolean) => {
    if (showLoading) setLoading(true);
    try {
      const res = await getMeterReadings(date);
      if (res.code === 0) {
        setData(res.data);
      } else {
        message.error(res.message || '获取抄表数据失败');
      }
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '获取抄表数据失败';
      message.error(msg);
    } finally {
      if (showLoading) setLoading(false);
    }
  };

  // 首次加载 + 30 秒自动刷新
  useEffect(() => {
    loadData(firstLoad.current);
    if (firstLoad.current) firstLoad.current = false;
    const timer = setInterval(() => loadData(false), 30000);
    return () => clearInterval(timer);
  }, [date]);

  // 分时用电分布图表配置
  const periodOption: EChartsOption = (() => {
    if (!data?.period_breakdown?.length) return {};
    return {
      tooltip: { trigger: 'axis' },
      legend: { data: ['用电量(kWh)', '电费(元)'] },
      grid: { left: 60, right: 60, top: 40, bottom: 40 },
      xAxis: {
        type: 'category',
        data: data.period_breakdown.map((p) => p.name),
      },
      yAxis: [
        { type: 'value', name: 'kWh' },
        { type: 'value', name: '元' },
      ],
      series: [
        {
          name: '用电量(kWh)',
          type: 'bar',
          data: data.period_breakdown.map((p) => +p.energy_kwh.toFixed(2)),
          barMaxWidth: 40,
        },
        {
          name: '电费(元)',
          type: 'line',
          yAxisIndex: 1,
          data: data.period_breakdown.map((p) => +p.cost_yuan.toFixed(2)),
        },
      ],
    };
  })();

  // 表格列定义
  const columns = [
    { title: '电表名称', dataIndex: 'meter_name', key: 'meter_name', width: 140 },
    { title: '所属车间', dataIndex: 'workshop_name', key: 'workshop_name', width: 120 },
    {
      title: '昨日初值', dataIndex: 'yesterday_init_value', key: 'yesterday_init_value', width: 100,
      render: (v: number) => v.toFixed(2),
    },
    {
      title: '昨日末值', dataIndex: 'yesterday_end_value', key: 'yesterday_end_value', width: 100,
      render: (v: number) => v.toFixed(2),
    },
    {
      title: '昨日用量', dataIndex: 'yesterday_energy_kwh', key: 'yesterday_energy_kwh', width: 100,
      render: (v: number) => v.toFixed(2),
    },
    {
      title: '当前读数', dataIndex: 'current_reading', key: 'current_reading', width: 100,
      render: (v: number) => v.toFixed(2),
    },
    {
      title: '环比变化', dataIndex: 'change_pct', key: 'change_pct', width: 100,
      render: (_: unknown, record: MeterReadingItem) => renderChangePct(record.change_pct),
    },
    {
      title: '数据质量', dataIndex: 'quality', key: 'quality', width: 100,
      render: (_: unknown, record: MeterReadingItem) => renderQualityTag(record.quality),
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (_: unknown, record: MeterReadingItem) => renderStatusTag(record.status),
    },
  ];

  // 空数据且非加载中
  if (!data && !loading) {
    return (
      <div style={{ padding: 24, background: '#fff', height: '100%' }}>
        <Empty description="暂无抄表数据" style={{ marginTop: 120 }} />
      </div>
    );
  }

  return (
    <Spin spinning={loading}>
      <div style={{ padding: 16, background: '#f5f5f5', height: '100%', overflow: 'auto' }}>
        {/* 标题行 + 日期选择器 */}
        <Row align="middle" style={{ marginBottom: 16 }}>
          <Col flex="auto">
            <Title level={5} style={{ margin: 0 }}>抄表记录</Title>
          </Col>
          <Col>
            <DatePicker
              defaultValue={dayjs()}
              onChange={(d) => { if (d) setDate(d.format('YYYY-MM-DD')); }}
              allowClear={false}
            />
          </Col>
        </Row>

        {/* KPI 卡片 */}
        <Row gutter={[16, 16]}>
          <Col xs={24} sm={12} lg={6}>
            <Card>
              <Statistic
                title="昨日用电"
                value={data?.summary.total_energy_kwh ?? 0}
                precision={2}
                suffix="kWh"
                prefix={<ThunderboltOutlined style={{ color: '#faad14' }} />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Card>
              <Statistic
                title="昨日电费"
                value={data?.summary.total_cost_yuan ?? 0}
                precision={2}
                suffix="元"
                prefix={<DollarOutlined style={{ color: '#52c41a' }} />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Card>
              <Statistic
                title="最大需量"
                value={data?.summary.peak_demand_kw ?? 0}
                precision={2}
                suffix="kW"
                prefix={<RiseOutlined style={{ color: '#ff4d4f' }} />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Card>
              <Statistic
                title="平均负载率"
                value={data?.summary.load_factor_pct ?? 0}
                precision={2}
                suffix="%"
                prefix={<DashboardOutlined style={{ color: '#1677ff' }} />}
              />
            </Card>
          </Col>
        </Row>

        {/* 分时用电分布图 */}
        <Card title="分时用电分布" style={{ marginTop: 16 }} bodyStyle={{ padding: '12px' }}>
          {data?.period_breakdown?.length ? (
            <ReactECharts option={periodOption} style={{ height: 360 }} notMerge opts={{ renderer: 'canvas' }} />
          ) : (
            <Empty description="暂无分时数据" style={{ padding: 40 }} />
          )}
        </Card>

        {/* 电表明细表 */}
        <Card title="电表明细" style={{ marginTop: 16 }} bodyStyle={{ padding: '12px' }}>
          <Table
            rowKey="meter_id"
            dataSource={data?.meters || []}
            columns={columns}
            scroll={{ x: 1060 }}
            pagination={{ pageSize: 15, showSizeChanger: true, showTotal: (total: number) => `共 ${total} 台电表` }}
            size="small"
          />
        </Card>
      </div>
    </Spin>
  );
}
