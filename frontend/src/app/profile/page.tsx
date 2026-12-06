"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Download, ExternalLink, FileText, RefreshCw, Save, Trash2, Upload } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { apiRequest, ApiError, API_BASE } from "@/lib/api";
import { getInitials } from "@/lib/utils";
import type { ResumeRecord, UserProfileData } from "@/types/ping";

export default function ProfilePage() {
  const [profile, setProfile] = useState<UserProfileData | null>(null);
  const [resumes, setResumes] = useState<ResumeRecord[]>([]);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const [fullName, setFullName] = useState("");
  const [photoUrl, setPhotoUrl] = useState("");
  const [headline, setHeadline] = useState("");
  const [company, setCompany] = useState("");
  const [designation, setDesignation] = useState("");
  const [university, setUniversity] = useState("");
  const [degree, setDegree] = useState("");
  const [gradYear, setGradYear] = useState("");
  const [location, setLocation] = useState("");
  const [hometown, setHometown] = useState("");
  const [skills, setSkills] = useState("");
  const [interests, setInterests] = useState("");
  const [extracurriculars, setExtracurriculars] = useState("");
  const [projectsText, setProjectsText] = useState("");
  const [experienceText, setExperienceText] = useState("");
  const [objectives, setObjectives] = useState("");
  const [visibility, setVisibility] = useState<"public" | "connections" | "private">("connections");
  const [targetCompanies, setTargetCompanies] = useState("");

  async function loadAll() {
    const p = await apiRequest<UserProfileData>("/profile");
    setProfile(p);
    setFullName(p.full_name);
    setPhotoUrl(p.photo_url || "");
    setHeadline(p.headline);
    setCompany(p.current_company);
    setDesignation(p.designation);
    setUniversity(p.university);
    setDegree(p.degree);
    setGradYear(p.graduation_year ? String(p.graduation_year) : "");
    setLocation(p.current_location);
    setHometown(p.hometown);
    setSkills(p.skills.join(", "));
    setInterests(p.interests.join(", "));
    setExtracurriculars((p.extracurriculars || []).join(", "));
    setProjectsText(
      (p.projects || []).map((pr) => `${pr.name || ""}${pr.summary ? `: ${pr.summary}` : ""}`).filter(Boolean).join("\n")
    );
    setExperienceText(
      (p.experience_history || []).map((ex) => ex.summary || `${ex.role || ""} at ${ex.company || ""}`).filter(Boolean).join("\n")
    );
    setObjectives(p.career_objectives);
    setVisibility(p.visibility);
    setTargetCompanies((p.preferences?.target_companies || []).join(", "));

    const r = await apiRequest<ResumeRecord[]>("/resumes");
    setResumes(r);
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  async function saveProfile(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      const parsedProjects = projectsText
        .split("\n")
        .map((l) => l.trim())
        .filter(Boolean)
        .map((l) => {
          const [name, ...rest] = l.split(":");
          return { name: name.trim(), summary: rest.join(":").trim() || l };
        });
      const parsedExp = experienceText
        .split("\n")
        .map((l) => l.trim())
        .filter(Boolean)
        .map((l) => ({ company: l.slice(0, 80), role: "", duration: "", summary: l }));

      await apiRequest("/profile", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName,
          photo_url: photoUrl || null,
          headline,
          current_company: company,
          designation,
          university,
          degree,
          graduation_year: gradYear ? Number(gradYear) : null,
          current_location: location,
          hometown,
          skills: skills.split(",").map((s) => s.trim()).filter(Boolean),
          interests: interests.split(",").map((s) => s.trim()).filter(Boolean),
          extracurriculars: extracurriculars.split(",").map((s) => s.trim()).filter(Boolean),
          projects: parsedProjects,
          experience_history: parsedExp,
          career_objectives: objectives,
          visibility,
        }),
      });
      await apiRequest("/profile/preferences", {
        method: "PATCH",
        body: JSON.stringify({
          target_companies: targetCompanies.split(",").map((s) => s.trim()).filter(Boolean),
          career_goals: objectives,
        }),
      });
      setMsg("Profile saved & matching embeddings updated.");
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Failed to save profile");
    } finally {
      setSaving(false);
    }
  }

  async function uploadNewResume(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    const created = await apiRequest<ResumeRecord>("/resumes/upload", { method: "POST", body: form });
    setResumes((prev) => [created, ...prev]);
    setMsg("Resume uploaded and parsed.");
  }

  async function reprocessResume(id: string) {
    const updated = await apiRequest<ResumeRecord>(`/resumes/${id}/reprocess`, { method: "POST" });
    setResumes((prev) => prev.map((r) => (r.id === id ? updated : r)));
    setMsg("Resume reprocessed cleanly.");
  }

  async function deleteResume(id: string) {
    await apiRequest(`/resumes/${id}`, { method: "DELETE" });
    setResumes((prev) => prev.filter((r) => r.id !== id));
  }

  const backendOrigin = API_BASE.replace(/\/api\/v1$/, "");

  return (
    <AppShell
      title="Profile & Resume"
      subtitle="Keep your verified background accurate for matching and AI outreach."
      actions={
        profile?.user_id && visibility === "public" ? (
          <Link href={`/p/${profile.user_id}`}>
            <Button size="sm" variant="outline">
              <ExternalLink className="w-3.5 h-3.5" /> View Public Profile
            </Button>
          </Link>
        ) : undefined
      }
    >
      <div className="grid lg:grid-cols-3 gap-6">
        <form onSubmit={saveProfile} className="lg:col-span-2 space-y-6">
          {msg && (
            <div className="p-3 rounded-xl bg-[#248A62]/10 border border-[#248A62]/30 text-xs text-[#248A62] flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" /> {msg}
            </div>
          )}

          <Card>
            <CardHeader>
              <div className="flex items-center gap-4">
                {photoUrl ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={photoUrl} alt={fullName || "Avatar"} className="w-14 h-14 rounded-2xl object-cover border border-[#E8E7E1]" />
                ) : (
                  <div className="w-14 h-14 rounded-2xl bg-[#F6D94C] flex items-center justify-center font-bold text-lg">
                    {getInitials(fullName || profile?.email || "P")}
                  </div>
                )}
                <div>
                  <CardTitle>Personal &amp; Career Details</CardTitle>
                  <p className="text-xs text-[#777777] mt-0.5">Verified profile attributes power explainable matching.</p>
                </div>
              </div>
            </CardHeader>
            <CardContent className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-medium text-[#555555]">Full Name</label>
                <Input value={fullName} onChange={(e) => setFullName(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Photo URL</label>
                <Input value={photoUrl} onChange={(e) => setPhotoUrl(e.target.value)} placeholder="https://..." />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-[#555555]">Headline</label>
                <Input value={headline} onChange={(e) => setHeadline(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Current Company</label>
                <Input value={company} onChange={(e) => setCompany(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Designation / Role</label>
                <Input value={designation} onChange={(e) => setDesignation(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">University</label>
                <Input value={university} onChange={(e) => setUniversity(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Degree &amp; Grad Year</label>
                <div className="flex gap-2">
                  <Input value={degree} onChange={(e) => setDegree(e.target.value)} />
                  <Input className="w-24" value={gradYear} onChange={(e) => setGradYear(e.target.value)} />
                </div>
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Current Location</label>
                <Input value={location} onChange={(e) => setLocation(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Hometown</label>
                <Input value={hometown} onChange={(e) => setHometown(e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-[#555555]">Skills</label>
                <Input value={skills} onChange={(e) => setSkills(e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-[#555555]">Interests</label>
                <Input value={interests} onChange={(e) => setInterests(e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-[#555555]">Extracurriculars</label>
                <Input value={extracurriculars} onChange={(e) => setExtracurriculars(e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-[#555555]">Experience (one entry per line)</label>
                <Textarea rows={3} value={experienceText} onChange={(e) => setExperienceText(e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-[#555555]">Projects (Name: summary, one per line)</label>
                <Textarea rows={3} value={projectsText} onChange={(e) => setProjectsText(e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-[#555555]">Target Companies</label>
                <Input value={targetCompanies} onChange={(e) => setTargetCompanies(e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-[#555555]">Career Objectives</label>
                <Textarea rows={3} value={objectives} onChange={(e) => setObjectives(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Profile Visibility</label>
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
              <div>
                <label className="text-xs font-medium text-[#555555]">Public Profile URL</label>
                <Input readOnly value={profile?.public_profile_url || ""} className="bg-[#FAFAF7]" />
              </div>
            </CardContent>
          </Card>

          <Button type="submit" disabled={saving}>
            <Save className="w-4 h-4" /> {saving ? "Saving..." : "Save Profile Changes"}
          </Button>
        </form>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center justify-between">
                <span>Resumes</span>
                <label className="cursor-pointer">
                  <input type="file" accept=".pdf,application/pdf" className="hidden" onChange={uploadNewResume} />
                  <span className="inline-flex items-center gap-1 text-xs font-semibold px-3 py-1.5 rounded-xl bg-[#F6D94C] text-[#171717]">
                    <Upload className="w-3.5 h-3.5" /> Upload PDF
                  </span>
                </label>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {resumes.length === 0 ? (
                <p className="text-xs text-[#777777]">No resumes uploaded yet.</p>
              ) : (
                resumes.map((r) => (
                  <div key={r.id} className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold flex items-center gap-1.5 truncate">
                        <FileText className="w-3.5 h-3.5 shrink-0" /> {r.original_filename}
                      </span>
                      <Badge variant={r.is_confirmed ? "success" : "yellow"}>
                        {r.is_confirmed ? "Confirmed" : r.parse_status}
                      </Badge>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#777777]">
                      <span>{(r.file_size_bytes / 1024).toFixed(1)} KB</span>
                      <div className="flex items-center gap-2.5">
                        <a
                          href={`${backendOrigin}${r.signed_download_url}`}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[#171717] hover:underline inline-flex items-center gap-1"
                        >
                          <Download className="w-3 h-3" /> PDF
                        </a>
                        <button
                          type="button"
                          onClick={() => reprocessResume(r.id)}
                          className="text-[#171717] hover:underline inline-flex items-center gap-1"
                        >
                          <RefreshCw className="w-3 h-3" /> Reprocess
                        </button>
                        <button
                          type="button"
                          onClick={() => deleteResume(r.id)}
                          className="text-red-600 hover:underline inline-flex items-center gap-1"
                        >
                          <Trash2 className="w-3 h-3" /> Delete
                        </button>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
