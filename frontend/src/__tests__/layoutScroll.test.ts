import { describe, expect, it } from "vitest";
import appShellSource from "../components/layout/AppShell.tsx?raw";

describe("layout scrolling", () => {
  it("keeps scrolling inside the shell panels instead of the full document", () => {
    expect(appShellSource).toContain('overflow: "hidden"');
    expect(appShellSource).toContain('overflowY: "auto"');
    expect(appShellSource).toContain('height: "100vh"');
    expect(appShellSource).toContain("minHeight: 0");
  });
});
