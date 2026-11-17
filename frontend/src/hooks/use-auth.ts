"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { ApiError, api } from "@/lib/api";
import type { User } from "@/lib/types";

import { queryKeys } from "./query-keys";

/** The signed-in user, or null when signed out (never throws for 401). */
export function useMe() {
  return useQuery({
    queryKey: queryKeys.me,
    queryFn: async () => {
      try {
        return await api.get<User>("/auth/me");
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    staleTime: 5 * 60_000,
  });
}

export function useAuthConfig() {
  return useQuery({
    queryKey: queryKeys.authConfig,
    queryFn: () => api.get<{ google_enabled: boolean }>("/auth/config"),
    staleTime: Infinity,
  });
}

/** `?next=/some/page` after signing in, only if it's a same-site path. */
function safeNext(): string | null {
  const next = new URLSearchParams(window.location.search).get("next");
  return next?.startsWith("/") && !next.startsWith("//") ? next : null;
}

function useSignIn<T>(request: (input: T) => Promise<User>) {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: request,
    onSuccess: (user) => {
      queryClient.clear();
      queryClient.setQueryData(queryKeys.me, user);
      router.push(safeNext() ?? "/dashboard");
    },
  });
}

export const useLogin = () =>
  useSignIn((input: { email: string; password: string }) => api.post<User>("/auth/login", input));

export const useRegister = () =>
  useSignIn((input: { email: string; password: string; full_name?: string }) =>
    api.post<User>("/auth/register", input),
  );

export const useDemoLogin = () => useSignIn(() => api.post<User>("/auth/demo"));

export function useLogout() {
  const queryClient = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: () => api.post<void>("/auth/logout"),
    onSettled: () => {
      queryClient.clear();
      queryClient.setQueryData(queryKeys.me, null);
      router.push("/");
    },
  });
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (full_name: string) => api.patch<User>("/auth/me", { full_name }),
    onSuccess: (user) => queryClient.setQueryData(queryKeys.me, user),
  });
}
