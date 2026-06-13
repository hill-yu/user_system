import permissionsPageSource from "../pages/PermissionsPage.tsx?raw";
import { describe, expect, it } from "vitest";

describe("permissions copy", () => {
  it("explains what the site ratio fields mean", () => {
    expect(permissionsPageSource).toContain("Settlement Ratio");
    expect(permissionsPageSource).toContain("Revenue Share Ratio");
    expect(permissionsPageSource).toContain("Visible Sites");
    expect(permissionsPageSource).toContain("Search Sites");
    expect(permissionsPageSource).toContain("Site Permissions");
    expect(permissionsPageSource).toContain("multiplies synced revenue");
    expect(permissionsPageSource).toContain("multiplies the post-settlement revenue");
  });
});
