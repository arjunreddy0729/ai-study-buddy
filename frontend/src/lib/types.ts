export interface User {
  id: number;
  email: string;
  created_at: string;
}

export interface Quota {
  used: number;
  limit: number;
  remaining: number;
}

export interface Document {
  id: number;
  title: string;
  source_filename: string;
  page_count: number;
  chunk_count: number;
  status: "processing" | "ready" | "failed";
  error: string;
  created_at: string;
}

export interface Citation {
  /** The number used in the answer's text. Chats saved before this was added don't have it. */
  number?: number;
  chunk_id: number;
  page: number;
  excerpt: string;
}

export interface Answer {
  answer: string;
  citations: Citation[];
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  created_at: string;
}

export interface Card {
  id: number;
  front: string;
  back: string;
  source_page: number;
  rating: "hard" | "medium" | "easy" | null;
  review_count: number;
  due_date: string | null;
}

export interface DeckStats {
  total: number;
  reviewed: number;
  due: number;
  hard: number;
  medium: number;
  easy: number;
}

export interface QuizQuestion {
  question: string;
  options: string[];
  correct_answer: string;
  explanation: string;
  source_page: number;
}

export interface QuizResult {
  score: number;
  total: number;
  percentage: number;
}

export interface QuizAttempt {
  id: number;
  score: number;
  total: number;
  created_at: string;
}

export interface Summary {
  summary: string;
  citations: Citation[];
}

export interface PlanTask {
  time: string;
  activity: string;
  type: string;
}

export interface PlanDay {
  day: number;
  focus: string;
  tasks: PlanTask[];
  tip?: string;
}

export interface StudyPlan {
  overview?: string;
  topics?: string[];
  days?: PlanDay[];
  final_tips?: string[];
}

export interface PlanResponse {
  plan: StudyPlan;
  exam_date: string | null;
}
