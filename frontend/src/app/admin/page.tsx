"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Database, ShieldAlert, ShieldCheck, Trash2, Upload } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { apiRequest, ApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";

interface AdminOverview {
  admin_role: string;
  directory_stats: {
    total_professionals: number;
    verified_professionals: number;
    synthetic_demo_professionals: number;
    total_users: number;
  };
  moderation: { pending_removal_requests: number; open_abuse_reports: number };
  ai_monitoring: { total_invocations: number; estimated_tokens: number };
  health: Record<string, unknown>;
  sources: Array<{ id: string; name: string; source_type: string; permitted_use: string }>;
  background_jobs: Array<{ id: string; task_name: string; status: string; error_message: string | null; created_at: string }>;
  recent_audits: Array<{ id: string; action: string; resource_type: string; resource_id: string; created_at: string }>;
}

interface AdminProfRow {
  id: string;
  full_name: string;
  role: string;
  company: string;
  source_label: string;
  is_synthetic: boolean;
  verification_status: string;
  is_active: boolean;
}

interface ModerationData {
  removal_requests: Array<{ id: string; professional_id: string; requester_email: string; reason: string; status: string; created_at: string }>;
  abuse_reports: Array<{ id: string; professional_id: string | null; category: string; description: string; status: string; created_at: string }>;
}

interface ImportResult {
  dry_run: boolean;
  imported_count: number;
  duplicates_skipped: number;
  error_count: number;
  preview: Array<{ full_name: string; role: string; company: string }>;
}

export default function AdminPage() {
  const [tab, setTab] = useState<"overview" | "directory" | "import" | "moderation" | "logs">("overview");
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [profs, setProfs] = useState<AdminProfRow[]>([]);
  const [profSearch, setProfSearch] = useState("");
  const [moderation, setModeration] = useState<ModerationData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [seedMessage, setSeedMessage] = useState<string | null>(null);

  const loadAdmin = useCallback(async () => {
    try {
      const res = await apiRequest<AdminOverview>("/admin/overview");
      setOverview(res);
      setError(null);
      const [dirRes, modRes] = await Promise.all([
        apiRequest<{ items: AdminProfRow[] }>(`/admin/professionals?page_size=25${profSearch ? `&q=${encodeURIComponent(profSearch)}` : ""}`),
        apiRequest<ModerationData>("/admin/moderation").catch(() => null),
      ]);
      setProfs(dirRes.items);
      if (modRes) setModeration(modRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Admin access denied");
    }
  }, [profSearch]);

  useEffect(() => {
    loadAdmin();
  }, [loadAdmin]);

  async function runCsvImport(dryRun: boolean) {
    if (!csvFile) return;
    const form = new FormData();
    form.append("file", csvFile);
    const res = await apiRequest<ImportResult>(`/admin/professionals/import?dry_run=${dryRun}`, {
      method: "POST",
      body: form,
    });
    setImportResult(res);
    if (!dryRun) await loadAdmin();
  }

  async function updateProfStatus(id: string, verification_status: string) {
    await apiRequest(`/admin/professionals/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ verification_status }),
    });
    await loadAdmin();
  }

  async function deleteProf(id: string) {
    await apiRequest(`/admin/professionals/${id}`, { method: "DELETE" });
    await loadAdmin();
  }

  async function resolveRemoval(id: string, status: string) {
    await apiRequest(`/admin/removal-requests/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    await loadAdmin();
  }

  async function resolveAbuse(id: string, status: string) {
    await apiRequest(`/admin/abuse-reports/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    await loadAdmin();
  }

  async function seedMoreDemo(targetCount: number) {
    const res = await apiRequest<{ created: number; total_professionals: number }>(
      `/admin/professionals/seed-demo?target_count=${targetCount}`,
      { method: "POST" }
    );
    setSeedMessage(`Seeded ${res.created} synthetic records (total: ${res.total_professionals}).`);
    await loadAdmin();
  }

  return (
    <AppShell title="Admin Console" subtitle="Directory governance, CSV import, moderation, AI telemetry, and application health.">
      {error ? (
        <Card>
          <CardContent className="py-12 text-center space-y-2">
            <AlertCircle className="w-8 h-8 mx-auto text-red-600" />
            <div className="font-semibold">{error}</div>
            <p className="text-xs text-[#777777]">Admin endpoints require SUPER_ADMIN, DATA_ADMIN, or SUPPORT_ADMIN role.</p>
          </CardContent>
        </Card>
      ) : !overview ? (
        <div className="text-sm text-[#777777]">Loading admin telemetry...</div>
      ) : (
        <div className="space-y-6">
          {/* Admin Tabs */}
          <div className="flex flex-wrap gap-2">
            {[
              ["overview", "Overview & Health"],
              ["directory", "Directory Management"],
              ["import", "CSV Import"],
              ["moderation", "Moderation Queue"],
              ["logs", "Tasks & Audit Logs"],
            ].map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key as typeof tab)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-medium border ${
                  tab === key ? "bg-[#171717] text-white border-[#171717]" : "bg-white border-[#E8E7E1] text-[#555555]"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "overview" && (
            <div className="space-y-6">
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <Card>
                  <CardContent className="pt-5">
                    <div className="text-xs text-[#777777]">Directory Professionals</div>
                    <div className="text-2xl font-bold mt-1">{overview.directory_stats.total_professionals}</div>
                    <div className="text-[11px] text-[#777777] mt-1">Synthetic: {overview.directory_stats.synthetic_demo_professionals}</div>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="pt-5">
                    <div className="text-xs text-[#777777]">Registered Users</div>
                    <div className="text-2xl font-bold mt-1">{overview.directory_stats.total_users}</div>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="pt-5">
                    <div className="text-xs text-[#777777]">AI Invocations</div>
                    <div className="text-2xl font-bold mt-1">{overview.ai_monitoring.total_invocations}</div>
                    <div className="text-[11px] text-[#777777] mt-1">~{overview.ai_monitoring.estimated_tokens} tokens</div>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="pt-5">
                    <div className="text-xs text-[#777777]">Moderation Queue</div>
                    <div className="text-2xl font-bold mt-1">
                      {overview.moderation.pending_removal_requests + overview.moderation.open_abuse_reports}
                    </div>
                  </CardContent>
                </Card>
              </div>

              <div className="grid md:grid-cols-2 gap-6">
                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-sm"><Database className="w-4 h-4" /> Source Provenance</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs">
                    {overview.sources.map((s) => (
                      <div key={s.id} className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
                        <div className="font-semibold flex items-center justify-between">
                          <span>{s.name}</span>
                          <Badge variant="outline">{s.source_type}</Badge>
                        </div>
                        <div className="text-[#666666] mt-1">{s.permitted_use}</div>
                      </div>
                    ))}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-sm"><ShieldCheck className="w-4 h-4" /> System Health</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs">
                    {Object.entries(overview.health).map(([k, v]) => (
                      <div key={k} className="flex items-center justify-between p-2.5 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
                        <span className="font-medium">{k}</span>
                        <Badge variant={v === true || v === "connected" ? "success" : "outline"}>{String(v)}</Badge>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              </div>
            </div>
          )}

          {tab === "directory" && (
            <Card>
              <CardHeader className="flex flex-wrap items-center justify-between gap-3">
                <CardTitle className="text-base">Directory Verification &amp; Demo Scale</CardTitle>
                <div className="flex items-center gap-2">
                  <Input
                    value={profSearch}
                    onChange={(e) => setProfSearch(e.target.value)}
                    placeholder="Filter name or company"
                    className="h-9 w-56"
                  />
                  <Button size="sm" variant="outline" onClick={() => seedMoreDemo(500)}>Seed 500 Demo</Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-3 overflow-x-auto">
                {seedMessage && <div className="text-xs text-[#248A62]">{seedMessage}</div>}
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-[#E8E7E1] text-[#777777]">
                    <tr>
                      <th className="py-2 pr-3">Name</th>
                      <th className="py-2 pr-3">Role &amp; Company</th>
                      <th className="py-2 pr-3">Source</th>
                      <th className="py-2 pr-3">Verification</th>
                      <th className="py-2 pr-3">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E8E7E1]">
                    {profs.map((p) => (
                      <tr key={p.id}>
                        <td className="py-2.5 pr-3 font-semibold">{p.full_name}</td>
                        <td className="py-2.5 pr-3">{p.role} · {p.company}</td>
                        <td className="py-2.5 pr-3">{p.source_label}</td>
                        <td className="py-2.5 pr-3"><Badge variant={p.verification_status === "verified" ? "success" : "outline"}>{p.verification_status}</Badge></td>
                        <td className="py-2.5 pr-3 flex gap-1.5">
                          <Button size="sm" variant="outline" onClick={() => updateProfStatus(p.id, "verified")}>Verify</Button>
                          <Button size="sm" variant="outline" onClick={() => updateProfStatus(p.id, "unverified")}>Unverify</Button>
                          <Button size="sm" variant="ghost" onClick={() => deleteProf(p.id)}><Trash2 className="w-3.5 h-3.5 text-red-600" /></Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          )}

          {tab === "import" && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Upload className="w-4 h-4" /> Authorized Directory CSV Import (Validate, Deduplicate &amp; Preview)
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-xs text-[#666666]">
                  Required columns: <code>full_name, role, company</code>. Optional: <code>industry, university, location, skills, interests, authorized_email</code>.
                </p>
                <div className="flex flex-wrap items-center gap-3">
                  <input type="file" accept=".csv,text/csv" onChange={(e) => setCsvFile(e.target.files?.[0] || null)} className="text-xs" />
                  <Button size="sm" variant="outline" disabled={!csvFile} onClick={() => runCsvImport(true)}>
                    Preview &amp; Validate
                  </Button>
                  <Button size="sm" disabled={!csvFile} onClick={() => runCsvImport(false)}>
                    Import CSV
                  </Button>
                </div>

                {importResult && (
                  <div className="p-4 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] text-xs space-y-2">
                    <div className="flex items-center gap-2 font-semibold">
                      <CheckCircle2 className="w-4 h-4 text-[#248A62]" />
                      {importResult.dry_run ? "Dry Run Preview" : "Import Completed"}: {importResult.imported_count} valid, {importResult.duplicates_skipped} duplicates skipped, {importResult.error_count} errors
                    </div>
                    {importResult.preview.map((row, idx) => (
                      <div key={idx} className="text-[#555555]">• {row.full_name} — {row.role} at {row.company}</div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {tab === "moderation" && (
            <div className="grid md:grid-cols-2 gap-6">
              <Card>
                <CardHeader><CardTitle className="text-sm flex items-center gap-2"><ShieldAlert className="w-4 h-4" /> Removal Requests</CardTitle></CardHeader>
                <CardContent className="space-y-3 text-xs">
                  {(moderation?.removal_requests || []).length === 0 ? (
                    <p className="text-[#777777]">No removal requests.</p>
                  ) : (
                    moderation?.removal_requests.map((r) => (
                      <div key={r.id} className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2">
                        <div className="flex justify-between font-semibold">
                          <span>{r.requester_email}</span>
                          <Badge>{r.status}</Badge>
                        </div>
                        <p className="text-[#555555]">{r.reason}</p>
                        {r.status === "pending" && (
                          <div className="flex gap-2">
                            <Button size="sm" onClick={() => resolveRemoval(r.id, "approved")}>Approve &amp; Remove</Button>
                            <Button size="sm" variant="outline" onClick={() => resolveRemoval(r.id, "rejected")}>Reject</Button>
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader><CardTitle className="text-sm">Abuse &amp; Correction Reports</CardTitle></CardHeader>
                <CardContent className="space-y-3 text-xs">
                  {(moderation?.abuse_reports || []).length === 0 ? (
                    <p className="text-[#777777]">No abuse reports.</p>
                  ) : (
                    moderation?.abuse_reports.map((a) => (
                      <div key={a.id} className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2">
                        <div className="flex justify-between font-semibold">
                          <span>{a.category}</span>
                          <Badge>{a.status}</Badge>
                        </div>
                        <p className="text-[#555555]">{a.description}</p>
                        {a.status === "open" && (
                          <div className="flex gap-2">
                            <Button size="sm" onClick={() => resolveAbuse(a.id, "resolved")}>Resolve</Button>
                            <Button size="sm" variant="outline" onClick={() => resolveAbuse(a.id, "dismissed")}>Dismiss</Button>
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            </div>
          )}

          {tab === "logs" && (
            <div className="grid md:grid-cols-2 gap-6">
              <Card>
                <CardHeader><CardTitle className="text-sm">Background Tasks</CardTitle></CardHeader>
                <CardContent className="space-y-2 text-xs">
                  {overview.background_jobs.length === 0 ? (
                    <p className="text-[#777777]">No background jobs recorded yet.</p>
                  ) : (
                    overview.background_jobs.map((j) => (
                      <div key={j.id} className="p-2.5 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] flex justify-between">
                        <span>{j.task_name}</span>
                        <Badge variant={j.status === "completed" ? "success" : "outline"}>{j.status}</Badge>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader><CardTitle className="text-sm">Recent Audit Logs</CardTitle></CardHeader>
                <CardContent className="space-y-2 text-xs max-h-96 overflow-y-auto">
                  {overview.recent_audits.map((a) => (
                    <div key={a.id} className="p-2.5 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] flex justify-between gap-2">
                      <span className="font-medium">{a.action}</span>
                      <span className="text-[#777777]">{formatDateTime(a.created_at)}</span>
                    </div>
                  ))}
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
