export type User = {
  id: string;
  email: string;
  full_name: string | null;
  avatar_url: string | null;
  is_demo: boolean;
  has_password: boolean;
  google_linked: boolean;
};

export type Collection = {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
  document_count: number;
  ready_count: number;
};

export type DocumentStatus = "queued" | "parsing" | "embedding" | "ready" | "failed";

export type DocumentItem = {
  id: string;
  collection_id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: DocumentStatus;
  error_message: string | null;
  page_count: number | null;
  chunk_count: number | null;
  created_at: string;
  updated_at: string;
};

export type Conversation = {
  id: string;
  collection_id: string;
  title: string;
  document_ids: string[] | null;
  created_at: string;
  updated_at: string;
};

export type Citation = {
  index: number;
  chunk_id: string;
  document_id: string;
  filename: string;
  page_number: number;
  content: string;
  score?: number | null;
};

export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  created_at: string;
};

export type Usage = {
  questions_today: number;
  question_limit: number;
  uploads_today: number;
  upload_limit: number;
  resets_at: string;
};

export type PageText = { page_number: number; page_count: number; text: string };
