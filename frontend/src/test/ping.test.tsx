import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import LandingPage from "@/app/page";
import LoginPage from "@/app/(auth)/login/page";
import OnboardingPage from "@/app/onboarding/page";
import DiscoverPage from "@/app/discover/page";
import ExplorePage from "@/app/explore/page";
import OutreachPage from "@/app/outreach/page";
import PipelinePage from "@/app/pipeline/page";

vi.mock("@/components/auth-provider", () => ({
  useAuth: () => ({
    user: {
      id: "u1",
      email: "alex@stanford.edu",
      role: "USER",
      is_verified: true,
      onboarding_completed: true,
      timezone: "UTC",
      full_name: "Alex Rivera",
      headline: "AI Engineer",
    },
    loading: false,
    refreshUser: vi.fn(),
    setSessionToken: vi.fn(),
    logout: vi.fn(),
  }),
}));

vi.mock("@/lib/api", () => ({
  API_BASE: "http://localhost:8000/api/v1",
  ApiError: class ApiError extends Error {},
  getStoredToken: () => "fake-token",
  setStoredToken: vi.fn(),
  apiRequest: vi.fn(async (path: string) => {
    if (path.startsWith("/auth/providers")) {
      return { google_oauth_configured: false, supabase_configured: false };
    }
    if (path.startsWith("/profile")) {
      return {
        full_name: "Alex Rivera",
        headline: "AI Engineer",
        university: "Stanford",
        degree: "BS CS",
        graduation_year: 2025,
        hometown: "Austin",
        current_location: "SF",
        high_school: "",
        extracurriculars: [],
        skills: ["Python"],
        interests: ["AI"],
        preferences: { target_companies: ["Stripe"], career_goals: "Build AI", preferred_connection_types: ["Coffee Chat"] },
      };
    }
    if (path.startsWith("/discovery/feed")) {
      return {
        cards: [
          {
            id: "p1",
            full_name: "Elena Rostova",
            role: "Staff ML Engineer",
            company: "Stripe",
            industry: "Fintech",
            university: "Stanford University",
            location: "San Francisco, CA",
            skills: ["Python", "LLMs"],
            interests: ["Artificial Intelligence"],
            compatibility_score: 94,
            relevance_score: 91,
            reasons: ["Same university: Stanford University"],
            why_recommended: "Same university: Stanford University",
            is_synthetic: true,
            source_label: "PING Synthetic Demo Directory",
            experience_years: 7,
            biography: "Staff ML engineer.",
          },
        ],
      };
    }
    if (path.startsWith("/professionals/search")) {
      return { items: [], total: 0, page: 1, page_size: 12, total_pages: 1 };
    }
    if (path.startsWith("/outreach/drafts")) {
      return [
        {
          id: "d1",
          professional_id: "p1",
          professional_name: "Elena Rostova",
          professional_role: "Staff ML Engineer",
          professional_company: "Stripe",
          recipient_email: "elena@synthetic.ping.example",
          style: "coffee_chat",
          cta: "15-minute coffee chat",
          subject: "Quick hello",
          body: "Hi Elena, would love to chat.",
          personalization_explanation: "Grounded in Stanford.",
          supporting_data: ["Same university: Stanford University"],
          missing_info_warnings: [],
          sequence_step: 0,
          status: "draft",
          is_approved: false,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
      ];
    }
    if (path.startsWith("/integrations/status")) {
      return { google_oauth_configured: false, microsoft_oauth_configured: false, gmail_connected: false, outlook_connected: false, accounts: [] };
    }
    if (path.startsWith("/pipeline")) {
      return { stages: ["Discovered", "Saved", "Contacted"], contacts: [] };
    }
    return [];
  }),
}));

describe("PING Frontend Suite", () => {
  it("renders landing page hero and CTAs", () => {
    render(<LandingPage />);
    expect(
      screen.getByText("Your next professional opportunity might begin with one conversation.")
    ).toBeInTheDocument();
    expect(screen.getAllByText("Get Started").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Explore PING")).toBeInTheDocument();
  });

  it("renders login form", () => {
    render(<LoginPage />);
    expect(screen.getByText("Welcome back")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("you@university.edu")).toBeInTheDocument();
  });

  it("renders onboarding step 1 with PDF resume dropzone", async () => {
    render(<OnboardingPage />);
    expect(await screen.findByText(/Step 1: Upload PDF Resume/i)).toBeInTheDocument();
    expect(screen.getByText(/Click to upload PDF resume/i)).toBeInTheDocument();
  });

  it("renders Discover swipe card with Like, Pass, and First Move", async () => {
    render(<DiscoverPage />);
    expect(await screen.findByText("Elena Rostova")).toBeInTheDocument();
    expect(screen.getByLabelText("Like")).toBeInTheDocument();
    expect(screen.getByLabelText("Pass")).toBeInTheDocument();
    expect(screen.getByText("First Move")).toBeInTheDocument();
  });

  it("renders Explore filters and AI search bar", async () => {
    render(<ExplorePage />);
    expect(await screen.findByPlaceholderText("Company")).toBeInTheDocument();
    expect(screen.getByText("AI Search")).toBeInTheDocument();
  });

  it("renders AI Outreach editor with approval gate disabling Send Now", async () => {
    render(<OutreachPage />);
    expect(await screen.findByDisplayValue("Quick hello")).toBeInTheDocument();
    const sendBtn = screen.getByRole("button", { name: /Send Now/i });
    expect(sendBtn).toBeDisabled();
  });

  it("renders CRM Pipeline Kanban & Table view toggles", async () => {
    render(<PipelinePage />);
    expect(await screen.findByText("Discovered")).toBeInTheDocument();
    expect(screen.getByText("Board")).toBeInTheDocument();
    expect(screen.getByText("Table")).toBeInTheDocument();
  });
});
