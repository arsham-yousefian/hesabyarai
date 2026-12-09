import { mutationKey, finishMutation } from "@/lib/mutation-key";
export async function financeRequest<T>(companyId: string, path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers); headers.set("Content-Type", "application/json");
  const operation = mutationKey(`/finance/${path}`, init, headers);
  const response = await fetch(`/api/v1/companies/${companyId}/finance/${path}`, { ...init, headers, credentials: "include", cache: "no-store" });
  let body:any=null;
  try{body=response.status===204?null:await response.json();}
  catch{if(response.ok)throw new Error("نتیجهٔ درخواست دریافت نشد؛ دوباره تلاش کنید.");}
  finishMutation(operation,response.status);
  if (!response.ok) throw new Error(body?.detail ?? "خطا در ارتباط با سرور");
  return body as T;
}
