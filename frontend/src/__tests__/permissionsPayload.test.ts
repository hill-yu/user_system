import permissionsPageSource from "../pages/PermissionsPage.tsx?raw";
import { describe, expect, it } from "vitest";

describe("permissions save payload", () => {
  it("only submits site rows for currently selected sites", () => {
    expect(permissionsPageSource).toContain("const selectedSiteIds = new Set(current.site_permissions.filter((siteId) => allowedSiteIds.has(siteId)))");
    expect(permissionsPageSource).toContain(".filter((item) => selectedSiteIds.has(item.site_id))");
  });

  it("submits app package permissions alongside scope selections", () => {
    expect(permissionsPageSource).toContain("app_package_permissions: current.app_package_permissions.map((appPackageId) => ({ app_package_id: appPackageId }))");
    expect(permissionsPageSource).toContain("<h3>App Packages</h3>");
  });

  it("prunes hidden site selections after account or node scope changes", () => {
    expect(permissionsPageSource).toContain("function pruneSiteSelections(");
    expect(permissionsPageSource).toContain("site_permissions: permissions.site_permissions.filter((siteId) => allowedSiteIds.has(siteId))");
    expect(permissionsPageSource).toContain("site_permission_rows: permissions.site_permission_rows.filter((item) => allowedSiteIds.has(item.site_id))");
  });
});
