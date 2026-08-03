import { useEffect, useState } from "react";
import { useAuth } from "../contexts/AuthContext";
import { api } from "../lib/api";
import type { ImportBatch, ImportPreviewResponse, ImportSiteRowInput, ManagedSiteResource } from "../types/api";

function parseRows(value: unknown): ImportSiteRowInput[] {
  if (!Array.isArray(value)) throw new Error("JSON 顶层必须是报表行数组。");
  return value as ImportSiteRowInput[];
}

export function ImportsPage() {
  const { user } = useAuth();
  const [sites, setSites] = useState<ManagedSiteResource[]>([]);
  const [rows, setRows] = useState<ImportSiteRowInput[]>([]);
  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null);
  const [history, setHistory] = useState<ImportBatch[]>([]);
  const [sourceKey, setSourceKey] = useState("manual-upload");
  const [mappings, setMappings] = useState<Record<string, number>>({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const loadHistory = async () => setHistory((await api.listImportHistory()).items);
  useEffect(() => { void api.listResources().then((result) => setSites(result.sites)); void loadHistory(); }, []);

  if (user?.role === "viewer") return <div className="page-stack"><p className="login-error">无手动导入权限。</p></div>;

  const onFile = async (file: File | undefined) => {
    if (!file) return;
    try {
      const imported = parseRows(JSON.parse(await file.text()));
      setRows(imported); setPreview(null); setMessage(`已读取 ${imported.length} 行，配置映射后可预览。`);
    } catch (error) { setMessage(error instanceof Error ? error.message : "文件解析失败。"); }
  };
  const previewImport = async () => {
    setBusy(true); setMessage("");
    try { setPreview(await api.previewImport({ source_type: "manual", source_key: sourceKey, rows, mappings })); await loadHistory(); }
    catch (error) { setMessage(error instanceof Error ? error.message : "预览失败。"); }
    finally { setBusy(false); }
  };
  const confirm = async () => { if (!preview) return; setBusy(true); try { await api.confirmImport(preview.batch.id); setMessage("批次已确认并生效。"); setPreview(null); await loadHistory(); } catch (error) { setMessage(error instanceof Error ? error.message : "确认失败。"); } finally { setBusy(false); } };
  const revert = async (id: number) => { setBusy(true); try { await api.revertImport(id); setMessage("批次已撤销。"); await loadHistory(); } catch (error) { setMessage(error instanceof Error ? error.message : "撤销失败。"); } finally { setBusy(false); } };

  return <div className="page-stack">
    <div className="page-header"><div><h2>手动导入数据</h2><p>上传结构化 JSON 日报，映射到已有站点后先预览，再确认生效。</p></div></div>
    <div className="section-card"><div className="section-card-body"><div className="form-grid">
      <div className="field"><label className="field-label">来源标识</label><input className="field-control" value={sourceKey} onChange={(e) => setSourceKey(e.target.value)} /></div>
      <div className="field"><label className="field-label">JSON 报表文件</label><input className="field-control" type="file" accept="application/json,.json" onChange={(e) => void onFile(e.target.files?.[0])} /></div>
      {rows.map((row, index) => <div className="inline-fields" key={`${row.external_site_key}-${index}`}><span>{row.external_site_key} / {row.report_date}</span><select className="field-control" value={mappings[row.external_site_key] ?? ""} onChange={(e) => setMappings((current) => ({ ...current, [row.external_site_key]: Number(e.target.value) }))}><option value="">选择现有站点</option>{sites.map((site) => <option key={site.id} value={site.id}>{site.site_name}</option>)}</select></div>)}
      <button className="primary-button" disabled={busy || rows.length === 0} onClick={() => void previewImport()}>预览导入</button>
      {message && <p className="login-error">{message}</p>}
    </div></div></div>
    {preview && <div className="section-card"><div className="section-card-body"><p>批次 #{preview.batch.id}：{preview.rows.length} 行，确认后才进入报表。</p><button className="primary-button" disabled={busy || preview.rows.some((row) => row.mapping_status !== "mapped")} onClick={() => void confirm()}>确认导入</button></div></div>}
    <div className="table-card"><table className="data-table"><thead><tr><th>批次</th><th>来源</th><th>状态</th><th>创建时间</th><th>操作</th></tr></thead><tbody>{history.map((batch) => <tr key={batch.id}><td>{batch.id}</td><td>{batch.source_key}</td><td>{batch.status}</td><td>{batch.created_at}</td><td>{user?.role === "super_user" && batch.status === "confirmed" && <button className="secondary-button" disabled={busy} onClick={() => void revert(batch.id)}>撤销</button>}</td></tr>)}</tbody></table></div>
  </div>;
}
