import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";

export function AppShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const isSuperUser = user?.role === "super_user";
  const isAdmin = user?.role === "admin";

  return (
    <div className="app-shell" style={{ height: "100vh", overflow: "hidden" }}>
      <aside className="app-sidebar" style={{ minHeight: 0, overflowY: "auto" }}>
        <div className="brand-block">
          <p className="brand-kicker">ADX User System</p>
          <h1>Agent Console</h1>
          <p>
            {user?.username}
            <span className="role-tag">{user?.role}</span>
          </p>
        </div>
        <nav className="app-nav">
          <NavLink to="/" end className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Dashboard
          </NavLink>
          {isSuperUser && (
            <NavLink to="/users" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
              Users
            </NavLink>
          )}
          {(isSuperUser || isAdmin) && (
            <NavLink to="/imports" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>Manual Imports</NavLink>
          )}
          {isAdmin && (
            <NavLink to="/users" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
              Users
            </NavLink>
          )}
          {(isSuperUser || isAdmin) && (
            <NavLink to="/permissions" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
              Permissions
            </NavLink>
          )}
          {isSuperUser && (
            <NavLink to="/app-packages" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
              App Packages
            </NavLink>
          )}
          {isSuperUser && (
            <NavLink to="/sync" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
              Sync Jobs
            </NavLink>
          )}
          {(isSuperUser || isAdmin) && (
            <NavLink to="/audit" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
              Audit Logs
            </NavLink>
          )}
          <NavLink to="/change-password" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Change Password
          </NavLink>
          <NavLink to="/reports/account" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Account Reports
          </NavLink>
          <NavLink to="/reports/app-package" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            App Package Reports
          </NavLink>
          <NavLink to="/reports/site" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Site Reports
          </NavLink>
          <NavLink to="/reports/dimensions" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Dimension Reports
          </NavLink>
        </nav>
        <div className="sidebar-footer">
          <button className="link-button" onClick={() => void handleLogout()} style={{ width: "100%" }}>
            Logout
          </button>
        </div>
      </aside>
      <main className="app-main" style={{ height: "100vh", minHeight: 0, overflowY: "auto" }}>
        <Outlet />
      </main>
    </div>
  );
}
