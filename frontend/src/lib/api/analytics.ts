import { apiFetch } from "./client";
import type { DashboardResponse } from "@/types/api";

export interface DashboardQueryParams {
  ingredient_id?: string;
  limit?: number;
}

export function getAnalyticsDashboard(
  token: string,
  params: DashboardQueryParams = {},
): Promise<DashboardResponse> {
  const search = new URLSearchParams();
  if (params.ingredient_id) search.set("ingredient_id", params.ingredient_id);
  if (params.limit) search.set("limit", String(params.limit));

  const qs = search.toString();
  return apiFetch<DashboardResponse>(
    `/analytics/dashboard${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
    },
  );
}
