"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Archive, HeartHandshake, Kanban, RotateCcw, Send, X } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { apiRequest } from "@/lib/api";
import { formatDate, getInitials } from "@/lib/utils";
import type { MatchRecord } from "@/types/ping";

export default function MatchesPage() {
  const router = useRouter();
  const [matches, setMatches] = useState<MatchRecord[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [selectedMatch, setSelectedMatch] = useState<MatchRecord | null>(null);
  const [loading, setLoading] = useState(true);

  const loadMatches = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiRequest<MatchRecord[]>(`/matches?include_archived=${showArchived}`);
      setMatches(showArchived ? data.filter((m) => m.is_archived) : data.filter((m) => !m.is_archived));
    } finally {
      setLoading(false);
    }
  }, [showArchived]);

  useEffect(() => {
    loadMatches();
  }, [loadMatches]);

  async function makeFirstMove(profId: string) {
    const draft = await apiRequest<{ id: string }>("/outreach/generate", {
      method: "POST",
      body: JSON.stringify({ professional_id: profId, style: "friendly", cta: "15-minute coffee chat" }),
    });
    router.push(`/outreach?draft=${draft.id}`);
  }

  async function saveToPipeline(profId: string) {
    await apiRequest("/pipeline", {
      method: "POST",
      body: JSON.stringify({ professional_id: profId, stage: "Saved" }),
    });
    router.push("/pipeline");
  }

  async function toggleArchive(matchId: string, archived: boolean) {
    await apiRequest(`/matches/${matchId}/archive?archived=${archived}`, { method: "POST" });
    setMatches((prev) => prev.filter((m) => m.match_id !== matchId));
  }

  return (
    <AppShell
      title="Matches"
      subtitle="Mutual likes — remember, matching is never required to send a First Move."
      actions={
        <Button size="sm" variant={showArchived ? "secondary" : "outline"} onClick={() => setShowArchived((v) => !v)}>
          <Archive className="w-3.5 h-3.5" /> {showArchived ? "Active Matches" : "Archived"}
        </Button>
      }
    >
      {loading ? (
        <div className="text-sm text-[#777777]">Loading matches...</div>
      ) : matches.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center space-y-3">
            <HeartHandshake className="w-8 h-8 mx-auto text-[#F6D94C]" />
            <h3 className="text-base font-semibold">
              {showArchived ? "No archived matches" : "No mutual matches yet"}
            </h3>
            <p className="text-sm text-[#777777] max-w-md mx-auto">
              Swipe right in Discover to build mutual matches, or reach out to anyone immediately via Explore.
            </p>
            <div className="flex justify-center gap-2 pt-2">
              <Button onClick={() => router.push("/discover")}>Go to Discover</Button>
              <Button variant="outline" onClick={() => router.push("/explore")}>Explore Directory</Button>
            </div>
          </CardContent>
        </Card>
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {matches.map((m) => (
            <Card key={m.match_id}>
              <CardContent className="pt-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <div className="w-11 h-11 rounded-2xl bg-[#F6D94C] flex items-center justify-center font-bold text-sm">
                      {getInitials(m.professional.full_name)}
                    </div>
                    <div>
                      <button
                        type="button"
                        onClick={() => setSelectedMatch(m)}
                        className="font-semibold text-sm hover:underline text-left"
                      >
                        {m.professional.full_name}
                      </button>
                      <div className="text-xs text-[#666666]">{m.professional.role} · {m.professional.company}</div>
                    </div>
                  </div>
                  <Badge variant="success">{m.compatibility_score}%</Badge>
                </div>

                <div className="text-[11px] text-[#777777]">Matched {formatDate(m.matched_at)}</div>

                {m.shared_reasons.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {m.shared_reasons.slice(0, 3).map((r) => (
                      <Badge key={r} variant="yellow">{r}</Badge>
                    ))}
                  </div>
                )}

                <div className="flex items-center gap-2 pt-2">
                  <Button size="sm" className="flex-1" onClick={() => makeFirstMove(m.professional.id)}>
                    <Send className="w-3.5 h-3.5" /> First Move
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => saveToPipeline(m.professional.id)} title="Save to Pipeline">
                    <Kanban className="w-3.5 h-3.5" />
                  </Button>
                  {showArchived ? (
                    <Button size="sm" variant="ghost" onClick={() => toggleArchive(m.match_id, false)} title="Restore Match">
                      <RotateCcw className="w-3.5 h-3.5" />
                    </Button>
                  ) : (
                    <Button size="sm" variant="ghost" onClick={() => toggleArchive(m.match_id, true)} title="Archive Match">
                      <Archive className="w-3.5 h-3.5" />
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {selectedMatch && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-lg w-full p-6 space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-lg font-bold">{selectedMatch.professional.full_name}</h2>
                <p className="text-xs text-[#666666]">
                  {selectedMatch.professional.role} at {selectedMatch.professional.company} · {selectedMatch.professional.university}
                </p>
              </div>
              <button onClick={() => setSelectedMatch(null)}><X className="w-5 h-5" /></button>
            </div>
            <p className="text-sm text-[#444444]">{selectedMatch.professional.biography}</p>
            <div className="flex flex-wrap gap-1.5">
              {selectedMatch.professional.skills.map((s) => <Badge key={s}>{s}</Badge>)}
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" size="sm" onClick={() => setSelectedMatch(null)}>Close</Button>
              <Button size="sm" onClick={() => makeFirstMove(selectedMatch.professional.id)}>Make First Move</Button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
