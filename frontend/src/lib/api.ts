import type {
  Answer,
  Card,
  ChatMessage,
  DeckStats,
  Document,
  PlanResponse,
  QuizAttempt,
  QuizQuestion,
  QuizResult,
  Quota,
  Summary,
  User,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "study-buddy-token";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  window.localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  window.localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Is the backend running?");
  }

  if (response.status === 204) return undefined as T;

  const isJson = response.headers.get("content-type")?.includes("application/json");
  const payload = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    const detail =
      typeof payload === "string"
        ? payload
        : Array.isArray(payload?.detail)
          ? payload.detail.map((d: { msg?: string }) => d.msg ?? "Invalid input").join(", ")
          : (payload?.detail ?? "Something went wrong");
    throw new ApiError(response.status, detail);
  }

  return payload as T;
}

export const api = {
  signup: (email: string, password: string, inviteCode?: string) =>
    request<{ access_token: string }>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify({
        email,
        password,
        ...(inviteCode ? { invite_code: inviteCode } : {}),
      }),
    }),

  login: (email: string, password: string) =>
    request<{ access_token: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  me: () => request<User>("/api/auth/me"),
  quota: () => request<Quota>("/api/auth/quota"),

  listDocuments: () => request<Document[]>("/api/documents"),
  getDocument: (id: number) => request<Document>(`/api/documents/${id}`),
  deleteDocument: (id: number) =>
    request<void>(`/api/documents/${id}`, { method: "DELETE" }),

  uploadDocument: (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<Document>("/api/documents", { method: "POST", body });
  },

  chatHistory: (id: number) => request<ChatMessage[]>(`/api/documents/${id}/chat`),
  ask: (id: number, question: string) =>
    request<Answer>(`/api/documents/${id}/chat`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),
  clearChat: (id: number) =>
    request<void>(`/api/documents/${id}/chat`, { method: "DELETE" }),

  listCards: (id: number) => request<Card[]>(`/api/documents/${id}/cards`),
  dueCards: (id: number) => request<Card[]>(`/api/documents/${id}/cards/due`),
  deckStats: (id: number) => request<DeckStats>(`/api/documents/${id}/cards/stats`),
  generateCards: (id: number, count: number, focus: string) =>
    request<Card[]>(`/api/documents/${id}/cards`, {
      method: "POST",
      body: JSON.stringify({ count, focus }),
    }),
  rateCard: (id: number, cardId: number, rating: string) =>
    request<Card>(`/api/documents/${id}/cards/${cardId}/rate`, {
      method: "POST",
      body: JSON.stringify({ rating }),
    }),
  resetDeck: (id: number) =>
    request<void>(`/api/documents/${id}/cards/reset`, { method: "POST" }),

  summarise: (id: number, detail: string) =>
    request<Summary>(`/api/documents/${id}/summary`, {
      method: "POST",
      body: JSON.stringify({ detail }),
    }),

  generateQuiz: (id: number, count: number, difficulty: string) =>
    request<{ questions: QuizQuestion[] }>(`/api/documents/${id}/quiz`, {
      method: "POST",
      body: JSON.stringify({ count, difficulty }),
    }),
  submitQuiz: (id: number, questions: QuizQuestion[], answers: Record<string, string>) =>
    request<QuizResult>(`/api/documents/${id}/quiz/submit`, {
      method: "POST",
      body: JSON.stringify({ questions, answers }),
    }),
  quizAttempts: (id: number) =>
    request<QuizAttempt[]>(`/api/documents/${id}/quiz/attempts`),

  getPlan: (id: number) => request<PlanResponse>(`/api/documents/${id}/plan`),
  generatePlan: (id: number, examDate: string, hoursPerDay: number) =>
    request<PlanResponse>(`/api/documents/${id}/plan`, {
      method: "POST",
      body: JSON.stringify({ exam_date: examDate, hours_per_day: hoursPerDay }),
    }),
};
