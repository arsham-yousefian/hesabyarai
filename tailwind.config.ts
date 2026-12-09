import type { Config } from "tailwindcss";
const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        navy: { DEFAULT:"#101C35", deep:"#263957" }, emerald:"#16B887", gold:"#F0B45A",
        page: "var(--page)", surface: "var(--surface)", "surface-muted": "var(--surface-muted)", ink: "var(--ink)", muted: { DEFAULT: "var(--muted)", strong: "var(--muted-strong)" },
        border: { DEFAULT: "var(--border)", subtle: "var(--border-subtle)", strong: "#d6e0d9" },
        brand: { DEFAULT:"#101C35", strong:"#263957", accent:"#16B887", 50:"#EDF9F5",100:"#D7F3E9",200:"#AAE5D2",300:"#70D8B8",400:"#3AC99F",500:"#16B887",600:"#129A72",700:"#107E60",800:"#263957",900:"#101C35" },
        success:{DEFAULT:"#16A36A",50:"#EDF9F2",200:"#BDE7D0",500:"#16A36A",700:"#107549",800:"#0D5F3C"},
        warning:{DEFAULT:"#E9A23B",50:"#FFF8EC",200:"#F8DEB6",500:"#E9A23B",700:"#8B5D12",800:"#714B10"},
        danger:{DEFAULT:"#E45D65",50:"#FFF2F3",100:"#FFE4E6",200:"#F8C7CB",400:"#EA8187",500:"#E45D65",600:"#BE3540",700:"#9D2933"},
        info:{DEFAULT:"#3B82F6",50:"#EFF5FF",200:"#C7DBFD",500:"#3B82F6",700:"#2356AA",800:"#1C4489"},
      },
      fontFamily: { sans: ["Vazirmatn", "Tahoma", "Arial", "sans-serif"] },
      boxShadow: { card: "0 2px 12px rgba(20, 52, 42, 0.035)", modal: "0 24px 80px rgba(15, 35, 27, 0.18)" },
      borderRadius: { "2xl": "1rem" },
    },
  },
  plugins: [],
};
export default config;
