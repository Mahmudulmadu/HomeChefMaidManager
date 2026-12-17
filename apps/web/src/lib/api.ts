// Typed client for the HomeChef API (docs/prototype/PROTOTYPE.md, section 7 and section 10).
import { t } from "./strings";
import type {
  AgentTeam,
  ApprovalCard,
  AttendanceMonth,
  AttendanceDay,
  AttendanceStatus,
  Brief,
  BudgetSummary,
  CalendarEvent,
  ChatReply,
  Conversation,
  DaySheet,
  DemoInfo,
  EventCreate,
  EventTask,
  EventTaskCreate,
  Expense,
  ExpenseCreate,
  ExpenseUpdate,
  GroceryItem,
  GroceryList,
  Health,
  Household,
  HouseholdUpdate,
  InventoryCreate,
  InventoryItem,
  InventoryUpdate,
  MealPlan,
  PayBreakdown,
  PayRunRequest,
  PayRunSummary,
  Recipe,
  SathiReply,
  Staff,
  Memory,
  MemoryCategory,
  Task,
  TaskChecklist,
  TaskCreate,
  TodayTask,
} from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

export const PASSCODE_KEY = "homechef.passcode";
/** Window event fired when the API answers 401 passcode_required. */
export const PASSCODE_EVENT = "homechef:passcode-required";
/** Window event fired when the stored passcode changes on this page. */
export const PASSCODE_CHANGED_EVENT = "homechef:passcode-changed";
/** Window event fired after a change that other cards show (an approval, a ticked prep task). */
export const DATA_CHANGED_EVENT = "homechef:data-changed";

let lastResponseAt = 0;

/** When the server last answered (ms since epoch; 0 = not yet). The wake notice uses it to spot a sleeping server. */
export function lastResponseTime(): number {
  return lastResponseAt;
}

export function notifyDataChanged(): void {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
}

export class ApiError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function getPasscode(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(PASSCODE_KEY);
  } catch {
    return null;
  }
}

export function setPasscode(value: string | null): void {
  try {
    if (value) window.localStorage.setItem(PASSCODE_KEY, value);
    else window.localStorage.removeItem(PASSCODE_KEY);
    window.dispatchEvent(new Event(PASSCODE_CHANGED_EVENT));
  } catch {
    // Storage may be blocked (private mode); the prompt will appear again.
  }
}

/** Turns a FastAPI error body into readable text. */
function detailText(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const msgs = detail
        .map((d) => (d && typeof d === "object" && "msg" in d ? String((d as { msg: unknown }).msg) : ""))
        .filter(Boolean);
      if (msgs.length) return msgs.join("; ");
    }
    if (detail != null) return JSON.stringify(detail);
  }
  return `${t.common.genericError} (HTTP ${status})`;
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  /** Employer endpoints send the demo passcode; Sathi endpoints use their token instead. */
  employer?: boolean;
  headers?: Record<string, string>;
}

async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, employer = true, headers = {} } = opts;
  const h: Record<string, string> = { Accept: "application/json", ...headers };
  if (body !== undefined) h["Content-Type"] = "application/json";
  if (employer) {
    const code = getPasscode();
    if (code) h["X-Demo-Passcode"] = code;
  }
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers: h,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, t.common.networkError);
  }
  if (res.status < 500) lastResponseAt = Date.now(); // 5xx may come from the gateway while the server starts
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  if (!res.ok) {
    const detail = detailText(data, res.status);
    if (res.status === 401 && detail === "passcode_required") {
      if (typeof window !== "undefined") window.dispatchEvent(new Event(PASSCODE_EVENT));
      throw new ApiError(401, t.passcode.required);
    }
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

/** Readable text for any thrown value. */
export function errorText(err: unknown): string {
  if (err instanceof ApiError) return err.detail;
  if (err instanceof Error && err.message) return err.message;
  return t.common.genericError;
}

const enc = encodeURIComponent;

// Health and household
export const getHealth = () => request<Health>("/api/health", { employer: false });
export const getAgentTeam = () => request<AgentTeam>("/api/agents");
export const getHousehold = () => request<Household>("/api/household");
export const updateHousehold = (body: HouseholdUpdate) => request<Household>("/api/household", { method: "PUT", body });

// Inventory and recipes
export const listInventory = () => request<InventoryItem[]>("/api/inventory");
export const createInventoryItem = (body: InventoryCreate) => request<InventoryItem>("/api/inventory", { method: "POST", body });
export const updateInventoryItem = (id: number, body: InventoryUpdate) =>
  request<InventoryItem>(`/api/inventory/${id}`, { method: "PATCH", body });
export const deleteInventoryItem = (id: number) => request<void>(`/api/inventory/${id}`, { method: "DELETE" });
export const listRecipes = () => request<Recipe[]>("/api/recipes");

// Chat
export const sendChat = (conversation_id: number | null, message: string) =>
  request<ChatReply>("/api/chat", { method: "POST", body: { conversation_id, message } });
export const getConversation = (conversationId: number) => request<Conversation>(`/api/chat/${conversationId}`);

// Approvals
export const listApprovals = (status: ApprovalCard["status"] | null = "pending") =>
  request<ApprovalCard[]>(status ? `/api/approvals?status=${enc(status)}` : "/api/approvals");
export const approveCard = (id: number) => request<ApprovalCard>(`/api/approvals/${id}/approve`, { method: "POST" });
export const rejectCard = (id: number) => request<ApprovalCard>(`/api/approvals/${id}/reject`, { method: "POST" });

// Meal plan and grocery list
export const getCurrentMealPlan = () => request<MealPlan | null>("/api/meal-plan/current");
export const getCurrentGroceryList = () => request<GroceryList | null>("/api/grocery-list/current");
export const setGroceryItemChecked = (id: number, checked: boolean) =>
  request<GroceryItem>(`/api/grocery-list/items/${id}`, { method: "PATCH", body: { checked } });

// Staff, attendance and pay
export const listStaff = () => request<Staff[]>("/api/staff");
export const getAttendance = (staffId: number, month: string) =>
  request<AttendanceMonth>(`/api/staff/${staffId}/attendance?month=${enc(month)}`);
export const setAttendance = (staffId: number, date: string, status: AttendanceStatus | null, note: string | null = null) =>
  request<AttendanceDay>(`/api/staff/${staffId}/attendance/${enc(date)}`, { method: "PUT", body: { status, note } });
export const getPayPreview = (staffId: number, month: string) =>
  request<PayBreakdown>(`/api/staff/${staffId}/pay-preview?month=${enc(month)}`);
export const createPayRun = (staffId: number, body: PayRunRequest) =>
  request<ApprovalCard>(`/api/staff/${staffId}/pay-runs`, { method: "POST", body });
export const listPayRuns = (staffId: number) => request<PayRunSummary[]>(`/api/staff/${staffId}/pay-runs`);

// Household tasks
export const listTasks = () => request<Task[]>("/api/tasks");
export const getTaskChecklist = () => request<TaskChecklist>("/api/tasks/day");
export const createTask = (body: TaskCreate) => request<Task>("/api/tasks", { method: "POST", body });
export const deleteTask = (id: number) => request<void>(`/api/tasks/${id}`, { method: "DELETE" });
export const setTaskDone = (id: number, date: string, done: boolean) =>
  request<TodayTask>(`/api/tasks/${id}/done`, { method: "PUT", body: { date, done } });

// Household memory
export const listMemories = () => request<Memory[]>("/api/memories");
export const createMemory = (text: string, category: MemoryCategory) =>
  request<Memory>("/api/memories", { method: "POST", body: { text, category } });
export const updateMemory = (id: number, body: { text?: string; category?: MemoryCategory }) =>
  request<Memory>(`/api/memories/${id}`, { method: "PATCH", body });
export const deleteMemory = (id: number) => request<void>(`/api/memories/${id}`, { method: "DELETE" });

// Family calendar
export const listEvents = () => request<CalendarEvent[]>("/api/events");
export const createEvent = (body: EventCreate) => request<CalendarEvent>("/api/events", { method: "POST", body });
export const deleteEvent = (id: number) => request<void>(`/api/events/${id}`, { method: "DELETE" });
export const addEventTask = (eventId: number, body: EventTaskCreate) =>
  request<EventTask>(`/api/events/${eventId}/tasks`, { method: "POST", body });
export const setEventTaskDone = (taskId: number, done: boolean) =>
  request<EventTask>(`/api/events/tasks/${taskId}/done`, { method: "PUT", body: { done } });
export const deleteEventTask = (taskId: number) => request<void>(`/api/events/tasks/${taskId}`, { method: "DELETE" });

// Budget and spending
export const getBudget = (month?: string) => request<BudgetSummary>(month ? `/api/budget?month=${enc(month)}` : "/api/budget");
export const listExpenses = (month: string) => request<Expense[]>(`/api/expenses?month=${enc(month)}`);
export const createExpense = (body: ExpenseCreate) => request<Expense>("/api/expenses", { method: "POST", body });
export const updateExpense = (id: number, body: ExpenseUpdate) =>
  request<Expense>(`/api/expenses/${id}`, { method: "PATCH", body });
export const deleteExpense = (id: number) => request<void>(`/api/expenses/${id}`, { method: "DELETE" });
export const setBudgetLimit = (category: string, monthly_limit_minor: number | null) =>
  request<{ category: string; monthly_limit_minor: number | null }>(`/api/budget/limits/${enc(category)}`, {
    method: "PUT",
    body: { monthly_limit_minor },
  });

// Morning brief
export const getTodayBrief = () => request<Brief | null>("/api/brief/today");
export const generateTodayBrief = () => request<Brief>("/api/brief/today/generate", { method: "POST" });

// Sathi (worker; token instead of passcode)
export const getDaySheet = (token: string) =>
  request<DaySheet>(`/api/sathi/${enc(token)}/day-sheet`, { employer: false });
export const askSathi = (token: string, conversation_id: number | null, message: string) =>
  request<SathiReply>(`/api/sathi/${enc(token)}/ask`, { method: "POST", body: { conversation_id, message }, employer: false });

// Demo
export const resetDemo = (adminKey: string) =>
  request<{ ok: true }>("/api/demo/reset", { method: "POST", headers: { "X-Admin-Key": adminKey } });
/** Fresh sample data for everyone, with the passcode (at most once in 5 minutes). */
export const startOver = () => request<{ ok: true }>("/api/demo/start-over", { method: "POST" });
export const getDemoInfo = () => request<DemoInfo>("/api/demo/info");
