import * as React from "react";
import { cn } from "@/lib/utils";

export function Badge({
  children,
  variant = "default",
  className,
}: {
  children: React.ReactNode;
  variant?: "default" | "yellow" | "success" | "dark" | "outline" | "warning";
  className?: string;
}) {
  const styles: Record<string, string> = {
    default: "bg-[#F3F2EC] text-[#171717] border border-[#E8E7E1]",
    yellow: "bg-[#F6D94C]/35 text-[#171717] border border-[#F6D94C]",
    success: "bg-[#248A62]/10 text-[#248A62] border border-[#248A62]/25",
    dark: "bg-[#171717] text-white border border-[#171717]",
    outline: "bg-white text-[#777777] border border-[#E8E7E1]",
    warning: "bg-amber-50 text-amber-800 border border-amber-200",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium",
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}
