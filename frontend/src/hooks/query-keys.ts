export const queryKeys = {
  me: ["me"] as const,
  authConfig: ["auth-config"] as const,
  usage: ["usage"] as const,
  collections: ["collections"] as const,
  collection: (id: string) => ["collections", id] as const,
  documents: (collectionId: string) => ["collections", collectionId, "documents"] as const,
  conversations: (collectionId: string) => ["conversations", { collectionId }] as const,
  conversation: (id: string) => ["conversation", id] as const,
  messages: (conversationId: string) => ["conversation", conversationId, "messages"] as const,
  pageText: (documentId: string, page: number) => ["page-text", documentId, page] as const,
};
