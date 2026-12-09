"use client";

import Link from "next/link";
import CompanySettings from "@/components/CompanySettings";
import { usePathname } from "next/navigation";
import { useMemo, useState } from "react";
import {
  Activity,
  ArrowDownLeft,
  ArrowLeft,
  ArrowUpLeft,
  Bell,
  Building2,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronLeft,
  CircleHelp,
  CreditCard,
  Download,
  FileCheck2,
  FilePlus2,
  FileText,
  LayoutDashboard,
  Menu,
  MoreHorizontal,
  Plus,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  TrendingDown,
  TrendingUp,
  Wallet,
  X,
  ArrowLeftRight,
  ReceiptText,
  Users,
  Landmark,
  Bot,
  SlidersHorizontal,
  Package,
  Filter,
  Eye,
  Pencil,
  Trash2,
  Upload,
  Printer,
  Clock3,
  CircleDollarSign,
} from "lucide-react";

type Row = {
  id: string;
  name: string;
  detail: string;
  date: string;
  amount: string;
  status: string;
  tone?: "green" | "orange" | "red" | "blue";
};
type PageConfig = {
  title: string;
  subtitle: string;
  primary: string;
  icon: typeof FileText;
  stats: {
    label: string;
    value: string;
    unit?: string;
    change?: string;
    icon: typeof Wallet;
  }[];
  filters: string[];
  columns: string[];
  notice?: string;
};

const navigation = [
  {
    title: "نمای کلی",
    links: [{ label: "داشبورد", href: "/dashboard", icon: LayoutDashboard }],
  },
  {
    title: "عملیات مالی",
    links: [
      { label: "اسناد حسابداری", href: "/accounting", icon: FileText },
      {
        label: "فروش و فاکتورها",
        href: "/sales",
        icon: ReceiptText,
        badge: "۸",
      },
      { label: "خرید و تأمین‌کنندگان", href: "/purchases", icon: FilePlus2 },
      { label: "هزینه‌ها", href: "/expenses", icon: ArrowDownLeft },
      { label: "درآمدها", href: "/income", icon: ArrowUpLeft },
      { label: "دریافت و پرداخت", href: "/receivables", icon: ArrowLeftRight },
      { label: "بانک و صندوق", href: "/banking", icon: Landmark },
    ],
  },
  {
    title: "مدیریت و تحلیل",
    links: [
      { label: "گزارش‌های مالی", href: "/reports", icon: Activity },
      { label: "مشتریان و اشخاص", href: "/people", icon: Users },
      { label: "دستیار هوشمند", href: "/assistant", icon: Bot, special: true },
    ],
  },
  {
    title: "سیستم",
    links: [{ label: "تنظیمات", href: "/settings", icon: Settings2 }],
  },
];

const sampleRows: Record<string, Row[]> = {
  accounting: [
    {
      id: "JV-1405-0318",
      name: "ثبت سند افتتاحیه",
      detail: "سند عمومی · واحد مالی",
      date: "۱۴۰۵/۱۱/۱۸",
      amount: "۱۲۵,۰۰۰,۰۰۰",
      status: "ثبت‌شده",
      tone: "green",
    },
    {
      id: "JV-1405-0317",
      name: "ثبت هزینه اجاره دفتر",
      detail: "سند هزینه · دفتر مرکزی",
      date: "۱۴۰۵/۱۱/۱۷",
      amount: "۲۸,۰۰۰,۰۰۰",
      status: "در انتظار",
      tone: "orange",
    },
    {
      id: "JV-1405-0316",
      name: "اصلاح دریافت مشتری",
      detail: "سند اصلاحی · دریافتنی‌ها",
      date: "۱۴۰۵/۱۱/۱۶",
      amount: "۴۲,۵۰۰,۰۰۰",
      status: "ثبت‌شده",
      tone: "green",
    },
    {
      id: "JV-1405-0315",
      name: "ثبت کارمزد بانکی",
      detail: "سند هزینه · بانک",
      date: "۱۴۰۵/۱۱/۱۵",
      amount: "۱,۲۵۰,۰۰۰",
      status: "پیش‌نویس",
      tone: "blue",
    },
  ],
  sales: [
    {
      id: "INV-1405-0248",
      name: "شرکت داده‌پردازان",
      detail: "فاکتور فروش خدمات نرم‌افزاری",
      date: "۱۴۰۵/۱۱/۱۸",
      amount: "۸۵,۰۰۰,۰۰۰",
      status: "پرداخت‌شده",
      tone: "green",
    },
    {
      id: "INV-1405-0247",
      name: "رایان سیستم",
      detail: "فاکتور پشتیبانی ماهانه",
      date: "۱۴۰۵/۱۱/۱۷",
      amount: "۴۲,۵۰۰,۰۰۰",
      status: "در انتظار پرداخت",
      tone: "orange",
    },
    {
      id: "INV-1405-0246",
      name: "گروه فناوری نوین",
      detail: "پیش‌فاکتور توسعه سامانه",
      date: "۱۴۰۵/۱۱/۱۵",
      amount: "۶۰,۰۰۰,۰۰۰",
      status: "پیش‌نویس",
      tone: "blue",
    },
  ],
  purchases: [
    {
      id: "PUR-1405-0132",
      name: "فروشگاه آریا",
      detail: "تجهیزات و ملزومات اداری",
      date: "۱۴۰۵/۱۱/۱۸",
      amount: "۱۲,۸۰۰,۰۰۰",
      status: "تأییدشده",
      tone: "green",
    },
    {
      id: "PUR-1405-0131",
      name: "شرکت رایانه‌گستر",
      detail: "خرید قطعات سخت‌افزاری",
      date: "۱۴۰۵/۱۱/۱۶",
      amount: "۷۴,۰۰۰,۰۰۰",
      status: "نیازمند بررسی",
      tone: "orange",
    },
    {
      id: "PUR-1405-0130",
      name: "تأمین کالای شرق",
      detail: "لوازم مصرفی",
      date: "۱۴۰۵/۱۱/۱۴",
      amount: "۸,۴۰۰,۰۰۰",
      status: "پرداخت‌شده",
      tone: "green",
    },
  ],
  expenses: [
    {
      id: "EXP-1405-0182",
      name: "اجاره دفتر مرکزی",
      detail: "هزینه اداری · بهمن",
      date: "۱۴۰۵/۱۱/۱۸",
      amount: "۲۸,۰۰۰,۰۰۰",
      status: "تأییدشده",
      tone: "green",
    },
    {
      id: "EXP-1405-0181",
      name: "خرید تجهیزات اداری",
      detail: "ملزومات و تجهیزات",
      date: "۱۴۰۵/۱۱/۱۷",
      amount: "۱۲,۸۰۰,۰۰۰",
      status: "تأییدشده",
      tone: "green",
    },
    {
      id: "EXP-1405-0180",
      name: "هزینه تبلیغات",
      detail: "بازاریابی دیجیتال",
      date: "۱۴۰۵/۱۱/۱۵",
      amount: "۹,۵۰۰,۰۰۰",
      status: "در انتظار",
      tone: "orange",
    },
  ],
  income: [
    {
      id: "INC-1405-0091",
      name: "دریافت از داده‌پردازان",
      detail: "وصول فاکتور شماره ۲۴۸",
      date: "۱۴۰۵/۱۱/۱۸",
      amount: "۸۵,۰۰۰,۰۰۰",
      status: "وصول‌شده",
      tone: "green",
    },
    {
      id: "INC-1405-0090",
      name: "درآمد پشتیبانی",
      detail: "قرارداد خدمات ماهانه",
      date: "۱۴۰۵/۱۱/۱۶",
      amount: "۲۲,۰۰۰,۰۰۰",
      status: "وصول‌شده",
      tone: "green",
    },
    {
      id: "INC-1405-0089",
      name: "پیش‌پرداخت پروژه",
      detail: "گروه فناوری نوین",
      date: "۱۴۰۵/۱۱/۱۴",
      amount: "۶۰,۰۰۰,۰۰۰",
      status: "در انتظار",
      tone: "orange",
    },
  ],
  banking: [
    {
      id: "BNK-1405-4412",
      name: "واریز شرکت داده‌پردازان",
      detail: "بانک ملت · حساب جاری",
      date: "۱۴۰۵/۱۱/۱۸",
      amount: "۸۵,۰۰۰,۰۰۰",
      status: "تطبیق‌شده",
      tone: "green",
    },
    {
      id: "BNK-1405-4411",
      name: "انتقال وجه به تأمین‌کننده",
      detail: "بانک تجارت · حساب جاری",
      date: "۱۴۰۵/۱۱/۱۷",
      amount: "۱۲,۸۰۰,۰۰۰",
      status: "نیازمند تطبیق",
      tone: "orange",
    },
    {
      id: "BNK-1405-4410",
      name: "کارمزد خدمات بانکی",
      detail: "بانک ملت · حساب جاری",
      date: "۱۴۰۵/۱۱/۱۶",
      amount: "۱,۲۵۰,۰۰۰",
      status: "تطبیق‌شده",
      tone: "green",
    },
  ],
  people: [
    {
      id: "CUS-0018",
      name: "شرکت داده‌پردازان",
      detail: "مشتری · شناسه اقتصادی آزمایشی",
      date: "۱۴۰۵/۱۱/۱۸",
      amount: "۸۵,۰۰۰,۰۰۰",
      status: "فعال",
      tone: "green",
    },
    {
      id: "SUP-0012",
      name: "شرکت رایانه‌گستر",
      detail: "تأمین‌کننده · خرید تجهیزات",
      date: "۱۴۰۵/۱۱/۱۶",
      amount: "۷۴,۰۰۰,۰۰۰",
      status: "فعال",
      tone: "green",
    },
    {
      id: "CUS-0017",
      name: "رایان سیستم",
      detail: "مشتری · خدمات پشتیبانی",
      date: "۱۴۰۵/۱۱/۱۴",
      amount: "۴۲,۵۰۰,۰۰۰",
      status: "فعال",
      tone: "green",
    },
  ],
};

const configs: Record<string, PageConfig> = {
  accounting: {
    title: "اسناد حسابداری",
    subtitle: "مدیریت اسناد روزنامه، ثبت‌های مالی و گردش تأیید",
    primary: "ثبت سند جدید",
    icon: FileText,
    stats: [
      { label: "تعداد اسناد", value: "۲۴۸", icon: FileText },
      { label: "ثبت‌شده", value: "۱۶۴", icon: FileCheck2 },
      { label: "در انتظار تأیید", value: "۴۵", icon: Clock3 },
      { label: "پیش‌نویس", value: "۳۹", icon: FilePlus2 },
    ],
    filters: ["همه", "ثبت‌شده", "در انتظار", "پیش‌نویس"],
    columns: ["شرح سند", "شماره سند", "تاریخ", "مبلغ (تومان)", "وضعیت"],
  },
  sales: {
    title: "فروش و فاکتورها",
    subtitle: "صدور فاکتور، پیگیری فروش و مدیریت مطالبات مشتریان",
    primary: "صدور فاکتور فروش",
    icon: ReceiptText,
    stats: [
      {
        label: "فروش این ماه",
        value: "۱,۲۸۴",
        unit: "میلیون تومان",
        icon: TrendingUp,
      },
      { label: "فاکتورهای صادرشده", value: "۸۶", icon: ReceiptText },
      {
        label: "مطالبات باز",
        value: "۲۴۵",
        unit: "میلیون تومان",
        icon: Wallet,
      },
      { label: "سررسید گذشته", value: "۸", icon: Clock3 },
    ],
    filters: ["همه", "پرداخت‌شده", "در انتظار پرداخت", "پیش‌نویس"],
    columns: [
      "مشتری / شرح",
      "شماره فاکتور",
      "تاریخ صدور",
      "مبلغ (تومان)",
      "وضعیت",
    ],
  },
  purchases: {
    title: "خرید و تأمین‌کنندگان",
    subtitle: "ثبت خریدها، مدیریت فاکتورهای دریافتی و بدهی‌ها",
    primary: "ثبت خرید جدید",
    icon: FilePlus2,
    stats: [
      {
        label: "خرید این ماه",
        value: "۵۲۶",
        unit: "میلیون تومان",
        icon: Package,
      },
      { label: "فاکتورهای خرید", value: "۴۲", icon: FileText },
      {
        label: "بدهی تأمین‌کنندگان",
        value: "۱۱۸",
        unit: "میلیون تومان",
        icon: Wallet,
      },
      { label: "در انتظار بررسی", value: "۶", icon: Clock3 },
    ],
    filters: ["همه", "تأییدشده", "نیازمند بررسی", "پرداخت‌شده"],
    columns: [
      "تأمین‌کننده / شرح",
      "شماره خرید",
      "تاریخ",
      "مبلغ (تومان)",
      "وضعیت",
    ],
  },
  expenses: {
    title: "هزینه‌ها",
    subtitle: "ثبت و کنترل هزینه‌های عملیاتی و اداری شرکت",
    primary: "ثبت هزینه جدید",
    icon: ArrowDownLeft,
    stats: [
      {
        label: "هزینه این ماه",
        value: "۵۲۶",
        unit: "میلیون تومان",
        icon: TrendingDown,
      },
      { label: "تعداد هزینه‌ها", value: "۷۴", icon: FileText },
      { label: "در انتظار تأیید", value: "۱۲", icon: Clock3 },
      {
        label: "میانگین هر هزینه",
        value: "۷.۱",
        unit: "میلیون تومان",
        icon: CircleDollarSign,
      },
    ],
    filters: ["همه", "تأییدشده", "در انتظار", "ردشده"],
    columns: ["عنوان هزینه", "شناسه", "تاریخ ثبت", "مبلغ (تومان)", "وضعیت"],
  },
  income: {
    title: "درآمدها",
    subtitle: "مدیریت منابع درآمد، دریافتی‌ها و پیگیری وصول مطالبات",
    primary: "ثبت درآمد جدید",
    icon: ArrowUpLeft,
    stats: [
      {
        label: "درآمد این ماه",
        value: "۱,۲۸۴",
        unit: "میلیون تومان",
        icon: TrendingUp,
      },
      { label: "تعداد دریافتی‌ها", value: "۵۸", icon: Wallet },
      {
        label: "در انتظار وصول",
        value: "۹۵",
        unit: "میلیون تومان",
        icon: Clock3,
      },
      { label: "رشد درآمد", value: "۱۲.۸٪", icon: Activity },
    ],
    filters: ["همه", "وصول‌شده", "در انتظار"],
    columns: ["شرح درآمد", "شناسه", "تاریخ", "مبلغ (تومان)", "وضعیت"],
  },
  banking: {
    title: "بانک و صندوق",
    subtitle: "مدیریت حساب‌ها، گردش وجوه و مغایرت‌گیری بانکی",
    primary: "ثبت تراکنش",
    icon: Landmark,
    stats: [
      { label: "موجودی کل", value: "۳۴۲", unit: "میلیون تومان", icon: Wallet },
      { label: "حساب‌های بانکی", value: "۳", icon: Landmark },
      { label: "تراکنش‌های این ماه", value: "۱۲۸", icon: ArrowLeftRight },
      { label: "مغایرت باز", value: "۴", icon: ShieldCheck },
    ],
    filters: ["همه", "تطبیق‌شده", "نیازمند تطبیق"],
    columns: ["شرح تراکنش", "شناسه تراکنش", "تاریخ", "مبلغ (تومان)", "وضعیت"],
  },
  people: {
    title: "مشتریان و اشخاص",
    subtitle: "مدیریت اطلاعات مشتریان، تأمین‌کنندگان و مانده حساب اشخاص",
    primary: "افزودن شخص جدید",
    icon: Users,
    stats: [
      { label: "کل اشخاص", value: "۱۲۶", icon: Users },
      { label: "مشتریان فعال", value: "۸۴", icon: Building2 },
      { label: "تأمین‌کنندگان", value: "۴۲", icon: Package },
      {
        label: "مانده دریافتنی",
        value: "۲۴۵",
        unit: "میلیون تومان",
        icon: Wallet,
      },
    ],
    filters: ["همه", "فعال", "غیرفعال"],
    columns: [
      "نام شخص / شرکت",
      "کد شخص",
      "آخرین فعالیت",
      "مانده حساب (تومان)",
      "وضعیت",
    ],
  },
};

const toneClasses: Record<string, string> = {
  green: "bg-[#eff7f1] text-[#4d8b63]",
  orange: "bg-[#fff6e9] text-[#ba8747]",
  red: "bg-[#fff0ed] text-[#c96b58]",
  blue: "bg-[#eef3fb] text-[#657eaf]",
};

export function Sidebar({
  mobileOpen,
  close,
}: {
  mobileOpen: boolean;
  close: () => void;
}) {
  const pathname = usePathname();
  return (
    <>
      {mobileOpen && (
        <button
          aria-label="بستن منو"
          onClick={close}
          className="fixed inset-0 z-40 bg-[#10251d]/35 lg:hidden"
        />
      )}
      <aside data-brand-nav="true"
        className={`fixed inset-y-0 right-0 z-50 flex w-[248px] flex-col border-l border-[#e7ede9] bg-white transition-transform duration-200 lg:translate-x-0 ${mobileOpen ? "translate-x-0" : "translate-x-full lg:translate-x-0"}`}
      >
        <div className="flex h-[72px] items-center justify-between border-b border-[#edf1ee] px-5">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#16B887] text-white">
              <Activity size={19} />
            </div>
            <div>
              <p className="text-[16px] font-extrabold leading-5 text-[#101C35]">
                حساب‌یار <span className="text-[#398364]">AI</span>
              </p>
              <p className="mt-0.5 text-[9px] tracking-[1.4px] text-[#9aa69f]">
                SMART FINANCE
              </p>
            </div>
          </Link>
          <button
            onClick={close}
            className="rounded-lg p-1.5 text-[#84918a] hover:bg-[#f4f7f5] lg:hidden"
          >
            <X size={18} />
          </button>
        </div>
        <div className="mx-3 mt-4 rounded-xl border border-[#e9efeb] bg-[#fbfcfb] p-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#e8f1eb] text-[#285e47]">
              <Building2 size={17} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[11px] font-bold text-[#2c3b33]">
                شرکت توسعه فناوری نوین
              </p>
              <p className="mt-0.5 text-[10px] text-[#929d97]">
                حساب سازمانی · آزمایشی
              </p>
            </div>
            <ChevronDown size={15} className="text-[#9aa69f]" />
          </div>
        </div>
        <nav className="scrollbar-thin flex-1 overflow-y-auto px-3 pb-4 pt-4">
          {navigation.map((group) => (
            <div key={group.title} className="mb-5">
              <p className="mb-2 px-3 text-[9px] font-bold text-[#a2ada7]">
                {group.title}
              </p>
              <div className="space-y-0.5">
                {group.links.map((link) => {
                  const Icon = link.icon;
                  const active = pathname === link.href;
                  return (
                    <Link
                      key={link.href}
                      href={link.href}
                      onClick={close}
                      className={`flex w-full items-center gap-3 rounded-lg px-3 py-[9px] transition ${active ? "bg-[#EDF9F5] font-bold text-[#16B887]" : "special" in link && link.special ? "text-[#39785b] hover:bg-[#f5f9f6]" : "text-[#68766f] hover:bg-[#f6f8f7] hover:text-[#254b39]"}`}
                    >
                      <Icon size={17} strokeWidth={1.8} />
                      <span className="flex-1 text-[11px]">{link.label}</span>
                      {"badge" in link && (
                        <span className="rounded-md bg-[#f0f3f1] px-1.5 py-0.5 text-[9px] text-[#77847d]">
                          {link.badge}
                        </span>
                      )}
                      {"special" in link && link.special && (
                        <Sparkles size={13} className="text-[#6b9b7e]" />
                      )}
                      {active && (
                        <span className="h-1.5 w-1.5 rounded-full bg-[#107E60]" />
                      )}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
        <div className="border-t border-[#edf1ee] p-3">
          <div className="mb-2 rounded-xl bg-[#f5f8f6] p-3">
            <div className="mb-1.5 flex items-center gap-2 text-[#315d47]">
              <ShieldCheck size={15} />
              <span className="text-[10px] font-bold">امنیت اطلاعات شما</span>
            </div>
            <p className="text-[9px] leading-5 text-[#87938c]">
              دسترسی‌ها و اطلاعات مالی شرکت تحت کنترل شماست.
            </p>
          </div>
          <Link
            href="/settings"
            className="flex items-center gap-3 rounded-lg px-3 py-2 text-[#718078] hover:bg-[#f6f8f7]"
          >
            <Settings2 size={16} />
            <span className="text-[11px]">تنظیمات</span>
          </Link>
          <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-[#718078] hover:bg-[#f6f8f7]">
            <CircleHelp size={16} />
            <span className="text-[11px]">راهنما و پشتیبانی</span>
          </button>
        </div>
      </aside>
    </>
  );
}

export function Header({ onMenu }: { onMenu: () => void }) {
  return (
    <header className="sticky top-0 z-30 flex h-[68px] items-center justify-between border-b border-[#e9eeeb] bg-white/95 px-4 backdrop-blur-md sm:px-6 xl:px-8">
      <div className="flex items-center gap-3">
        <button
          onClick={onMenu}
          className="rounded-lg border border-[#E3E8F0] p-2 text-[#52645a] lg:hidden"
        >
          <Menu size={18} />
        </button>
        <div>
          <div className="flex items-center gap-2">
            <span className="text-[14px] font-bold text-[#24352c]">
              پنل مدیریت مالی
            </span>
            <span className="hidden h-1 w-1 rounded-full bg-[#c4cec8] sm:block" />
            <span className="hidden text-[10px] text-[#98a39d] sm:block">
              شرکت توسعه فناوری نوین
            </span>
          </div>
          <p className="mt-0.5 text-[10px] text-[#9aa59f]">
            شنبه، ۱۸ بهمن ۱۴۰۵
          </p>
        </div>
      </div>
      <div className="flex items-center gap-2 sm:gap-3">
        <button className="hidden h-9 items-center gap-2 rounded-lg border border-[#E3E8F0] px-3 text-[10px] text-[#65736b] hover:bg-[#f8faf9] sm:flex">
          <CalendarDays size={14} /> بازه زمانی <ChevronDown size={13} />
        </button>
        <button
          aria-label="اعلان‌ها"
          className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-[#E3E8F0] text-[#65736b]"
        >
          <Bell size={17} />
          <span className="absolute right-[7px] top-[7px] h-1.5 w-1.5 rounded-full bg-[#e17a58]" />
        </button>
        <div className="hidden h-8 w-px bg-[#edf1ee] sm:block" />
        <button className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#e7f0ea] text-[11px] font-bold text-[#285e47]">
            م
          </div>
          <div className="hidden text-right sm:block">
            <p className="text-[10px] font-bold text-[#405047]">مدیر سیستم</p>
            <p className="text-[9px] text-[#9aa59f]">مدیر کل</p>
          </div>
          <ChevronDown size={13} className="hidden text-[#9aa59f] sm:block" />
        </button>
      </div>
    </header>
  );
}

function Metric({
  label,
  value,
  unit,
  icon: Icon,
  index,
}: {
  label: string;
  value: string;
  unit?: string;
  icon: typeof Wallet;
  index: number;
}) {
  const colors = [
    "bg-[#edf6ef] text-[#2d8054]",
    "bg-[#eef2fb] text-[#6176b2]",
    "bg-[#fff2ed] text-[#d47757]",
    "bg-[#f5f0fb] text-[#8b6caf]",
  ];
  return (
    <div className="rounded-2xl border border-[#E3E8F0] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)]">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-[10px] font-medium text-[#78857f]">{label}</p>
          <p className="mt-2 text-[22px] font-bold text-[#1a2922]">{value}</p>
          {unit && <p className="text-[9px] text-[#9aa59f]">{unit}</p>}
        </div>
        <div
          className={`flex h-9 w-9 items-center justify-center rounded-xl ${colors[index % 4]}`}
        >
          <Icon size={17} />
        </div>
      </div>
    </div>
  );
}

function DataTable({
  rows,
  filters,
  columns,
  pageKey,
}: {
  rows: Row[];
  filters: string[];
  columns: string[];
  pageKey: string;
}) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("همه");
  const filtered = useMemo(
    () =>
      rows.filter(
        (row) =>
          `${row.name} ${row.detail} ${row.id}`
            .toLowerCase()
            .includes(query.toLowerCase()) &&
          (filter === "همه" || row.status === filter),
      ),
    [rows, query, filter],
  );
  return (
    <section className="overflow-hidden rounded-2xl border border-[#E3E8F0] bg-white shadow-[0_3px_14px_rgba(20,52,42,0.025)]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#edf1ee] px-4 py-4 sm:px-5">
        <div>
          <h2 className="text-[12px] font-bold text-[#263957]">
            فهرست اطلاعات
          </h2>
          <p className="mt-0.5 text-[10px] text-[#98a39d]">
            اطلاعات نمونه برای بررسی رابط کاربری
          </p>
        </div>
        <button className="flex items-center gap-1.5 rounded-lg border border-[#e7ede9] px-2.5 py-1.5 text-[9px] text-[#718078]">
          <SlidersHorizontal size={13} /> فیلتر پیشرفته
        </button>
      </div>
      <div className="flex flex-wrap items-center gap-2 px-4 py-3 sm:px-5">
        <div className="relative min-w-[190px] flex-1 sm:max-w-[290px]">
          <Search
            size={14}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-[#a2ada6]"
          />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="جست‌وجو در اطلاعات..."
            className="h-8 w-full rounded-lg border border-[#e9efeb] bg-[#fbfcfb] pr-9 pl-3 text-[10px] outline-none focus:border-[#a7c3b0]"
          />
        </div>
        <div className="flex flex-wrap items-center gap-1 rounded-lg bg-[#F5F7FA] p-1">
          {["همه", ...filters].map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`rounded-md px-2.5 py-1 text-[9px] ${filter === f ? "bg-white font-bold text-[#315e47] shadow-sm" : "text-[#849088]"}`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>
      <div className="scrollbar-thin overflow-x-auto">
        <table className="w-full min-w-[720px] border-collapse text-right">
          <thead>
            <tr className="bg-[#fafcfb] text-[9px] font-semibold text-[#99a49e]">
              {columns.map((c) => (
                <th key={c} className="px-4 py-3 font-semibold first:px-5">
                  {c}
                </th>
              ))}
              <th className="px-4 py-3 font-semibold">عملیات</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((row) => (
              <tr
                key={row.id}
                className="border-t border-[#f0f3f1] hover:bg-[#fcfdfc]"
              >
                <td className="px-5 py-3">
                  <p className="text-[10px] font-bold text-[#45544b]">
                    {row.name}
                  </p>
                  <p className="mt-0.5 text-[9px] text-[#a0aaa4]">
                    {row.detail}
                  </p>
                </td>
                <td className="px-4 py-3">
                  <span className="ltr text-[9px] text-[#8a9790]">
                    {row.id}
                  </span>
                </td>
                <td className="px-4 py-3 text-[9px] text-[#829087]">
                  {row.date}
                </td>
                <td className="px-4 py-3 text-[10px] font-bold text-[#43554a]">
                  <span className="numeric">{row.amount}</span>
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-md px-2 py-1 text-[9px] font-medium ${toneClasses[row.tone || "blue"]}`}
                  >
                    {row.status}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-1">
                    <button
                      title="مشاهده"
                      onClick={() => alert(`نمایش جزئیات ${row.id}`)}
                      className="rounded-md p-1.5 text-[#84938a] hover:bg-[#f0f5f1]"
                    >
                      <Eye size={14} />
                    </button>
                    <button
                      title="ویرایش"
                      onClick={() =>
                        alert("ویرایش در نسخه متصل به Backend فعال می‌شود.")
                      }
                      className="rounded-md p-1.5 text-[#84938a] hover:bg-[#f0f5f1]"
                    >
                      <Pencil size={13} />
                    </button>
                    <button
                      title="حذف"
                      onClick={() => alert("حذف داده آزمایشی غیرفعال است.")}
                      className="rounded-md p-1.5 text-[#c48a7b] hover:bg-[#fff3f0]"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td
                  colSpan={columns.length + 1}
                  className="py-9 text-center text-[10px] text-[#98a39d]"
                >
                  موردی مطابق جست‌وجوی شما پیدا نشد.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="flex items-center justify-between border-t border-[#edf1ee] px-5 py-3 text-[9px] text-[#9aa59f]">
        <span>
          نمایش {filtered.length} مورد از {rows.length} مورد
        </span>
        <span>صفحه ۱ از ۱ · داده آزمایشی</span>
      </div>
    </section>
  );
}

function FormModal({ title, onClose }: { title: string; onClose: () => void }) {
  const [saved, setSaved] = useState(false);
  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-[#10251d]/40 p-4">
      <div className="w-full max-w-[520px] rounded-2xl bg-white p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h3 className="text-[14px] font-bold text-[#101C35]">{title}</h3>
            <p className="mt-1 text-[10px] text-[#98a39d]">
              فرم نمایشی؛ هنوز به Backend متصل نیست.
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-2 text-[#89958e] hover:bg-[#F5F7FA]"
          >
            <X size={17} />
          </button>
        </div>
        {saved ? (
          <div className="rounded-xl bg-[#eff7f1] p-4 text-center text-[11px] text-[#107E60]">
            <Check className="mx-auto mb-2" size={22} />
            پیش‌نویس نمایشی ایجاد شد. برای ثبت واقعی باید Backend متصل شود.
          </div>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="grid gap-1 text-[10px] text-[#68766f]">
              عنوان / طرف حساب
              <input
                className="h-9 rounded-lg border border-[#E3E8F0] px-3 text-[11px] outline-none focus:border-[#9dbba8]"
                placeholder="مثلاً شرکت نمونه"
              />
            </label>
            <label className="grid gap-1 text-[10px] text-[#68766f]">
              تاریخ
              <input
                className="h-9 rounded-lg border border-[#E3E8F0] px-3 text-[11px] outline-none"
                placeholder="۱۴۰۵/۱۱/۱۸"
              />
            </label>
            <label className="grid gap-1 text-[10px] text-[#68766f]">
              مبلغ (تومان)
              <input
                inputMode="numeric"
                className="h-9 rounded-lg border border-[#E3E8F0] px-3 text-[11px] outline-none"
                placeholder="۰"
              />
            </label>
            <label className="grid gap-1 text-[10px] text-[#68766f]">
              وضعیت
              <select className="h-9 rounded-lg border border-[#E3E8F0] bg-white px-3 text-[11px] outline-none">
                <option>پیش‌نویس</option>
                <option>در انتظار تأیید</option>
              </select>
            </label>
            <label className="grid gap-1 text-[10px] sm:col-span-2">
              توضیحات
              <textarea
                className="min-h-[76px] rounded-lg border border-[#E3E8F0] p-3 text-[11px] outline-none"
                placeholder="توضیحات تکمیلی..."
              />
            </label>
          </div>
        )}
        <div className="mt-5 flex justify-end gap-2">
          <button
            onClick={onClose}
            className="rounded-lg border border-[#E3E8F0] px-4 py-2 text-[10px] text-[#718078]"
          >
            بستن
          </button>
          {!saved && (
            <button
              onClick={() => setSaved(true)}
              className="rounded-lg bg-[#16B887] px-4 py-2 text-[10px] font-bold text-white"
            >
              ذخیره پیش‌نویس
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function AssistantPage() {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "سلام! من دستیار هوشمند حساب‌یار هستم. می‌توانم بر اساس داده‌های ثبت‌شده شرکت، گزارش‌ها را توضیح دهم و به پرسش‌های مالی شما پاسخ بدهم.",
    },
  ]);
  const send = () => {
    if (!input.trim()) return;
    setMessages((m) => [
      ...m,
      { role: "user", text: input },
      {
        role: "assistant",
        text: "این نسخه نمایشی هنوز به موتور هوش مصنوعی و اطلاعات حسابداری متصل نیست. پس از اتصال Backend، پاسخ‌ها بر اساس اسناد مجاز شرکت و همراه با ارجاع به داده‌ها ارائه می‌شوند.",
      },
    ]);
    setInput("");
  };
  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1.5fr)_minmax(260px,0.8fr)]">
      <section className="flex min-h-[480px] flex-col overflow-hidden rounded-2xl border border-[#E3E8F0] bg-white">
        <div className="flex items-center gap-3 border-b border-[#edf1ee] p-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#EDF9F5] text-[#107E60]">
            <Bot size={21} />
          </div>
          <div>
            <h2 className="text-[12px] font-bold text-[#263957]">
              دستیار مالی هوشمند
            </h2>
            <p className="text-[9px] text-[#93a098]">
              نسخه نمایشی · بدون اتصال به مدل AI
            </p>
          </div>
          <span className="mr-auto rounded-md bg-[#fff6e9] px-2 py-1 text-[9px] text-[#b68140]">
            Demo
          </span>
        </div>
        <div className="flex-1 space-y-3 overflow-y-auto bg-[#fbfcfb] p-4">
          {messages.map((m, i) => (
            <div
              key={i}
              className={`max-w-[88%] rounded-xl p-3 text-[10px] leading-6 ${m.role === "user" ? "mr-auto bg-[#eaf3ee] text-[#315b43]" : "ml-auto border border-[#edf1ee] bg-white text-[#66746c]"}`}
            >
              {m.text}
            </div>
          ))}
        </div>
        <div className="border-t border-[#edf1ee] p-3">
          <div className="flex gap-2">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && send()}
              placeholder="سؤال مالی خود را بنویسید..."
              className="h-10 flex-1 rounded-lg border border-[#E3E8F0] px-3 text-[10px] outline-none focus:border-[#9dbba8]"
            />
            <button
              onClick={send}
              className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#16B887] text-white"
            >
              <ArrowLeft size={16} />
            </button>
          </div>
          <p className="mt-2 text-[9px] text-[#a0aaa4]">
            پاسخ‌های AI در نسخه عملیاتی باید قابل ردیابی و مبتنی بر داده‌های
            مجاز باشند.
          </p>
        </div>
      </section>
      <aside className="rounded-2xl border border-[#E3E8F0] bg-white p-4">
        <h3 className="text-[12px] font-bold text-[#263957]">
          پرسش‌های پیشنهادی
        </h3>
        <div className="mt-3 space-y-2">
          {[
            "وضعیت سود و زیان این ماه چیست؟",
            "بیشترین هزینه شرکت مربوط به کدام بخش است؟",
            "کدام مشتریان بدهی سررسیدشده دارند؟",
            "خلاصه جریان نقدی را توضیح بده",
          ].map((q) => (
            <button
              key={q}
              onClick={() => setInput(q)}
              className="w-full rounded-lg border border-[#edf1ee] p-3 text-right text-[10px] text-[#65736b] hover:border-[#cbded1] hover:bg-[#f8fbf9]"
            >
              {q}
            </button>
          ))}
        </div>
        <div className="mt-5 rounded-xl bg-[#f4f8f5] p-3">
          <div className="flex items-center gap-2 text-[#107E60]">
            <ShieldCheck size={15} />
            <b className="text-[10px]">حریم خصوصی و کنترل</b>
          </div>
          <p className="mt-1 text-[9px] leading-5 text-[#87938c]">
            دستیار نهایی نباید بدون تأیید کاربر سند قطعی ثبت کند یا محاسبات اصلی
            حسابداری را تغییر دهد.
          </p>
        </div>
      </aside>
    </div>
  );
}

function ReportsPage() {
  const cards = [
    [
      "صورت سود و زیان",
      "عملکرد درآمد، هزینه و سود در بازه انتخابی",
      "گزارش سود و زیان",
    ],
    ["ترازنامه", "دارایی‌ها، بدهی‌ها و حقوق صاحبان سرمایه", "ترازنامه"],
    ["تراز آزمایشی", "مانده حساب‌های دفتر کل و کنترل توازن", "تراز آزمایشی"],
    [
      "گردش حساب اشخاص",
      "ریز بدهکار و بستانکار مشتریان و تأمین‌کنندگان",
      "گردش اشخاص",
    ],
    ["جریان وجوه نقد", "ورودی‌ها و خروجی‌های نقدی شرکت", "جریان نقدی"],
    ["دفتر کل", "گردش و مانده حساب‌های کل و معین", "دفتر کل"],
  ];
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      {cards.map((c, i) => (
        <div
          key={c[0]}
          className="rounded-2xl border border-[#E3E8F0] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)]"
        >
          <div className="flex items-start justify-between">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#EDF9F5] text-[#107E60]">
              <FileCheck2 size={19} />
            </div>
            <span className="rounded-md bg-[#f4f7f5] px-2 py-1 text-[9px] text-[#89958e]">
              گزارش استاندارد
            </span>
          </div>
          <h3 className="mt-4 text-[12px] font-bold text-[#263957]">{c[0]}</h3>
          <p className="mt-1 min-h-10 text-[10px] leading-5 text-[#929e97]">
            {c[1]}
          </p>
          <button
            onClick={() =>
              alert(`گزارش «${c[0]}» پس از اتصال موتور گزارش‌گیری فعال می‌شود.`)
            }
            className="mt-3 flex items-center gap-1 text-[10px] font-bold text-[#107E60]"
          >
            مشاهده گزارش <ChevronLeft size={13} />
          </button>
        </div>
      ))}
    </div>
  );
}

export default function WorkspacePage({ pageKey }: { pageKey: string }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [modal, setModal] = useState(false);
  const config = configs[pageKey];
  if (pageKey === "assistant")
    return (
      <div className="min-h-screen bg-[#F5F7FA]">
        <Sidebar mobileOpen={mobileOpen} close={() => setMobileOpen(false)} />
        <main className="min-h-screen lg:mr-[248px]">
          <Header onMenu={() => setMobileOpen(true)} />
          <div className="mx-auto max-w-[1500px] px-4 py-5 sm:px-6 xl:px-8">
            <div className="mb-5">
              <h1 className="text-[18px] font-extrabold text-[#101C35]">
                دستیار هوشمند
              </h1>
              <p className="mt-1 text-[11px] text-[#89958e]">
                تعامل با داده‌های مالی و دریافت تحلیل هوشمند
              </p>
            </div>
            <AssistantPage />
          </div>
        </main>
      </div>
    );
  if (pageKey === "reports")
    return (
      <div className="min-h-screen bg-[#F5F7FA]">
        <Sidebar mobileOpen={mobileOpen} close={() => setMobileOpen(false)} />
        <main className="min-h-screen lg:mr-[248px]">
          <Header onMenu={() => setMobileOpen(true)} />
          <div className="mx-auto max-w-[1500px] px-4 py-5 sm:px-6 xl:px-8">
            <div className="mb-5">
              <h1 className="text-[18px] font-extrabold text-[#101C35]">
                گزارش‌های مالی
              </h1>
              <p className="mt-1 text-[11px] text-[#89958e]">
                گزارش‌های مدیریتی و حسابداری شرکت
              </p>
            </div>
            <ReportsPage />
          </div>
        </main>
      </div>
    );
  if (pageKey === "settings")
    return (
      <div className="min-h-screen bg-[#F5F7FA]">
        <Sidebar mobileOpen={mobileOpen} close={() => setMobileOpen(false)} />
        <main className="min-h-screen lg:mr-[248px]">
          <Header onMenu={() => setMobileOpen(true)} />
          <div className="mx-auto max-w-[1500px] px-4 py-5 sm:px-6 xl:px-8">
            <div className="mb-5">
              <h1 className="text-[18px] font-extrabold text-[#101C35]">
                تنظیمات
              </h1>
              <p className="mt-1 text-[11px] text-[#89958e]">
                پیکربندی شرکت و مدیریت دسترسی‌ها
              </p>
            </div>
            <CompanySettings />
          </div>
        </main>
      </div>
    );
  if (!config) return <div className="p-10 text-center">صفحه پیدا نشد.</div>;
  const PageIcon = config.icon;
  return (
    <div className="min-h-screen bg-[#F5F7FA]">
      <Sidebar mobileOpen={mobileOpen} close={() => setMobileOpen(false)} />
      <main className="min-h-screen lg:mr-[248px]">
        <Header onMenu={() => setMobileOpen(true)} />
        <div className="mx-auto max-w-[1500px] px-4 pb-8 pt-5 sm:px-6 xl:px-8">
          <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#eaf3ee] text-[#107E60]">
                  <PageIcon size={17} />
                </div>
                <h1 className="text-[18px] font-extrabold tracking-tight text-[#101C35]">
                  {config.title}
                </h1>
              </div>
              <p className="mt-1 text-[11px] text-[#89958e]">
                {config.subtitle}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() =>
                  alert("فایل خروجی پس از اتصال داده‌های واقعی فعال می‌شود.")
                }
                className="flex h-9 items-center gap-2 rounded-lg border border-[#e3eae5] bg-white px-3 text-[10px] font-semibold text-[#617168]"
              >
                <Download size={14} /> خروجی
              </button>
              {pageKey === "accounting" ? (
                <Link
                  href="/accounting/new"
                  className="flex h-9 items-center gap-2 rounded-lg bg-[#16B887] px-3.5 text-[10px] font-bold text-white"
                >
                  <Plus size={15} />
                  {config.primary}
                </Link>
              ) : pageKey === "sales" ? (
                <Link
                  href="/sales/new"
                  className="flex h-9 items-center gap-2 rounded-lg bg-[#16B887] px-3.5 text-[10px] font-bold text-white"
                >
                  <Plus size={15} />
                  {config.primary}
                </Link>
              ) : (
                <button
                  onClick={() => setModal(true)}
                  className="flex h-9 items-center gap-2 rounded-lg bg-[#16B887] px-3.5 text-[10px] font-bold text-white"
                >
                  <Plus size={15} />
                  {config.primary}
                </button>
              )}
            </div>
          </div>
          <div className="mb-4 grid grid-cols-2 gap-2.5 xl:grid-cols-4">
            {config.stats.map((s, i) => (
              <Metric key={s.label} {...s} index={i} />
            ))}
          </div>
          {pageKey === "banking" && (
            <div className="mb-4 grid gap-3 md:grid-cols-3">
              <div className="rounded-xl border border-[#E3E8F0] bg-white p-4">
                <p className="text-[10px] text-[#89958e]">
                  بانک ملت · حساب جاری
                </p>
                <p className="mt-2 text-[18px] font-bold text-[#263957]">
                  ۲۱۸,۵۰۰,۰۰۰{" "}
                  <small className="text-[9px] font-normal text-[#9aa59f]">
                    تومان
                  </small>
                </p>
              </div>
              <div className="rounded-xl border border-[#E3E8F0] bg-white p-4">
                <p className="text-[10px] text-[#89958e]">
                  بانک تجارت · حساب جاری
                </p>
                <p className="mt-2 text-[18px] font-bold text-[#263957]">
                  ۹۸,۰۰۰,۰۰۰{" "}
                  <small className="text-[9px] font-normal text-[#9aa59f]">
                    تومان
                  </small>
                </p>
              </div>
              <div className="rounded-xl border border-[#E3E8F0] bg-white p-4">
                <p className="text-[10px] text-[#89958e]">صندوق شرکت</p>
                <p className="mt-2 text-[18px] font-bold text-[#263957]">
                  ۲۵,۵۰۰,۰۰۰{" "}
                  <small className="text-[9px] font-normal text-[#9aa59f]">
                    تومان
                  </small>
                </p>
              </div>
            </div>
          )}
          <DataTable
            rows={sampleRows[pageKey] || []}
            filters={config.filters}
            columns={config.columns}
            pageKey={pageKey}
          />
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-[#e7eee8] bg-[#f0f6f1] px-3.5 py-3 text-[10px] text-[#567060]">
            <ShieldCheck size={15} className="shrink-0 text-[#107E60]" />
            <span>
              این صفحه با داده‌های آزمایشی کار می‌کند. ثبت قطعی، گردش مالی و
              محاسبات حسابداری تنها پس از اتصال Backend و موتور حسابداری فعال
              می‌شوند.
            </span>
          </div>
        </div>
      </main>
      {modal && (
        <FormModal title={config.primary} onClose={() => setModal(false)} />
      )}
    </div>
  );
}
