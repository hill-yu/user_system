import { createBrowserRouter, type RouteObject } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { RequireAuth } from "./components/layout/RequireAuth";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { UsersPage } from "./pages/UsersPage";
import { PermissionsPage } from "./pages/PermissionsPage";
import { SyncJobsPage } from "./pages/SyncJobsPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { AccountReportsPage } from "./pages/AccountReportsPage";
import { SiteReportsPage } from "./pages/SiteReportsPage";
import { OAuthAppsPage } from "./pages/OAuthAppsPage";
import { ChangePasswordPage } from "./pages/ChangePasswordPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";

const basename = import.meta.env.PROD ? "/user-system" : undefined;

const routes: RouteObject[] = [
  { path: "/login", element: <LoginPage /> },
  { path: "/forgot-password", element: <ForgotPasswordPage /> },
  {
    path: "/",
    element: (
      <RequireAuth>
        <AppShell />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "users", element: <UsersPage /> },
      { path: "permissions", element: <PermissionsPage /> },
      { path: "sync", element: <SyncJobsPage /> },
      { path: "oauth", element: <OAuthAppsPage /> },
      { path: "audit", element: <AuditLogsPage /> },
      { path: "change-password", element: <ChangePasswordPage /> },
      { path: "reports/account", element: <AccountReportsPage /> },
      { path: "reports/site", element: <SiteReportsPage /> },
    ],
  },
];

export const router = createBrowserRouter(routes, basename ? { basename } : undefined);
