import * as React from "react";
import { cn } from "@/lib/utils";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "outline" | "ghost" | "danger" | "success";
  size?: "sm" | "md" | "lg";
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "primary", size = "md", ...props }, ref) => {
    const variants: Record<string, string> = {
      primary:
        "bg-[#F6D94C] text-[#171717] hover:bg-[#ebd043] border border-[#e3c63a] shadow-sm font-semibold",
      secondary:
        "bg-[#171717] text-white hover:bg-[#2a2a2a] border border-[#171717] font-medium",
      outline:
        "bg-white text-[#171717] border border-[#E8E7E1] hover:bg-[#F5F4EE] font-medium",
      ghost:
        "bg-transparent text-[#171717] hover:bg-[#EFECE3] font-medium",
      danger:
        "bg-red-600 text-white hover:bg-red-700 border border-red-700 font-medium",
      success:
        "bg-[#248A62] text-white hover:bg-[#1e7452] border border-[#248A62] font-medium",
    };

    const sizes: Record<string, string> = {
      sm: "h-8 px-3 text-xs rounded-xl",
      md: "h-10 px-4 text-sm rounded-xl",
      lg: "h-12 px-6 text-base rounded-2xl",
    };

    return (
      <button
        ref={ref}
        className={cn(
          "inline-flex items-center justify-center gap-2 transition-all duration-150 disabled:opacity-50 disabled:pointer-events-none active:scale-[0.99]",
          variants[variant],
          sizes[size],
          className
        )}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";
