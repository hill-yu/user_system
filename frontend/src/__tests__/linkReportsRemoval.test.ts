import { describe, expect, it } from "vitest";
import appShellSource from "../components/layout/AppShell.tsx?raw";
import routerSource from "../router.tsx?raw";
import apiSource from "../lib/api.ts?raw";

describe("link reports removal", () => {
  it("removes the link reports navigation entry for every user", () => {
    expect(appShellSource).not.toContain("Link Reports");
    expect(appShellSource).not.toContain('to="/reports/link"');
  });

  it("removes the link reports route", () => {
    expect(routerSource).not.toContain("LinkReportsPage");
    expect(routerSource).not.toContain('path: "reports/link"');
  });

  it("removes the frontend link reports api helper", () => {
    expect(apiSource).not.toContain("LinkDailyReportListResponse");
    expect(apiSource).not.toContain("listLinkDailyReports");
    expect(apiSource).not.toContain("/api/v1/reports/link-daily");
  });
});
