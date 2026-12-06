import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/components/auth-provider";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: "PING — Discover people. Find common ground. Make your first move.",
  description:
    "AI-powered professional networking, explainable matching, personalized cold email outreach, CRM pipeline, and coffee chat scheduling.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="font-sans bg-[#FAFAF7] text-[#171717] antialiased">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
