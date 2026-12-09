"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  Bot,
  Send,
  Sparkles,
  ShieldCheck,
  Plus,
  MessageSquare,
  RefreshCw,
  FileText,
  Check,
  X,
  Activity,
  Database,
  ChevronLeft,
  Loader2,
} from "lucide-react";

type Conversation = { id: string; title: string; updated_at?: string };
type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  metadata?: Record<string, any>;
};
type Proposal = {
  id: string;
  title: string;
  operation_type: string;
  payload: Record<string, any>;
  payload_hash: string;
  status: string;
};
const suggestions = [
  "خلاصه وضعیت مالی شرکت را تحلیل کن",
  "درآمد و هزینه ثبت‌شده را مقایسه کن",
  "آخرین اسناد قطعی را فهرست کن",
  "تراز آزمایشی شرکت را بررسی کن",
];
const money = (n: any) => new Intl.NumberFormat("fa-IR").format(Number(n || 0));
function errorText(error: unknown) {
  return error instanceof Error ? error.message : "خطا در ارتباط با سرور";
}
function json(body: unknown): RequestInit {
  return { method: "POST", body: JSON.stringify(body) };
}
async function api(path: string, init: RequestInit = {}) {
  const response = await fetch(path, {
    ...init,
    credentials: "include",
    cache: "no-store",
    headers: { "Content-Type": "application/json", ...init.headers },
  });
  const data =
    response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(
      Array.isArray(detail)
        ? detail.map((item: { msg: string }) => item.msg).join("؛ ")
        : detail || "خطا در ارتباط با سرور",
    );
  }
  return data;
}
export default function AssistantWorkspace() {
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("");
  const [health, setHealth] = useState<any>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [active, setActive] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  const [error, setError] = useState("");
  const [context, setContext] = useState<any>(null);
  const [toolResult, setToolResult] = useState<any>(null);
  const [partyName, setPartyName] = useState("");
  const [proposalJson, setProposalJson] = useState(
    JSON.stringify({
      entry_date: new Date().toLocaleDateString("en-CA"),
      description: "پیش‌نویس پیشنهادی",
      lines: [],
    }),
  );

  const loadWorkspace = useCallback(async () => {
    try {
      setError("");
      const me = await api("/api/v1/auth/me");
      if (!me.active_company_id)
        throw new Error("ابتدا یک شرکت را از فضای شرکت‌ها انتخاب کنید.");
      const id = me.active_company_id;
      const [workspace, list] = await Promise.all([
        api(`/api/v1/companies/${id}/ai/workspace`),
        api(`/api/v1/companies/${id}/ai/conversations`),
      ]);
      setCompany(id);
      setRole(workspace.role);
      setHealth(workspace.ai);
      setContext(workspace.context);
      setConversations(list);
      setActive((previous) =>
        list.some((c: Conversation) => c.id === previous)
          ? previous
          : list[0]?.id || "",
      );
    } catch (e) {
      setError(errorText(e));
    }
  }, []);
  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);
  useEffect(() => {
    if (!company || !active) return;
    const controller = new AbortController();
    api(`/api/v1/companies/${company}/ai/conversations/${active}`, {
      signal: controller.signal,
    })
      .then((data) => {
        setMessages(data.messages || []);
        setProposals(data.proposals || []);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(errorText(e));
      });
    return () => controller.abort();
  }, [company, active]);

  const newChat = async () => {
    if (!company || sending.current) return;
    try {
      const chat = await api(
        `/api/v1/companies/${company}/ai/conversations`,
        json({ title: "گفت‌وگوی جدید" }),
      );
      setConversations((list) => [chat, ...list]);
      setActive(chat.id);
      setMessages([]);
      setProposals([]);
      setError("");
    } catch (e) {
      setError(errorText(e));
    }
  };
  const send = async (text = prompt) => {
    if (!text.trim() || !company || sending.current) return;
    sending.current = true;
    setBusy(true);
    setError("");
    const value = text.trim();
    try {
      let id = active;
      if (!id) {
        const chat = await api(
          `/api/v1/companies/${company}/ai/conversations`,
          json({ title: "گفت‌وگوی جدید" }),
        );
        id = chat.id;
      }
      await api(
        `/api/v1/companies/${company}/ai/conversations/${id}/messages`,
        json({ message: value }),
      );
      const [detail, list, workspace] = await Promise.all([
        api(`/api/v1/companies/${company}/ai/conversations/${id}`),
        api(`/api/v1/companies/${company}/ai/conversations`),
        api(`/api/v1/companies/${company}/ai/workspace`),
      ]);
      setActive(id);
      setMessages(detail.messages);
      setProposals(detail.proposals);
      setConversations(list);
      setContext(workspace.context);
      setPrompt("");
    } catch (e) {
      setError(errorText(e));
      setPrompt(value);
    } finally {
      sending.current = false;
      setBusy(false);
    }
  };
  const runTool = async (tool: string) => {
    try {
      setError("");
      const result = await api(
        `/api/v1/companies/${company}/ai/tools`,
        json({
          tool,
          arguments: tool === "party_lookup" ? { name: partyName } : {},
        }),
      );
      setToolResult(result);
    } catch (e) {
      setError(errorText(e));
    }
  };
  const createProposal = async () => {
    try {
      const payload = JSON.parse(proposalJson);
      const proposal = await api(
        `/api/v1/companies/${company}/ai/conversations/${active}/proposals`,
        json({
          operation_type: "journal_draft",
          title: "پیش‌نویس سند حسابداری",
          payload,
        }),
      );
      setProposals((list) => [proposal, ...list]);
      setError("");
    } catch (e) {
      setError(
        e instanceof SyntaxError ? "ساختار JSON معتبر نیست." : errorText(e),
      );
    }
  };
  const review = async (proposal: Proposal, decision: "approve" | "reject") => {
    try {
      setError("");
      const result = await api(
        `/api/v1/companies/${company}/ai/proposals/${proposal.id}/review`,
        json({ decision, payload_hash: proposal.payload_hash }),
      );
      setProposals((list) =>
        list.map((item) =>
          item.id === proposal.id ? { ...item, status: result.status } : item,
        ),
      );
    } catch (e) {
      setError(errorText(e));
    }
  };
  const statusLabel = !health?.enabled
    ? "غیرفعال"
    : health?.available
      ? "متصل"
      : "در دسترس نیست";
  return (
    <div className="grid gap-4 xl:grid-cols-[245px_minmax(0,1fr)_285px]">
      <aside className="order-2 space-y-3 xl:order-1">
        <section className="overflow-hidden rounded-2xl border border-[#E3E8F0] bg-white">
          <div className="flex items-center justify-between border-b border-[#edf1ee] p-3">
            <b className="text-[11px] text-[#263957]">تاریخچه شرکت</b>
            <button
              disabled={!company || busy}
              onClick={newChat}
              className="flex items-center gap-1 rounded-lg bg-[#EDF9F5] px-2 py-1.5 text-[9px] font-bold text-[#107E60]"
            >
              <Plus size={12} /> گفت‌وگوی جدید
            </button>
          </div>
          <div className="max-h-[520px] space-y-1 overflow-y-auto p-2">
            {conversations.map((c) => (
              <button
                key={c.id}
                disabled={busy}
                onClick={() => setActive(c.id)}
                className={`flex w-full items-center gap-2 rounded-lg p-2.5 text-right text-[9px] ${active === c.id ? "bg-[#EDF9F5] text-[#315e47]" : "text-[#748178] hover:bg-[#f7faf8]"}`}
              >
                <MessageSquare size={13} />
                <span className="truncate">{c.title}</span>
              </button>
            ))}
            {!conversations.length && (
              <p className="p-3 text-[9px] text-[#98a39d]">
                گفت‌وگویی وجود ندارد.
              </p>
            )}
          </div>
        </section>
        <section className="rounded-2xl border border-[#E3E8F0] bg-white p-3">
          <div className="mb-2 flex items-center gap-2 text-[10px] font-bold text-[#263957]">
            <Activity size={13} /> وضعیت سرویس AI
          </div>
          <div className="flex items-center justify-between text-[9px]">
            <span className="text-[#87948c]">
              {health?.provider || "Provider"} · {health?.model || "مدل نامشخص"}
            </span>
            <span
              className={`rounded-full px-2 py-1 ${health?.available ? "bg-[#EDF9F5] text-[#107E60]" : "bg-[#fff4e8] text-[#a9793e]"}`}
            >
              {statusLabel}
            </span>
          </div>
          {health?.error && (
            <p role="status" className="mt-2 text-xs text-amber-800">
              {health.error}
            </p>
          )}
          <p className="mt-2 text-[8px] leading-5 text-[#98a39d]">
            حالت امن · اجرای محلی پیش‌فرض · ابزارها محدود به فهرست مجاز
          </p>
          <button
            onClick={loadWorkspace}
            className="mt-2 flex items-center gap-1 text-[9px] text-[#107E60]"
          >
            <RefreshCw size={11} /> به‌روزرسانی وضعیت
          </button>
        </section>
      </aside>
      <section className="order-1 flex min-h-[680px] flex-col overflow-hidden rounded-2xl border border-[#E3E8F0] bg-white xl:order-2">
        <header className="flex items-center gap-3 border-b border-[#edf1ee] p-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#eaf3ee] text-[#107E60]">
            <Bot size={21} />
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="text-[12px] font-bold text-[#263957]">
              دستیار هوشمند حساب‌یار
            </h2>
            <p className="mt-1 text-[9px] text-[#8c9991]">
              زمینه مالی شرکت فعال · فقط داده‌های قطعی دفترکل
            </p>
          </div>
          <span className="rounded-full bg-[#EDF9F5] px-2 py-1 text-[8px] text-[#107E60]">
            Company AI
          </span>
        </header>
        <div className="flex-1 space-y-3 overflow-y-auto bg-[#fbfcfb] p-4">
          {error && (
            <div className="rounded-lg border border-[#f1dfd7] bg-[#fff8f5] p-3 text-[9px] text-[#a35f48]">
              {error}
            </div>
          )}
          {messages.length === 0 && (
            <div className="mx-auto mt-12 max-w-md text-center">
              <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#eaf3ee] text-[#107E60]">
                <Sparkles size={25} />
              </div>
              <h3 className="text-[14px] font-bold text-[#263957]">
                چه چیزی را بررسی کنیم؟
              </h3>
              <p className="mt-2 text-[10px] leading-6 text-[#87948c]">
                پاسخ‌ها با زمینه واقعی شرکت ساخته می‌شوند. اطلاعات پیش‌نویس و
                اسناد ثبت‌نشده در گزارش‌های مالی مبنا قرار نمی‌گیرند.
              </p>
              <div className="mt-5 grid gap-2 sm:grid-cols-2">
                {suggestions.map((q) => (
                  <button
                    key={q}
                    disabled={!company || busy}
                    onClick={() => send(q)}
                    className="rounded-xl border border-[#e5ece7] bg-white p-3 text-right text-[9px] text-[#607166] hover:bg-[#f3f8f4]"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex ${m.role === "user" ? "justify-start" : "justify-end"}`}
            >
              <div
                className={`max-w-[88%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-[10px] leading-7 ${m.role === "user" ? "rounded-tr-sm bg-[#eaf3ee] text-[#315e47]" : "rounded-tl-sm border border-[#E3E8F0] bg-white text-[#526158]"}`}
              >
                {m.role === "assistant" && (
                  <div className="mb-1 flex items-center gap-1 font-bold text-[#107E60]">
                    <Sparkles size={12} /> حساب‌یار AI{" "}
                    <span className="font-normal text-[#9aa69f]">
                      · {m.metadata?.mode || "AI"}
                    </span>
                  </div>
                )}
                {m.content}
                {m.role === "assistant" && m.metadata?.verified_context && (
                  <details className="mt-3 rounded-lg border border-[#dce8df] p-2">
                    <summary className="cursor-pointer font-bold">
                      اطلاعات مرجع محاسبه‌شدهٔ برنامه
                    </summary>
                    <p className="mt-2 whitespace-pre-wrap">
                      {m.metadata.verified_context}
                    </p>
                  </details>
                )}
                {m.role === "assistant" && (
                  <div className="mt-2 flex gap-3">
                    {m.metadata?.sources?.map(
                      (source: { label: string; url: string }) => (
                        <a
                          key={source.url}
                          className="underline"
                          href={source.url}
                        >
                          {source.label}
                        </a>
                      ),
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}
          {busy && (
            <div className="flex justify-end">
              <div className="flex items-center gap-2 rounded-xl border border-[#E3E8F0] bg-white px-4 py-3 text-[9px] text-[#87948c]">
                <Loader2 size={13} className="animate-spin" /> در حال تحلیل
                داده‌های شرکت...
              </div>
            </div>
          )}
        </div>
        <footer className="border-t border-[#edf1ee] p-3">
          <div className="flex items-end gap-2 rounded-xl border border-[#e1e9e3] bg-white p-2">
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault();
                  send();
                }
              }}
              rows={2}
              placeholder="سؤال خود را درباره وضعیت مالی شرکت بنویسید..."
              className="max-h-32 min-h-10 flex-1 resize-y px-2 py-2 text-[10px] outline-none"
            />
            <button
              disabled={busy || !company || !prompt.trim()}
              aria-label="ارسال پیام"
              onClick={() => send()}
              className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#16B887] text-white disabled:opacity-40"
            >
              <Send size={15} />
            </button>
          </div>
          <p className="mt-2 text-[8px] text-[#a0aaa4]">
            Enter برای ارسال · Shift + Enter برای خط جدید
          </p>
        </footer>
      </section>
      <aside className="order-3 space-y-3">
        <section className="rounded-2xl border border-[#E3E8F0] bg-white p-4">
          <h3 className="mb-3 flex items-center gap-2 text-[11px] font-bold text-[#263957]">
            <Database size={13} /> اطلاعات مرتبط شرکت
          </h3>
          {context ? (
            <div className="grid grid-cols-2 gap-2">
              {[
                { l: "اسناد قطعی", v: context.posted_entries },
                { l: "طرف حساب فعال", v: context.active_contacts },
                { l: "درآمد", v: money(context.revenue) },
                { l: "هزینه", v: money(context.expense) },
                { l: "سود خالص", v: money(context.net_profit) },
              ].map((x) => (
                <div key={x.l} className="rounded-lg bg-[#f7faf8] p-2">
                  <span className="block text-[8px] text-[#98a39d]">{x.l}</span>
                  <b className="mt-1 block text-[10px] text-[#315e47]">{x.v}</b>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-[9px] text-[#98a39d]">
              در حال دریافت زمینه شرکت...
            </p>
          )}
          <p className="mt-2 text-[8px] leading-5 text-[#98a39d]">
            منبع: اسناد قطعی (Posted) · مبالغ به واحد{" "}
            {context?.currency === "IRR"
              ? "ریال"
              : context?.currency || "پایه دفترکل"}
          </p>
        </section>
        <section className="rounded-2xl border border-[#E3E8F0] bg-white p-4">
          <h3 className="mb-3 text-[11px] font-bold text-[#263957]">
            ابزارهای مجاز Agent
          </h3>
          {[
            { id: "financial_summary", label: "خلاصه مالی" },
            { id: "trial_balance", label: "تراز آزمایشی" },
            { id: "recent_entries", label: "آخرین اسناد قطعی" },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => runTool(t.id)}
              className="mb-2 flex w-full items-center justify-between rounded-lg bg-[#f7faf8] p-2.5 text-right text-[9px] text-[#607166] hover:bg-[#EDF9F5]"
            >
              {t.label}
              <ChevronLeft size={12} />
            </button>
          ))}
          <label className="block text-xs">
            نام طرف حساب
            <input
              value={partyName}
              onChange={(e) => setPartyName(e.target.value)}
              className="my-2 w-full rounded border p-2"
            />
          </label>
          <button
            disabled={!partyName.trim() || !company}
            onClick={() => runTool("party_lookup")}
            className="rounded border p-2 text-xs"
          >
            جست‌وجوی طرف حساب
          </button>
          {toolResult && (
            <pre className="mt-2 max-h-48 overflow-auto rounded-lg bg-[#f7faf8] p-2 text-[8px] leading-5 text-[#526158]">
              {JSON.stringify(toolResult.result, null, 2)}
            </pre>
          )}
        </section>
        <section className="rounded-xl border border-[#e1ebe4] bg-[#f8fbf8] p-3">
          <div className="flex items-center gap-2 text-[#4c7958]">
            <ShieldCheck size={14} />
            <b className="text-[9px]">پیش‌نمایش و تأیید عملیات</b>
          </div>
          <p className="mt-1 text-[9px] leading-5 text-[#78877d]">
            پیشنهادها با هش محتوای ثابت ذخیره می‌شوند. تأیید فقط برای مالک/مدیر
            است و در این فاز به‌تنهایی سند یا پرداختی ایجاد نمی‌کند.
          </p>
          <details className="mt-2">
            <summary className="cursor-pointer text-[9px] font-semibold text-[#107E60]">
              ساخت پیش‌نمایش سند حسابداری
            </summary>
            <textarea
              value={proposalJson}
              onChange={(e) => setProposalJson(e.target.value)}
              rows={5}
              className="mt-2 w-full rounded-lg border border-[#e1e9e3] bg-white p-2 text-[8px] leading-5 outline-none"
            />
            <button
              onClick={createProposal}
              disabled={
                !active || !["owner", "admin", "accountant"].includes(role)
              }
              className="mt-2 w-full rounded-lg bg-[#16B887] p-2 text-[9px] font-bold text-white"
            >
              اعتبارسنجی و ذخیره پیش‌نمایش
            </button>
          </details>
        </section>
        {proposals.length > 0 && (
          <section className="rounded-2xl border border-[#E3E8F0] bg-white p-3">
            <h3 className="mb-2 text-[10px] font-bold text-[#263957]">
              پیشنهادهای این مکالمه
            </h3>
            {proposals.map((p) => (
              <div
                key={p.id}
                className="mb-2 rounded-lg border border-[#edf1ee] p-2"
              >
                <div className="flex items-center gap-2 text-[9px] font-bold text-[#526158]">
                  <FileText size={12} />
                  {p.title}
                </div>
                <p className="mt-1 text-[8px] text-[#98a39d]">
                  {p.operation_type} · {p.status}
                </p>
                <pre className="mt-2 max-h-28 overflow-auto rounded bg-[#f7faf8] p-2 text-[8px]">
                  {JSON.stringify(p.payload, null, 2)}
                </pre>
                {p.status === "pending" && (
                  <div className="mt-2 flex gap-2">
                    <button
                      disabled={!["owner", "admin"].includes(role)}
                      onClick={() => review(p, "approve")}
                      className="flex flex-1 items-center justify-center gap-1 rounded bg-[#EDF9F5] p-2 text-[8px] text-[#107E60] disabled:opacity-40"
                    >
                      <Check size={11} /> تأیید
                    </button>
                    <button
                      disabled={!["owner", "admin"].includes(role)}
                      onClick={() => review(p, "reject")}
                      className="flex flex-1 items-center justify-center gap-1 rounded bg-[#fff4f0] p-2 text-[8px] text-[#a35f48] disabled:opacity-40"
                    >
                      <X size={11} /> رد
                    </button>
                  </div>
                )}
              </div>
            ))}
          </section>
        )}
      </aside>
    </div>
  );
}
