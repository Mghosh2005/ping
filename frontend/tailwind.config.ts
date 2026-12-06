import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        ping: {
          yellow: "#F6D94C",
          "yellow-hover": "#ebd043",
          black: "#171717",
          bg: "#FAFAF7",
          white: "#FFFFFF",
          muted: "#777777",
          success: "#248A62",
          border: "#E8E7E1",
        },
      },
      fontFamily: {
        sans: ["Inter", "Geist", "system-ui", "-apple-system", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(23, 23, 23, 0.04), 0 8px 24px rgba(23, 23, 23, 0.04)",
        swipe: "0 20px 50px rgba(23, 23, 23, 0.10)",
      },
    },
  },
  plugins: [],
};

export default config;
