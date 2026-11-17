import type { Page, Route } from "@playwright/test";

/**
 * A tiny fake backend for E2E tests, so they run in CI without the API.
 * (The real stack is exercised by the backend tests and the CI "docker" job.)
 */
export const user = {
  id: "u1",
  email: "demo@example.com",
  full_name: "Demo user",
  avatar_url: null,
  is_demo: true,
  has_password: false,
  google_linked: false,
};

export const collection = {
  id: "c1",
  name: "Sample documents",
  description: "Two sample documents",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  document_count: 1,
  ready_count: 1,
};

export const document = {
  id: "d1",
  collection_id: "c1",
  filename: "notes.md",
  content_type: "text/markdown",
  size_bytes: 1200,
  status: "ready",
  error_message: null,
  page_count: 1,
  chunk_count: 1,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const passage = "The launch date moved to March 14.";
export const citation = {
  index: 1,
  chunk_id: "k1",
  document_id: "d1",
  filename: "notes.md",
  page_number: 1,
  content: passage,
};

const json = (route: Route, body: unknown, status = 200) =>
  route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });

export async function mockApi(page: Page, { signedIn }: { signedIn: boolean }) {
  let authed = signedIn;
  const messages: unknown[] = [];
  const conversation = {
    id: "v1",
    collection_id: "c1",
    title: "New conversation",
    document_ids: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };

  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/^\/api/, "");
    const method = route.request().method();

    if (path === "/auth/config") return json(route, { google_enabled: false });
    if (path === "/auth/me")
      return authed
        ? json(route, user)
        : json(route, { error: { code: "not_authenticated", message: "Sign in" } }, 401);
    if (path === "/auth/refresh")
      return json(route, { error: { code: "not_authenticated", message: "Sign in" } }, 401);
    if (path === "/auth/demo" && method === "POST") {
      authed = true;
      return json(route, user);
    }
    if (path === "/collections") return json(route, [collection]);
    if (path === "/collections/c1") return json(route, collection);
    if (path === "/collections/c1/documents") return json(route, [document]);
    if (path === "/conversations" && method === "POST") return json(route, conversation, 201);
    if (path === "/conversations") return json(route, [conversation]);
    if (path === "/conversations/v1") return json(route, conversation);
    if (path === "/conversations/v1/messages") return json(route, messages);
    if (path === "/usage")
      return json(route, {
        questions_today: 1,
        question_limit: 20,
        uploads_today: 0,
        upload_limit: 3,
        resets_at: "2026-01-02T00:00:00Z",
      });
    if (path === "/documents/d1/pages")
      return json(route, {
        page_number: 1,
        page_count: 1,
        text: `Team meeting. ${passage} Budget is 42,000 EUR.`,
      });
    if (path === "/conversations/v1/ask") {
      const answer = {
        id: "m2",
        role: "assistant",
        content: "It moved to **March 14** [1].",
        citations: [citation],
        created_at: "2026-01-01T00:00:01Z",
      };
      messages.push(
        {
          id: "m1",
          role: "user",
          content: "When is the launch?",
          citations: [],
          created_at: "2026-01-01T00:00:00Z",
        },
        answer,
      );
      const events = [
        ["sources", { citations: [citation] }],
        ["token", { text: "It moved to " }],
        ["token", { text: "**March 14** [1]." }],
        [
          "done",
          {
            message: {
              id: "m2",
              role: "assistant",
              content: "It moved to **March 14** [1].",
              citations: [citation],
              created_at: "2026-01-01T00:00:01Z",
            },
            conversation: { id: "v1", title: "When is the launch?" },
          },
        ],
      ];
      return route.fulfill({
        status: 200,
        contentType: "text/event-stream",
        body: events.map(([e, d]) => `event: ${e}\ndata: ${JSON.stringify(d)}\n\n`).join(""),
      });
    }
    return json(
      route,
      { error: { code: "not_found", message: `No mock for ${method} ${path}` } },
      404,
    );
  });
}
