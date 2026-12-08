import type { Config } from "tailwindcss";
const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        page: "var(--page)", surface: "var(--surface)", "surface-muted": "var(--surface-muted)", ink: "var(--ink)", muted: { DEFAULT: "var(--muted)", strong: "var(--muted-strong)" },
        border: { DEFAULT: "var(--border)", subtle: "var(--border-subtle)", strong: "#d6e0d9" },
        brand: { 50: "#eff7f3", 100: "#dceee4", 200: "#c2dfce", 300: "#9bc8ae", 400: "#65a184", 500: "#2f765c", 600: "#245f49", 700: "#1d4e3d", 800: "#173f35", 900: "#12332b" },
        success: { 50: "#edf7f0", 200: "#c9e6d1", 700: "#28734a", 800: "#205d3c" },
        warning: { 50: "#fff7e9", 200: "#f5dfb5", 500: "#d69a36", 700: "#9a681e", 800: "#805619" },
        danger: { 50: "#fff1ef", 100: "#ffe3df", 200: "#f6c8c0", 400: "#e58c7c", 500: "#d76b58", 600: "#c65340", 700: "#a83f30" },
        info: { 50: "#eff5ff", 200: "#d1e0fb", 700: "#4167a8", 800: "#34558f" },
      },
      fontFamily: { sans: ["Vazirmatn", "Tahoma", "Arial", "sans-serif"] },
      boxShadow: { card: "0 2px 12px rgba(20, 52, 42, 0.035)", modal: "0 24px 80px rgba(15, 35, 27, 0.18)" },
      borderRadius: { "2xl": "1rem" },
    },
  },
  plugins: [],
};
export default config;
