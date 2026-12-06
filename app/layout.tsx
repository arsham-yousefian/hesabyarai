import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "حساب‌یار AI | مدیریت هوشمند مالی",
  description: "سامانه هوشمند مدیریت مالی و حسابداری کسب‌وکارها",
  applicationName: "حساب‌یار AI"
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="fa" dir="rtl">
      <body>{children}</body>
    </html>
  );
}
