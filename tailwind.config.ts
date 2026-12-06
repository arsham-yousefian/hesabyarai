import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eff7f3",
          100: "#dceee4",
          500: "#2f765c",
          600: "#245f49",
          700: "#1d4e3d",
          800: "#173f35",
          900: "#12332b"
        }
      },
      fontFamily: {
        sans: ["Vazirmatn", "IRANSansX", "Tahoma", "sans-serif"]
      },
      boxShadow: {
        soft: "0 8px 30px rgba(20, 52, 42, 0.06)"
      }
    }
  },
  plugins: []
};

export default config;
