import type { Ingredient, IngredientsResponse } from "@/types/api";

const mockIngredients: Ingredient[] = [
  {
    id: "ING-ESKRIM",
    code: "ING-ESKRIM",
    name: "Es Krim Vanila (1 ember = 8L)",
    unit: "ember",
    lead_time_days: 1,
    is_critical: true,
    is_assumption: false,
    latest_closing_stock: 2,
    latest_log_date: "2026-12-02",
  },
  {
    id: "ING-SUSU",
    code: "ING-SUSU",
    name: "Susu Pasteurisasi",
    unit: "liter",
    lead_time_days: 1,
    is_critical: true,
    is_assumption: false,
    latest_closing_stock: 28,
    latest_log_date: "2026-12-02",
  },
  {
    id: "ING-POWDER",
    code: "ING-POWDER",
    name: "Powder Minuman (All Varian)",
    unit: "kg",
    lead_time_days: 2,
    is_critical: true,
    is_assumption: false,
    latest_closing_stock: 2,
    latest_log_date: "2026-12-02",
  },
  {
    id: "ING-ESBATU",
    code: "ING-ESBATU",
    name: "Es Batu (1 bal = 10kg)",
    unit: "bal",
    lead_time_days: 1,
    is_critical: true,
    is_assumption: false,
    latest_closing_stock: 2,
    latest_log_date: "2026-12-02",
  },
  {
    id: "ING-CUP-14",
    code: "ING-CUP-14",
    name: "Cup 14oz - Small (1 pack = 50 pcs)",
    unit: "pack",
    lead_time_days: 2,
    is_critical: false,
    is_assumption: false,
    latest_closing_stock: 10,
    latest_log_date: "2026-12-02",
  },
  {
    id: "ING-SEALER",
    code: "ING-SEALER",
    name: "Lid Sealer (0 = roll terakhir dipakai)",
    unit: "roll",
    lead_time_days: 3,
    is_critical: false,
    is_assumption: false,
    latest_closing_stock: 2,
    latest_log_date: "2026-12-02",
  },
];

const sleep = (ms: number) =>
  new Promise((resolve) => setTimeout(resolve, ms));

export async function mockGetIngredients(): Promise<IngredientsResponse> {
  await sleep(400);

  return {
    items: mockIngredients,
    total: mockIngredients.length,
  };
}
