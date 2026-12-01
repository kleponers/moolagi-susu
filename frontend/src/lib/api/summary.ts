import { apiFetch } from "./client";
import type { DailySummary, DailySummaryHistoryResponse } from "@/types/api";

export function getDailySummary(
  token: string,
  date?: string,
  refresh = false,
): Promise<DailySummary> {
  const params = new URLSearchParams();
  if (date) params.set("date", date);
  if (refresh) params.set("refresh", "true");
  const qs = params.toString();
  return apiFetch<DailySummary>(`/summary/daily${qs ? `?${qs}` : ""}`, {
    method: "GET",
    token,
  });
}

export function getSummaryHistory(
  token: string,
  limit = 14,
): Promise<DailySummaryHistoryResponse> {
  return apiFetch<DailySummaryHistoryResponse>(
    `/summary/history?limit=${limit}`,
    {
      method: "GET",
      token,
    },
  );
}
