"use client";
import { mutationKey, finishMutation } from "@/lib/mutation-key";


import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

type ModuleId =
  | "expenses"
  | "income"
  | "people"
  | "chart"
  | "documents"
  | "sales"
  | "purchases"
  | "receivables"
  | "banking"
  | "reports";
type Account = {
  id: string;
  parent_id: string | null;
  code: string;
  name: string;
  account_type: string;
  normal_balance: string;
  level: number;
  is_group: boolean;
  is_active: boolean;
};
type Person = {
  id: string;
  name: string;
  contact_type: string;
  phone?: string | null;
  national_id?: string | null;
  email?: string | null;
  address?: string | null;
  is_active: boolean;
};
type Invoice = {
  id: string;
  direction: "sale" | "purchase";
  number: string;
  contact_id: string;
  contact_name: string;
  issued_on: string;
  due_date: string;
  description: string;
  amount: number;
  paid: number;
  remaining: number;
  posted: boolean;
};
type JournalLine = {
  account_id: string;
  contact_id: string;
  description: string;
  debit: string;
  credit: string;
};
type InvoiceLine = {
  title: string;
  quantity: string;
  price: string;
  discount: string;
  account_id: string;
};
type BankMovement = {
  id: string;
  account_id: string;
  date: string;
  reference: string;
  amount: number;
  matched: boolean;
  journal_line_id?: string | null;
};
type Candidate = {
  journal_line_id: string;
  entry_number: number;
  entry_date: string;
  description: string;
  account_name: string;
  debit: number;
  credit: number;
};
type Report = {
  accounts: Array<{
    account_id: string;
    code: string;
    name: string;
    account_type: string;
    debit: number;
    credit: number;
    balance: number;
    has_activity: boolean;
  }>;
  totals: Record<string, number>;
  trial_balance_difference: number;
  net_income: number;
};

const modules: { id: ModuleId; label: string; hint: string }[] = [
  {
    id: "people",
    label: "اشخاص و طرف حساب‌ها",
    hint: "مدیریت مشتریان و تأمین‌کنندگان",
  },
  { id: "chart", label: "کدینگ حساب‌ها", hint: "ساختار کل، معین و تفصیلی" },
  {
    id: "documents",
    label: "اسناد حسابداری",
    hint: "سند چندردیفی و کنترل تراز",
  },
  { id: "sales", label: "فاکتور فروش", hint: "صدور و قطعی‌سازی فاکتور" },
  {
    id: "purchases",
    label: "فاکتور خرید",
    hint: "ثبت خرید و بدهی تأمین‌کننده",
  },
  { id: "expenses", label: "هزینه‌ها", hint: "ثبت هزینه و سند متوازن" },
  { id: "income", label: "درآمدها", hint: "ثبت درآمد و سند متوازن" },
  {
    id: "receivables",
    label: "دریافت و پرداخت",
    hint: "تسویه فاکتور و محاسبه مانده",
  },
  {
    id: "banking",
    label: "مغایرت‌گیری بانکی",
    hint: "ورود گردش و تطبیق با دفترکل",
  },
  {
    id: "reports",
    label: "گزارش‌های مالی",
    hint: "تراز آزمایشی و عملکرد حساب‌ها",
  },
];

const today = new Date().toISOString().slice(0, 10);
const money = (value: number | string) =>
  new Intl.NumberFormat("fa-IR").format(Number(value || 0));
const accountTypeFa: Record<string, string> = {
  asset: "دارایی",
  liability: "بدهی",
  equity: "حقوق مالکانه",
  revenue: "درآمد",
  expense: "هزینه",
};
const statusFa: Record<string, string> = {
  draft: "پیش‌نویس",
  posted: "قطعی",
  pending_approval: "در انتظار تأیید",
  reversed: "برگشت‌شده",
};
const field =
  "w-full rounded-xl border border-border bg-white px-3 py-2.5 text-sm text-ink outline-none transition focus:border-brand-accent focus:ring-2 focus:ring-brand-accent/10";
const label = "mb-1.5 block text-xs font-semibold text-muted-strong";

function quantityMicros(value: string): bigint {
  const normalized = value.replaceAll(",", ".").trim();
  if (!/^\d+(\.\d{0,6})?$/.test(normalized)) return 0n;
  const [whole, fraction = ""] = normalized.split(".");
  return (
    BigInt(whole || "0") * 1_000_000n +
    BigInt((fraction + "000000").slice(0, 6))
  );
}
function invoicePreview(
  lines: InvoiceLine[],
  discount: string,
  taxRate: string,
): number {
  const gross = lines.reduce((sum, line) => {
    const q = quantityMicros(line.quantity);
    const price = BigInt(Math.max(0, Math.trunc(Number(line.price || 0))));
    const lineDiscount = BigInt(
      Math.max(0, Math.trunc(Number(line.discount || 0))),
    );
    const lineGross = (q * price + 500_000n) / 1_000_000n;
    return sum + (lineGross > lineDiscount ? lineGross - lineDiscount : 0n);
  }, 0n);
  const net =
    gross > BigInt(Math.max(0, Math.trunc(Number(discount || 0))))
      ? gross - BigInt(Math.max(0, Math.trunc(Number(discount || 0))))
      : 0n;
  const rateScaled = BigInt(
    Math.max(0, Math.round(Number(taxRate || 0) * 10_000)),
  );
  const tax = (net * rateScaled + 500_000n) / 1_000_000n;
  return Number(net + tax);
}

async function api<T>(
  companyId: string,
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  const operation = mutationKey(path, init, headers);
  const response = await fetch(`/api/v1/companies/${companyId}/${path}`, {
    ...init,
    headers,
    credentials: "include",
    cache: "no-store",
  });
  let data:any=null;
  try{data=response.status===204?null:await response.json();}
  catch{if(response.ok)throw new Error("نتیجهٔ درخواست دریافت نشد؛ با همین اطلاعات دوباره تلاش کنید.");}
  finishMutation(operation,response.status);
  if (!response.ok)
    throw new Error(
      (typeof data?.detail === "string"
        ? data.detail
        : data?.detail?.map((x: any) => x.msg).join("؛ ")) ||
        "درخواست با خطا مواجه شد.",
    );
  return data as T;
}
function finance(companyId: string, path: string, init?: RequestInit) {
  return api<any>(companyId, `finance/${path}`, init);
}
function json(method: string, body?: unknown): RequestInit {
  return {
    method,
    body: body === undefined ? undefined : JSON.stringify(body),
  };
}
function Field({ title, children }: { title: string; children: ReactNode }) {
  return (
    <label className="block min-w-0">
      <span className={label}>{title}</span>
      {children}
    </label>
  );
}
function Empty({
  children = "اطلاعاتی برای نمایش وجود ندارد.",
}: {
  children?: ReactNode;
}) {
  return (
    <div className="rounded-xl border border-dashed border-border p-8 text-center text-sm text-muted">
      {children}
    </div>
  );
}
function Table({
  headers,
  children,
}: {
  headers: string[];
  children: ReactNode;
}) {
  return (
    <div className="overflow-x-auto rounded-xl border border-border">
      <table className="w-full min-w-[680px] text-right text-sm">
        <thead className="bg-surface-muted text-xs text-muted-strong">
          <tr>
            {headers.map((h) => (
              <th key={h} className="whitespace-nowrap px-4 py-3 font-bold">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border-subtle">{children}</tbody>
      </table>
    </div>
  );
}

export default function FinancePage() {
  const [company, setCompany] = useState("");
  const [companies, setCompanies] = useState<{ id: string; name: string; currency_code: string }[]>([]);
  const [switching, setSwitching] = useState(false);
  const [module, setModule] = useState<ModuleId>("people");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [people, setPeople] = useState<Person[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [defaults, setDefaults] = useState<any[]>([]);
  const [canManageChart, setCanManageChart] = useState(false);
  const [canDirectPost,setCanDirectPost]=useState(false);
  const [canWrite,setCanWrite]=useState(false);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [payments, setPayments] = useState<any[]>([]);
  const [documents, setDocuments] = useState<any[]>([]);
  const [bankRows, setBankRows] = useState<BankMovement[]>([]);
  const [candidates, setCandidates] = useState<Record<string, Candidate[]>>({});
  const [report, setReport] = useState<Report | null>(null);
  const [reportStart, setReportStart] = useState("");
  const [reportEnd, setReportEnd] = useState("");

  const [personForm, setPersonForm] = useState({
    name: "",
    contact_type: "customer",
    phone: "",
    national_id: "",
    email: "",
    address: "",
  });
  const [accountForm, setAccountForm] = useState({
    code: "",
    name: "",
    parent_id: "",
    account_type: "asset",
    normal_balance: "debit",
    is_group: false,
  });
  const [editAccount, setEditAccount] = useState<Account | null>(null);
  const [journalDate, setJournalDate] = useState(today);
  const [journalDescription, setJournalDescription] = useState("");
  const [journalLines, setJournalLines] = useState<JournalLine[]>([
    { account_id: "", contact_id: "", description: "", debit: "", credit: "" },
    { account_id: "", contact_id: "", description: "", debit: "", credit: "" },
  ]);
  const [invoiceHeader, setInvoiceHeader] = useState({
    number: "",
    contact_id: "",
    issued_on: today,
    due_date: today,
    description: "",
    discount: "0",
    tax_rate: "0",
  });
  const [invoiceLines, setInvoiceLines] = useState<InvoiceLine[]>([
    { title: "", quantity: "1", price: "0", discount: "0", account_id: "" },
  ]);
  const [paymentForm, setPaymentForm] = useState({
    invoice_id: "",
    amount: "",
    booked_on: today,
    method: "bank",
    reference: "",
  });
  const [cashForm, setCashForm] = useState({
    booked_on: today,
    description: "",
    amount: "",
    method: "bank",
  });
  const [bankCsv, setBankCsv] = useState(
    "date,amount,reference\n2026-12-08,12500000,TRX-001",
  );
  const [bankFilter, setBankFilter] = useState("all");

  const current = modules.find((item) => item.id === module)!;
  const debitTotal = journalLines.reduce(
    (sum, line) => sum + Math.max(0, Math.trunc(Number(line.debit || 0))),
    0,
  );
  const creditTotal = journalLines.reduce(
    (sum, line) => sum + Math.max(0, Math.trunc(Number(line.credit || 0))),
    0,
  );
  const journalBalanced =
    debitTotal > 0 &&
    debitTotal === creditTotal &&
    journalLines.every(
      (line) =>
        Number(line.debit || 0) > 0 !== Number(line.credit || 0) > 0 &&
        line.account_id,
    );
  const invoiceTotal = useMemo(
    () =>
      invoicePreview(
        invoiceLines,
        invoiceHeader.discount,
        invoiceHeader.tax_rate,
      ),
    [invoiceLines, invoiceHeader.discount, invoiceHeader.tax_rate],
  );
  const invoiceAccounts = accounts.filter(
    (a) =>
      a.is_active &&
      !a.is_group &&
      (module === "sales"
        ? a.account_type === "revenue"
        : ["expense", "asset"].includes(a.account_type)),
  );
  const openInvoices = invoices.filter((x) => x.posted && x.remaining > 0);

  const loadCompanyData = useCallback(async () => {
    if (!company) return;
    setBusy(true);
    setError("");
    try {
      const [p, chart, docs, sales, purchases, pays, banks] = await Promise.all(
        [
          finance(company, "people"),
          api<any>(company, "chart-of-accounts"),
          finance(company, "documents"),
          finance(company, "invoices?direction=sale"),
          finance(company, "invoices?direction=purchase"),
          finance(company, "payments"),
          finance(company, "banking"),
        ],
      );
      setPeople(p);
      setAccounts(chart.accounts || []);
      setDefaults(chart.defaults || []);
      setCanManageChart(!!chart.can_manage);
      setCanDirectPost(chart.role==="owner");
      setCanWrite(["owner","admin","accountant"].includes(chart.role));
      setDocuments(docs);
      setInvoices(
        [...(sales || []), ...(purchases || [])].sort(
          (a: Invoice, b: Invoice) => b.issued_on.localeCompare(a.issued_on),
        ),
      );
      setPayments(pays);
      setBankRows(banks);
    } catch (e) {
      setError(e instanceof Error ? e.message : "بارگذاری اطلاعات ناموفق بود.");
    } finally {
      setBusy(false);
    }
  }, [company]);

  useEffect(() => {
    const requested = new URLSearchParams(window.location.search).get(
      "module",
    ) as ModuleId | null;
    if (requested && modules.some((m) => m.id === requested))
      setModule(requested);
    Promise.all([
      fetch("/api/v1/auth/me", { credentials: "include" }),
      fetch("/api/v1/auth/companies", { credentials: "include" }),
    ]).then(async ([session, membership]) => {
      if (!session.ok || !membership.ok) throw new Error("پرونده‌های حساب بارگذاری نشدند.");
      const me = await session.json();
      const records = await membership.json();
      setCompanies(records.map((record: { company: { id: string; name: string; currency_code: string } }) => record.company));
      if (me.active_company_id) setCompany(me.active_company_id);
    }).catch(() => setError("پرونده‌های حساب بارگذاری نشدند."));
  }, []);
  useEffect(() => {
    if (company) loadCompanyData();
  }, [company, loadCompanyData]);
  useEffect(() => {
    if (module === "reports" && company)
      loadReport(); /* eslint-disable-next-line react-hooks/exhaustive-deps */
  }, [module, company]);

  async function chooseCompany(id: string) {
    if (!id || id === company || switching || busy) return;
    if (!window.confirm("پرونده تغییر می‌کند و اطلاعات واردشده در فرم این صفحه کنار گذاشته می‌شود. ادامه می‌دهید؟")) return;
    setSwitching(true);
    try {
      const response = await fetch("/api/v1/auth/companies/" + encodeURIComponent(id) + "/select", {
        method: "POST",
        credentials: "include",
      });
      if (!response.ok) throw new Error("انتخاب پرونده انجام نشد.");
      window.location.reload();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "انتخاب پرونده انجام نشد.");
      setSwitching(false);
    }
  }

  async function run(
    action: () => Promise<unknown>,
    success: string,
    refresh = true,
  ): Promise<boolean> {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
      setNotice(success);
      if (refresh) await loadCompanyData();
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : "عملیات انجام نشد.");
      return false;
    } finally {
      setBusy(false);
    }
  }
  async function loadReport() {
    if (!company) return;
    setBusy(true);
    setError("");
    try {
      const query = new URLSearchParams();
      if (reportStart) query.set("start", reportStart);
      if (reportEnd) query.set("end", reportEnd);
      setReport(
        await finance(
          company,
          `reports/summary${query.size ? `?${query}` : ""}`,
        ),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "گزارش دریافت نشد.");
    } finally {
      setBusy(false);
    }
  }
  async function submitPerson(e: FormEvent) {
    e.preventDefault();
    const saved = await run(
      () =>
        finance(
          company,
          "people",
          json("POST", {
            ...personForm,
            phone: personForm.phone || null,
            national_id: personForm.national_id || null,
            email: personForm.email || null,
            address: personForm.address || null,
          }),
        ),
      "طرف حساب با موفقیت ایجاد شد.",
    );
    if (!saved) return;
    setPersonForm({
      name: "",
      contact_type: "customer",
      phone: "",
      national_id: "",
      email: "",
      address: "",
    });
  }
  async function submitAccount(e: FormEvent) {
    e.preventDefault();
    const parent = accounts.find((a) => a.id === accountForm.parent_id);
    const payload = {
      code: accountForm.code,
      name: accountForm.name,
      parent_id: accountForm.parent_id || null,
      account_type: parent ? parent.account_type : accountForm.account_type,
      normal_balance: parent
        ? parent.normal_balance
        : accountForm.normal_balance,
      is_group: parent ? accountForm.is_group : true,
    };
    const saved = await run(
      () => api(company, "accounts", json("POST", payload)),
      "حساب جدید به کدینگ اضافه شد.",
    );
    if (!saved) return;
    setAccountForm({
      code: "",
      name: "",
      parent_id: "",
      account_type: "asset",
      normal_balance: "debit",
      is_group: false,
    });
  }
  async function saveAccountEdit(e: FormEvent) {
    e.preventDefault();
    if (!editAccount) return;
    await run(
      () =>
        api(
          company,
          `accounts/${editAccount.id}`,
          json("PATCH", {
            name: editAccount.name,
            is_active: editAccount.is_active,
          }),
        ),
      "اطلاعات حساب به‌روزرسانی شد.",
    );
    setEditAccount(null);
  }
  async function submitJournal(e: FormEvent) {
    e.preventDefault();
    if (!journalBalanced) {
      setError(
        "سند باید حداقل دو ردیف معتبر داشته باشد و جمع بدهکار و بستانکار آن برابر باشد.",
      );
      return;
    }
    const saved = await run(async () => {
      const draft = await finance(
        company,
        `documents?post=${canDirectPost}`,
        json("POST", {
          entry_date: journalDate,
          description: journalDescription,
          lines: journalLines.map((line) => ({
            account_id: line.account_id,
            contact_id: line.contact_id || null,
            description: line.description || null,
            debit: Number(line.debit || 0),
            credit: Number(line.credit || 0),
          })),
        }),
      );
      return draft;
    }, canDirectPost?"سند ثبت و قطعی شد.":"پیش‌نویس ذخیره شد؛ از کنترل حسابداری برای بررسی و تأیید استفاده کنید.");
    if (!saved) return;
    setJournalDescription("");
    setJournalLines([
      {
        account_id: "",
        contact_id: "",
        description: "",
        debit: "",
        credit: "",
      },
      {
        account_id: "",
        contact_id: "",
        description: "",
        debit: "",
        credit: "",
      },
    ]);
  }
  async function submitInvoice(e: FormEvent) {
    e.preventDefault();
    if (
      !invoiceHeader.number ||
      !invoiceHeader.contact_id ||
      invoiceLines.some(
        (x) => !x.title || !x.account_id || quantityMicros(x.quantity) <= 0,
      )
    ) {
      setError("شماره، طرف حساب و اطلاعات کامل تمام ردیف‌ها الزامی است.");
      return;
    }
    const saved = await run(async () => {
      const direction = module === "sales" ? "sale" : "purchase";
      const draft = await finance(
        company,
        `invoices/${direction}?post=${canManageChart}`,
        json("POST", {
          ...invoiceHeader,
          discount: Number(invoiceHeader.discount || 0),
          tax_rate: Number(invoiceHeader.tax_rate || 0),
          lines: invoiceLines.map((line) => ({
            ...line,
            quantity: line.quantity,
            price: Number(line.price || 0),
            discount: Number(line.discount || 0),
          })),
        }),
      );
      return draft;
    }, canManageChart?"فاکتور ثبت و به سند حسابداری متصل شد.":"پیش‌نویس فاکتور ذخیره شد؛ مدیر یا مالک آن را قطعی می‌کند.");
    if (!saved) return;
    setInvoiceHeader({
      number: "",
      contact_id: "",
      issued_on: today,
      due_date: today,
      description: "",
      discount: "0",
      tax_rate: "0",
    });
    setInvoiceLines([
      { title: "", quantity: "1", price: "0", discount: "0", account_id: "" },
    ]);
  }
  async function submitPayment(e: FormEvent) {
    e.preventDefault();
    const selected = openInvoices.find((x) => x.id === paymentForm.invoice_id);
    if (
      !selected ||
      Number(paymentForm.amount) <= 0 ||
      Number(paymentForm.amount) > selected.remaining
    ) {
      setError(
        "مبلغ دریافت/پرداخت باید مثبت و حداکثر برابر مانده فاکتور باشد.",
      );
      return;
    }
    const saved = await run(
      () =>
        finance(
          company,
          "payments",
          json("POST", { ...paymentForm, amount: Number(paymentForm.amount) }),
        ),
      "دریافت/پرداخت ثبت و سند حسابداری آن قطعی شد.",
    );
    if (!saved) return;
    setPaymentForm({
      invoice_id: "",
      amount: "",
      booked_on: today,
      method: "bank",
      reference: "",
    });
  }
  async function submitCash(e: FormEvent) {
    e.preventDefault();
    const saved = await run(
      () =>
        finance(
          company,
          module,
          json("POST", { ...cashForm, amount: Number(cashForm.amount) }),
        ),
      "عملیات و سند حسابداری آن ثبت و قطعی شد.",
    );
    if (saved) setCashForm({ ...cashForm, description: "", amount: "" });
  }
  async function importBank(e: FormEvent) {
    e.preventDefault();
    await run(
      () =>
        finance(company, "banking/import", json("POST", { csv_text: bankCsv })),
      "گردش‌های بانکی وارد شدند.",
    );
  }
  async function showCandidates(row: BankMovement) {
    setError("");
    try {
      const data = await finance(company, `banking/${row.id}/candidates`);
      setCandidates((old) => ({ ...old, [row.id]: data }));
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "دریافت گزینه‌های تطبیق ناموفق بود.",
      );
    }
  }
  async function matchBank(row: BankMovement, candidate: Candidate) {
    await run(
      () =>
        finance(
          company,
          `banking/${row.id}/match`,
          json("POST", { journal_line_id: candidate.journal_line_id }),
        ),
      "گردش بانکی با سند انتخابی تطبیق داده شد.",
    );
    setCandidates((old) => ({ ...old, [row.id]: [] }));
  }
  const filteredBankRows = bankRows.filter(
    (row) =>
      bankFilter === "all" ||
      (bankFilter === "matched" ? row.matched : !row.matched),
  );

  return (
    <main className="mx-auto max-w-[1600px] p-4 md:p-7" dir="rtl">
      <a className="mb-4 inline-flex rounded-lg border border-border bg-white px-4 py-2 text-sm text-brand-accent" href="/ledger-control">کنترل حسابداری، دوره‌ها و کارتابل اسناد ←</a>
      <div className="page-heading">
        <div>
          <p className="text-xs font-semibold text-brand-accent">
            حساب‌یار AI / عملیات مالی
          </p>
          <h1 className="page-title mt-1">مرکز عملیات مالی</h1>
          <p className="page-description">
            ثبت، کنترل و گزارش‌گیری مالی در فضای کاری شرکت
          </p>
        </div>
        <div className="flex w-full flex-wrap gap-2 md:w-auto">
          <label className="flex items-center gap-2 text-sm font-medium">
            پرونده
            <select className="w-full rounded-lg border border-border bg-white px-3 py-2"
              value={company} disabled={busy || switching} onChange={(event) => void chooseCompany(event.target.value)}>
              <option value="">انتخاب پرونده</option>
              {companies.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.currency_code === "IRR" ? "ریال" : item.currency_code}</option>)}
            </select>
          </label>
          <Button onClick={loadCompanyData} disabled={busy}>
            بارگذاری مجدد
          </Button>
        </div>
      </div>
      {error && (
        <div
          role="alert"
          className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
        >
          {error}
        </div>
      )}
      {notice && (
        <div
          role="status"
          className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
        >
          {notice}
        </div>
      )}
      {!company ? (
        <Card>
          <CardContent className="p-8 text-center text-sm text-muted">
            برای شروع، <a href="/companies" className="underline">یک پرونده را انتخاب یا ایجاد کنید</a>.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[250px_minmax(0,1fr)]">
          <Card className="h-fit">
            <CardContent className="p-3">
              <div className="mb-2 px-3 py-2">
                <p className="text-xs font-bold text-muted">
                  ماژول‌های حسابداری
                </p>
              </div>
              <nav className="flex gap-1 overflow-x-auto xl:flex-col">
                {modules.map((item) => (
                  <button
                    key={item.id}
                    onClick={() => {
                      setModule(item.id);
                      setError("");
                      setNotice("");
                    }}
                    className={`min-w-max rounded-xl px-3 py-3 text-right transition xl:w-full ${module === item.id ? "bg-brand-50 text-brand-800 ring-1 ring-brand-100" : "text-muted-strong hover:bg-surface-muted"}`}
                  >
                    <span className="block text-sm font-bold">
                      {item.label}
                    </span>
                    <span className="mt-0.5 hidden text-[11px] opacity-70 xl:block">
                      {item.hint}
                    </span>
                  </button>
                ))}
              </nav>
            </CardContent>
          </Card>
          <section className="min-w-0 space-y-4">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle>{current.label}</CardTitle>
                    <p className="mt-1 text-xs text-muted">{current.hint}</p>
                  </div>
                  <span className="rounded-full bg-surface-muted px-3 py-1 text-xs text-muted">
                    {busy ? "در حال پردازش…" : "متصل به API مالی"}
                  </span>
                </div>
              </CardHeader>
              <CardContent className="space-y-5">
                {(module === "expenses" || module === "income") && (
                  <>
                    <form
                      onSubmit={submitCash}
                      className="grid gap-3 rounded-xl border border-border bg-surface-muted/60 p-4 md:grid-cols-2"
                    >
                      <Field title="شرح عملیات">
                        <Input
                          required
                          maxLength={400}
                          value={cashForm.description}
                          onChange={(e) =>
                            setCashForm({
                              ...cashForm,
                              description: e.target.value,
                            })
                          }
                        />
                      </Field>
                      <Field title="مبلغ (واحد پایه شرکت)">
                        <Input
                          required
                          type="number"
                          min="1"
                          step="1"
                          value={cashForm.amount}
                          onChange={(e) =>
                            setCashForm({ ...cashForm, amount: e.target.value })
                          }
                        />
                      </Field>
                      <Field title="تاریخ">
                        <Input
                          required
                          type="date"
                          value={cashForm.booked_on}
                          onChange={(e) =>
                            setCashForm({
                              ...cashForm,
                              booked_on: e.target.value,
                            })
                          }
                        />
                      </Field>
                      <Field title="روش">
                        <select
                          className={field}
                          value={cashForm.method}
                          onChange={(e) =>
                            setCashForm({ ...cashForm, method: e.target.value })
                          }
                        >
                          <option value="bank">بانک</option>
                          <option value="cash">صندوق</option>
                        </select>
                      </Field>
                      <div>
                        <Button type="submit" disabled={busy}>
                          ثبت و قطعی‌سازی
                        </Button>
                      </div>
                    </form>
                    <p className="text-xs text-muted">
                      دوره مالی باز و حساب‌های پیش‌فرض لازم است.{" "}
                      <a className="underline" href="/settings">
                        تنظیمات شرکت
                      </a>
                    </p>
                    <Table headers={["شماره سند", "تاریخ", "شرح", "وضعیت"]}>
                      {documents
                        .filter(
                          (d) =>
                            d.source_type ===
                            (module === "expenses" ? "expense" : "income"),
                        )
                        .map((d) => (
                          <tr key={d.id}>
                            <td className="p-3">{d.number}</td>
                            <td className="p-3">{d.date}</td>
                            <td className="p-3">{d.description}</td>
                            <td className="p-3">
                              {statusFa[d.status] || d.status}
                            </td>
                          </tr>
                        ))}
                    </Table>
                  </>
                )}
                {module === "people" && (
                  <>
                    <form
                      onSubmit={submitPerson}
                      className="grid gap-3 rounded-xl border border-border bg-surface-muted/60 p-4 md:grid-cols-3"
                    >
                      <Field title="نام شخص / شرکت">
                        <Input
                          required
                          value={personForm.name}
                          onChange={(e) =>
                            setPersonForm({
                              ...personForm,
                              name: e.target.value,
                            })
                          }
                          placeholder="مثلاً شرکت پارس افزار"
                        />
                      </Field>
                      <Field title="نوع طرف حساب">
                        <select
                          className={field}
                          value={personForm.contact_type}
                          onChange={(e) =>
                            setPersonForm({
                              ...personForm,
                              contact_type: e.target.value,
                            })
                          }
                        >
                          <option value="customer">مشتری</option>
                          <option value="supplier">تأمین‌کننده</option>
                          <option value="both">مشتری و تأمین‌کننده</option>
                          <option value="other">سایر</option>
                        </select>
                      </Field>
                      <Field title="شماره تماس">
                        <Input
                          value={personForm.phone}
                          onChange={(e) =>
                            setPersonForm({
                              ...personForm,
                              phone: e.target.value,
                            })
                          }
                        />
                      </Field>
                      <Field title="شناسه ملی">
                        <Input
                          value={personForm.national_id}
                          onChange={(e) =>
                            setPersonForm({
                              ...personForm,
                              national_id: e.target.value,
                            })
                          }
                        />
                      </Field>
                      <Field title="ایمیل">
                        <Input
                          type="email"
                          value={personForm.email}
                          onChange={(e) =>
                            setPersonForm({
                              ...personForm,
                              email: e.target.value,
                            })
                          }
                        />
                      </Field>
                      <Field title="نشانی">
                        <Input
                          value={personForm.address}
                          onChange={(e) =>
                            setPersonForm({
                              ...personForm,
                              address: e.target.value,
                            })
                          }
                        />
                      </Field>
                      <div className="md:col-span-3">
                        <Button type="submit" disabled={busy}>
                          ایجاد طرف حساب
                        </Button>
                      </div>
                    </form>
                    {people.length ? (
                      <Table
                        headers={["نام", "نوع", "تلفن", "شناسه ملی", "وضعیت"]}
                      >
                        {people.map((p) => (
                          <tr key={p.id}>
                            <td className="px-4 py-3 font-semibold">
                              {p.name}
                            </td>
                            <td className="px-4 py-3">
                              {
                                {
                                  customer: "مشتری",
                                  supplier: "تأمین‌کننده",
                                  both: "هر دو",
                                  other: "سایر",
                                }[p.contact_type]
                              }
                            </td>
                            <td className="px-4 py-3">{p.phone || "—"}</td>
                            <td className="px-4 py-3">
                              {p.national_id || "—"}
                            </td>
                            <td className="px-4 py-3">
                              {p.is_active ? "فعال" : "غیرفعال"}
                            </td>
                          </tr>
                        ))}
                      </Table>
                    ) : (
                      <Empty />
                    )}
                  </>
                )}

                {module === "chart" && (
                  <>
                    {canManageChart && (
                      <form
                        onSubmit={submitAccount}
                        className="grid gap-3 rounded-xl border border-border bg-surface-muted/60 p-4 md:grid-cols-3"
                      >
                        <Field title="کد حساب">
                          <Input
                            required
                            value={accountForm.code}
                            onChange={(e) =>
                              setAccountForm({
                                ...accountForm,
                                code: e.target.value,
                              })
                            }
                            placeholder="مثلاً 4103"
                          />
                        </Field>
                        <Field title="عنوان حساب">
                          <Input
                            required
                            value={accountForm.name}
                            onChange={(e) =>
                              setAccountForm({
                                ...accountForm,
                                name: e.target.value,
                              })
                            }
                            placeholder="عنوان حساب"
                          />
                        </Field>
                        <Field title="حساب والد">
                          <select
                            className={field}
                            value={accountForm.parent_id}
                            onChange={(e) =>
                              setAccountForm({
                                ...accountForm,
                                parent_id: e.target.value,
                              })
                            }
                          >
                            <option value="">حساب کل جدید</option>
                            {accounts
                              .filter(
                                (a) => a.is_active && a.is_group && a.level < 3,
                              )
                              .map((a) => (
                                <option key={a.id} value={a.id}>
                                  {a.code} — {a.name}
                                </option>
                              ))}
                          </select>
                        </Field>
                        {!accountForm.parent_id && (
                          <>
                            <Field title="ماهیت حساب">
                              <select
                                className={field}
                                value={accountForm.account_type}
                                onChange={(e) =>
                                  setAccountForm({
                                    ...accountForm,
                                    account_type: e.target.value,
                                    normal_balance: [
                                      "asset",
                                      "expense",
                                    ].includes(e.target.value)
                                      ? "debit"
                                      : "credit",
                                  })
                                }
                              >
                                {Object.entries(accountTypeFa).map(([v, t]) => (
                                  <option key={v} value={v}>
                                    {t}
                                  </option>
                                ))}
                              </select>
                            </Field>
                            <Field title="ماهیت مانده">
                              <select
                                className={field}
                                value={accountForm.normal_balance}
                                onChange={(e) =>
                                  setAccountForm({
                                    ...accountForm,
                                    normal_balance: e.target.value,
                                  })
                                }
                              >
                                <option value="debit">بدهکار</option>
                                <option value="credit">بستانکار</option>
                              </select>
                            </Field>
                          </>
                        )}
                        {accountForm.parent_id && (
                          <Field title="نوع زیرحساب">
                            <select
                              className={field}
                              value={String(accountForm.is_group)}
                              onChange={(e) =>
                                setAccountForm({
                                  ...accountForm,
                                  is_group: e.target.value === "true",
                                })
                              }
                            >
                              <option value="false">
                                قابل ثبت (تفصیلی/معین)
                              </option>
                              <option value="true">
                                گروهی (دارای زیرحساب)
                              </option>
                            </select>
                          </Field>
                        )}
                        <div className="flex items-end">
                          <Button type="submit" disabled={busy}>
                            افزودن حساب
                          </Button>
                        </div>
                      </form>
                    )}
                    {accounts.length === 0 && canManageChart && (
                      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4">
                        <div>
                          <p className="text-sm font-bold text-amber-900">
                            کدینگ پایه ایجاد نشده است
                          </p>
                          <p className="mt-1 text-xs text-amber-800">
                            برای شروع ثبت فاکتور و سند، ساختار پایه حساب‌ها و
                            حساب‌های پیش‌فرض را ایجاد کنید.
                          </p>
                        </div>
                        <Button
                          onClick={() =>
                            run(
                              () =>
                                api(
                                  company,
                                  "chart-of-accounts/seed",
                                  json("POST"),
                                ),
                              "کدینگ پایه و حساب‌های پیش‌فرض ایجاد شدند.",
                            )
                          }
                        >
                          ایجاد کدینگ پایه
                        </Button>
                      </div>
                    )}
                    {defaults.length > 0 && (
                      <div className="rounded-xl border border-border p-4">
                        <h3 className="mb-3 text-sm font-bold">
                          حساب‌های پیش‌فرض عملیاتی
                        </h3>
                        <div className="grid gap-3 md:grid-cols-2">
                          {defaults.map((d) => (
                            <Field key={d.purpose} title={d.label}>
                              <select
                                disabled={!canManageChart}
                                className={field}
                                value={d.account_id || ""}
                                onChange={(e) =>
                                  run(
                                    () =>
                                      api(
                                        company,
                                        `account-defaults/${d.purpose}`,
                                        json("PUT", {
                                          account_id: e.target.value,
                                        }),
                                      ),
                                    `حساب پیش‌فرض «${d.label}» تغییر کرد.`,
                                  )
                                }
                              >
                                <option value="">انتخاب نشده</option>
                                {accounts
                                  .filter(
                                    (a) =>
                                      a.is_active &&
                                      !a.is_group &&
                                      a.account_type === d.account_type,
                                  )
                                  .map((a) => (
                                    <option key={a.id} value={a.id}>
                                      {a.code} — {a.name}
                                    </option>
                                  ))}
                              </select>
                            </Field>
                          ))}
                        </div>
                      </div>
                    )}
                    {accounts.length ? (
                      <Table
                        headers={[
                          "کد",
                          "عنوان",
                          "نوع",
                          "سطح",
                          "ماهیت",
                          "وضعیت",
                          ...(canManageChart ? ["عملیات"] : []),
                        ]}
                      >
                        {accounts.map((a) => (
                          <tr key={a.id}>
                            <td className="px-4 py-3 font-mono">{a.code}</td>
                            <td className="px-4 py-3 font-semibold">
                              {a.name}
                            </td>
                            <td className="px-4 py-3">
                              {accountTypeFa[a.account_type]}
                            </td>
                            <td className="px-4 py-3">
                              {a.level === 1
                                ? "کل"
                                : a.level === 2
                                  ? "معین"
                                  : "تفصیلی"}
                              {a.is_group ? " / گروهی" : ""}
                            </td>
                            <td className="px-4 py-3">
                              {a.normal_balance === "debit"
                                ? "بدهکار"
                                : "بستانکار"}
                            </td>
                            <td className="px-4 py-3">
                              {a.is_active ? "فعال" : "غیرفعال"}
                            </td>
                            {canManageChart && (
                              <td className="px-4 py-3">
                                <button
                                  className="text-xs font-bold text-brand-accent"
                                  onClick={() => setEditAccount(a)}
                                >
                                  ویرایش
                                </button>
                              </td>
                            )}
                          </tr>
                        ))}
                      </Table>
                    ) : (
                      <Empty>
                        کدینگ حسابی ثبت نشده است؛ ابتدا الگوی پایه را از تنظیمات
                        کدینگ ایجاد کنید.
                      </Empty>
                    )}
                    {editAccount && (
                      <form
                        onSubmit={saveAccountEdit}
                        className="flex flex-wrap items-end gap-3 rounded-xl border border-brand-100 bg-brand-50/40 p-4"
                      >
                        <Field title="عنوان حساب">
                          <Input
                            value={editAccount.name}
                            onChange={(e) =>
                              setEditAccount({
                                ...editAccount,
                                name: e.target.value,
                              })
                            }
                          />
                        </Field>
                        <Field title="وضعیت">
                          <select
                            className={field}
                            value={String(editAccount.is_active)}
                            onChange={(e) =>
                              setEditAccount({
                                ...editAccount,
                                is_active: e.target.value === "true",
                              })
                            }
                          >
                            <option value="true">فعال</option>
                            <option value="false">غیرفعال</option>
                          </select>
                        </Field>
                        <Button type="submit" disabled={busy}>
                          ذخیره تغییرات
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => setEditAccount(null)}
                        >
                          انصراف
                        </Button>
                      </form>
                    )}
                  </>
                )}

                {module === "documents" && (
                  <>
                    <form onSubmit={submitJournal} className="space-y-4">
                      <div className="grid gap-3 md:grid-cols-2">
                        <Field title="تاریخ سند">
                          <Input
                            type="date"
                            required
                            value={journalDate}
                            onChange={(e) => setJournalDate(e.target.value)}
                          />
                        </Field>
                        <Field title="شرح سند">
                          <Input
                            required
                            value={journalDescription}
                            onChange={(e) =>
                              setJournalDescription(e.target.value)
                            }
                            placeholder="شرح کامل رویداد مالی"
                          />
                        </Field>
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="text-sm font-bold">ردیف‌های سند</h3>
                        <Button
                          type="button"
                          variant="outline"
                          onClick={() =>
                            setJournalLines([
                              ...journalLines,
                              {
                                account_id: "",
                                contact_id: "",
                                description: "",
                                debit: "",
                                credit: "",
                              },
                            ])
                          }
                        >
                          افزودن ردیف
                        </Button>
                      </div>
                      <div className="space-y-3">
                        {journalLines.map((line, index) => (
                          <div
                            key={index}
                            className="grid gap-2 rounded-xl border border-border p-3 md:grid-cols-[1.4fr_1fr_1fr_1fr_auto]"
                          >
                            <Field title={`حساب ردیف ${index + 1}`}>
                              <select
                                required
                                className={field}
                                value={line.account_id}
                                onChange={(e) =>
                                  setJournalLines(
                                    journalLines.map((x, i) =>
                                      i === index
                                        ? { ...x, account_id: e.target.value }
                                        : x,
                                    ),
                                  )
                                }
                              >
                                <option value="">انتخاب حساب</option>
                                {accounts
                                  .filter((a) => a.is_active && !a.is_group)
                                  .map((a) => (
                                    <option key={a.id} value={a.id}>
                                      {a.code} — {a.name}
                                    </option>
                                  ))}
                              </select>
                            </Field>
                            <Field title="طرف حساب (اختیاری)">
                              <select
                                className={field}
                                value={line.contact_id}
                                onChange={(e) =>
                                  setJournalLines(
                                    journalLines.map((x, i) =>
                                      i === index
                                        ? { ...x, contact_id: e.target.value }
                                        : x,
                                    ),
                                  )
                                }
                              >
                                <option value="">بدون طرف حساب</option>
                                {people
                                  .filter((p) => p.is_active)
                                  .map((p) => (
                                    <option key={p.id} value={p.id}>
                                      {p.name}
                                    </option>
                                  ))}
                              </select>
                            </Field>
                            <Field title="بدهکار (ریال)">
                              <Input
                                type="number"
                                min="0"
                                value={line.debit}
                                onChange={(e) =>
                                  setJournalLines(
                                    journalLines.map((x, i) =>
                                      i === index
                                        ? {
                                            ...x,
                                            debit: e.target.value,
                                            credit: e.target.value
                                              ? "0"
                                              : x.credit,
                                          }
                                        : x,
                                    ),
                                  )
                                }
                              />
                            </Field>
                            <Field title="بستانکار (ریال)">
                              <Input
                                type="number"
                                min="0"
                                value={line.credit}
                                onChange={(e) =>
                                  setJournalLines(
                                    journalLines.map((x, i) =>
                                      i === index
                                        ? {
                                            ...x,
                                            credit: e.target.value,
                                            debit: e.target.value
                                              ? "0"
                                              : x.debit,
                                          }
                                        : x,
                                    ),
                                  )
                                }
                              />
                            </Field>
                            <div className="flex items-end">
                              <Button
                                type="button"
                                variant="ghost"
                                disabled={journalLines.length <= 2}
                                onClick={() =>
                                  setJournalLines(
                                    journalLines.filter((_, i) => i !== index),
                                  )
                                }
                              >
                                حذف
                              </Button>
                            </div>
                            <div className="md:col-span-5">
                              <Input
                                value={line.description}
                                onChange={(e) =>
                                  setJournalLines(
                                    journalLines.map((x, i) =>
                                      i === index
                                        ? { ...x, description: e.target.value }
                                        : x,
                                    ),
                                  )
                                }
                                placeholder="شرح ردیف (اختیاری)"
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                      <div
                        className={`flex flex-wrap items-center justify-between gap-3 rounded-xl p-4 ${journalBalanced ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900"}`}
                      >
                        <div className="flex gap-5 text-sm">
                          <span>
                            جمع بدهکار: <b>{money(debitTotal)}</b>
                          </span>
                          <span>
                            جمع بستانکار: <b>{money(creditTotal)}</b>
                          </span>
                          <span>
                            اختلاف:{" "}
                            <b>{money(Math.abs(debitTotal - creditTotal))}</b>
                          </span>
                        </div>
                        <span className="text-xs font-bold">
                          {journalBalanced
                            ? "سند متوازن است"
                            : "سند هنوز متوازن نیست"}
                        </span>
                      </div>
                      <Button
                        type="submit"
                        disabled={
                          busy || !canWrite || !journalBalanced || !journalDescription.trim()
                        }
                      >
                        {canDirectPost?"ثبت و قطعی‌سازی سند":"ذخیره پیش‌نویس سند"}
                      </Button>
                    </form>
                    <div className="border-t border-border pt-4">
                      <h3 className="mb-3 text-sm font-bold">اسناد اخیر</h3>
                      {documents.length ? (
                        <Table
                          headers={[
                            "شماره",
                            "تاریخ",
                            "شرح",
                            "وضعیت",
                            "تعداد ردیف",
                          ]}
                        >
                          {documents.map((d) => (
                            <tr key={d.id}>
                              <td className="px-4 py-3">{d.number}</td>
                              <td className="px-4 py-3">{d.date}</td>
                              <td className="px-4 py-3"><a href={`/accounting/${d.id}`} className="text-brand-accent underline">{d.description}</a></td>
                              <td className="px-4 py-3">
                                {statusFa[d.status] || d.status}
                              </td>
                              <td className="px-4 py-3">
                                {d.lines?.length || 0}
                              </td>
                            </tr>
                          ))}
                        </Table>
                      ) : (
                        <Empty />
                      )}
                    </div>
                  </>
                )}

                {(module === "sales" || module === "purchases") && (
                  <>
                    <form onSubmit={submitInvoice} className="space-y-4">
                      <div className="grid gap-3 md:grid-cols-3">
                        <Field title="شماره فاکتور">
                          <Input
                            required
                            value={invoiceHeader.number}
                            onChange={(e) =>
                              setInvoiceHeader({
                                ...invoiceHeader,
                                number: e.target.value,
                              })
                            }
                          />
                        </Field>
                        <Field
                          title={module === "sales" ? "مشتری" : "تأمین‌کننده"}
                        >
                          <select
                            required
                            className={field}
                            value={invoiceHeader.contact_id}
                            onChange={(e) =>
                              setInvoiceHeader({
                                ...invoiceHeader,
                                contact_id: e.target.value,
                              })
                            }
                          >
                            <option value="">انتخاب طرف حساب</option>
                            {people
                              .filter(
                                (p) =>
                                  p.is_active &&
                                  (module === "sales"
                                    ? ["customer", "both"].includes(
                                        p.contact_type,
                                      )
                                    : ["supplier", "both"].includes(
                                        p.contact_type,
                                      )),
                              )
                              .map((p) => (
                                <option key={p.id} value={p.id}>
                                  {p.name}
                                </option>
                              ))}
                          </select>
                        </Field>
                        <Field title="تاریخ صدور">
                          <Input
                            type="date"
                            required
                            value={invoiceHeader.issued_on}
                            onChange={(e) =>
                              setInvoiceHeader({
                                ...invoiceHeader,
                                issued_on: e.target.value,
                              })
                            }
                          />
                        </Field>
                        <Field title="سررسید">
                          <Input
                            type="date"
                            required
                            min={invoiceHeader.issued_on}
                            value={invoiceHeader.due_date}
                            onChange={(e) =>
                              setInvoiceHeader({
                                ...invoiceHeader,
                                due_date: e.target.value,
                              })
                            }
                          />
                        </Field>
                        <Field title="تخفیف کل (ریال)">
                          <Input
                            type="number"
                            min="0"
                            value={invoiceHeader.discount}
                            onChange={(e) =>
                              setInvoiceHeader({
                                ...invoiceHeader,
                                discount: e.target.value,
                              })
                            }
                          />
                        </Field>
                        <Field title="نرخ مالیات (%)">
                          <Input
                            type="number"
                            min="0"
                            max="100"
                            step="0.01"
                            value={invoiceHeader.tax_rate}
                            onChange={(e) =>
                              setInvoiceHeader({
                                ...invoiceHeader,
                                tax_rate: e.target.value,
                              })
                            }
                          />
                        </Field>
                        <div className="md:col-span-3">
                          <Field title="شرح فاکتور">
                            <Input
                              required
                              value={invoiceHeader.description}
                              onChange={(e) =>
                                setInvoiceHeader({
                                  ...invoiceHeader,
                                  description: e.target.value,
                                })
                              }
                            />
                          </Field>
                        </div>
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="text-sm font-bold">اقلام فاکتور</h3>
                        <Button
                          type="button"
                          variant="outline"
                          onClick={() =>
                            setInvoiceLines([
                              ...invoiceLines,
                              {
                                title: "",
                                quantity: "1",
                                price: "0",
                                discount: "0",
                                account_id: "",
                              },
                            ])
                          }
                        >
                          افزودن قلم
                        </Button>
                      </div>
                      {invoiceLines.map((line, index) => (
                        <div
                          key={index}
                          className="grid gap-2 rounded-xl border border-border p-3 md:grid-cols-[1.5fr_0.7fr_1fr_1fr_1.4fr_auto]"
                        >
                          <Field title="شرح قلم">
                            <Input
                              required
                              value={line.title}
                              onChange={(e) =>
                                setInvoiceLines(
                                  invoiceLines.map((x, i) =>
                                    i === index
                                      ? { ...x, title: e.target.value }
                                      : x,
                                  ),
                                )
                              }
                            />
                          </Field>
                          <Field title="تعداد">
                            <Input
                              required
                              type="number"
                              min="0.000001"
                              step="0.000001"
                              value={line.quantity}
                              onChange={(e) =>
                                setInvoiceLines(
                                  invoiceLines.map((x, i) =>
                                    i === index
                                      ? { ...x, quantity: e.target.value }
                                      : x,
                                  ),
                                )
                              }
                            />
                          </Field>
                          <Field title="قیمت واحد (ریال)">
                            <Input
                              required
                              type="number"
                              min="0"
                              value={line.price}
                              onChange={(e) =>
                                setInvoiceLines(
                                  invoiceLines.map((x, i) =>
                                    i === index
                                      ? { ...x, price: e.target.value }
                                      : x,
                                  ),
                                )
                              }
                            />
                          </Field>
                          <Field title="تخفیف ردیف">
                            <Input
                              type="number"
                              min="0"
                              value={line.discount}
                              onChange={(e) =>
                                setInvoiceLines(
                                  invoiceLines.map((x, i) =>
                                    i === index
                                      ? { ...x, discount: e.target.value }
                                      : x,
                                  ),
                                )
                              }
                            />
                          </Field>
                          <Field
                            title={
                              module === "sales"
                                ? "حساب درآمد"
                                : "حساب هزینه / دارایی"
                            }
                          >
                            <select
                              required
                              className={field}
                              value={line.account_id}
                              onChange={(e) =>
                                setInvoiceLines(
                                  invoiceLines.map((x, i) =>
                                    i === index
                                      ? { ...x, account_id: e.target.value }
                                      : x,
                                  ),
                                )
                              }
                            >
                              <option value="">انتخاب حساب معین/تفصیلی</option>
                              {invoiceAccounts.map((a) => (
                                <option key={a.id} value={a.id}>
                                  {a.code} — {a.name}
                                </option>
                              ))}
                            </select>
                          </Field>
                          <div className="flex items-end">
                            <Button
                              type="button"
                              variant="ghost"
                              disabled={invoiceLines.length === 1}
                              onClick={() =>
                                setInvoiceLines(
                                  invoiceLines.filter((_, i) => i !== index),
                                )
                              }
                            >
                              حذف
                            </Button>
                          </div>
                        </div>
                      ))}
                      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-surface-muted p-4">
                        <div>
                          <p className="text-xs text-muted">
                            جمع تقریبی با تخفیف و مالیات
                          </p>
                          <p className="mt-1 text-xl font-black">
                            <span className="numeric">
                              {money(invoiceTotal)}
                            </span>{" "}
                            <span className="text-xs font-normal text-muted">
                              ریال
                            </span>
                          </p>
                          <p className="mt-1 text-[11px] text-muted">
                            محاسبه قطعی مبلغ در سرور انجام می‌شود.
                          </p>
                        </div>
                        <Button
                          type="submit"
                          disabled={busy || !invoiceLines.length}
                        >
                          {canManageChart?"ثبت و قطعی‌سازی فاکتور":"ذخیره پیش‌نویس فاکتور"}
                        </Button>
                      </div>
                    </form>
                    <div className="border-t border-border pt-4">
                      <h3 className="mb-3 text-sm font-bold">
                        فاکتورهای {module === "sales" ? "فروش" : "خرید"}
                      </h3>
                      {invoices.filter(
                        (x) =>
                          x.direction ===
                          (module === "sales" ? "sale" : "purchase"),
                      ).length ? (
                        <Table
                          headers={[
                            "شماره",
                            "طرف حساب",
                            "تاریخ",
                            "مبلغ",
                            "تسویه‌شده",
                            "مانده",
                            "وضعیت",
                          ]}
                        >
                          {invoices
                            .filter(
                              (x) =>
                                x.direction ===
                                (module === "sales" ? "sale" : "purchase"),
                            )
                            .map((x) => (
                              <tr key={x.id}>
                                <td className="px-4 py-3">{x.number}</td>
                                <td className="px-4 py-3">{x.contact_name}</td>
                                <td className="px-4 py-3">{x.issued_on}</td>
                                <td className="px-4 py-3">{money(x.amount)}</td>
                                <td className="px-4 py-3">{money(x.paid)}</td>
                                <td className="px-4 py-3">
                                  {money(x.remaining)}
                                </td>
                                <td className="px-4 py-3">
                                  {x.posted ? "قطعی" : "پیش‌نویس"}
                                </td>
                              </tr>
                            ))}
                        </Table>
                      ) : (
                        <Empty />
                      )}
                    </div>
                  </>
                )}

                {module === "receivables" && (
                  <>
                    <form
                      onSubmit={submitPayment}
                      className="grid gap-3 rounded-xl border border-border bg-surface-muted/60 p-4 md:grid-cols-3"
                    >
                      <Field title="فاکتور باز">
                        <select
                          required
                          className={field}
                          value={paymentForm.invoice_id}
                          onChange={(e) =>
                            setPaymentForm({
                              ...paymentForm,
                              invoice_id: e.target.value,
                              amount: String(
                                openInvoices.find(
                                  (x) => x.id === e.target.value,
                                )?.remaining || "",
                              ),
                            })
                          }
                        >
                          <option value="">انتخاب فاکتور</option>
                          {openInvoices.map((x) => (
                            <option key={x.id} value={x.id}>
                              {x.direction === "sale" ? "دریافت" : "پرداخت"} —{" "}
                              {x.number} — {x.contact_name} — مانده{" "}
                              {money(x.remaining)} ریال
                            </option>
                          ))}
                        </select>
                      </Field>
                      <Field title="مبلغ (ریال)">
                        <Input
                          required
                          type="number"
                          min="1"
                          max={
                            openInvoices.find(
                              (x) => x.id === paymentForm.invoice_id,
                            )?.remaining || undefined
                          }
                          value={paymentForm.amount}
                          onChange={(e) =>
                            setPaymentForm({
                              ...paymentForm,
                              amount: e.target.value,
                            })
                          }
                        />
                      </Field>
                      <Field title="تاریخ عملیات">
                        <Input
                          required
                          type="date"
                          value={paymentForm.booked_on}
                          onChange={(e) =>
                            setPaymentForm({
                              ...paymentForm,
                              booked_on: e.target.value,
                            })
                          }
                        />
                      </Field>
                      <Field title="روش">
                        <select
                          className={field}
                          value={paymentForm.method}
                          onChange={(e) =>
                            setPaymentForm({
                              ...paymentForm,
                              method: e.target.value,
                            })
                          }
                        >
                          <option value="bank">بانک</option>
                          <option value="cash">صندوق</option>
                        </select>
                      </Field>
                      <Field title="شناسه پیگیری">
                        <Input
                          value={paymentForm.reference}
                          onChange={(e) =>
                            setPaymentForm({
                              ...paymentForm,
                              reference: e.target.value,
                            })
                          }
                        />
                      </Field>
                      <div className="flex items-end">
                        <Button
                          type="submit"
                          disabled={busy || !paymentForm.invoice_id}
                        >
                          ثبت دریافت / پرداخت
                        </Button>
                      </div>
                    </form>
                    {paymentForm.invoice_id && (
                      <div className="rounded-xl bg-brand-50 p-4 text-sm text-brand-900">
                        مانده قبل از عملیات:{" "}
                        <b>
                          {money(
                            openInvoices.find(
                              (x) => x.id === paymentForm.invoice_id,
                            )?.remaining || 0,
                          )}{" "}
                          ریال
                        </b>{" "}
                        — مانده پس از عملیات:{" "}
                        <b>
                          {money(
                            Math.max(
                              0,
                              (openInvoices.find(
                                (x) => x.id === paymentForm.invoice_id,
                              )?.remaining || 0) -
                                Number(paymentForm.amount || 0),
                            ),
                          )}{" "}
                          ریال
                        </b>
                      </div>
                    )}
                    <div>
                      <h3 className="mb-3 text-sm font-bold">مانده فاکتورها</h3>
                      {invoices.length ? (
                        <Table
                          headers={[
                            "نوع",
                            "شماره",
                            "طرف حساب",
                            "مبلغ",
                            "پرداخت‌شده",
                            "مانده",
                            "وضعیت",
                          ]}
                        >
                          {invoices.map((x) => (
                            <tr key={x.id}>
                              <td className="px-4 py-3">
                                {x.direction === "sale" ? "فروش" : "خرید"}
                              </td>
                              <td className="px-4 py-3">{x.number}</td>
                              <td className="px-4 py-3">{x.contact_name}</td>
                              <td className="px-4 py-3">{money(x.amount)}</td>
                              <td className="px-4 py-3">{money(x.paid)}</td>
                              <td className="px-4 py-3">
                                {money(x.remaining)}
                              </td>
                              <td className="px-4 py-3">
                                {x.posted ? "قطعی" : "پیش‌نویس"}
                              </td>
                            </tr>
                          ))}
                        </Table>
                      ) : (
                        <Empty />
                      )}
                    </div>
                    <div>
                      <h3 className="mb-3 text-sm font-bold">
                        تاریخچه دریافت و پرداخت
                      </h3>
                      {payments.length ? (
                        <Table
                          headers={[
                            "تاریخ",
                            "مبلغ",
                            "شناسه پیگیری",
                            "سند حسابداری",
                          ]}
                        >
                          {payments.map((p) => (
                            <tr key={p.id}>
                              <td className="px-4 py-3">{p.date}</td>
                              <td className="px-4 py-3">{money(p.amount)}</td>
                              <td className="px-4 py-3">
                                {p.reference || "—"}
                              </td>
                              <td className="px-4 py-3 font-mono text-xs">
                                {p.journal_id}
                              </td>
                            </tr>
                          ))}
                        </Table>
                      ) : (
                        <Empty />
                      )}
                    </div>
                  </>
                )}

                {module === "banking" && (
                  <>
                    <form
                      onSubmit={importBank}
                      className="space-y-3 rounded-xl border border-border bg-surface-muted/60 p-4"
                    >
                      <div>
                        <h3 className="text-sm font-bold">
                          ورود گردش بانکی از CSV
                        </h3>
                        <p className="mt-1 text-xs text-muted">
                          ستون‌ها دقیقاً: date,amount,reference — مبلغ مثبت برای
                          ورود و منفی برای خروج
                        </p>
                      </div>
                      <textarea
                        className={`${field} min-h-32 font-mono text-xs`}
                        value={bankCsv}
                        onChange={(e) => setBankCsv(e.target.value)}
                      />
                      <Button type="submit" disabled={busy}>
                        وارد کردن گردش‌ها
                      </Button>
                    </form>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-bold">
                        گردش‌ها و وضعیت تطبیق
                      </h3>
                      <select
                        className={`${field} w-44`}
                        value={bankFilter}
                        onChange={(e) => setBankFilter(e.target.value)}
                      >
                        <option value="all">همه گردش‌ها</option>
                        <option value="matched">تطبیق‌شده</option>
                        <option value="unmatched">تطبیق‌نشده</option>
                      </select>
                    </div>
                    {filteredBankRows.length ? (
                      <div className="space-y-3">
                        {filteredBankRows.map((row) => (
                          <div
                            key={row.id}
                            className="rounded-xl border border-border p-4"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-3">
                              <div>
                                <p className="font-bold">{row.reference}</p>
                                <p className="mt-1 text-xs text-muted">
                                  {row.date} ·{" "}
                                  {row.amount > 0 ? "واریز" : "برداشت"}
                                </p>
                              </div>
                              <div className="text-left">
                                <p className="font-bold">
                                  <span className="numeric">
                                    {money(Math.abs(row.amount))}
                                  </span>{" "}
                                  ریال
                                </p>
                                <p
                                  className={`mt-1 text-xs font-bold ${row.matched ? "text-emerald-700" : "text-amber-700"}`}
                                >
                                  {row.matched
                                    ? "تطبیق‌شده"
                                    : "در انتظار تطبیق"}
                                </p>
                              </div>
                              {!row.matched && (
                                <Button
                                  type="button"
                                  variant="outline"
                                  onClick={() => showCandidates(row)}
                                >
                                  یافتن سند متناظر
                                </Button>
                              )}
                            </div>
                            {candidates[row.id] && (
                              <div className="mt-3 border-t border-border pt-3">
                                {candidates[row.id].length ? (
                                  <div className="space-y-2">
                                    {candidates[row.id].map((c) => (
                                      <div
                                        key={c.journal_line_id}
                                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface-muted p-3 text-xs"
                                      >
                                        <div>
                                          <b>سند {c.entry_number}</b> ·{" "}
                                          {c.entry_date} · {c.description}
                                          <p className="mt-1 text-muted">
                                            {c.account_name} · بدهکار{" "}
                                            {money(c.debit)} · بستانکار{" "}
                                            {money(c.credit)}
                                          </p>
                                        </div>
                                        <Button
                                          size="sm"
                                          onClick={() => matchBank(row, c)}
                                          disabled={busy}
                                        >
                                          تطبیق این سند
                                        </Button>
                                      </div>
                                    ))}
                                  </div>
                                ) : (
                                  <p className="text-xs text-muted">
                                    سند قطعی متناظری با همین حساب، تاریخ و مبلغ
                                    پیدا نشد.
                                  </p>
                                )}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <Empty />
                    )}
                  </>
                )}

                {module === "reports" && (
                  <>
                    <div className="grid gap-3 rounded-xl border border-border bg-surface-muted/60 p-4 md:grid-cols-[1fr_1fr_auto]">
                      <Field title="از تاریخ">
                        <Input
                          type="date"
                          value={reportStart}
                          onChange={(e) => setReportStart(e.target.value)}
                        />
                      </Field>
                      <Field title="تا تاریخ">
                        <Input
                          type="date"
                          value={reportEnd}
                          onChange={(e) => setReportEnd(e.target.value)}
                        />
                      </Field>
                      <div className="flex items-end">
                        <Button onClick={loadReport} disabled={busy}>
                          به‌روزرسانی گزارش
                        </Button>
                      </div>
                    </div>
                    {report && (
                      <>
                        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                          {[
                            { title: "جمع بدهکار", value: report.totals.debit },
                            {
                              title: "جمع بستانکار",
                              value: report.totals.credit,
                            },
                            { title: "درآمد", value: report.totals.revenue },
                            { title: "هزینه", value: report.totals.expense },
                          ].map((item) => (
                            <div
                              key={item.title}
                              className="rounded-xl border border-border p-4"
                            >
                              <p className="text-xs text-muted">{item.title}</p>
                              <p className="mt-2 text-lg font-black">
                                <span className="numeric">
                                  {money(item.value)}
                                </span>
                                <span className="mr-1 text-xs font-normal text-muted">
                                  ریال
                                </span>
                              </p>
                            </div>
                          ))}
                        </div>
                        <div
                          className={`rounded-xl p-4 text-sm ${report.trial_balance_difference === 0 ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-800"}`}
                        >
                          اختلاف تراز آزمایشی:{" "}
                          <b>
                            {money(Math.abs(report.trial_balance_difference))}{" "}
                            ریال
                          </b>{" "}
                          —{" "}
                          {report.trial_balance_difference === 0
                            ? "تراز برقرار است"
                            : "تراز برقرار نیست؛ اسناد و مانده‌ها را بررسی کنید."}{" "}
                          <span className="mr-3">
                            سود / زیان خالص:{" "}
                            <b>{money(report.net_income)} ریال</b>
                          </span>
                        </div>
                        <Table
                          headers={[
                            "کد",
                            "حساب",
                            "نوع",
                            "بدهکار",
                            "بستانکار",
                            "مانده خالص",
                          ]}
                        >
                          {report.accounts
                            .filter((a) => a.has_activity)
                            .map((a) => (
                              <tr key={a.account_id}>
                                <td className="px-4 py-3 font-mono">
                                  {a.code}
                                </td>
                                <td className="px-4 py-3 font-semibold">
                                  {a.name}
                                </td>
                                <td className="px-4 py-3">
                                  {accountTypeFa[a.account_type]}
                                </td>
                                <td className="px-4 py-3">{money(a.debit)}</td>
                                <td className="px-4 py-3">{money(a.credit)}</td>
                                <td className="px-4 py-3">
                                  {money(Math.abs(a.balance))}{" "}
                                  {a.balance > 0
                                    ? "بدهکار"
                                    : a.balance < 0
                                      ? "بستانکار"
                                      : ""}
                                </td>
                              </tr>
                            ))}
                        </Table>
                      </>
                    )}
                  </>
                )}
              </CardContent>
            </Card>
          </section>
        </div>
      )}
    </main>
  );
}
