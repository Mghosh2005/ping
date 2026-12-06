"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Bell, Download, Eye, FileText, KeyRound, Link2, Mail, Shield, Sliders, Trash2, Unlink } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { apiRequest, ApiError, API_BASE, getStoredToken } from "@/lib/api";
import type { IntegrationStatus, ResumeRecord, UserProfileData } from "@/types/ping";

interface MeResponse {
  timezone: string;
  notification_preferences: Record<string, boolean>;
  email_preferences: Record<string, boolean>;
}

export default function SettingsPage() {
  const router = useRouter();
  const { user, logout } = useAuth();
  const [integrations, setIntegrations] = useState<IntegrationStatus | null>(null);
  const [resumes, setResumes] = useState<ResumeRecord[]>([]);
  const [timezone, setTimezone] = useState(user?.timezone || "UTC");
  const [visibility, setVisibility] = useState<"public" | "connections" | "private">("connections");
  const [notifPrefs, setNotifPrefs] = useState<Record<string, boolean>>({
    matches: true,
    followups: true,
    meetings: true,
  });
  const [emailPrefs, setEmailPrefs] = useState<Record<string, boolean>>({
    daily_digest: true,
    require_approval: true,
  });
  const [weights, setWeights] = useState<Record<string, number>>({
    career_goals: 0.3,
    skills_interests: 0.2,
    education: 0.15,
    experience_industry: 0.15,
    location_hometown: 0.1,
    extracurriculars: 0.1,
  });
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  async function loadAll() {
    const [intRes, profRes, meRes, resList] = await Promise.all([
      apiRequest<IntegrationStatus>("/integrations/status"),
      apiRequest<UserProfileData>("/profile"),
      apiRequest<MeResponse>("/users/me"),
      apiRequest<ResumeRecord[]>("/resumes"),
    ]);
    setIntegrations(intRes);
    setVisibility(profRes.visibility);
    setTimezone(meRes.timezone || "UTC");
    setNotifPrefs({ matches: true, followups: true, meetings: true, ...(meRes.notification_preferences || {}) });
    setEmailPrefs({ daily_digest: true, require_approval: true, ...(meRes.email_preferences || {}) });
    setResumes(resList);
    if (profRes.preferences?.matching_weights) {
      setWeights(profRes.preferences.matching_weights);
    }
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  async function connectGoogle(includeCalendar: boolean) {
    try {
      const res = await apiRequest<{ authorization_url: string }>(
        `/integrations/google/authorize?include_calendar=${includeCalendar}`
      );
      window.location.href = res.authorization_url;
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Google OAuth unavailable");
    }
  }

  async function connectMicrosoft() {
    try {
      const res = await apiRequest<{ authorization_url: string }>("/integrations/microsoft/authorize");
      window.location.href = res.authorization_url;
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Microsoft OAuth unavailable");
    }
  }

  async function disconnectAccount(accountId: string) {
    await apiRequest(`/integrations/accounts/${accountId}`, { method: "DELETE" });
    await loadAll();
    setMsg("Connected account disconnected and encrypted tokens wiped.");
  }

  async function savePreferences() {
    await apiRequest("/users/me", {
      method: "PATCH",
      body: JSON.stringify({
        timezone,
        notification_preferences: notifPrefs,
        email_preferences: emailPrefs,
      }),
    });
    await apiRequest("/profile", {
      method: "PATCH",
      body: JSON.stringify({ visibility }),
    });
    await apiRequest("/profile/preferences", {
      method: "PATCH",
      body: JSON.stringify({ matching_weights: weights }),
    });
    setMsg("Account, notification, privacy, and matching preferences saved.");
  }

  async function handleChangePassword(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setMsg("Password updated securely.");
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Unable to update password");
    }
  }

  async function deleteResume(id: string) {
    await apiRequest(`/resumes/${id}`, { method: "DELETE" });
    setResumes((prev) => prev.filter((r) => r.id !== id));
    setMsg("Resume deleted from private storage.");
  }

  async function exportData() {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/users/me/export`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "include",
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "ping-data-export.json";
    a.click();
    URL.revokeObjectURL(url);
  }

  async function deleteAccount() {
    if (!window.confirm("Permanently delete your PING account, resumes, and outreach history?")) return;
    await apiRequest("/users/me", { method: "DELETE" });
    await logout();
    router.push("/");
  }

  return (
    <AppShell title="Settings & Privacy" subtitle="Manage connected apps, security, notifications, matching weights, and data controls.">
      <div className="max-w-4xl space-y-6">
        {msg && <div className="p-3 rounded-xl bg-[#F3F2EC] border border-[#E8E7E1] text-xs">{msg}</div>}

        {/* Connected Apps */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Link2 className="w-4 h-4" /> Connected Applications (Gmail, Calendar, Outlook)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid sm:grid-cols-2 gap-4">
              <div className="p-4 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm">Google (Gmail &amp; Calendar)</span>
                  <Badge variant={integrations?.gmail_connected ? "success" : "outline"}>
                    {integrations?.gmail_connected ? "Connected" : "Not Connected"}
                  </Badge>
                </div>
                <p className="text-xs text-[#666666]">
                  Requests send-only Gmail scope by default (never reads inbox).
                </p>
                {!integrations?.google_oauth_configured && (
                  <p className="text-[11px] text-amber-800">
                    Server setup required: configure GOOGLE_CLIENT_ID &amp; GOOGLE_CLIENT_SECRET.
                  </p>
                )}
                <div className="flex gap-2 pt-1">
                  <Button size="sm" onClick={() => connectGoogle(false)}>Connect Gmail</Button>
                  <Button size="sm" variant="outline" onClick={() => connectGoogle(true)}>Gmail + Calendar</Button>
                </div>
              </div>

              <div className="p-4 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm">Microsoft Outlook (Graph)</span>
                  <Badge variant={integrations?.outlook_connected ? "success" : "outline"}>
                    {integrations?.outlook_connected ? "Connected" : "Not Connected"}
                  </Badge>
                </div>
                <p className="text-xs text-[#666666]">Optional Mail.Send integration via Microsoft Graph.</p>
                {!integrations?.microsoft_oauth_configured && (
                  <p className="text-[11px] text-amber-800">
                    Server setup required: configure MICROSOFT_CLIENT_ID &amp; MICROSOFT_CLIENT_SECRET.
                  </p>
                )}
                <Button size="sm" variant="outline" onClick={connectMicrosoft}>Connect Outlook</Button>
              </div>
            </div>

            {integrations && integrations.accounts.length > 0 && (
              <div className="space-y-2 pt-2">
                <div className="text-xs font-semibold">Linked Accounts</div>
                {integrations.accounts.map((acc) => (
                  <div key={acc.id} className="flex items-center justify-between p-3 rounded-xl border border-[#E8E7E1] text-xs">
                    <div>
                      <span className="font-semibold uppercase mr-2">{acc.provider}</span>
                      <span>{acc.email_address}</span>
                      <Badge variant={acc.status === "connected" ? "success" : "outline"} className="ml-2">{acc.status}</Badge>
                    </div>
                    {acc.status === "connected" && (
                      <Button size="sm" variant="ghost" onClick={() => disconnectAccount(acc.id)}>
                        <Unlink className="w-3.5 h-3.5" /> Disconnect
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Notifications, Email Preferences, Visibility & Matching Weights */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Sliders className="w-4 h-4" /> Account, Notifications &amp; Matching Preferences
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-medium text-[#555555]">Timezone</label>
                <Input value={timezone} onChange={(e) => setTimezone(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555] flex items-center gap-1"><Eye className="w-3.5 h-3.5" /> Profile Visibility</label>
                <select
                  value={visibility}
                  onChange={(e) => setVisibility(e.target.value as "public" | "connections" | "private")}
                  className="w-full h-10 px-3 rounded-xl border border-[#E8E7E1] bg-white text-sm"
                >
                  <option value="public">Public</option>
                  <option value="connections">Connections Only</option>
                  <option value="private">Private</option>
                </select>
              </div>
            </div>

            <div className="grid sm:grid-cols-2 gap-4 pt-1">
              <div className="p-4 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2">
                <div className="text-xs font-semibold flex items-center gap-1.5"><Bell className="w-3.5 h-3.5" /> Notifications</div>
                {[
                  ["matches", "New mutual matches"],
                  ["followups", "Due Reachly follow-up drafts"],
                  ["meetings", "Coffee chat reminders"],
                ].map(([k, label]) => (
                  <label key={k} className="flex items-center gap-2 text-xs text-[#444444]">
                    <input
                      type="checkbox"
                      checked={Boolean(notifPrefs[k])}
                      onChange={(e) => setNotifPrefs((p) => ({ ...p, [k]: e.target.checked }))}
                    />
                    {label}
                  </label>
                ))}
              </div>

              <div className="p-4 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2">
                <div className="text-xs font-semibold flex items-center gap-1.5"><Mail className="w-3.5 h-3.5" /> Email Preferences</div>
                <label className="flex items-center gap-2 text-xs text-[#444444]">
                  <input
                    type="checkbox"
                    checked={Boolean(emailPrefs.daily_digest)}
                    onChange={(e) => setEmailPrefs((p) => ({ ...p, daily_digest: e.target.checked }))}
                  />
                  Weekly outreach digest
                </label>
                <label className="flex items-center gap-2 text-xs text-[#444444]">
                  <input type="checkbox" checked readOnly />
                  Always require explicit approval before sending (enforced)
                </label>
              </div>
            </div>

            <div className="grid sm:grid-cols-3 gap-3">
              {Object.entries(weights).map(([key, val]) => (
                <div key={key} className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
                  <div className="flex justify-between text-xs font-medium mb-1">
                    <span className="capitalize">{key.replace("_", " & ")}</span>
                    <span>{Math.round(val * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min="0"
                    max="0.6"
                    step="0.05"
                    value={val}
                    onChange={(e) => setWeights((w) => ({ ...w, [key]: Number(e.target.value) }))}
                    className="w-full accent-[#171717]"
                  />
                </div>
              ))}
            </div>
            <Button size="sm" onClick={savePreferences}>Save All Preferences</Button>
          </CardContent>
        </Card>

        {/* Security: Change Password */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <KeyRound className="w-4 h-4" /> Security &amp; Password
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleChangePassword} className="flex flex-wrap gap-3 items-end">
              <div className="flex-1 min-w-[200px]">
                <label className="text-xs font-medium text-[#555555]">Current Password</label>
                <Input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
              </div>
              <div className="flex-1 min-w-[200px]">
                <label className="text-xs font-medium text-[#555555]">New Password (8+ chars)</label>
                <Input type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
              </div>
              <Button type="submit" size="sm" variant="outline">Update Password</Button>
            </form>
          </CardContent>
        </Card>

        {/* Privacy, Resumes & Account Deletion */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Shield className="w-4 h-4" /> Privacy Controls, Resumes &amp; Account Deletion
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {resumes.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-semibold">Stored Resumes</div>
                {resumes.map((r) => (
                  <div key={r.id} className="flex items-center justify-between p-2.5 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] text-xs">
                    <span className="flex items-center gap-2"><FileText className="w-3.5 h-3.5" /> {r.original_filename}</span>
                    <Button size="sm" variant="ghost" onClick={() => deleteResume(r.id)}>
                      <Trash2 className="w-3.5 h-3.5 text-red-600" /> Delete Resume
                    </Button>
                  </div>
                ))}
              </div>
            )}

            <div className="flex flex-wrap gap-3 pt-1">
              <Button variant="outline" size="sm" onClick={exportData}>
                <Download className="w-4 h-4" /> Export All My Data (JSON)
              </Button>
              <Button variant="danger" size="sm" onClick={deleteAccount}>
                <Trash2 className="w-4 h-4" /> Delete Account Permanently
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
