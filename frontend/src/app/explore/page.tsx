"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Bookmark, Building2, Flag, GraduationCap, MapPin, Search, Send, Sparkles, Trash2, X } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { apiRequest } from "@/lib/api";
import { getInitials } from "@/lib/utils";
import type { ProfessionalCard } from "@/types/ping";

interface SearchResponse {
  items: ProfessionalCard[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

interface SavedSearchItem {
  id: string;
  name: string;
  query_text: string;
  filters: Record<string, string>;
}

export default function ExplorePage() {
  const router = useRouter();
  const [nlQuery, setNlQuery] = useState("");
  const [parsedFilters, setParsedFilters] = useState<Record<string, unknown> | null>(null);

  const [nameFilter, setNameFilter] = useState("");
  const [company, setCompany] = useState("");
  const [university, setUniversity] = useState("");
  const [role, setRole] = useState("");
  const [industry, setIndustry] = useState("");
  const [location, setLocation] = useState("");
  const [skill, setSkill] = useState("");
  const [interest, setInterest] = useState("");
  const [minExp, setMinExp] = useState("");
  const [minCompat, setMinCompat] = useState("");
  const [sortBy, setSortBy] = useState("compatibility");
  const [page, setPage] = useState(1);

  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [savedSearches, setSavedSearches] = useState<SavedSearchItem[]>([]);
  const [savedIds, setSavedIds] = useState<Set<string>>(new Set());
  const [selectedProf, setSelectedProf] = useState<ProfessionalCard | null>(null);
  const [draftingId, setDraftingId] = useState<string | null>(null);

  const [reportTarget, setReportTarget] = useState<ProfessionalCard | null>(null);
  const [reportReason, setReportReason] = useState("");
  const [toast, setToast] = useState<string | null>(null);

  const runSearch = useCallback(
    async (targetPage = page) => {
      setLoading(true);
      try {
        const params = new URLSearchParams();
        if (nameFilter) params.set("name", nameFilter);
        if (company) params.set("company", company);
        if (university) params.set("university", university);
        if (role) params.set("role", role);
        if (industry) params.set("industry", industry);
        if (location) params.set("location", location);
        if (skill) params.set("skill", skill);
        if (interest) params.set("interest", interest);
        if (minExp) params.set("min_experience", minExp);
        if (minCompat) params.set("min_compatibility", minCompat);
        params.set("sort_by", sortBy);
        params.set("page", String(targetPage));
        params.set("page_size", "12");
        const res = await apiRequest<SearchResponse>(`/professionals/search?${params.toString()}`);
        setData(res);
      } finally {
        setLoading(false);
      }
    },
    [nameFilter, company, university, role, industry, location, skill, interest, minExp, minCompat, sortBy, page]
  );

  useEffect(() => {
    runSearch(1);
    apiRequest<SavedSearchItem[]>("/professionals/saved-searches").then(setSavedSearches).catch(() => {});
    apiRequest<ProfessionalCard[]>("/saved-professionals")
      .then((list) => setSavedIds(new Set(list.map((p) => p.id))))
      .catch(() => {});
  }, [runSearch]);

  async function handleNaturalSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!nlQuery.trim()) return;
    setLoading(true);
    try {
      const res = await apiRequest<{ parsed_filters: Record<string, unknown>; items: ProfessionalCard[]; total: number }>(
        "/professionals/natural-search",
        {
          method: "POST",
          body: JSON.stringify({ query: nlQuery }),
        }
      );
      setParsedFilters(res.parsed_filters);
      setData({ items: res.items, total: res.total, page: 1, page_size: 30, total_pages: 1 });
    } finally {
      setLoading(false);
    }
  }

  async function saveCurrentSearch() {
    const label = nlQuery.trim() || [nameFilter, company, role, university, location].filter(Boolean).join(" · ") || "Custom Search";
    const created = await apiRequest<SavedSearchItem>("/professionals/saved-searches", {
      method: "POST",
      body: JSON.stringify({
        name: label.slice(0, 80),
        query_text: nlQuery,
        filters: { nameFilter, company, university, role, industry, location, skill, interest, minExp, minCompat },
      }),
    });
    setSavedSearches((prev) => [created, ...prev]);
    setToast("Search saved.");
  }

  async function deleteSavedSearch(id: string) {
    await apiRequest(`/professionals/saved-searches/${id}`, { method: "DELETE" });
    setSavedSearches((prev) => prev.filter((s) => s.id !== id));
  }

  async function handleFirstMove(profId: string) {
    setDraftingId(profId);
    try {
      const draft = await apiRequest<{ id: string }>("/outreach/generate", {
        method: "POST",
        body: JSON.stringify({ professional_id: profId, style: "professional", cta: "15-minute coffee chat" }),
      });
      router.push(`/outreach?draft=${draft.id}`);
    } finally {
      setDraftingId(null);
    }
  }

  async function handleSaveProf(profId: string) {
    await apiRequest("/saved-professionals", {
      method: "POST",
      body: JSON.stringify({ professional_id: profId }),
    });
    setSavedIds((prev) => new Set(prev).add(profId));
    setToast("Professional saved.");
  }

  async function submitAbuseReport() {
    if (!reportTarget || !reportReason.trim()) return;
    await apiRequest("/ethics/abuse-reports", {
      method: "POST",
      body: JSON.stringify({
        professional_id: reportTarget.id,
        category: "profile_correction_or_abuse",
        description: reportReason,
      }),
    });
    setReportTarget(null);
    setReportReason("");
    setToast("Report submitted to moderation queue.");
  }

  return (
    <AppShell title="Explore Directory" subtitle="Search professionals with combined filters or plain-English AI queries.">
      <div className="space-y-5">
        {toast && (
          <div className="p-3 rounded-xl bg-[#248A62]/10 border border-[#248A62]/30 text-xs text-[#248A62] flex items-center justify-between">
            <span>{toast}</span>
            <button onClick={() => setToast(null)} className="underline">Dismiss</button>
          </div>
        )}

        {/* Natural Language Search Bar */}
        <Card>
          <CardContent className="pt-5 space-y-4">
            <form onSubmit={handleNaturalSearch} className="flex flex-col sm:flex-row gap-2.5">
              <div className="relative flex-1">
                <Sparkles className="w-4 h-4 text-[#777777] absolute left-3.5 top-3" />
                <Input
                  value={nlQuery}
                  onChange={(e) => setNlQuery(e.target.value)}
                  placeholder='Try: "ML engineers at Stripe from Stanford in San Francisco"'
                  className="pl-10"
                />
              </div>
              <Button type="submit" disabled={loading}>
                <Search className="w-4 h-4" /> AI Search
              </Button>
              <Button type="button" variant="outline" onClick={saveCurrentSearch}>
                Save Search
              </Button>
            </form>

            {parsedFilters && (
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="text-[#777777]">Parsed filters:</span>
                {Object.entries(parsedFilters)
                  .filter(([, v]) => v !== null && (!Array.isArray(v) || v.length > 0))
                  .map(([k, v]) => (
                    <Badge key={k} variant="yellow">
                      {k}: {Array.isArray(v) ? v.join(", ") : String(v)}
                    </Badge>
                  ))}
                <button
                  type="button"
                  onClick={() => {
                    setParsedFilters(null);
                    setNlQuery("");
                    runSearch(1);
                  }}
                  className="text-[#777777] hover:text-[#171717] underline"
                >
                  Clear AI filter
                </button>
              </div>
            )}

            {/* All Combined Filters */}
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-2.5">
              <Input placeholder="Name" value={nameFilter} onChange={(e) => setNameFilter(e.target.value)} />
              <Input placeholder="Company" value={company} onChange={(e) => setCompany(e.target.value)} />
              <Input placeholder="Role / Job title" value={role} onChange={(e) => setRole(e.target.value)} />
              <Input placeholder="University" value={university} onChange={(e) => setUniversity(e.target.value)} />
              <Input placeholder="Industry" value={industry} onChange={(e) => setIndustry(e.target.value)} />
              <Input placeholder="Location" value={location} onChange={(e) => setLocation(e.target.value)} />
              <Input placeholder="Skill (e.g. Python)" value={skill} onChange={(e) => setSkill(e.target.value)} />
              <Input placeholder="Interest (e.g. AI)" value={interest} onChange={(e) => setInterest(e.target.value)} />
              <Input type="number" min={0} placeholder="Min exp (yrs)" value={minExp} onChange={(e) => setMinExp(e.target.value)} />
              <Input type="number" min={0} max={100} placeholder="Min match %" value={minCompat} onChange={(e) => setMinCompat(e.target.value)} />
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="h-10 px-3 rounded-xl border border-[#E8E7E1] bg-white text-sm col-span-2"
              >
                <option value="compatibility">Sort: Compatibility Score</option>
                <option value="relevance">Sort: Career Relevance</option>
                <option value="experience">Sort: Experience Years</option>
                <option value="name">Sort: Name (A–Z)</option>
              </select>
            </div>

            {savedSearches.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <span className="text-xs text-[#777777]">Saved searches:</span>
                {savedSearches.map((s) => (
                  <span
                    key={s.id}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#FAFAF7] border border-[#E8E7E1] text-xs"
                  >
                    <button
                      type="button"
                      onClick={() => {
                        const f = s.filters || {};
                        setNameFilter(f.nameFilter || "");
                        setCompany(f.company || "");
                        setUniversity(f.university || "");
                        setRole(f.role || "");
                        setIndustry(f.industry || "");
                        setLocation(f.location || "");
                        setSkill(f.skill || "");
                        setInterest(f.interest || "");
                        setMinExp(f.minExp || "");
                        setMinCompat(f.minCompat || "");
                        setNlQuery(s.query_text || "");
                      }}
                      className="hover:underline"
                    >
                      {s.name}
                    </button>
                    <button type="button" onClick={() => deleteSavedSearch(s.id)} aria-label="Delete saved search" className="text-[#999999] hover:text-red-600">
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Results Header & Pagination */}
        <div className="flex items-center justify-between text-xs text-[#777777]">
          <span>{loading ? "Searching..." : `${data?.total ?? 0} matching professionals`}</span>
          {data && data.total_pages > 1 && (
            <div className="flex items-center gap-2">
              <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => { setPage((p) => p - 1); runSearch(page - 1); }}>
                Prev
              </Button>
              <span>Page {data.page} / {data.total_pages}</span>
              <Button size="sm" variant="outline" disabled={page >= data.total_pages} onClick={() => { setPage((p) => p + 1); runSearch(page + 1); }}>
                Next
              </Button>
            </div>
          )}
        </div>

        {/* Results Grid */}
        {!loading && (data?.items || []).length === 0 ? (
          <Card>
            <CardContent className="py-12 text-center text-sm text-[#777777]">
              No professionals matched those filters. Try broadening your search criteria.
            </CardContent>
          </Card>
        ) : (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {(data?.items || []).map((prof) => {
              const isSaved = savedIds.has(prof.id);
              return (
                <Card key={prof.id} className="hover:border-[#F6D94C] transition flex flex-col justify-between">
                  <CardContent className="pt-5 space-y-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="w-11 h-11 rounded-2xl bg-[#F6D94C] flex items-center justify-center font-bold text-sm shrink-0">
                          {getInitials(prof.full_name)}
                        </div>
                        <div className="min-w-0">
                          <button
                            type="button"
                            onClick={() => setSelectedProf(prof)}
                            className="font-semibold text-sm hover:underline truncate block text-left"
                          >
                            {prof.full_name}
                          </button>
                          <div className="text-xs text-[#666666] truncate">{prof.role}</div>
                        </div>
                      </div>
                      <div className="flex flex-col items-end gap-1 shrink-0">
                        <Badge variant="success">{prof.compatibility_score ?? 0}% match</Badge>
                        <span className="text-[10px] text-[#777777]">Rel: {prof.relevance_score ?? 0}%</span>
                      </div>
                    </div>

                    <div className="space-y-1 text-xs text-[#555555]">
                      <div className="flex items-center gap-1.5"><Building2 className="w-3.5 h-3.5 text-[#777777]" /> {prof.company} · {prof.industry}</div>
                      <div className="flex items-center gap-1.5"><GraduationCap className="w-3.5 h-3.5 text-[#777777]" /> {prof.university}</div>
                      <div className="flex items-center gap-1.5"><MapPin className="w-3.5 h-3.5 text-[#777777]" /> {prof.location}</div>
                    </div>

                    <div className="flex flex-wrap gap-1.5">
                      {prof.skills.slice(0, 4).map((sk) => (
                        <Badge key={sk} variant="default">{sk}</Badge>
                      ))}
                    </div>

                    {prof.reasons.length > 0 && (
                      <div className="p-2.5 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] text-[11px] text-[#555555]">
                        {prof.reasons[0]}
                      </div>
                    )}

                    <div className="flex items-center gap-2 pt-2">
                      <Button size="sm" variant={isSaved ? "success" : "outline"} onClick={() => handleSaveProf(prof.id)}>
                        <Bookmark className="w-3.5 h-3.5" /> {isSaved ? "Saved" : "Save"}
                      </Button>
                      <Button
                        size="sm"
                        className="flex-1"
                        disabled={draftingId === prof.id}
                        onClick={() => handleFirstMove(prof.id)}
                      >
                        <Send className="w-3.5 h-3.5" /> {draftingId === prof.id ? "Drafting..." : "First Move"}
                      </Button>
                      <button
                        type="button"
                        onClick={() => setReportTarget(prof)}
                        title="Report profile issue"
                        className="p-2 rounded-xl text-[#999999] hover:text-[#171717] hover:bg-[#F5F4EE]"
                      >
                        <Flag className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}
      </div>

      {/* Full Profile & Match Explanation Modal */}
      {selectedProf && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-xl w-full p-6 space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-xl font-bold">{selectedProf.full_name}</h2>
                <p className="text-sm text-[#666666]">{selectedProf.role} at {selectedProf.company}</p>
              </div>
              <button onClick={() => setSelectedProf(null)} className="p-1.5 rounded-xl hover:bg-[#F5F4EE]">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
                <div className="text-[#777777]">Compatibility Score</div>
                <div className="text-lg font-bold text-[#248A62]">{selectedProf.compatibility_score}%</div>
              </div>
              <div className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
                <div className="text-[#777777]">Professional Relevance</div>
                <div className="text-lg font-bold">{selectedProf.relevance_score}%</div>
              </div>
            </div>

            <p className="text-sm text-[#444444] leading-relaxed">{selectedProf.biography}</p>

            {selectedProf.reasons.length > 0 && (
              <div>
                <div className="text-xs font-semibold mb-1.5">Why PING recommends {selectedProf.full_name.split(" ")[0]}</div>
                <ul className="space-y-1 text-xs text-[#555555]">
                  {selectedProf.reasons.map((r) => (
                    <li key={r} className="px-3 py-1.5 rounded-xl bg-[#F6D94C]/25">{r}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="text-[11px] text-[#777777]">
              Source: {selectedProf.source_label} · Status: {selectedProf.verification_status}
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setSelectedProf(null)}>Close</Button>
              <Button onClick={() => handleFirstMove(selectedProf.id)}>Make First Move</Button>
            </div>
          </div>
        </div>
      )}

      {/* Ethics / Abuse Report Modal */}
      {reportTarget && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold">Report Profile or Request Correction</h3>
              <button onClick={() => setReportTarget(null)}><X className="w-4 h-4" /></button>
            </div>
            <p className="text-xs text-[#666666]">Reporting: {reportTarget.full_name} ({reportTarget.company})</p>
            <Textarea
              rows={3}
              value={reportReason}
              onChange={(e) => setReportReason(e.target.value)}
              placeholder="Describe inaccurate info, spam, or removal concern..."
            />
            <div className="flex justify-end gap-2">
              <Button variant="outline" size="sm" onClick={() => setReportTarget(null)}>Cancel</Button>
              <Button size="sm" onClick={submitAbuseReport}>Submit Report</Button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
