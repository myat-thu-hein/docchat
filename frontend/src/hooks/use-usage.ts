"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { Usage } from "@/lib/types";

import { queryKeys } from "./query-keys";

export function useUsage() {
  return useQuery({ queryKey: queryKeys.usage, queryFn: () => api.get<Usage>("/usage") });
}
