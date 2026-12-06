"use client";

import React, { useEffect, useState } from "react";
import { Calendar as CalendarIcon, CheckCircle2, Clock, Plus, RefreshCw, StickyNote } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { apiRequest, ApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import type { CalendarEventItem, ProfessionalCard } from "@/types/ping";

export default function CalendarPage() {
  const [events, setEvents] = useState<CalendarEventItem[]>([]);
  const [googleConnected, setGoogleConnected] = useState(false);
  const [googleConfigured, setGoogleConfigured] = useState(false);
  const [profs, setProfs] = useState<ProfessionalCard[]>([]);

  const [title, setTitle] = useState("Coffee chat");
  const [profId, setProfId] = useState("");
  const [startTime, setStartTime] = useState("");
  const [duration, setDuration] = useState("20");
  const [locationLink, setLocationLink] = useState("https://meet.google.com/");
  const [status, setStatus] = useState<"Proposed" | "Confirmed">("Proposed");

  const [activeNoteEventId, setActiveNoteEventId] = useState<string | null>(null);
  const [noteText, setNoteText] = useState("");
  const [actionItemsText, setActionItemsText] = useState("");
  const [outcomeInputs, setOutcomeInputs] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null);

  async function loadAll() {
    const [calRes, profRes] = await Promise.all([
      apiRequest<{ google_calendar_configured: boolean; google_calendar_connected: boolean; events: CalendarEventItem[] }>("/calendar/events"),
      apiRequest<{ items: ProfessionalCard[] }>("/professionals/search?page_size=25"),
    ]);
    setEvents(calRes.events);
    setGoogleConnected(calRes.google_calendar_connected);
    setGoogleConfigured(calRes.google_calendar_configured);
    setProfs(profRes.items);
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  async function createCoffeeChat(e: React.FormEvent) {
    e.preventDefault();
    if (!startTime) return;
    setMsg(null);
    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      await apiRequest("/calendar/events", {
        method: "POST",
        body: JSON.stringify({
          professional_id: profId || null,
          title,
          start_time: new Date(startTime).toISOString(),
          duration_minutes: Number(duration),
          timezone: tz,
          location_or_link: locationLink,
          status,
          sync_to_google: googleConnected,
        }),
      });
      setTitle("Coffee chat");
      setStartTime("");
      setMsg("Coffee chat scheduled!");
      await loadAll();
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Failed to create event");
    }
  }

  async function syncGoogleCalendar() {
    setMsg(null);
    try {
      const res = await apiRequest<{ imported_count: number }>("/calendar/sync", { method: "POST" });
      setMsg(`Synced Google Calendar (${res.imported_count} new events imported).`);
      await loadAll();
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Sync failed");
    }
  }

  async function updateEventStatus(id: string, newStatus: string) {
    await apiRequest(`/calendar/events/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: newStatus }),
    });
    await loadAll();
  }

  async function saveOutcome(id: string) {
    const outcome = outcomeInputs[id] || "";
    await apiRequest(`/calendar/events/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ outcome }),
    });
    setMsg("Meeting outcome saved.");
    await loadAll();
  }

  async function saveMeetingNotes(eventId: string) {
    if (!noteText.trim()) return;
    await apiRequest(`/calendar/events/${eventId}/notes`, {
      method: "POST",
      body: JSON.stringify({
        notes: noteText,
        action_items: actionItemsText.split(",").map((s) => s.trim()).filter(Boolean),
      }),
    });
    setNoteText("");
    setActionItemsText("");
    setActiveNoteEventId(null);
    await loadAll();
  }

  return (
    <AppShell
      title="Calendar & Coffee Chats"
      subtitle="Schedule chats, track outcomes, and record meeting notes."
      actions={
        googleConnected ? (
          <Button size="sm" variant="outline" onClick={syncGoogleCalendar}>
            <RefreshCw className="w-3.5 h-3.5" /> Sync Google Calendar
          </Button>
        ) : undefined
      }
    >
      <div className="grid lg:grid-cols-12 gap-6">
        {/* Schedule Form */}
        <div className="lg:col-span-4 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <Plus className="w-4 h-4" /> Schedule Coffee Chat
              </CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={createCoffeeChat} className="space-y-3">
                {msg && <div className="p-2.5 rounded-xl bg-[#248A62]/10 text-xs text-[#248A62]">{msg}</div>}
                <div>
                  <label className="text-xs font-medium text-[#555555]">Title</label>
                  <Input value={title} onChange={(e) => setTitle(e.target.value)} required />
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">Professional (optional)</label>
                  <select
                    value={profId}
                    onChange={(e) => setProfId(e.target.value)}
                    className="w-full h-10 px-3 rounded-xl border border-[#E8E7E1] bg-white text-sm"
                  >
                    <option value="">Select professional...</option>
                    {profs.map((p) => (
                      <option key={p.id} value={p.id}>{p.full_name} ({p.company})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">Date &amp; Time</label>
                  <Input type="datetime-local" value={startTime} onChange={(e) => setStartTime(e.target.value)} required />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="text-xs font-medium text-[#555555]">Duration (min)</label>
                    <select value={duration} onChange={(e) => setDuration(e.target.value)} className="w-full h-10 px-3 rounded-xl border border-[#E8E7E1] bg-white text-sm">
                      <option value="15">15 min</option>
                      <option value="20">20 min</option>
                      <option value="30">30 min</option>
                      <option value="45">45 min</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-xs font-medium text-[#555555]">State</label>
                    <select value={status} onChange={(e) => setStatus(e.target.value as "Proposed" | "Confirmed")} className="w-full h-10 px-3 rounded-xl border border-[#E8E7E1] bg-white text-sm">
                      <option value="Proposed">Proposed</option>
                      <option value="Confirmed">Confirmed</option>
                    </select>
                  </div>
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">Location / Video Link</label>
                  <Input value={locationLink} onChange={(e) => setLocationLink(e.target.value)} />
                </div>
                <Button type="submit" className="w-full">Create Coffee Chat</Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-5 text-xs space-y-1.5">
              <div className="font-semibold">Google Calendar Sync</div>
              <div className="text-[#666666]">
                {googleConnected
                  ? "Connected — new events sync to Google Calendar automatically."
                  : googleConfigured
                  ? "Google Calendar is configured on the server; connect your Google account in Settings."
                  : "Google OAuth credentials are not configured; meetings are stored in PING Calendar."}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Events List */}
        <div className="lg:col-span-8 space-y-4">
          {events.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center text-sm text-[#777777]">
                <CalendarIcon className="w-8 h-8 mx-auto text-[#F6D94C] mb-2" />
                No coffee chats scheduled yet. Create your first meeting on the left.
              </CardContent>
            </Card>
          ) : (
            events.map((ev) => (
              <Card key={ev.id}>
                <CardContent className="pt-5 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h3 className="font-semibold text-base">{ev.title}</h3>
                      <div className="text-xs text-[#666666] flex items-center gap-3 mt-1">
                        <span className="flex items-center gap-1"><Clock className="w-3.5 h-3.5" /> {formatDateTime(ev.start_time)} ({ev.duration_minutes}m)</span>
                        {ev.professional_name && <span>with {ev.professional_name} ({ev.professional_company})</span>}
                      </div>
                    </div>
                    <Badge variant={ev.status === "Completed" ? "success" : ev.status === "Confirmed" ? "yellow" : "outline"}>
                      {ev.status}
                    </Badge>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {["Proposed", "Confirmed", "Completed", "Cancelled"].map((st) => (
                      <Button
                        key={st}
                        size="sm"
                        variant={ev.status === st ? "secondary" : "outline"}
                        onClick={() => updateEventStatus(ev.id, st)}
                      >
                        {st}
                      </Button>
                    ))}
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => setActiveNoteEventId(activeNoteEventId === ev.id ? null : ev.id)}
                    >
                      <StickyNote className="w-3.5 h-3.5" /> Add Notes
                    </Button>
                  </div>

                  {/* Outcome Recording */}
                  <div className="flex gap-2 items-center">
                    <Input
                      className="h-8 text-xs"
                      value={outcomeInputs[ev.id] ?? ev.outcome ?? ""}
                      onChange={(e) => setOutcomeInputs((prev) => ({ ...prev, [ev.id]: e.target.value }))}
                      placeholder="Record meeting outcome (e.g. Offered referral for SWE role)"
                    />
                    <Button size="sm" variant="outline" onClick={() => saveOutcome(ev.id)}>
                      Save Outcome
                    </Button>
                  </div>

                  {activeNoteEventId === ev.id && (
                    <div className="p-3.5 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2.5">
                      <Textarea rows={3} value={noteText} onChange={(e) => setNoteText(e.target.value)} placeholder="Key takeaways from this conversation..." />
                      <Input value={actionItemsText} onChange={(e) => setActionItemsText(e.target.value)} placeholder="Action items (comma-separated)" />
                      <Button size="sm" onClick={() => saveMeetingNotes(ev.id)}>
                        <CheckCircle2 className="w-3.5 h-3.5" /> Save Meeting Notes
                      </Button>
                    </div>
                  )}

                  {ev.notes.length > 0 && (
                    <div className="space-y-1.5 pt-2 border-t border-[#E8E7E1]">
                      {ev.notes.map((n) => (
                        <div key={n.id} className="p-2.5 rounded-xl bg-[#FAFAF7] text-xs">
                          <div>{n.notes}</div>
                          {n.action_items.length > 0 && (
                            <div className="text-[11px] text-[#248A62] mt-1">
                              Action items: {n.action_items.join(" · ")}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      </div>
    </AppShell>
  );
}
