"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

const field =
  "h-10 w-full rounded-lg border border-[#E3E8F0] bg-white px-3 text-xs";
const button =
  "rounded-lg bg-[#16B887] px-4 py-2 text-xs font-bold text-white disabled:opacity-40";
async function request(path: string, body?: unknown) {
  const r = await fetch(path, {
    credentials: "include",
    cache: "no-store",
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  const data = await r.json();
  if (!r.ok)
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "اطلاعات واردشده معتبر نیست.",
    );
  return data;
}
export default function CompanySettings() {
  const [tab, setTab] = useState("شرکت"),
    [company, setCompany] = useState(""),
    [profile, setProfile] = useState<any>(null),
    [periods, setPeriods] = useState<any[]>([]);
  const [draft, setDraft] = useState({
      name: "",
      start_date: "",
      end_date: "",
    }),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [canManage, setCanManage] = useState(false);
  const tabs = [
    "شرکت",
    "کاربران و نقش‌ها",
    "کدینگ حساب‌ها",
    "اطلاعات مالیاتی",
    "اعلان‌ها",
  ];
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const me = await request("/api/v1/auth/me"),
          id = me.active_company_id;
        if (!id) throw new Error("ابتدا یک شرکت را انتخاب کنید.");
        const [details, rows, permissions] = await Promise.all([
          request(`/api/v1/companies/${id}`),
          request(`/api/v1/companies/${id}/finance/periods`),
          request(`/api/v1/companies/${id}/chart-of-accounts`),
        ]);
        if (active) {
          setCompany(id);
          setProfile(details);
          setPeriods(rows);
          setCanManage(permissions.can_manage);
        }
      } catch (e) {
        if (active) setError((e as Error).message);
      }
    })();
    return () => {
      active = false;
    };
  }, []);
  async function save() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const r = await fetch(`/api/v1/companies/${company}`, {
        method: "PATCH",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: profile.name,
          legal_name: profile.legal_name || null,
          national_id: profile.national_id || null,
          economic_code: profile.economic_code || null,
        }),
      });
      const data = await r.json();
      if (!r.ok)
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "مشخصات شرکت معتبر نیست.",
        );
      setProfile(data);
      setNotice("تغییرات در پایگاه داده ذخیره شد.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function addPeriod(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await request(`/api/v1/companies/${company}/finance/periods`, draft);
      setPeriods(await request(`/api/v1/companies/${company}/finance/periods`));
      setDraft({ name: "", start_date: "", end_date: "" });
      setNotice("دوره مالی ایجاد شد.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="grid gap-4 lg:grid-cols-[210px_minmax(0,1fr)]">
      <aside className="h-fit rounded-2xl border border-[#E3E8F0] bg-white p-2">
        {tabs.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`w-full rounded-lg px-3 py-2.5 text-right text-xs ${tab === t ? "bg-[#EDF9F5] font-bold text-[#16B887]" : "text-[#718078]"}`}
          >
            {t}
          </button>
        ))}
      </aside>
      <section className="space-y-5 rounded-2xl border border-[#E3E8F0] bg-white p-5">
        <h2 className="text-sm font-bold text-[#263957]">تنظیمات {tab}</h2>
        {error && (
          <p
            role="alert"
            className="rounded-lg bg-red-50 p-3 text-xs text-red-800"
          >
            {error}
          </p>
        )}
        {notice && (
          <p role="status" className="rounded-lg bg-green-50 p-3 text-xs">
            {notice}
          </p>
        )}
        {!company && (
          <Link className="text-xs underline" href="/companies">
            ورود و انتخاب شرکت
          </Link>
        )}
        {company &&
          profile &&
          (tab === "شرکت" || tab === "اطلاعات مالیاتی") && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                {[
                  { key: "name", label: "نام شرکت" },
                  { key: "legal_name", label: "نام ثبتی" },
                  { key: "national_id", label: "شناسه ملی" },
                  { key: "economic_code", label: "کد اقتصادی" },
                ].map((f) => (
                  <label
                    key={f.key}
                    className="grid gap-2 text-xs text-[#68766f]"
                  >
                    {f.label}
                    <input
                      className={field}
                      disabled={!canManage}
                      value={profile[f.key] || ""}
                      onChange={(e) =>
                        setProfile({ ...profile, [f.key]: e.target.value })
                      }
                    />
                  </label>
                ))}
              </div>
              <p className="text-xs text-[#68766f]">
                واحد پایه شرکت:{" "}
                {profile.currency_code === "IRR"
                  ? "ریال"
                  : profile.currency_code}{" "}
                · نمایش رابط پایتونی برای ریال به تومان تبدیل می‌شود.
              </p>
              {canManage && (
                <button disabled={busy} onClick={save} className={button}>
                  ذخیره تغییرات
                </button>
              )}
              {tab === "شرکت" && (
                <>
                  <h3 className="border-t pt-5 text-sm font-bold">
                    دوره‌های مالی
                  </h3>
                  {periods.map((p) => (
                    <div
                      key={p.id}
                      className="flex flex-wrap justify-between gap-2 rounded-lg border p-3 text-xs"
                    >
                      <b>{p.name}</b>
                      <span dir="ltr">
                        {p.start_date} — {p.end_date}
                      </span>
                      <span>{p.status === "open" ? "باز" : "بسته"}</span>
                    </div>
                  ))}
                  {canManage && (
                    <form
                      onSubmit={addPeriod}
                      className="grid gap-3 sm:grid-cols-3"
                    >
                      <label className="grid gap-2 text-xs">
                        نام دوره
                        <input
                          required
                          className={field}
                          value={draft.name}
                          onChange={(e) =>
                            setDraft({ ...draft, name: e.target.value })
                          }
                        />
                      </label>
                      <label className="grid gap-2 text-xs">
                        شروع
                        <input
                          required
                          type="date"
                          className={field}
                          value={draft.start_date}
                          onChange={(e) =>
                            setDraft({ ...draft, start_date: e.target.value })
                          }
                        />
                      </label>
                      <label className="grid gap-2 text-xs">
                        پایان
                        <input
                          required
                          type="date"
                          className={field}
                          value={draft.end_date}
                          onChange={(e) =>
                            setDraft({ ...draft, end_date: e.target.value })
                          }
                        />
                      </label>
                      <button disabled={busy} className={button}>
                        ایجاد دوره مالی
                      </button>
                    </form>
                  )}
                </>
              )}
            </>
          )}
        {tab === "کاربران و نقش‌ها" && (
          <Link className="text-xs underline" href="/settings/team">
            مدیریت اعضا و دسترسی‌ها
          </Link>
        )}
        {tab === "کدینگ حساب‌ها" && (
          <Link className="text-xs underline" href="/finance?module=chart">
            مدیریت حساب کل، معین، تفصیلی و حساب‌های پیش‌فرض
          </Link>
        )}
        {tab === "اعلان‌ها" && (
          <p className="text-xs text-[#68766f]">
            سرویس ارسال اعلان در این نسخه تنظیم نشده است. وضعیت عملیات داخل هر
            صفحه نمایش داده می‌شود.
          </p>
        )}
      </section>
    </div>
  );
}
