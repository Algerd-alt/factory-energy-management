import { useState, useEffect, useCallback, useRef } from 'react';
import { Row, Col, Card, Statistic, Spin, Empty, Typography, Segmented, Alert, List } from 'antd';
import {
  ThunderboltOutlined, DashboardOutlined, CalendarOutlined,
  CheckCircleOutlined, WarningOutlined,
} from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import type { EChartsOption } from 'echarts';
import {
  getDashboardSummary, getPeakShiftAdvice, getDemandAlert, getIdleCheck,
  type DashboardSummary, type DemandAlertData, type PeakShiftSuggestion, type IdlePoint,
} from '../../api/dashboard';

const { Title } = Typography;

export default function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [trendRange, setTrendRange] = useState<string>('1h');
  const [demandAlert, setDemandAlert] = useState<DemandAlertData | null>(null);
  const [peakShift, setPeakShift] = useState<PeakShiftSuggestion[]>([]);
  const [idlePoints, setIdlePoints] = useState<IdlePoint[]>([]);
  const firstLoad = useRef(true);

  const loadData = useCallback(async (showLoading: boolean) => {
    if (showLoading) setLoading(true);
    try {
      const res = await getDashboardSummary(trendRange);
      if (res.code === 0) setData(res.data);
    } catch { /* ignore */ }
    finally { if (showLoading) setLoading(false); }
  }, [trendRange]);

  const loadExtras = useCallback(async () => {
    try {
      const [dRes, pRes, iRes] = await Promise.all([
        getDemandAlert(), getPeakShiftAdvice(), getIdleCheck(),
      ]);
      if (dRes.code === 0) setDemandAlert(dRes.data);
      if (pRes.code === 0) setPeakShift(pRes.data.suggestions || []);
      if (iRes.code === 0) setIdlePoints(iRes.data.idle_points || []);
    } catch { /* ignore */ }
  }, []);

  // 首次加载 + 10 秒静默刷新（不显示 loading 遮罩）
  useEffect(() => {
    loadData(firstLoad.current);
    loadExtras();
    if (firstLoad.current) firstLoad.current = false;
    const timer = setInterval(() => { loadData(false); loadExtras(); }, 10000);
    return () => clearInterval(timer);
  }, [loadData, loadExtras]);

  // 功率趋势图配置
  const trendOption: EChartsOption = (() => {
    if (!data?.power_trend?.length) return {};
    return {
      tooltip: {
        trigger: 'axis',
        valueFormatter: (v: unknown) => `${(v as number).toFixed(2)} kW`,
      },
      grid: { left: 50, right: 20, top: 16, bottom: 30 },
      xAxis: {
        type: 'category',
        data: data.power_trend.map((p) => {
          const t = p.time;
          if (trendRange === '1h') return t.slice(11, 16);
          if (trendRange === '1d') return t.slice(11, 16);
          return t.slice(5, 16).replace('T', ' ');
        }),
        axisLabel: { fontSize: 10, rotate: trendRange === '1w' || trendRange === '1m' ? 45 : 30 },
      },
      yAxis: {
        type: 'value',
        name: 'kW',
        scale: true,
        nameTextStyle: { fontSize: 11 },
      },
      series: [{
        name: '功率',
        type: 'line',
        data: data.power_trend.map((p) => p.value),
        smooth: true,
        symbol: 'none',
        lineStyle: { color: '#1677ff', width: 2 },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(22,119,255,0.3)' },
              { offset: 1, color: 'rgba(22,119,255,0.02)' },
            ],
          },
        },
      }],
      dataZoom: [{ type: 'inside', start: 0, end: 100 }],
    };
  })();

  // 车间排行图配置
  const rankingOption: EChartsOption = (() => {
    if (!data?.workshop_ranking?.length) return {};
    const sorted = [...data.workshop_ranking].sort((a, b) => b.energy - a.energy);
    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        valueFormatter: (v: unknown) => `${(v as number).toFixed(2)} kWh`,
      },
      grid: { left: 80, right: 30, top: 10, bottom: 30 },
      xAxis: {
        type: 'value',
        name: 'kWh',
        nameTextStyle: { fontSize: 11 },
      },
      yAxis: {
        type: 'category',
        data: sorted.map((r) => r.workshop),
        axisLabel: { fontSize: 11 },
      },
      series: [{
        name: '能耗',
        type: 'bar',
        data: sorted.map((r) => ({
          value: r.energy,
          itemStyle: {
            color: {
              type: 'linear',
              x: 0, y: 0, x2: 1, y2: 0,
              colorStops: [
                { offset: 0, color: '#1677ff' },
                { offset: 1, color: '#52c41a' },
              ],
            },
          },
        })),
        barMaxWidth: 32,
      }],
    };
  })();

  if (!data && !loading) {
    return (
      <div style={{ padding: 24, background: '#fff', height: '100%' }}>
        <Empty description="暂无看板数据" style={{ marginTop: 120 }} />
      </div>
    );
  }

  return (
    <Spin spinning={loading}>
      <div style={{ padding: 16, background: '#f5f5f5', height: '100%', overflow: 'auto' }}>
        <Title level={5} style={{ margin: '0 0 16px 0' }}>数据大屏</Title>

        {/* KPI 卡片 */}
        <Row gutter={[16, 16]}>
          <Col xs={24} sm={12} lg={6}>
            <Card>
              <Statistic
                title="实时总功率"
                value={data?.total_power ?? 0}
                precision={2}
                suffix="kW"
                prefix={<ThunderboltOutlined style={{ color: '#faad14' }} />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Card>
              <Statistic
                title="今日总能耗"
                value={data?.today_energy ?? 0}
                precision={2}
                suffix="kWh"
                prefix={<DashboardOutlined style={{ color: '#1677ff' }} />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Card>
              <Statistic
                title="本月总能耗"
                value={data?.month_energy ?? 0}
                precision={2}
                suffix="kWh"
                prefix={<CalendarOutlined style={{ color: '#52c41a' }} />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Card>
              <Statistic
                title="在线 / 离线"
                value={`${data?.online_meters ?? 0} / ${data?.offline_meters ?? 0}`}
                suffix="台"
                prefix={<CheckCircleOutlined style={{ color: '#13c2c2' }} />}
              />
            </Card>
          </Col>
        </Row>

        {/* 需量预警 */}
        {demandAlert && (demandAlert.level === 'warning' || demandAlert.level === 'danger') && (
          <Alert
            style={{ marginTop: 16 }}
            message={`需量预警：当前最大需量 ${demandAlert.current_peak} kW，占合同需量 ${demandAlert.usage_pct}%`}
            type={demandAlert.level === 'danger' ? 'error' : 'warning'}
            showIcon
            icon={<WarningOutlined />}
          />
        )}

        {/* 图表区域 */}
        <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
          <Col xs={24} lg={12}>
            <Card
              title={
                <span>
                  功率趋势
                  <span style={{ marginLeft: 12, fontSize: 12, color: '#999', fontWeight: 400 }}>
                    本月峰值: <strong style={{ color: '#ff4d4f' }}>{data?.peak_power ?? '-'} kW</strong>
                  </span>
                </span>
              }
              extra={
                <Segmented
                  size="small"
                  value={trendRange}
                  onChange={(v) => setTrendRange(v as string)}
                  options={[
                    { value: '1h', label: '1小时' },
                    { value: '1d', label: '1天' },
                    { value: '1w', label: '1周' },
                    { value: '1m', label: '1月' },
                  ]}
                />
              }
              bodyStyle={{ padding: '12px' }}
            >
              {data?.power_trend?.length ? (
                <ReactECharts option={trendOption} style={{ height: 340 }} notMerge opts={{ renderer: 'canvas' }} />
              ) : (
                <Empty description="暂无趋势数据" style={{ padding: 60 }} />
              )}
            </Card>
          </Col>
          <Col xs={24} lg={12}>
            <Card title="车间能耗排行（今日）" bodyStyle={{ padding: '12px' }}>
              {data?.workshop_ranking?.length ? (
                <ReactECharts option={rankingOption} style={{ height: 340 }} notMerge opts={{ renderer: 'canvas' }} />
              ) : (
                <Empty description="暂无排行数据" style={{ padding: 60 }} />
              )}
            </Card>
          </Col>
        </Row>

        {/* 错峰建议 + 空载检测 */}
        <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
          <Col xs={24} lg={12}>
            <Card title="错峰用电建议" bodyStyle={{ padding: '12px' }}>
              {peakShift.length > 0 ? (
                <List
                  size="small"
                  dataSource={peakShift}
                  renderItem={(s: PeakShiftSuggestion) => (
                    <List.Item>
                      <span>
                        将 <strong>{s.shiftable_kw} kW</strong> 从
                        「{s.from_period}」({s.from_price} 元) 移至
                        「{s.to_period}」({s.to_price} 元)
                        —— 日省 <strong style={{ color: '#52c41a' }}>{s.daily_savings} 元</strong>
                      </span>
                    </List.Item>
                  )}
                />
              ) : (
                <Empty description="暂无错峰建议" style={{ padding: 20 }} />
              )}
            </Card>
          </Col>
          <Col xs={24} lg={12}>
            <Card title="空载检测" bodyStyle={{ padding: '12px' }}>
              {idlePoints.length > 0 ? (
                <List
                  size="small"
                  dataSource={idlePoints}
                  renderItem={(item: IdlePoint) => (
                    <List.Item>
                      <span>
                        「{item.point_name}」平均 {item.avg_power} kW，
                        持续 {item.duration_minutes} 分钟，
                        浪费约 <strong style={{ color: '#ff4d4f' }}>{item.wasted_kwh} kWh</strong>
                      </span>
                    </List.Item>
                  )}
                />
              ) : (
                <Empty description="暂无空载告警" style={{ padding: 20 }} />
              )}
            </Card>
          </Col>
        </Row>
      </div>
    </Spin>
  );
}
