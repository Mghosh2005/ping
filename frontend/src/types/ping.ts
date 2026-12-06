export interface UserSummary {
  id: string;
  email: string;
  role: "USER" | "SUPER_ADMIN" | "DATA_ADMIN" | "SUPPORT_ADMIN";
  is_verified: boolean;
  onboarding_completed: boolean;
  timezone: string;
  full_name: string;
  headline: string;
}

export interface UserProfileData {
  user_id: string;
  email: string;
  onboarding_completed: boolean;
  full_name: string;
  photo_url: string | null;
  headline: string;
  current_company: string;
  designation: string;
  university: string;
  degree: string;
  graduation_year: number | null;
  hometown: string;
  current_location: string;
  high_school: string;
  extracurriculars: string[];
  education_history: Array<{ institution?: string; degree?: string; graduation_year?: number | null }>;
  experience_history: Array<{ company?: string; role?: string; duration?: string; summary?: string }>;
  internships: Array<{ company?: string; role?: string; duration?: string; summary?: string }>;
  projects: Array<{ name?: string; summary?: string }>;
  certifications: string[];
  achievements: string[];
  career_objectives: string;
  public_profile_url: string;
  visibility: "public" | "connections" | "private";
  skills: string[];
  interests: string[];
  preferences: {
    target_companies: string[];
    target_roles: string[];
    target_industries: string[];
    career_goals: string;
    preferred_connection_types: string[];
    matching_weights: Record<string, number>;
  };
}

export interface ResumeRecord {
  id: string;
  original_filename: string;
  file_size_bytes: number;
  parse_status: "pending" | "parsed" | "failed";
  parse_error: string | null;
  is_confirmed: boolean;
  parsed_data: {
    education?: Array<{ institution?: string; degree?: string; graduation_year?: number | null }>;
    skills?: string[];
    experience?: Array<{ company?: string; role?: string; duration?: string; summary?: string }>;
    internships?: Array<{ company?: string; role?: string; duration?: string; summary?: string }>;
    projects?: Array<{ name?: string; summary?: string }>;
    certifications?: string[];
    achievements?: string[];
    interests?: string[];
  };
  extracted_text_preview: string;
  signed_download_url: string;
  created_at: string;
}

export interface FactorBreakdown {
  career_goals: number;
  skills_interests: number;
  education: number;
  experience_industry: number;
  location_hometown: number;
  extracurriculars: number;
  semantic_similarity: number;
  shared_skills: string[];
  shared_interests: string[];
  shared_extracurriculars: string[];
}

export interface ProfessionalCard {
  id: string;
  full_name: string;
  photo_url: string | null;
  role: string;
  company: string;
  industry: string;
  university: string;
  degree: string;
  graduation_year: number | null;
  location: string;
  hometown: string;
  experience_years: number;
  experience_summary: string;
  extracurriculars: string[];
  biography: string;
  public_profile_url: string;
  authorized_email: string | null;
  source_label: string;
  is_synthetic: boolean;
  verification_status: string;
  skills: string[];
  interests: string[];
  relevance_score: number | null;
  compatibility_score: number | null;
  reasons: string[];
  factor_breakdown: FactorBreakdown | null;
  is_saved?: boolean;
  why_recommended?: string;
}

export interface MatchRecord {
  match_id: string;
  matched_at: string;
  is_archived: boolean;
  compatibility_score: number;
  relevance_score: number;
  shared_reasons: string[];
  professional: ProfessionalCard;
}

export interface OutreachDraft {
  id: string;
  professional_id: string;
  professional_name: string | null;
  professional_role: string | null;
  professional_company: string | null;
  email_account_id: string | null;
  recipient_email: string | null;
  style: string;
  cta: string;
  subject: string;
  body: string;
  personalization_explanation: string;
  supporting_data: string[];
  missing_info_warnings: string[];
  sequence_step: number;
  status: "draft" | "approved" | "scheduled" | "sending" | "sent" | "failed" | "cancelled";
  is_approved: boolean;
  approved_at: string | null;
  scheduled_at: string | null;
  user_timezone: string;
  provider_message_id: string | null;
  sent_at: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
  compatibility_score?: number;
  relevance_score?: number;
}

export interface PipelineContact {
  id: string;
  professional_id: string;
  stage: string;
  tags: string[];
  next_action: string;
  next_action_date: string | null;
  reply_recorded: boolean;
  reply_sentiment: string | null;
  reply_source: string | null;
  reply_recorded_at: string | null;
  followups_paused: boolean;
  allow_followups_after_meeting: boolean;
  last_contacted_at: string | null;
  professional: ProfessionalCard | null;
  notes: Array<{ id: string; content: string; created_at: string }>;
  email_history: Array<{ id: string; subject: string; status: string; sequence_step: number; sent_at: string | null; created_at: string }>;
  followup_tasks: Array<{ id: string; day_offset: number; due_at: string; status: string; stop_reason: string | null }>;
  meetings: Array<{ id: string; title: string; start_time: string; status: string; outcome: string }>;
}

export interface FollowupTaskItem {
  id: string;
  contact_id: string;
  professional_id: string;
  professional_name: string;
  professional_role: string;
  professional_company: string;
  contact_stage: string;
  day_offset: number;
  due_at: string;
  status: string;
  stop_reason: string | null;
  draft_id: string | null;
}

export interface CalendarEventItem {
  id: string;
  professional_id: string | null;
  professional_name: string | null;
  professional_company: string | null;
  contact_id: string | null;
  title: string;
  description: string;
  start_time: string;
  duration_minutes: number;
  timezone: string;
  location_or_link: string;
  status: "Proposed" | "Confirmed" | "Completed" | "Cancelled";
  outcome: string;
  external_event_id: string | null;
  provider: string;
  notes: Array<{ id: string; notes: string; action_items: string[]; created_at: string }>;
}

export interface IntegrationStatus {
  google_oauth_configured: boolean;
  microsoft_oauth_configured: boolean;
  gmail_connected: boolean;
  outlook_connected: boolean;
  google_calendar_connected: boolean;
  accounts: Array<{
    id: string;
    provider: string;
    email_address: string;
    status: string;
    scopes: string[];
    last_error: string | null;
    updated_at: string;
  }>;
}
