import { describe, expect, it } from 'vitest';
import dashboardSource from '../pages/DashboardPage.tsx?raw';
import accountReportsSource from '../pages/AccountReportsPage.tsx?raw';
import siteReportsSource from '../pages/SiteReportsPage.tsx?raw';

describe('viewer report copy', () => {
  it('does not expose revenue adjustment language on viewer-facing report pages', () => {
    const source = [
      dashboardSource,
      accountReportsSource,
      siteReportsSource,
    ].join('\n');

    expect(source).not.toContain('Share Revenue');
    expect(source).not.toContain('share revenue');
    expect(source).not.toContain('ratio-adjusted');
    expect(source).not.toContain('Permission-adjusted');
    expect(source).not.toContain('Revenue View');
    expect(source).not.toContain('Current User');
  });
});
