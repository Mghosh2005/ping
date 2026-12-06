"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Kanban, List, MessageSquarePlus, Plus, Search, Tag, X } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { apiRequest } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/utils";
import type { PipelineContact, ProfessionalCard } from "@/types/ping";

export default function PipelinePage() {
  const [stages, setStages] = useState<string[]>([]);
  const [contacts, setContacts] = useState<PipelineContact[]>([]);
  const [viewMode, setViewMode] = useState<"kanban" | "table">("kanban");
  const [searchQ, setSearchQ] = useState("");
  const [tagFilter, setTagFilter] = useState("");
  const [selected, setSelected] = useState<PipelineContact | null>(null);

  const [addOpen, setAddOpen] = useState(false);
  const [profs, setProfs] = useState<ProfessionalCard[]>([]);
  const [newProfId, setNewProfId] = useState("");
  const [newStage, setNewStage] = useState("Saved");

  const [newNote, setNewNote] = useState("");
  const [nextActionInput, setNextActionInput] = useState("");
  const [nextActionDate, setNextActionDate] = useState("");
  const [tagsInput, setTagsInput] = useState("");
  const [draggingId, setDraggingId] = useState<string | null>(null);

  const loadPipeline = useCallback(async () => {
    const params = new URLSearchParams();
    if (searchQ) params.set("q", searchQ);
    if (tagFilter) params.set("tag", tagFilter);
    const res = await apiRequest<{ stages: string[]; contacts: PipelineContact[] }>(`/pipeline?${params.toString()}`);
    setStages(res.stages);
    setContacts(res.contacts);
    if (selected) {
      const refreshed = res.contacts.find((c) => c.id === selected.id) || null;
      setSelected(refreshed);
    }
  }, [searchQ, tagFilter, selected]);

  useEffect(() => {
    loadPipeline().catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchQ, tagFilter]);

  useEffect(() => {
    apiRequest<{ items: ProfessionalCard[] }>("/professionals/search?page_size=25")
      .then((r) => setProfs(r.items))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (selected) {
      setNextActionInput(selected.next_action || "");
      setNextActionDate(selected.next_action_date ? selected.next_action_date.slice(0, 10) : "");
      setTagsInput((selected.tags || []).join(", "));
    }
  }, [selected]);

  async function addContact() {
    if (!newProfId) return;
    await apiRequest("/pipeline", {
      method: "POST",
      body: JSON.stringify({ professional_id: newProfId, stage: newStage }),
    });
    setAddOpen(false);
    await loadPipeline();
  }

  async function moveStage(contactId: string, newStageVal: string) {
    setContacts((prev) => prev.map((c) => (c.id === contactId ? { ...c, stage: newStageVal } : c)));
    const updated = await apiRequest<PipelineContact>(`/pipeline/${contactId}`, {
      method: "PATCH",
      body: JSON.stringify({ stage: newStageVal }),
    });
    setContacts((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
    if (selected?.id === updated.id) setSelected(updated);
  }

  async function recordReply(contactId: string, sentiment: "positive" | "neutral" | "negative") {
    const updated = await apiRequest<PipelineContact>(`/pipeline/${contactId}`, {
      method: "PATCH",
      body: JSON.stringify({ reply_recorded: true, reply_sentiment: sentiment }),
    });
    setContacts((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
    setSelected(updated);
  }

  async function saveDetails() {
    if (!selected) return;
    const updated = await apiRequest<PipelineContact>(`/pipeline/${selected.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        next_action: nextActionInput,
        next_action_date: nextActionDate ? new Date(nextActionDate).toISOString() : null,
        tags: tagsInput.split(",").map((t) => t.trim()).filter(Boolean),
      }),
    });
    setContacts((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
    setSelected(updated);
  }

  async function toggleAllowFollowups(val: boolean) {
    if (!selected) return;
    const updated = await apiRequest<PipelineContact>(`/pipeline/${selected.id}`, {
      method: "PATCH",
      body: JSON.stringify({ allow_followups_after_meeting: val }),
    });
    setContacts((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
    setSelected(updated);
  }

  async function addNote() {
    if (!selected || !newNote.trim()) return;
    await apiRequest(`/pipeline/${selected.id}/notes`, {
      method: "POST",
      body: JSON.stringify({ content: newNote }),
    });
    setNewNote("");
    await loadPipeline();
  }

  return (
    <AppShell
      title="CRM Pipeline"
      subtitle="Manage relationships across 11 stages with drag-and-drop, notes, replies, and next actions."
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" onClick={() => setAddOpen(true)}>
            <Plus className="w-3.5 h-3.5" /> Add Contact
          </Button>
          <div className="flex items-center gap-1 bg-white border border-[#E8E7E1] rounded-xl p-1">
            <button
              type="button"
              onClick={() => setViewMode("kanban")}
              className={`px-2.5 py-1 rounded-lg text-xs font-medium flex items-center gap-1 ${viewMode === "kanban" ? "bg-[#F6D94C]" : ""}`}
            >
              <Kanban className="w-3.5 h-3.5" /> Board
            </button>
            <button
              type="button"
              onClick={() => setViewMode("table")}
              className={`px-2.5 py-1 rounded-lg text-xs font-medium flex items-center gap-1 ${viewMode === "table" ? "bg-[#F6D94C]" : ""}`}
            >
              <List className="w-3.5 h-3.5" /> Table
            </button>
          </div>
        </div>
      }
    >
      <div className="space-y-5">
        <div className="flex flex-wrap gap-3">
          <div className="relative flex-1 min-w-[220px] max-w-sm">
            <Search className="w-4 h-4 text-[#777777] absolute left-3 top-3" />
            <Input value={searchQ} onChange={(e) => setSearchQ(e.target.value)} placeholder="Search contacts, companies..." className="pl-9" />
          </div>
          <div className="relative w-48">
            <Tag className="w-4 h-4 text-[#777777] absolute left-3 top-3" />
            <Input value={tagFilter} onChange={(e) => setTagFilter(e.target.value)} placeholder="Filter by tag" className="pl-9" />
          </div>
        </div>

        {viewMode === "kanban" ? (
          <div className="flex gap-4 overflow-x-auto pb-4">
            {stages.map((stage) => {
              const items = contacts.filter((c) => c.stage === stage);
              return (
                <div
                  key={stage}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={() => {
                    if (draggingId) {
                      moveStage(draggingId, stage);
                      setDraggingId(null);
                    }
                  }}
                  className="w-72 shrink-0 bg-[#F3F2EC]/70 border border-[#E8E7E1] rounded-2xl p-3 space-y-2.5 min-h-[380px]"
                >
                  <div className="flex items-center justify-between px-1">
                    <span className="text-xs font-semibold text-[#171717]">{stage}</span>
                    <Badge variant="outline">{items.length}</Badge>
                  </div>

                  {items.map((c) => (
                    <div
                      key={c.id}
                      draggable
                      onDragStart={() => setDraggingId(c.id)}
                      onClick={() => setSelected(c)}
                      className="p-3.5 rounded-xl bg-white border border-[#E8E7E1] shadow-sm cursor-pointer hover:border-[#F6D94C] space-y-2"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="font-semibold text-xs">{c.professional?.full_name}</div>
                        {c.professional?.compatibility_score && (
                          <span className="text-[11px] font-semibold text-[#248A62]">{c.professional.compatibility_score}%</span>
                        )}
                      </div>
                      <div className="text-[11px] text-[#666666]">
                        {c.professional?.role} · {c.professional?.company}
                      </div>
                      {c.next_action && (
                        <div className="text-[11px] px-2 py-1 rounded-lg bg-[#FAFAF7] border border-[#E8E7E1]">
                          Next: {c.next_action}
                        </div>
                      )}
                      {c.reply_recorded && <Badge variant="success">Replied ({c.reply_sentiment})</Badge>}
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        ) : (
          <Card>
            <CardContent className="pt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E8E7E1] text-[#777777]">
                  <tr>
                    <th className="py-2.5 pr-4">Professional</th>
                    <th className="py-2.5 pr-4">Company</th>
                    <th className="py-2.5 pr-4">Compatibility</th>
                    <th className="py-2.5 pr-4">Stage</th>
                    <th className="py-2.5 pr-4">Next Action</th>
                    <th className="py-2.5 pr-4">Reply</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8E7E1]">
                  {contacts.map((c) => (
                    <tr key={c.id} className="hover:bg-[#FAFAF7] cursor-pointer" onClick={() => setSelected(c)}>
                      <td className="py-3 pr-4 font-semibold">{c.professional?.full_name}</td>
                      <td className="py-3 pr-4 text-[#555555]">{c.professional?.company}</td>
                      <td className="py-3 pr-4 font-semibold text-[#248A62]">{c.professional?.compatibility_score ?? 0}%</td>
                      <td className="py-3 pr-4"><Badge variant="yellow">{c.stage}</Badge></td>
                      <td className="py-3 pr-4 text-[#555555]">{c.next_action || "—"}</td>
                      <td className="py-3 pr-4">{c.reply_recorded ? `Yes (${c.reply_sentiment})` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}
      </div>

      {/* Contact Detail Drawer */}
      {selected && (
        <div className="fixed inset-0 z-50 bg-black/40 flex justify-end">
          <div className="bg-white w-full max-w-lg h-full p-6 overflow-y-auto space-y-5 shadow-2xl">
            <div className="flex items-start justify-between border-b border-[#E8E7E1] pb-4">
              <div>
                <h2 className="text-lg font-bold">{selected.professional?.full_name}</h2>
                <p className="text-xs text-[#666666]">
                  {selected.professional?.role} at {selected.professional?.company} · {selected.professional?.university}
                </p>
              </div>
              <button onClick={() => setSelected(null)} className="p-1.5 rounded-xl hover:bg-[#F5F4EE]">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Compatibility & Common Ground */}
            {selected.professional && (
              <div className="p-3.5 rounded-2xl bg-[#F6D94C]/20 border border-[#F6D94C]/60 space-y-2 text-xs">
                <div className="flex items-center justify-between font-semibold">
                  <span>Compatibility &amp; Common Ground</span>
                  <span className="text-[#248A62]">
                    {selected.professional.compatibility_score ?? 0}% Compatible · {selected.professional.relevance_score ?? 0}% Relevant
                  </span>
                </div>
                {selected.professional.reasons.length > 0 ? (
                  <div className="flex flex-wrap gap-1.5">
                    {selected.professional.reasons.map((r) => (
                      <Badge key={r} variant="outline" className="bg-white/80 text-[11px]">{r}</Badge>
                    ))}
                  </div>
                ) : (
                  <p className="text-[#555555]">{selected.professional.biography}</p>
                )}
              </div>
            )}

            {/* Stage Selector */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold">Pipeline Stage</label>
              <select
                value={selected.stage}
                onChange={(e) => moveStage(selected.id, e.target.value)}
                className="w-full h-10 px-3 rounded-xl border border-[#E8E7E1] bg-white text-sm"
              >
                {stages.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>

            {/* Record Reply */}
            <div className="p-3.5 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2">
              <div className="text-xs font-semibold flex items-center justify-between">
                <span>Manual Reply Tracking</span>
                {selected.followups_paused && <Badge variant="success">Follow-ups paused</Badge>}
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="success" onClick={() => recordReply(selected.id, "positive")}>
                  <CheckCircle2 className="w-3.5 h-3.5" /> Positive Reply
                </Button>
                <Button size="sm" variant="outline" onClick={() => recordReply(selected.id, "neutral")}>
                  Neutral Reply
                </Button>
                <Button size="sm" variant="outline" onClick={() => recordReply(selected.id, "negative")}>
                  Not Interested
                </Button>
              </div>
              <label className="flex items-center gap-2 text-[11px] text-[#555555] pt-1">
                <input
                  type="checkbox"
                  checked={selected.allow_followups_after_meeting}
                  onChange={(e) => toggleAllowFollowups(e.target.checked)}
                />
                Allow follow-ups even after a meeting is booked
              </label>
            </div>

            {/* Next Action & Tags */}
            <div className="space-y-3">
              <div className="grid sm:grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-medium text-[#555555]">Next Action</label>
                  <Input value={nextActionInput} onChange={(e) => setNextActionInput(e.target.value)} placeholder="e.g. Send coffee chat invite" />
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">Next Action Date</label>
                  <Input type="date" value={nextActionDate} onChange={(e) => setNextActionDate(e.target.value)} />
                </div>
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Tags (comma-separated)</label>
                <Input value={tagsInput} onChange={(e) => setTagsInput(e.target.value)} placeholder="AI, Alumni, High Priority" />
              </div>
              <Button size="sm" onClick={saveDetails}>Save Action &amp; Tags</Button>
            </div>

            {/* Notes */}
            <div className="space-y-2 border-t border-[#E8E7E1] pt-4">
              <div className="text-xs font-semibold">Notes</div>
              <Textarea rows={2} value={newNote} onChange={(e) => setNewNote(e.target.value)} placeholder="Add a relationship note..." />
              <Button size="sm" variant="outline" onClick={addNote}>
                <MessageSquarePlus className="w-3.5 h-3.5" /> Add Note
              </Button>
              <div className="space-y-2 pt-2">
                {selected.notes.map((n) => (
                  <div key={n.id} className="p-2.5 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] text-xs">
                    <div>{n.content}</div>
                    <div className="text-[10px] text-[#777777] mt-1">{formatDate(n.created_at)}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Follow-up Tasks & Meetings */}
            <div className="grid sm:grid-cols-2 gap-3 border-t border-[#E8E7E1] pt-4 text-xs">
              <div className="space-y-1.5">
                <div className="font-semibold">Follow-up Tasks</div>
                {selected.followup_tasks.length === 0 ? (
                  <p className="text-[#777777]">None yet.</p>
                ) : (
                  selected.followup_tasks.map((t) => (
                    <div key={t.id} className="p-2 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
                      Day {t.day_offset} · {t.status} {t.stop_reason ? `(${t.stop_reason})` : ""}
                    </div>
                  ))
                )}
              </div>
              <div className="space-y-1.5">
                <div className="font-semibold">Meetings</div>
                {selected.meetings.length === 0 ? (
                  <p className="text-[#777777]">No meetings booked.</p>
                ) : (
                  selected.meetings.map((m) => (
                    <div key={m.id} className="p-2 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
                      {m.title} · {m.status} ({formatDateTime(m.start_time)})
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Email History */}
            <div className="space-y-2 border-t border-[#E8E7E1] pt-4">
              <div className="text-xs font-semibold">Email History</div>
              {selected.email_history.map((e) => (
                <Link key={e.id} href={`/outreach?draft=${e.id}`} className="block p-2.5 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] text-xs hover:border-[#F6D94C]">
                  <div className="font-medium">{e.subject}</div>
                  <div className="text-[11px] text-[#777777]">Status: {e.status} · Step {e.sequence_step}</div>
                </Link>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Add Contact Modal */}
      {addOpen && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold">Add Professional to Pipeline</h3>
              <button onClick={() => setAddOpen(false)}><X className="w-4 h-4" /></button>
            </div>
            <select value={newProfId} onChange={(e) => setNewProfId(e.target.value)} className="w-full h-10 px-3 rounded-xl border border-[#E8E7E1] text-sm">
              <option value="">Select professional...</option>
              {profs.map((p) => <option key={p.id} value={p.id}>{p.full_name} ({p.company})</option>)}
            </select>
            <select value={newStage} onChange={(e) => setNewStage(e.target.value)} className="w-full h-10 px-3 rounded-xl border border-[#E8E7E1] text-sm">
              {stages.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
            <div className="flex justify-end gap-2">
              <Button variant="outline" size="sm" onClick={() => setAddOpen(false)}>Cancel</Button>
              <Button size="sm" onClick={addContact} disabled={!newProfId}>Add to CRM</Button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
