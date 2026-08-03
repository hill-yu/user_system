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
import { AppPackageReportsPage } from "./pages/AppPackageReportsPage";
import { AppPackagesPage } from "./pages/AppPackagesPage";
import { SiteReportsPage } from "./pages/SiteReportsPage";
import { ChangePasswordPage } from "./pages/ChangePasswordPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { ImportsPage } from "./pages/ImportsPage";
import { DimensionReportsPage } from "./pages/DimensionReportsPage";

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
      { path: "app-packages", element: <AppPackagesPage /> },
      { path: "sync", element: <SyncJobsPage /> },
      { path: "imports", element: <ImportsPage /> },
      { path: "audit", element: <AuditLogsPage /> },
      { path: "change-password", element: <ChangePasswordPage /> },
      { path: "reports/account", element: <AccountReportsPage /> },
      { path: "reports/app-package", element: <AppPackageReportsPage /> },
      { path: "reports/site", element: <SiteReportsPage /> },
      { path: "reports/dimensions", element: <DimensionReportsPage /> },
    ],
  },
];

export const router = createBrowserRouter(routes, basename ? { basename } : undefined);
