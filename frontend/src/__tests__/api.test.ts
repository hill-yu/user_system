import { describe, expect, it, vi } from 'vitest';
import { api } from '../lib/api';

describe('api client', () => {
  it('builds correct URL for account daily reports', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ items: [] }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.listAccountDailyReports('2026-05-01', '2026-05-02');
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/reports/account-daily?start_date=2026-05-01&end_date=2026-05-02'),
      expect.anything(),
    );

    vi.unstubAllGlobals();
  });

  it('builds permission-filtered dimension report URLs', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ items: [], dimension_data_available: true, available_from: '2026-08-02' }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.listAccountDailyDimensions('2026-08-02', '2026-08-03', 7, 'US', 'slot-1');
    await api.listSiteDailyDimensions('2026-08-02', '2026-08-03', 7, 12, 'US', 'slot-1');

    expect(fetchSpy).toHaveBeenNthCalledWith(
      1,
      expect.stringContaining('/api/v1/reports/account-daily-dimensions?start_date=2026-08-02&end_date=2026-08-03&account_id=7&ad_country_code=US&ad_slot_id=slot-1'),
      expect.anything(),
    );
    expect(fetchSpy).toHaveBeenNthCalledWith(
      2,
      expect.stringContaining('/api/v1/reports/site-daily-dimensions?start_date=2026-08-02&end_date=2026-08-03&account_id=7&site_id=12&ad_country_code=US&ad_slot_id=slot-1'),
      expect.anything(),
    );
    vi.unstubAllGlobals();
  });

  it('includes account and display currency filters for account daily reports', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ items: [] }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.listAccountDailyReports('2026-05-01', '2026-05-02', 7, 'HKD', 'Asia/Shanghai');
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining(
        '/api/v1/reports/account-daily?start_date=2026-05-01&end_date=2026-05-02&account_id=7&display_currency=HKD&timezone=Asia%2FShanghai',
      ),
      expect.anything(),
    );

    vi.unstubAllGlobals();
  });

  it('includes account_id and site_id filters in report requests', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ items: [] }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.listAccountDailyReports('2026-05-01', '2026-05-02', 9);
    await api.listSiteDailyReports('2026-05-01', '2026-05-02', 9, 21, 'USD', 'UTC');

    expect(fetchSpy).toHaveBeenNthCalledWith(
      1,
      expect.stringContaining('/api/v1/reports/account-daily?start_date=2026-05-01&end_date=2026-05-02&account_id=9'),
      expect.anything(),
    );
    expect(fetchSpy).toHaveBeenNthCalledWith(
      2,
      expect.stringContaining('/api/v1/reports/site-daily?start_date=2026-05-01&end_date=2026-05-02&account_id=9&site_id=21&display_currency=USD&timezone=UTC'),
      expect.anything(),
    );

    vi.unstubAllGlobals();
  });

  it('builds correct URL for app package daily reports', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ items: [] }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.listAppPackageDailyReports('2026-05-01', '2026-05-02', 3, 'USD', 'UTC');
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining(
        '/api/v1/reports/app-package-daily?start_date=2026-05-01&end_date=2026-05-02&app_package_id=3&display_currency=USD&timezone=UTC',
      ),
      expect.anything(),
    );

    vi.unstubAllGlobals();
  });

  it('throws ApiError on 401 and clears token', async () => {
    vi.stubGlobal('fetch', () =>
      Promise.resolve({
        ok: false,
        status: 401,
        statusText: 'Unauthorized',
        json: () => Promise.resolve({ detail: 'invalid session' }),
      }),
    );
    const removeItemSpy = vi.spyOn(Storage.prototype, 'removeItem');

    await expect(api.getMe()).rejects.toThrow('invalid session');
    expect(removeItemSpy).toHaveBeenCalledWith('user_system_token');

    vi.unstubAllGlobals();
    removeItemSpy.mockRestore();
  });

  it('builds correct URL for overview reports', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () => Promise.resolve({}),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.getOverviewReport('2026-05-01', '2026-05-31');
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/reports/overview?start_date=2026-05-01&end_date=2026-05-31'),
      expect.anything(),
    );

    vi.unstubAllGlobals();
  });

  it('sends patch payload for a single link permission', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          id: 1,
          link_id: 99,
          can_view: true,
          settlement_ratio: '0.8000',
          revenue_share_ratio: '0.4000',
          created_by: 1,
          updated_by: 1,
          created_at: '2026-06-10T00:00:00',
          updated_at: '2026-06-10T00:00:00',
        }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.patchLinkPermission(7, 99, {
      can_view: true,
      settlement_ratio: '0.8000',
      revenue_share_ratio: '0.4000',
    });

    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/users/7/link-permissions/99'),
      expect.objectContaining({
        method: 'PATCH',
        body: JSON.stringify({
          can_view: true,
          settlement_ratio: '0.8000',
          revenue_share_ratio: '0.4000',
        }),
      }),
    );

    vi.unstubAllGlobals();
  });

  it('sends patch payload for a single site permission', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          account_permissions: [],
          node_permissions: [],
          site_permissions: [12],
          site_permission_rows: [
            {
              id: 1,
              site_id: 12,
              can_view: true,
              settlement_ratio: '0.8000',
              revenue_share_ratio: '0.4000',
            },
          ],
          link_permissions: [],
        }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.patchSitePermission(7, 12, {
      can_view: true,
      settlement_ratio: '0.8000',
      revenue_share_ratio: '0.4000',
    });

    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/users/7/site-permissions/12'),
      expect.objectContaining({
        method: 'PATCH',
        body: JSON.stringify({
          can_view: true,
          settlement_ratio: '0.8000',
          revenue_share_ratio: '0.4000',
        }),
      }),
    );

    vi.unstubAllGlobals();
  });

  it('requests resources from the resource listing endpoint', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          accounts: [],
          nodes: [],
          sites: [],
          links: [],
        }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.listResources();
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/resources'),
      expect.anything(),
    );

    vi.unstubAllGlobals();
  });

  it('sends node_ids in sync payload when provided', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          id: 1,
          triggered_by_user_id: 1,
          sync_type: 'single_day',
          start_date: '2026-05-14',
          end_date: '2026-05-14',
          status: 'success',
          error_message: null,
          started_at: null,
          finished_at: null,
          created_at: '2026-05-14T00:00:00',
        }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.runSync({
      sync_mode: 'single_day',
      start_date: '2026-05-14',
      end_date: '2026-05-14',
      sync_resources: true,
      sync_reports: true,
      node_ids: [3, 8],
    });

    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/sync/run'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({
          sync_mode: 'single_day',
          start_date: '2026-05-14',
          end_date: '2026-05-14',
          sync_resources: true,
          sync_reports: true,
          node_ids: [3, 8],
        }),
      }),
    );

    vi.unstubAllGlobals();
  });

  it('sends patch payload for account currency updates', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          id: 3,
          external_account_key: 'acc-3',
          account_name: 'Account 3',
          network_code: 'net',
          status: 'active',
          currency: 'CNY',
          created_at: '2026-06-12T00:00:00',
          updated_at: '2026-06-12T00:00:00',
        }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    await api.updateAccountCurrency(3, { currency: 'CNY' });
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/resources/accounts/3/currency'),
      expect.objectContaining({
        method: 'PATCH',
        body: JSON.stringify({ currency: 'CNY' }),
      }),
    );

    vi.unstubAllGlobals();
  });

  it('previews and confirms manual imports through the import endpoints', async () => {
    const fetchSpy = vi.fn().mockResolvedValue({ ok: true, status: 200, json: () => Promise.resolve({ id: 8, status: 'preview' }) });
    vi.stubGlobal('fetch', fetchSpy);
    const payload = { source_type: 'manual' as const, source_key: 'manual-ui', rows: [], mappings: {} };

    await api.previewImport(payload);
    await api.confirmImport(8);
    expect(fetchSpy).toHaveBeenNthCalledWith(1, expect.stringContaining('/api/v1/imports/preview'), expect.objectContaining({ method: 'POST' }));
    expect(fetchSpy).toHaveBeenNthCalledWith(2, expect.stringContaining('/api/v1/imports/8/confirm'), expect.objectContaining({ method: 'POST' }));
    vi.unstubAllGlobals();
  });

  it('uses the user-system api prefix on non-localhost production paths', async () => {
    vi.resetModules();
    vi.stubGlobal('window', {
      ...window,
      location: {
        ...window.location,
        hostname: 'alldata.xin',
        origin: 'https://alldata.xin',
        pathname: '/user-system/login',
      },
    });

    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          id: 1,
          username: 'root',
          role: 'super_user',
          status: 'active',
          parent_user_id: null,
          access_token: 'token',
        }),
    });
    vi.stubGlobal('fetch', fetchSpy);

    const { api: reloadedApi } = await import('../lib/api');
    await reloadedApi.login({ username: 'root', password: 'secret' });

    expect(fetchSpy).toHaveBeenCalledWith(
      'https://alldata.xin/user-system/api/v1/auth/login',
      expect.anything(),
    );

    vi.unstubAllGlobals();
  });
});
