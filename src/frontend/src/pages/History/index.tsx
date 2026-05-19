import { useState, useEffect, useCallback, useRef } from 'react';
import {
  Select, DatePicker, Row, Col, Spin, Empty, message, Typography, Button,
} from 'antd';
import ReactECharts from 'echarts-for-react';
import type { EChartsOption } from 'echarts';
import { listAllMeters } from '../../api/hierarchy';
import { getPointHistory, listPoints, type Point, type HistoryData } from '../../api/points';
import type { MeterSummary } from '../../api/hierarchy';
import dayjs from 'dayjs';

const { RangePicker } = DatePicker;
const { Title } = Typography;

const AGGREGATION_OPTIONS = [
  { value: 'raw', label: '原始数据' },
  { value: 'hour', label: '按小时聚合' },
  { value: 'day', label: '按天聚合' },
];

/** 快捷时间范围：最近 N 天 */
const QUICK_RANGES: { label: string; days: number }[] = [
  { label: '最近1天', days: 1 },
  { label: '最近1周', days: 7 },
  { label: '最近1月', days: 30 },
];

const LINE_COLORS = [
  '#1677ff', '#52c41a', '#faad14', '#ff4d4f', '#722ed1',
  '#13c2c2', '#eb2f96', '#fa8c16', '#2f54eb', '#a0d911',
];

export default function HistoryPage() {
  const [meters, setMeters] = useState<MeterSummary[]>([]);
  const [points, setPoints] = useState<Point[]>([]);
  const [selectedMeterId, setSelectedMeterId] = useState<number | undefined>();
  const [selectedPointIds, setSelectedPointIds] = useState<number[]>([]);
  const [dateRange, setDateRange] = useState<[string, string] | null>(null);
  const [aggregation, setAggregation] = useState<string>('raw');
  const [loading, setLoading] = useState(false);
  const [historyMap, setHistoryMap] = useState<Map<number, HistoryData>>(new Map());
  const chartRef = useRef<ReactECharts>(null);

  // 加载电表列表
  useEffect(() => {
    listAllMeters().then((res) => {
      if (res.code === 0) setMeters(res.data);
    }).catch(() => {});
  }, []);

  // 电表变更时加载点位
  useEffect(() => {
    if (!selectedMeterId) {
      setPoints([]);
      setSelectedPointIds([]);
      return;
    }
    listPoints(selectedMeterId).then((res) => {
      if (res.code === 0) setPoints(res.data);
    }).catch(() => {});
  }, [selectedMeterId]);

  // 加载历史数据
  const loadHistory = useCallback(async () => {
    if (!selectedPointIds.length) {
      setHistoryMap(new Map());
      return;
    }
    setLoading(true);
    try {
      const params: {
        from?: string;
        to?: string;
        aggregation?: string;
      } = { aggregation };
      if (dateRange) {
        params.from = dateRange[0];
        params.to = dateRange[1];
      }
      const results = await Promise.allSettled(
        selectedPointIds.map((pid) => getPointHistory(pid, params)),
      );
      const map = new Map<number, HistoryData>();
      results.forEach((r, idx) => {
        if (r.status === 'fulfilled' && r.value.code === 0) {
          map.set(selectedPointIds[idx], r.value.data);
        }
      });
      setHistoryMap(map);
    } finally {
      setLoading(false);
    }
  }, [selectedPointIds, dateRange, aggregation]);

  // 参数变更自动加载
  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  // 电表选择
  const handleMeterChange = (v: number) => {
    setSelectedMeterId(v);
    setSelectedPointIds([]);
    setHistoryMap(new Map());
  };

  // 快捷时间范围
  const handleQuickRange = (days: number) => {
    const end = dayjs();
    const start = dayjs().subtract(days, 'day');
    setDateRange([start.toISOString(), end.toISOString()]);
  };

  // RangePicker 用的 dayjs 值
  const pickerValue = dateRange
    ? [dayjs(dateRange[0]), dayjs(dateRange[1])] as [dayjs.Dayjs, dayjs.Dayjs]
    : null;

  // 构建 ECharts 配置
  const chartOption: EChartsOption = (() => {
    const series: EChartsOption['series'] = [];
    let colorIdx = 0;

    selectedPointIds.forEach((pid) => {
      const hd = historyMap.get(pid);
      if (!hd || !hd.values.length) return;

      const point = points.find((p) => p.id === pid);
      const name = point ? `${point.name} (${point.unit || ''})` : `PID ${pid}`;
      const color = LINE_COLORS[colorIdx % LINE_COLORS.length];
      colorIdx++;

      series.push({
        name,
        type: 'line',
        data: hd.values.map((v) => [v.time, v.value]),
        smooth: true,
        symbol: 'none',
        lineStyle: { color, width: 2 },
        itemStyle: { color },
      });
    });

    if (!series.length) return {};

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
      },
      legend: {
        type: 'scroll',
        bottom: 0,
        textStyle: { fontSize: 12 },
      },
      grid: {
        left: 60,
        right: 40,
        top: 20,
        bottom: 40,
      },
      xAxis: {
        type: 'time',
        axisLabel: {
          formatter: (value: unknown) => {
            const d = new Date(value as string);
            if (aggregation === 'day') return `${d.getMonth() + 1}/${d.getDate()}`;
            return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`;
          },
        },
      },
      yAxis: {
        type: 'value',
        name: '数值',
        scale: true,
        nameTextStyle: { fontSize: 12 },
      },
      dataZoom: [
        { type: 'inside', start: 0, end: 100 },
        { type: 'slider', start: 0, end: 100, height: 20, bottom: 30 },
      ],
      series,
    };
  })();

  // 判断是否有数据可展示
  const hasData = Array.from(historyMap.values()).some((hd) => hd.values.length > 0);

  return (
    <div style={{ padding: 16, background: '#fff', height: '100%', display: 'flex', flexDirection: 'column' }}>
      <Title level={5} style={{ margin: '0 0 12px 0' }}>历史曲线</Title>

      {/* 筛选栏 */}
      <Row gutter={[12, 12]} style={{ marginBottom: 16 }}>
        <Col>
          <Select
            placeholder="选择电表"
            showSearch
            allowClear
            style={{ width: 220 }}
            value={selectedMeterId}
            onChange={handleMeterChange}
            filterOption={(input, option) => (option?.label as string || '').includes(input)}
            options={meters.map((m) => ({
              value: m.id,
              label: `${m.name} (${m.code})`,
            }))}
          />
        </Col>
        <Col>
          <Select
            mode="multiple"
            placeholder="选择点位"
            allowClear
            style={{ minWidth: 300, maxWidth: 500 }}
            value={selectedPointIds}
            onChange={setSelectedPointIds}
            disabled={!selectedMeterId}
            maxTagCount={3}
            filterOption={(input, option) => (option?.label as string || '').includes(input)}
            options={points.map((p) => ({
              value: p.id,
              label: `${p.name} (${p.measure_type})`,
            }))}
          />
        </Col>
        <Col>
          {QUICK_RANGES.map((qr) => (
            <Button
              key={qr.label}
              size="small"
              style={{ marginRight: 8 }}
              onClick={() => handleQuickRange(qr.days)}
            >
              {qr.label}
            </Button>
          ))}
        </Col>
        <Col>
          <RangePicker
            showTime={{ format: 'HH:mm' }}
            value={pickerValue}
            onChange={(dates) => {
              if (dates && dates[0] && dates[1]) {
                setDateRange([dates[0].toISOString(), dates[1].toISOString()]);
              } else {
                setDateRange(null);
              }
            }}
          />
        </Col>
        <Col>
          <Select
            style={{ width: 140 }}
            value={aggregation}
            onChange={setAggregation}
            options={AGGREGATION_OPTIONS}
          />
        </Col>
      </Row>

      {/* 图表区域 */}
      <div style={{ flex: 1, minHeight: 0 }}>
        <Spin spinning={loading}>
          {selectedPointIds.length === 0 ? (
            <Empty description="请选择电表和点位后查看历史曲线" style={{ marginTop: 100 }} />
          ) : !hasData ? (
            <Empty description="所选时间段内暂无历史数据" style={{ marginTop: 100 }} />
          ) : (
            <ReactECharts
              ref={chartRef}
              option={chartOption}
              style={{ height: '100%', minHeight: 400 }}
              notMerge
              opts={{ renderer: 'canvas' }}
            />
          )}
        </Spin>
      </div>
    </div>
  );
}
