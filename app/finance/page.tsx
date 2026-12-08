"use client";
import { useEffect, useMemo, useState } from "react";
import { financeRequest, FinanceModule } from "@/lib/finance-api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

const modules: {id:FinanceModule;label:string;path:string}[] = [
 {id:"people",label:"اشخاص",path:"people"},{id:"chart",label:"کدینگ حساب‌ها",path:"chart"},
 {id:"documents",label:"اسناد حسابداری",path:"documents"},{id:"sales",label:"فاکتور فروش",path:"invoices/sale"},
 {id:"purchases",label:"فاکتور خرید",path:"invoices/purchase"},{id:"receivables",label:"مطالبات و دریافت/پرداخت",path:"payments"},
 {id:"expenses",label:"هزینه‌ها",path:"expenses"},{id:"income",label:"درآمدها",path:"income"},{id:"banking",label:"بانک و صندوق",path:"banking"}];
type Row = Record<string, any>;
export default function FinancePage(){
 const [company,setCompany]=useState("");
 const [module,setModule]=useState<FinanceModule>("people");
 const [rows,setRows]=useState<Row[]>([]); const [error,setError]=useState(""); const [busy,setBusy]=useState(false);
 const [form,setForm]=useState({name:"",contact_type:"customer",phone:"",number:"",contact_id:"",issued_on:new Date().toISOString().slice(0,10),due_date:new Date().toISOString().slice(0,10),description:"",amount:"",booked_on:new Date().toISOString().slice(0,10),method:"bank",csv_text:""});
 const current=modules.find(x=>x.id===module)!;
 useEffect(()=>{ const requested=new URLSearchParams(window.location.search).get("module") as FinanceModule|null; if(requested && modules.some(m=>m.id===requested)) setModule(requested); if(!company){fetch("/api/v1/auth/me",{credentials:"include"}).then(r=>r.ok?r.json():null).then(me=>{if(me?.active_company_id)setCompany(me.active_company_id);}).catch(()=>{});} },[]);
 async function load(){ if(!company)return; setBusy(true);setError("");try{let path=current.path; if(module==="sales"||module==="purchases")path+= "?direction="+(module==="sales"?"sale":"purchase");const data=await financeRequest<any>(company,path);setRows(Array.isArray(data)?data:(data.accounts??[]));}catch(e){setError(e instanceof Error?e.message:"خطا");}finally{setBusy(false);} }
 useEffect(()=>{load();},[company,module]);
 async function submit(e:React.FormEvent){e.preventDefault();if(!company)return;setBusy(true);setError("");try{
 let path=current.path, body:any={};
 if(module==="people"){path="people";body={name:form.name,contact_type:form.contact_type,phone:form.phone||null};}
 else if(module==="expenses"||module==="income"){body={booked_on:form.booked_on,description:form.description,amount:Number(form.amount),method:form.method};}
 else if(module==="banking"){path="banking/import";body={csv_text:form.csv_text};}
 else throw new Error("فرم ثبت این ماژول در مرحله بعد تکمیل می‌شود؛ API آن آماده است.");
 await financeRequest(company,path,{method:"POST",body:JSON.stringify(body)}); await load();
 }catch(e){setError(e instanceof Error?e.message:"خطا");}finally{setBusy(false);} }
 const columns=useMemo(()=>rows.length?Object.keys(rows[0]).filter(k=>!["lines","id"].includes(k)).slice(0,7):[],[rows]);
 return <main className="mx-auto max-w-[1500px] p-5 md:p-8" dir="rtl">
  <div className="mb-6 flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs text-muted">حساب‌یار AI / عملیات مالی</p><h1 className="mt-1 text-2xl font-black">ماژول‌های مالی</h1><p className="text-sm text-muted">اتصال مستقیم رابط Next.js به APIهای مالی شرکت</p></div><div className="flex gap-2"><Input value={company} onChange={e=>{setCompany(e.target.value)}} placeholder="شناسه شرکت (UUID)" /><Button onClick={load}>بارگذاری</Button></div></div>
  <div className="grid gap-4 lg:grid-cols-[230px_1fr]"><Card><CardContent className="p-3"><nav className="flex flex-col gap-1">{modules.map(m=><button key={m.id} onClick={()=>setModule(m.id)} className={`rounded-lg px-3 py-2 text-right text-sm ${module===m.id?"bg-brand-50 font-bold text-brand-800":"hover:bg-surface-muted"}`}>{m.label}</button>)}</nav></CardContent></Card>
  <section className="space-y-4"><Card><CardHeader><div className="flex items-center justify-between"><CardTitle>{current.label}</CardTitle><Badge tone="info">{rows.length} رکورد</Badge></div></CardHeader><CardContent>
   {error&&<p role="alert" className="mb-3 rounded-lg bg-danger-50 p-3 text-danger-700">{error}</p>}
   {(module==="people"||module==="expenses"||module==="income"||module==="banking")&&<form onSubmit={submit} className="mb-5 grid gap-3 rounded-xl border border-border p-4 sm:grid-cols-2">
    {module==="people"?<><Input required placeholder="نام شخص/شرکت" value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/><select className="rounded-lg border p-2" value={form.contact_type} onChange={e=>setForm({...form,contact_type:e.target.value})}><option value="customer">مشتری</option><option value="supplier">تأمین‌کننده</option><option value="both">هر دو</option><option value="other">سایر</option></select><Input placeholder="تلفن" value={form.phone} onChange={e=>setForm({...form,phone:e.target.value})}/></>:module==="banking"?<textarea className="min-h-28 rounded-lg border p-3 sm:col-span-2" placeholder="CSV با ستون‌های date,amount,reference" value={form.csv_text} onChange={e=>setForm({...form,csv_text:e.target.value})}/>:<><Input required type="date" value={form.booked_on} onChange={e=>setForm({...form,booked_on:e.target.value})}/><Input required type="number" min="1" placeholder="مبلغ به ریال" value={form.amount} onChange={e=>setForm({...form,amount:e.target.value})}/><Input required placeholder="شرح" value={form.description} onChange={e=>setForm({...form,description:e.target.value})}/><select className="rounded-lg border p-2" value={form.method} onChange={e=>setForm({...form,method:e.target.value})}><option value="bank">بانک</option><option value="cash">صندوق</option></select></>}
    <div className="sm:col-span-2"><Button type="submit" disabled={busy}>{busy?"در حال ثبت…":"ثبت اطلاعات"}</Button></div>
   </form>}
   {!company?<p className="text-sm text-muted">شناسه شرکت فعال را وارد کنید. این شناسه از بخش انتخاب شرکت قابل دریافت است.</p>:busy?<p>در حال دریافت اطلاعات…</p>:rows.length===0?<p className="py-8 text-center text-sm text-muted">رکوردی برای نمایش وجود ندارد.</p>:<div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr className="border-b text-right">{columns.map(c=><th className="p-3" key={c}>{c}</th>)}</tr></thead><tbody>{rows.map((row,i)=><tr className="border-b border-border-subtle" key={row.id??i}>{columns.map(c=><td className="max-w-64 truncate p-3" key={c}>{String(row[c]??"—")}</td>)}</tr>)}</tbody></table></div>}
  </CardContent></Card></section></div></main>;
}
