import { useEffect, useRef, useState } from 'react';
import {
  ArrowUpRight,
  ChartNoAxesColumnIncreasing,
  ChevronLeft,
  ChevronRight,
  Menu,
  Moon,
  Sun,
  X,
} from 'lucide-react';
import { Link, NavLink, Outlet, useLocation } from 'react-router';
import { useTheme } from '../../hooks/use-theme';
import { navigation } from '../../routes/navigation';
import { apiDocsUrl } from '../../api/client';
import { useAuth } from '../../auth/auth-context';

export function AppLayout() {
  const auth = useAuth();
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState('');
  async function signOut() {
    setSigningOut(true);
    setLogoutError('');
    try {
      await auth.logout();
    } catch {
      setLogoutError('Could not sign out. Please try again.');
    } finally {
      setSigningOut(false);
    }
  }
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const mobileMenu = useRef<HTMLDialogElement>(null);
  const { theme, toggleTheme } = useTheme();
  const { pathname } = useLocation();
  const page = navigation.find((item) => item.path === pathname);

  useEffect(() => {
    if (mobileOpen) mobileMenu.current?.showModal();
    else mobileMenu.current?.close();
  }, [mobileOpen]);

  useEffect(() => {
    document.title = `${page?.title ?? 'Page not found'} · OpsIQ`;
  }, [page]);

  const sidebar = (mobile = false) => (
    <>
      <Link
        className="brand"
        to="/dashboard"
        aria-label="OpsIQ home"
        onClick={() => setMobileOpen(false)}
      >
        <span className="brand-mark">
          <ChartNoAxesColumnIncreasing size={24} />
        </span>
        <span className="sidebar-label">
          Ops<span className="brand-iq">IQ</span>
          <small>OPERATIONS, CONNECTED.</small>
        </span>
      </Link>
      <div className="workspace-card sidebar-label">
        <span className="workspace-avatar">N</span>
        <div>
          <strong>Northstar</strong>
          <span>Technology Services</span>
        </div>
        <span className="workspace-dot" />
      </div>
      <nav aria-label={mobile ? 'Mobile navigation' : 'Main navigation'}>
        {['Workspace', 'Intelligence', 'Manage'].map((group) => (
          <div className="nav-group" key={group}>
            <p className="nav-label sidebar-label">{group}</p>
            {navigation
              .filter((item) => item.group === group)
              .map(({ path, title, icon: Icon }) => (
                <NavLink
                  key={path}
                  to={path}
                  title={title}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                >
                  <Icon size={19} />
                  <span className="sidebar-label">{title}</span>
                </NavLink>
              ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <div className="foundation-note sidebar-label">
          <span className="tiny-dot" />
          Foundation release<span>v0.1</span>
        </div>
        {!mobile && (
          <button
            className="collapse-button"
            onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={!collapsed}
          >
            {collapsed ? (
              <ChevronRight size={18} />
            ) : (
              <>
                <ChevronLeft size={18} />
                <span className="sidebar-label">Collapse sidebar</span>
              </>
            )}
          </button>
        )}
      </div>
    </>
  );

  return (
    <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      <aside className="sidebar desktop-sidebar">{sidebar()}</aside>
      <dialog
        ref={mobileMenu}
        className="mobile-sidebar sidebar"
        onCancel={() => setMobileOpen(false)}
        onClose={() => setMobileOpen(false)}
        aria-label="Workspace navigation"
      >
        <button
          className="mobile-close icon-button"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        >
          <X size={20} />
        </button>
        {sidebar(true)}
      </dialog>
      <div className="main-shell">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="icon-button mobile-toggle"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={20} />
            </button>
            <span className="workspace-heading">Operations workspace</span>
            <span className="topbar-separator" />
            <span className="environment-badge">Foundation</span>
          </div>
          <div className="topbar-actions">
            <a className="docs-link" href={apiDocsUrl} target="_blank" rel="noreferrer">
              API docs
              <ArrowUpRight size={14} />
            </a>
            <button
              className="icon-button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`}
            >
              {theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}
            </button>
            <div className="current-user">
              <span>{auth.user?.full_name}</span>
              <button
                className="secondary-button"
                disabled={signingOut}
                onClick={() => {
                  void signOut();
                }}
              >
                {signingOut ? 'Signing out…' : 'Sign out'}
              </button>
              {logoutError && <span role="alert">{logoutError}</span>}
            </div>
          </div>
        </header>
        <main id="main-content" tabIndex={-1} className="main-content">
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <Link to="/dashboard">Workspace</Link>
            <ChevronRight size={13} />
            <span aria-current="page">{page?.title ?? 'Page not found'}</span>
          </nav>
          <Outlet />
        </main>
        <footer className="page-footer">
          <span>
            OpsIQ <span className="footer-divider">/</span> Northstar Technology Services
          </span>
          <span>Built for better operations.</span>
        </footer>
      </div>
    </div>
  );
}
