export async function financeRequest<T>(companyId: string, path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers); headers.set("Content-Type", "application/json");
  const response = await fetch(`/api/v1/companies/${companyId}/finance/${path}`, { ...init, headers, credentials: "include", cache: "no-store" });
  const body = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) throw new Error(body?.detail ?? "خطا در ارتباط با سرور");
  return body as T;
}
