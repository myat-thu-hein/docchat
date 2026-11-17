"use client";

import { useParams, usePathname } from "next/navigation";

import { useConversation } from "./use-conversations";

/** The collection the user is looking at: from the URL, or from the open chat. */
export function useActiveCollectionId(): string | null {
  const pathname = usePathname();
  const params = useParams<{ id?: string }>();
  const isChat = pathname.startsWith("/chat/");
  const { data: conversation } = useConversation(isChat ? (params.id ?? "") : "");
  if (pathname.startsWith("/collections/")) return params.id ?? null;
  if (isChat) return conversation?.collection_id ?? null;
  return null;
}
