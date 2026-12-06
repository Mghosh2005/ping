"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, FileText, Sparkles, Upload } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { apiRequest, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import type { ResumeRecord, UserProfileData } from "@/types/ping";

const CONNECTION_TYPES = ["Coffee Chat", "Mentorship", "Career Advice", "Referral", "Internship", "Technical Discussion"];

export default function OnboardingPage() {
  const router = useRouter();
  const { user, loading, refreshUser } = useAuth();
  const [step, setStep] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Resume state
  const [uploading, setUploading] = useState(false);
  const [resume, setResume] = useState<ResumeRecord | null>(null);
  const [parsedSkillsText, setParsedSkillsText] = useState("");
  const [parsedInterestsText, setParsedInterestsText] = useState("");
  const [parsedCertsText, setParsedCertsText] = useState("");
  const [parsedAchievementsText, setParsedAchievementsText] = useState("");
  const [parsedEducationLines, setParsedEducationLines] = useState("");
  const [parsedExperienceLines, setParsedExperienceLines] = useState("");
  const [parsedInternshipLines, setParsedInternshipLines] = useState("");
  const [parsedProjectLines, setParsedProjectLines] = useState("");

  // Profile fields
  const [fullName, setFullName] = useState("");
  const [headline, setHeadline] = useState("");
  const [university, setUniversity] = useState("");
  const [degree, setDegree] = useState("");
  const [graduationYear, setGraduationYear] = useState("2025");
  const [hometown, setHometown] = useState("");
  const [currentLocation, setCurrentLocation] = useState("");
  const [highSchool, setHighSchool] = useState("");
  const [extracurriculars, setExtracurriculars] = useState("");

  // Career & interests
  const [skillsText, setSkillsText] = useState("");
  const [interestsText, setInterestsText] = useState("");
  const [targetCompanies, setTargetCompanies] = useState("");
  const [careerGoals, setCareerGoals] = useState("");
  const [connTypes, setConnTypes] = useState<string[]>(["Coffee Chat", "Mentorship"]);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    apiRequest<UserProfileData>("/profile")
      .then((p) => {
        setFullName(p.full_name || user.full_name || "");
        setHeadline(p.headline || "");
        setUniversity(p.university || "");
        setDegree(p.degree || "");
        if (p.graduation_year) setGraduationYear(String(p.graduation_year));
        setHometown(p.hometown || "");
        setCurrentLocation(p.current_location || "");
        setHighSchool(p.high_school || "");
        setExtracurriculars((p.extracurriculars || []).join(", "));
        setSkillsText((p.skills || []).join(", "));
        setInterestsText((p.interests || []).join(", "));
        setTargetCompanies((p.preferences?.target_companies || []).join(", "));
        setCareerGoals(p.preferences?.career_goals || p.career_objectives || "");
        if (p.preferences?.preferred_connection_types?.length) {
          setConnTypes(p.preferences.preferred_connection_types);
        }
      })
      .catch(() => {});
  }, [user]);

  async function handleResumeUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    if (file.size > 5 * 1024 * 1024) {
      setError("Resume file exceeds 5 MB limit.");
      return;
    }
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await apiRequest<ResumeRecord>("/resumes/upload", {
        method: "POST",
        body: form,
      });
      setResume(res);
      setParsedSkillsText((res.parsed_data.skills || []).join(", "));
      setParsedInterestsText((res.parsed_data.interests || []).join(", "));
      setParsedCertsText((res.parsed_data.certifications || []).join(", "));
      setParsedAchievementsText((res.parsed_data.achievements || []).join(", "));
      setParsedEducationLines(
        (res.parsed_data.education || []).map((ed) => `${ed.institution || ""}${ed.degree ? ` | ${ed.degree}` : ""}`).join("\n")
      );
      setParsedExperienceLines(
        (res.parsed_data.experience || []).map((ex) => ex.summary || ex.company || "").filter(Boolean).join("\n")
      );
      setParsedInternshipLines(
        (res.parsed_data.internships || []).map((it) => it.summary || it.company || "").filter(Boolean).join("\n")
      );
      setParsedProjectLines(
        (res.parsed_data.projects || []).map((pr) => `${pr.name || ""}${pr.summary ? `: ${pr.summary}` : ""}`).filter(Boolean).join("\n")
      );

      if (!skillsText && res.parsed_data.skills?.length) {
        setSkillsText(res.parsed_data.skills.join(", "));
      }
      if (!interestsText && res.parsed_data.interests?.length) {
        setInterestsText(res.parsed_data.interests.join(", "));
      }
      if (!university && res.parsed_data.education?.[0]?.institution) {
        setUniversity(res.parsed_data.education[0].institution);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Resume upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function confirmResumeAndNext() {
    if (resume) {
      try {
        const sList = parsedSkillsText.split(",").map((s) => s.trim()).filter(Boolean);
        const iList = parsedInterestsText.split(",").map((s) => s.trim()).filter(Boolean);
        const cList = parsedCertsText.split(",").map((s) => s.trim()).filter(Boolean);
        const aList = parsedAchievementsText.split(",").map((s) => s.trim()).filter(Boolean);
        const edList = parsedEducationLines
          .split("\n")
          .map((l) => l.trim())
          .filter(Boolean)
          .map((l) => {
            const [inst, deg] = l.split("|").map((x) => x.trim());
            return { institution: inst || l, degree: deg || "", graduation_year: null };
          });
        const expList = parsedExperienceLines
          .split("\n")
          .map((l) => l.trim())
          .filter(Boolean)
          .map((l) => ({ company: l.slice(0, 80), role: "", duration: "", summary: l }));
        const intList = parsedInternshipLines
          .split("\n")
          .map((l) => l.trim())
          .filter(Boolean)
          .map((l) => ({ company: l.slice(0, 80), role: "Intern", duration: "", summary: l }));
        const projList = parsedProjectLines
          .split("\n")
          .map((l) => l.trim())
          .filter(Boolean)
          .map((l) => {
            const [name, ...rest] = l.split(":");
            return { name: name.trim(), summary: rest.join(":").trim() || l };
          });

        await apiRequest(`/resumes/${resume.id}/confirm`, {
          method: "POST",
          body: JSON.stringify({
            education: edList,
            skills: sList,
            experience: expList,
            internships: intList,
            projects: projList,
            certifications: cList,
            achievements: aList,
            interests: iList,
            apply_to_profile: true,
          }),
        });
        if (sList.length) setSkillsText(sList.join(", "));
        if (iList.length) setInterestsText(iList.join(", "));
        if (!university && edList[0]?.institution) setUniversity(edList[0].institution);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to save resume details");
        return;
      }
    }
    setStep(2);
  }

  async function handleFinishOnboarding() {
    setError(null);
    setSaving(true);
    try {
      await apiRequest("/profile/onboarding", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          headline,
          university,
          degree,
          graduation_year: graduationYear ? Number(graduationYear) : null,
          hometown,
          current_location: currentLocation,
          high_school: highSchool,
          extracurriculars: extracurriculars.split(",").map((s) => s.trim()).filter(Boolean),
          skills: skillsText.split(",").map((s) => s.trim()).filter(Boolean),
          interests: interestsText.split(",").map((s) => s.trim()).filter(Boolean),
          target_companies: targetCompanies.split(",").map((s) => s.trim()).filter(Boolean),
          career_goals: careerGoals,
          career_objectives: careerGoals,
          preferred_connection_types: connTypes,
        }),
      });
      await refreshUser();
      router.push("/discover");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to complete onboarding");
    } finally {
      setSaving(false);
    }
  }

  function toggleConnType(val: string) {
    setConnTypes((prev) => (prev.includes(val) ? prev.filter((x) => x !== val) : [...prev, val]));
  }

  return (
    <div className="min-h-screen bg-[#FAFAF7] py-10 px-4">
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="w-9 h-9 rounded-xl bg-[#F6D94C] flex items-center justify-center font-bold">P</span>
            <div>
              <h1 className="text-xl font-bold tracking-tight">Set up your PING profile</h1>
              <p className="text-xs text-[#777777]">Step {step} of 3 — Grounded personalization starts with confirmed facts</p>
            </div>
          </div>
          <div className="flex gap-1.5" aria-label={`Step ${step} of 3`}>
            {[1, 2, 3].map((n) => (
              <div key={n} className={`h-2 w-10 rounded-full ${step >= n ? "bg-[#F6D94C]" : "bg-[#E8E7E1]"}`} />
            ))}
          </div>
        </div>

        {error && <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}

        {step === 1 && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Upload className="w-4 h-4" /> Step 1: Upload PDF Resume (Optional, max 5 MB)
              </CardTitle>
              <p className="text-xs text-[#777777]">
                PyMuPDF extracts your text and AI structures your education, skills, experience, internships, projects, certifications, achievements, and interests. Review and edit before saving.
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              <label className="block border-2 border-dashed border-[#E8E7E1] hover:border-[#F6D94C] rounded-2xl p-8 text-center cursor-pointer bg-[#FAFAF7] transition">
                <input type="file" accept=".pdf,application/pdf" className="hidden" onChange={handleResumeUpload} />
                <FileText className="w-8 h-8 mx-auto text-[#777777] mb-2" />
                <div className="text-sm font-medium">{uploading ? "Extracting resume with PyMuPDF..." : "Click to upload PDF resume"}</div>
                <div className="text-xs text-[#777777] mt-1">PDF up to 5 MB · Stored privately with signed access</div>
              </label>

              {resume && (
                <div className="p-4 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="text-sm font-semibold flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 text-[#248A62]" /> {resume.original_filename}
                    </div>
                    <Badge variant="success">{resume.parse_status}</Badge>
                  </div>
                  <div className="grid sm:grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs font-medium text-[#555555]">Education (one per line)</label>
                      <Textarea rows={2} value={parsedEducationLines} onChange={(e) => setParsedEducationLines(e.target.value)} />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-[#555555]">Experience (one per line)</label>
                      <Textarea rows={2} value={parsedExperienceLines} onChange={(e) => setParsedExperienceLines(e.target.value)} />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-[#555555]">Internships (one per line)</label>
                      <Textarea rows={2} value={parsedInternshipLines} onChange={(e) => setParsedInternshipLines(e.target.value)} />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-[#555555]">Projects (Name: summary)</label>
                      <Textarea rows={2} value={parsedProjectLines} onChange={(e) => setParsedProjectLines(e.target.value)} />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-[#555555]">Extracted Skills (editable)</label>
                      <Textarea rows={2} value={parsedSkillsText} onChange={(e) => setParsedSkillsText(e.target.value)} />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-[#555555]">Extracted Interests (editable)</label>
                      <Textarea rows={2} value={parsedInterestsText} onChange={(e) => setParsedInterestsText(e.target.value)} />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-[#555555]">Certifications</label>
                      <Input value={parsedCertsText} onChange={(e) => setParsedCertsText(e.target.value)} />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-[#555555]">Achievements</label>
                      <Input value={parsedAchievementsText} onChange={(e) => setParsedAchievementsText(e.target.value)} />
                    </div>
                  </div>
                </div>
              )}

              <div className="flex justify-end gap-3 pt-2">
                <Button variant="outline" onClick={() => setStep(2)}>Skip for now</Button>
                <Button onClick={confirmResumeAndNext}>{resume ? "Confirm & Continue" : "Continue"}</Button>
              </div>
            </CardContent>
          </Card>
        )}

        {step === 2 && (
          <Card>
            <CardHeader>
              <CardTitle>Step 2: Background &amp; Common Ground</CardTitle>
              <p className="text-xs text-[#777777]">These verified details help PING uncover real shared experiences.</p>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="text-xs font-medium text-[#555555]">Full Name</label>
                  <Input value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Alex Rivera" />
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">Professional Headline</label>
                  <Input value={headline} onChange={(e) => setHeadline(e.target.value)} placeholder="CS Senior · AI Systems Builder" />
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">University</label>
                  <Input value={university} onChange={(e) => setUniversity(e.target.value)} placeholder="Stanford University" />
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">Degree &amp; Graduation Year</label>
                  <div className="flex gap-2">
                    <Input value={degree} onChange={(e) => setDegree(e.target.value)} placeholder="B.S. Computer Science" />
                    <Input className="w-24" value={graduationYear} onChange={(e) => setGraduationYear(e.target.value)} placeholder="2025" />
                  </div>
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">Hometown</label>
                  <Input value={hometown} onChange={(e) => setHometown(e.target.value)} placeholder="Austin, TX" />
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">Current Location</label>
                  <Input value={currentLocation} onChange={(e) => setCurrentLocation(e.target.value)} placeholder="San Francisco, CA" />
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">High School</label>
                  <Input value={highSchool} onChange={(e) => setHighSchool(e.target.value)} placeholder="Westlake High School" />
                </div>
                <div>
                  <label className="text-xs font-medium text-[#555555]">Sports &amp; Extracurriculars</label>
                  <Input value={extracurriculars} onChange={(e) => setExtracurriculars(e.target.value)} placeholder="Hackathons, Robotics Club, Varsity Tennis" />
                </div>
              </div>

              <div className="flex justify-between pt-2">
                <Button variant="outline" onClick={() => setStep(1)}>Back</Button>
                <Button onClick={() => setStep(3)}>Continue</Button>
              </div>
            </CardContent>
          </Card>
        )}

        {step === 3 && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="w-4 h-4" /> Step 3: Skills, Interests &amp; Career Goals
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <label className="text-xs font-medium text-[#555555]">Skills (comma-separated)</label>
                <Input value={skillsText} onChange={(e) => setSkillsText(e.target.value)} placeholder="Python, TypeScript, FastAPI, Machine Learning" />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Interests (comma-separated)</label>
                <Input value={interestsText} onChange={(e) => setInterestsText(e.target.value)} placeholder="Artificial Intelligence, Fintech, Developer Tools" />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Target Companies (comma-separated)</label>
                <Input value={targetCompanies} onChange={(e) => setTargetCompanies(e.target.value)} placeholder="Stripe, Anthropic, Linear, Figma" />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555]">Career Goals</label>
                <Textarea rows={3} value={careerGoals} onChange={(e) => setCareerGoals(e.target.value)} placeholder="Break into AI product engineering and connect with founders and staff engineers." />
              </div>
              <div>
                <label className="text-xs font-medium text-[#555555] block mb-2">Preferred Connection Types</label>
                <div className="flex flex-wrap gap-2">
                  {CONNECTION_TYPES.map((ct) => {
                    const selected = connTypes.includes(ct);
                    return (
                      <button
                        key={ct}
                        type="button"
                        onClick={() => toggleConnType(ct)}
                        className={`px-3 py-1.5 rounded-full text-xs font-medium border transition ${
                          selected
                            ? "bg-[#F6D94C] border-[#171717]/20 text-[#171717]"
                            : "bg-white border-[#E8E7E1] text-[#666666]"
                        }`}
                      >
                        {ct}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex justify-between pt-3">
                <Button variant="outline" onClick={() => setStep(2)}>Back</Button>
                <Button onClick={handleFinishOnboarding} disabled={saving}>
                  {saving ? "Saving profile..." : "Save & Start Discovering"}
                </Button>
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
