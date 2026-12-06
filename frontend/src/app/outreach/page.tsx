"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Eye,
  Mail,
  RefreshCw,
  Save,
  Send,
  Sparkles,
  Wand2,
  X,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { apiRequest, ApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import type { IntegrationStatus, OutreachDraft } from "@/types/ping";

const EMAIL_STYLES = [
  { value: "friendly", label: "Friendly" },
  { value: "professional", label: "Professional" },
  { value: "concise", label: "Concise" },
  { value: "formal", label: "Formal" },
  { value: "mentorship", label: "Mentorship Request" },
  { value: "referral", label: "Referral Request" },
  { value: "internship", label: "Internship Inquiry" },
  { value: "career_advice", label: "Career Advice" },
  { value: "coffee_chat", label: "Coffee Chat" },
  { value: "technical_discussion", label: "Technical Discussion" },
];

function OutreachWorkspace() {
  const searchParams = useSearchParams();
  const requestedDraftId = searchParams.get("draft");

  const [drafts, setDrafts] = useState<OutreachDraft[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(requestedDraftId);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [integrations, setIntegrations] = useState<IntegrationStatus | null>(null);

  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [recipientEmail, setRecipientEmail] = useState("");
  const [cta, setCta] = useState("");
  const [scheduleInput, setScheduleInput] = useState("");
  const [previewOpen, setPreviewOpen] = useState(false);
  const [top10Open, setTop10Open] = useState(false);
  const [top10Style, setTop10Style] = useState("coffee_chat");
  const [top10Cta, setTop10Cta] = useState("15-minute coffee chat");
  const [top10Count, setTop10Count] = useState("10");
  const [rewriteInstruction, setRewriteInstruction] = useState("");
  const [selectedText, setSelectedText] = useState("");

  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const bodyRef = useRef<HTMLTextAreaElement | null>(null);

  const loadData = useCallback(async () => {
    const [list, intStatus] = await Promise.all([
      apiRequest<OutreachDraft[]>("/outreach/drafts"),
      apiRequest<IntegrationStatus>("/integrations/status"),
    ]);
    setDrafts(list);
    setIntegrations(intStatus);
    if (!selectedId && list.length > 0) {
      setSelectedId(requestedDraftId || list[0].id);
    }
  }, [selectedId, requestedDraftId]);

  useEffect(() => {
    loadData().catch(() => {});
  }, [loadData]);

  const activeDraft = drafts.find((d) => d.id === selectedId) || null;

  useEffect(() => {
    if (activeDraft) {
      setSubject(activeDraft.subject);
      setBody(activeDraft.body);
      setRecipientEmail(activeDraft.recipient_email || "");
      setCta(activeDraft.cta || "");
    }
  }, [activeDraft]);

  const isDirty = Boolean(
    activeDraft && (subject !== activeDraft.subject || body !== activeDraft.body)
  );
  const canSendOrSchedule = Boolean(activeDraft && activeDraft.is_approved && !isDirty);

  function replaceDraftInList(updated: OutreachDraft) {
    setDrafts((prev) => prev.map((d) => (d.id === updated.id ? updated : d)));
  }

  async function generateTop10() {
    setBusy(true);
    setFeedback(null);
    setTop10Open(false);
    try {
      const res = await apiRequest<{ generated_count: number; drafts: OutreachDraft[] }>("/outreach/top-10", {
        method: "POST",
        body: JSON.stringify({
          style: top10Style,
          cta: top10Cta,
          limit: Number(top10Count) || 10,
        }),
      });
      setDrafts((prev) => [...res.drafts, ...prev]);
      if (res.drafts[0]) setSelectedId(res.drafts[0].id);
      setFeedback({
        type: "ok",
        text: `Generated ${res.generated_count} personalized drafts for top-ranked professionals. Review and approve each before sending.`,
      });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiError ? err.message : "Failed to generate Top-10 drafts" });
    } finally {
      setBusy(false);
    }
  }

  async function saveDraft() {
    if (!activeDraft) return;
    setBusy(true);
    setFeedback(null);
    try {
      const updated = await apiRequest<OutreachDraft>(`/outreach/drafts/${activeDraft.id}`, {
        method: "PATCH",
        body: JSON.stringify({ subject, body, recipient_email: recipientEmail || null, cta }),
      });
      replaceDraftInList(updated);
      setFeedback({ type: "ok", text: "Draft saved." });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiError ? err.message : "Save failed" });
    } finally {
      setBusy(false);
    }
  }

  async function runTransform(action: string, extra: Record<string, string> = {}) {
    if (!activeDraft) return;
    setBusy(true);
    setFeedback(null);
    try {
      await apiRequest(`/outreach/drafts/${activeDraft.id}`, {
        method: "PATCH",
        body: JSON.stringify({ subject, body }),
      });
      const updated = await apiRequest<OutreachDraft>(`/outreach/drafts/${activeDraft.id}/transform`, {
        method: "POST",
        body: JSON.stringify({ action, ...extra }),
      });
      replaceDraftInList(updated);
      setSubject(updated.subject);
      setBody(updated.body);
      setFeedback({ type: "ok", text: `Applied '${action.replace("_", " ")}'. Approve draft when ready.` });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiError ? err.message : "Transform failed" });
    } finally {
      setBusy(false);
    }
  }

  async function approveDraft() {
    if (!activeDraft) return;
    setBusy(true);
    setFeedback(null);
    try {
      await apiRequest(`/outreach/drafts/${activeDraft.id}`, {
        method: "PATCH",
        body: JSON.stringify({ subject, body, recipient_email: recipientEmail || null }),
      });
      const updated = await apiRequest<OutreachDraft>(`/outreach/drafts/${activeDraft.id}/approve`, {
        method: "POST",
      });
      replaceDraftInList(updated);
      setFeedback({ type: "ok", text: "Draft explicitly approved and ready to send or schedule." });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiError ? err.message : "Approval failed" });
    } finally {
      setBusy(false);
    }
  }

  async function sendNow() {
    if (!activeDraft) return;
    setBusy(true);
    setFeedback(null);
    try {
      const updated = await apiRequest<OutreachDraft>(`/outreach/drafts/${activeDraft.id}/send`, {
        method: "POST",
        body: JSON.stringify({ recipient_email: recipientEmail || null }),
      });
      replaceDraftInList(updated);
      setFeedback({ type: "ok", text: `Sent! Provider message ID: ${updated.provider_message_id}` });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiError ? err.message : "Send failed" });
    } finally {
      setBusy(false);
    }
  }

  async function scheduleDraft() {
    if (!activeDraft || !scheduleInput) return;
    setBusy(true);
    setFeedback(null);
    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      const updated = await apiRequest<OutreachDraft>(`/outreach/drafts/${activeDraft.id}/schedule`, {
        method: "POST",
        body: JSON.stringify({
          scheduled_at: new Date(scheduleInput).toISOString(),
          user_timezone: tz,
          recipient_email: recipientEmail || null,
        }),
      });
      replaceDraftInList(updated);
      setFeedback({ type: "ok", text: `Scheduled for ${formatDateTime(updated.scheduled_at)} (${tz}).` });
    } catch (err) {
      setFeedback({ type: "err", text: err instanceof ApiError ? err.message : "Scheduling failed" });
    } finally {
      setBusy(false);
    }
  }

  async function cancelScheduled() {
    if (!activeDraft) return;
    setBusy(true);
    try {
      await apiRequest(`/outreach/scheduled/${activeDraft.id}`, { method: "DELETE" });
      await loadData();
      setFeedback({ type: "ok", text: "Scheduled send cancelled." });
    } finally {
      setBusy(false);
    }
  }

  function captureSelection() {
    const el = bodyRef.current;
    if (!el) return;
    const sel = el.value.slice(el.selectionStart, el.selectionEnd);
    setSelectedText(sel);
  }

  const filteredDrafts = drafts.filter((d) => (statusFilter === "all" ? true : d.status === statusFilter));
  const hasConnectedEmail = Boolean(integrations?.gmail_connected || integrations?.outlook_connected);

  return (
    <AppShell
      title="AI Outreach"
      subtitle="Grounded cold emails with explicit user approval required before every send."
      actions={
        <Button size="sm" onClick={() => setTop10Open(true)} disabled={busy}>
          <Sparkles className="w-4 h-4" /> Top-10 Recommendations
        </Button>
      }
    >
      <div className="grid lg:grid-cols-12 gap-5">
        {/* Drafts Queue */}
        <div className="lg:col-span-4 space-y-3">
          <div className="flex flex-wrap gap-1.5">
            {["all", "draft", "approved", "scheduled", "sent"].map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`px-3 py-1 rounded-full text-xs capitalize border ${
                  statusFilter === st ? "bg-[#171717] text-white border-[#171717]" : "bg-white border-[#E8E7E1] text-[#666666]"
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          <div className="space-y-2 max-h-[70vh] overflow-y-auto pr-1">
            {filteredDrafts.length === 0 ? (
              <Card>
                <CardContent className="py-8 text-center text-xs text-[#777777]">
                  No drafts here yet. Click &ldquo;Top-10 Recommendations&rdquo; or use First Move on any professional.
                </CardContent>
              </Card>
            ) : (
              filteredDrafts.map((d) => (
                <div
                  key={d.id}
                  onClick={() => setSelectedId(d.id)}
                  className={`p-3.5 rounded-2xl border cursor-pointer transition ${
                    selectedId === d.id
                      ? "bg-white border-[#171717] shadow-card"
                      : "bg-white/80 border-[#E8E7E1] hover:border-[#F6D94C]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold truncate">{d.professional_name || "Professional"}</span>
                    <Badge variant={d.status === "sent" ? "success" : d.is_approved ? "yellow" : "outline"}>
                      {d.status}
                    </Badge>
                  </div>
                  <div className="text-xs text-[#777777] truncate">
                    {d.professional_role} · {d.professional_company}
                  </div>
                  <div className="text-xs text-[#333333] truncate mt-1.5 font-medium">{d.subject}</div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Editor & Grounding Inspector */}
        <div className="lg:col-span-8 space-y-4">
          {feedback && (
            <div
              className={`p-3 rounded-xl text-xs border ${
                feedback.type === "ok"
                  ? "bg-[#248A62]/10 border-[#248A62]/30 text-[#248A62]"
                  : "bg-red-50 border-red-200 text-red-700"
              }`}
            >
              {feedback.text}
            </div>
          )}

          {!hasConnectedEmail && (
            <div className="p-3.5 rounded-2xl bg-amber-50 border border-amber-200 flex items-center justify-between gap-3 text-xs text-amber-900">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>No Gmail or Outlook account connected. You can draft, edit, and approve emails now, then connect an account to send.</span>
              </div>
              <Link href="/settings">
                <Button size="sm" variant="outline">Connect Email</Button>
              </Link>
            </div>
          )}

          {!activeDraft ? (
            <Card>
              <CardContent className="py-16 text-center text-sm text-[#777777]">
                Select a draft from the left or generate Top-10 outreach drafts.
              </CardContent>
            </Card>
          ) : (
            <Card>
              <CardHeader className="border-b border-[#E8E7E1]">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <CardTitle>{activeDraft.professional_name}</CardTitle>
                    <p className="text-xs text-[#777777]">
                      {activeDraft.professional_role} at {activeDraft.professional_company} · Style: {activeDraft.style}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={canSendOrSchedule ? "success" : "warning"}>
                      {canSendOrSchedule ? "Approved" : isDirty ? "Edited — Re-approve Required" : "Approval Required"}
                    </Badge>
                    <Button size="sm" variant="outline" onClick={() => setPreviewOpen(true)}>
                      <Eye className="w-3.5 h-3.5" /> Preview
                    </Button>
                  </div>
                </div>
              </CardHeader>

              <CardContent className="pt-5 space-y-4">
                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-medium text-[#555555]">Recipient Email</label>
                    <Input
                      value={recipientEmail}
                      disabled={activeDraft.status === "sent"}
                      onChange={(e) => setRecipientEmail(e.target.value)}
                      placeholder="recipient@company.com"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-[#555555]">Call to Action / Style</label>
                    <div className="flex gap-2">
                      <Input value={cta} disabled={activeDraft.status === "sent"} onChange={(e) => setCta(e.target.value)} />
                      <select
                        disabled={activeDraft.status === "sent"}
                        value={activeDraft.style}
                        onChange={async (e) => {
                          await apiRequest(`/outreach/drafts/${activeDraft.id}`, {
                            method: "PATCH",
                            body: JSON.stringify({ style: e.target.value }),
                          });
                          await runTransform("regenerate", { new_cta: cta });
                        }}
                        className="h-10 px-2 rounded-xl border border-[#E8E7E1] bg-white text-xs"
                      >
                        {EMAIL_STYLES.map((s) => (
                          <option key={s.value} value={s.value}>{s.label}</option>
                        ))}
                      </select>
                    </div>
                  </div>
                </div>

                <div>
                  <label className="text-xs font-medium text-[#555555]">Subject</label>
                  <Input
                    value={subject}
                    disabled={activeDraft.status === "sent"}
                    onChange={(e) => setSubject(e.target.value)}
                  />
                </div>

                <div>
                  <label className="text-xs font-medium text-[#555555]">Email Body (select text to rewrite a specific phrase)</label>
                  <Textarea
                    ref={bodyRef}
                    rows={9}
                    value={body}
                    disabled={activeDraft.status === "sent"}
                    onMouseUp={captureSelection}
                    onKeyUp={captureSelection}
                    onChange={(e) => setBody(e.target.value)}
                  />
                </div>

                {/* AI Editor Actions */}
                {activeDraft.status !== "sent" && (
                  <div className="space-y-3">
                    <div className="flex flex-wrap gap-2">
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => runTransform("regenerate")}>
                        <RefreshCw className="w-3.5 h-3.5" /> Regenerate
                      </Button>
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => runTransform("shorten")}>
                        Shorten
                      </Button>
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => runTransform("expand")}>
                        Expand
                      </Button>
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => runTransform("more_formal")}>
                        More Formal
                      </Button>
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => runTransform("more_conversational")}>
                        More Conversational
                      </Button>
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => runTransform("change_cta", { new_cta: cta })}>
                        Apply CTA
                      </Button>
                    </div>

                    {selectedText && (
                      <div className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] flex flex-col sm:flex-row gap-2 items-center">
                        <span className="text-xs text-[#555555] truncate max-w-xs">
                          Selected: &ldquo;{selectedText}&rdquo;
                        </span>
                        <Input
                          value={rewriteInstruction}
                          onChange={(e) => setRewriteInstruction(e.target.value)}
                          placeholder="Replacement or rewrite instruction"
                          className="h-8 text-xs flex-1"
                        />
                        <Button
                          size="sm"
                          onClick={() => runTransform("rewrite_selection", { selected_text: selectedText, instruction: rewriteInstruction })}
                        >
                          <Wand2 className="w-3.5 h-3.5" /> Rewrite Selection
                        </Button>
                      </div>
                    )}
                  </div>
                )}

                {/* Explainability & Missing Warnings */}
                <div className="grid sm:grid-cols-2 gap-3 pt-2">
                  <div className="p-3.5 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-1.5">
                    <div className="text-xs font-semibold">Personalization Grounding</div>
                    <p className="text-xs text-[#555555]">{activeDraft.personalization_explanation}</p>
                    <ul className="space-y-1 pt-1">
                      {activeDraft.supporting_data.map((item) => (
                        <li key={item} className="text-[11px] text-[#248A62]">• {item}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="p-3.5 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-1.5">
                    <div className="text-xs font-semibold">Verification &amp; Warnings</div>
                    {activeDraft.missing_info_warnings.length === 0 ? (
                      <p className="text-xs text-[#248A62]">All personalization and recipient checks look complete.</p>
                    ) : (
                      <ul className="space-y-1">
                        {activeDraft.missing_info_warnings.map((w) => (
                          <li key={w} className="text-[11px] text-amber-800">• {w}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>

                {/* Approval, Send & Schedule Controls */}
                {activeDraft.status === "sent" ? (
                  <div className="p-3.5 rounded-2xl bg-[#248A62]/10 border border-[#248A62]/30 text-xs text-[#248A62] flex items-center justify-between">
                    <span>Sent on {formatDateTime(activeDraft.sent_at)}</span>
                    <span>Provider Message ID: {activeDraft.provider_message_id}</span>
                  </div>
                ) : (
                  <div className="pt-3 border-t border-[#E8E7E1] flex flex-wrap items-center justify-between gap-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <Button variant="outline" size="sm" onClick={saveDraft} disabled={busy}>
                        <Save className="w-3.5 h-3.5" /> Save Draft
                      </Button>
                      <Button variant={canSendOrSchedule ? "success" : "primary"} size="sm" onClick={approveDraft} disabled={busy}>
                        <CheckCircle2 className="w-3.5 h-3.5" /> {canSendOrSchedule ? "Approved" : "Approve Draft"}
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={sendNow}
                        disabled={busy || !canSendOrSchedule || !hasConnectedEmail}
                      >
                        <Send className="w-3.5 h-3.5" /> Send Now
                      </Button>
                    </div>

                    <div className="flex items-center gap-2">
                      {activeDraft.status === "scheduled" ? (
                        <Button size="sm" variant="danger" onClick={cancelScheduled} disabled={busy}>
                          Cancel Schedule ({formatDateTime(activeDraft.scheduled_at)})
                        </Button>
                      ) : (
                        <>
                          <input
                            type="datetime-local"
                            value={scheduleInput}
                            onChange={(e) => setScheduleInput(e.target.value)}
                            className="h-8 px-2 rounded-xl border border-[#E8E7E1] text-xs bg-white"
                          />
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={scheduleDraft}
                            disabled={busy || !canSendOrSchedule || !scheduleInput || !hasConnectedEmail}
                          >
                            <CalendarClock className="w-3.5 h-3.5" /> Schedule
                          </Button>
                        </>
                      )}
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>
      </div>

      {/* Preview Modal */}
      {previewOpen && activeDraft && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-lg w-full p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-[#E8E7E1] pb-3">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <Mail className="w-4 h-4" /> Email Preview
              </div>
              <button onClick={() => setPreviewOpen(false)}><X className="w-5 h-5" /></button>
            </div>
            <div className="text-xs text-[#777777]">To: {recipientEmail || "Not set"}</div>
            <div className="text-sm font-bold">{subject}</div>
            <pre className="whitespace-pre-wrap font-sans text-sm text-[#333333] bg-[#FAFAF7] p-4 rounded-2xl border border-[#E8E7E1]">
              {body}
            </pre>
            <div className="flex justify-end">
              <Button size="sm" onClick={() => setPreviewOpen(false)}>Close Preview</Button>
            </div>
          </div>
        </div>
      )}

      {/* Top-10 Recommendation Config Modal */}
      {top10Open && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold">Top-10 Recommendation Workflow</h3>
              <button onClick={() => setTop10Open(false)}><X className="w-4 h-4" /></button>
            </div>
            <p className="text-xs text-[#666666]">
              PING will rank your highest-compatibility professionals and create unapproved drafts for your review.
            </p>
            <div className="space-y-3">
              <div>
                <label className="text-xs font-medium text-[#555555]">Email Style</label>
                <select value={top10Style} onChange={(e) => setTop10Style(e.target.value)} className="w-full h-10 px-3 rounded-xl border border-[#E8E7E1] text-sm">
                  {EMAIL_STYLES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Call to Action</label>
                <Input value={top10Cta} onChange={(e) => setTop10Cta(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Number of Drafts (1–10)</label>
                <Input type="number" min={1} max={10} value={top10Count} onChange={(e) => setTop10Count(e.target.value)} />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" size="sm" onClick={() => setTop10Open(false)}>Cancel</Button>
              <Button size="sm" onClick={generateTop10}>Generate Drafts</Button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}

export default function OutreachPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-[#777777]">Loading AI Outreach...</div>}>
      <OutreachWorkspace />
    </Suspense>
  );
}
