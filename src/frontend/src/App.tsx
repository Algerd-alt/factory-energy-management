import { useState, useEffect } from 'react';
import { ConfigProvider, Layout, Menu, Button, theme } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import {
  ApartmentOutlined, DashboardOutlined, LineChartOutlined,
  LogoutOutlined, ThunderboltOutlined, DollarOutlined,
  UserOutlined, ReadOutlined,
} from '@ant-design/icons';
import LoginPage from './pages/Login';
import HierarchyPage from './pages/Hierarchy';
import PointsPage from './pages/Points';
import HistoryPage from './pages/History';
import DashboardPage from './pages/Dashboard';
import TariffPage from './pages/Tariff';
import UsersPage from './pages/Users';
import MeterReadingPage from './pages/MeterReading';
import { getCurrentUser } from './api/auth';

const { Header, Content: LayoutContent } = Layout;

const ROLE_MENUS: Record<string, string[]> = {
  super_admin: ['dashboard','hierarchy','points','history','tariff','users','meter-reading'],
  energy_admin: ['dashboard','hierarchy','points','history','tariff','meter-reading'],
  workshop_director: ['dashboard','history','meter-reading'],
  visitor: ['dashboard'],
};

const ALL_MENU_ITEMS = [
  { key: 'dashboard', icon: <DashboardOutlined />, label: '数据大屏' },
  { key: 'hierarchy', icon: <ApartmentOutlined />, label: '组织架构' },
  { key: 'points', icon: <ThunderboltOutlined />, label: '点位管理' },
  { key: 'history', icon: <LineChartOutlined />, label: '历史曲线' },
  { key: 'meter-reading', icon: <ReadOutlined />, label: '抄表记录' },
  { key: 'tariff', icon: <DollarOutlined />, label: '分时电价' },
  { key: 'users', icon: <UserOutlined />, label: '账号管理' },
];

export default function App() {
  const [token, setToken] = useState<string>(localStorage.getItem('token') || '');
  const [userRole, setUserRole] = useState<string>('visitor');
  const [page, setPage] = useState<'hierarchy' | 'points' | 'history' | 'dashboard' | 'tariff' | 'users' | 'meter-reading'>('dashboard');

  const handleLogin = async (newToken: string) => {
    localStorage.setItem('token', newToken);
    setToken(newToken);
    try {
      const res = await getCurrentUser();
      if (res.code === 0 && res.data?.role) {
        setUserRole(res.data.role);
        const allowed = ROLE_MENUS[res.data.role] || ['dashboard'];
        setPage(allowed[0] as any);
      }
    } catch { /* ignore */ }
  };

  useEffect(() => {
    if (token) {
      getCurrentUser().then(res => {
        if (res.code === 0 && res.data?.role) setUserRole(res.data.role);
      }).catch(() => {});
    }
  }, []);

  const handleLogout = () => {
    localStorage.removeItem('token');
    setToken('');
    setUserRole('visitor');
  };

  if (!token) {
    return <LoginPage onLogin={handleLogin} />;
  }

  return (
    <ConfigProvider locale={zhCN}>
      <Layout style={{ height: '100vh' }}>
        <Header style={{ display: 'flex', alignItems: 'center', padding: '0 24px' }}>
          <h2 style={{ color: '#fff', margin: 0, marginRight: 40, whiteSpace: 'nowrap' }}>
            工厂能源管理系统
          </h2>
          <Menu
            theme="dark"
            mode="horizontal"
            selectedKeys={[page]}
            items={ALL_MENU_ITEMS.filter(m => (ROLE_MENUS[userRole] || []).includes(m.key))}
            onClick={({ key }) => setPage(key as typeof page)}
            style={{ flex: 1, minWidth: 0 }}
          />
          <Button type="text" icon={<LogoutOutlined />} onClick={handleLogout} style={{ color: '#fff' }}>
            退出
          </Button>
        </Header>
        <LayoutContent style={{ overflow: 'auto' }}>
          {page === 'dashboard' && <DashboardPage />}
          {page === 'hierarchy' && <HierarchyPage userRole={userRole} />}
          {page === 'points' && <PointsPage userRole={userRole} />}
          {page === 'history' && <HistoryPage />}
          {page === 'tariff' && <TariffPage userRole={userRole} />}
          {page === 'users' && <UsersPage />}
          {page === 'meter-reading' && <MeterReadingPage />}
        </LayoutContent>
      </Layout>
    </ConfigProvider>
  );
}
