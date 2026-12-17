// Shapes of the HomeChef API (docs/prototype/PROTOTYPE.md, section 7 and section 10).
// Keep these in step with the contract: they are copied from it verbatim.

export type AttendanceStatus = "present" | "absent" | "paid_leave" | "unpaid_leave" | "half_day" | "day_off";
export interface Member { id: number; name: string; role: "adult" | "child"; allergies: string[]; dislikes: string[]; diet: string | null }
export interface Staff { id: number; name: string; role: string; monthly_salary_minor: number; currency: string; weekly_day_off: number; sathi_path: string; today_status: AttendanceStatus | null }
export interface Household { id: number; name: string; currency: string; timezone: string; city: string; house_notes: string; emergency_number: string; today: string; members: Member[]; staff: Staff[] }
export interface InventoryItem { id: number; name: string; quantity: number; unit: string; category: string; location: "fridge" | "freezer" | "pantry"; expiry_date: string | null; days_left: number | null }
export interface Ingredient { name: string; quantity: number; unit: string; staple: boolean }
export interface Recipe { id: number; name: string; servings: number; minutes: number; slots: string[]; tags: string[]; ingredients: Ingredient[]; steps: string[]; allergens: string[] }
export interface MealEntry { date: string; slot: "breakfast" | "lunch" | "dinner"; recipe_id: number; recipe_name: string; servings: number; why: string; uses_expiring: string[] }
export interface GroceryLine { name: string; quantity: number; unit: string; est_price_minor: number }
export interface MealPlanDetails { from_date: string; to_date: string; meals: MealEntry[]; grocery: GroceryLine[]; grocery_total_minor: number; currency: string; allergy_check: { ok: boolean; notes: string[] }; notes: string | null }
export interface PayLine { label: string; amount_minor: number }
export interface PayBreakdown { staff_id: number; staff_name: string; period: string; days_in_month: number; monthly_salary_minor: number; unpaid_days: number; deduction_minor: number; adjustments_minor: number; adjustment_note: string | null; net_minor: number; currency: string; lines: PayLine[]; attendance_counts: Record<string, number>; rule: string }
export type MemoryCategory = "food" | "routine" | "shopping" | "home" | "other";
export interface MemoryDetails { text: string; category: MemoryCategory; action?: "remember" | "forget"; memory_id?: number | null }
export interface ApprovalCard { id: number; kind: "meal_plan" | "salary_settlement" | "memory" | "event_plan"; status: "pending" | "approved" | "rejected"; title: string; summary: string; details: MealPlanDetails | PayBreakdown | MemoryDetails | EventPlanDetails; created_at: string; decided_at: string | null }
/** An agent of HomeChef's team that worked on a reply (in order; empty for the user's messages). */
export interface AgentTag { key: string; label: string }
/** One step the team took for a reply: the agent's name, what it did, and whether it worked. */
export interface AgentStep { agent: string; action: string; ok: boolean }
export interface ChatMessage { id: number; role: "user" | "assistant"; text: string; cards: ApprovalCard[]; agents: AgentTag[]; steps?: AgentStep[]; created_at: string }
/** A visitor's AI use today; a limit of 0 means no limit. */
export interface Allowance { requests: number; requests_limit: number; usd: number; usd_limit: number; resets: string }
export interface DemoInfo { seeded_on: string; daily_reset: boolean; visitor_reset: boolean; timezone: string; allowance: Allowance }
/** tier "fast": the low-cost model; "strong": the planning model. */
export interface AgentInfo { key: string; label: string; purpose: string; tier: "fast" | "strong"; tools: string[] }
export interface AgentTeam { mode: "multi" | "single"; llm_mode: string; agents: AgentInfo[] }
export interface MealPlan { id: number; from_date: string; to_date: string; meals: MealEntry[] }
export interface GroceryItem { id: number; name: string; quantity: number; unit: string; est_price_minor: number; checked: boolean; source: string }
export interface GroceryList { id: number; items: GroceryItem[]; total_minor: number; currency: string }
export interface Brief { date: string; text: string; generated_at: string; facts: Record<string, unknown> }
/** slot "event": a dish of an approved event plan; `event` is the event's title. */
export interface DayMeal { slot: string; event: string | null; recipe_name: string; servings: number; minutes: number; ingredients: Ingredient[]; steps: string[]; allergy_warnings: string[] }
/** Ids are unique per kind: a recurring ("routine") task, or a prep task of an event. */
export interface DaySheetTask { id: number; kind: "routine" | "event"; time: string; title: string; notes: string }
export interface DaySheet { date: string; worker_name: string; household_name: string; greeting: string; allergy_alerts: string[]; tasks: DaySheetTask[]; meals: DayMeal[]; house_notes: string[]; rights_and_help: string[]; emergency_number: string }

// Response wrappers named in section 7 (inline object types there).
// Household task planner. days: 0 = Monday .. 6 = Sunday.
export type Assignee = "staff" | "family";
export interface Task {
  id: number;
  title: string;
  time: string;
  notes: string;
  days: number[];
  assignee: Assignee;
  assignee_label: string;
}
/** A checklist row: a recurring task, or (event_id set) a prep task of an event due that day. */
export interface TodayTask extends Task { done: boolean; event_id: number | null; event_title: string | null }
export interface TaskChecklist { date: string; tasks: TodayTask[]; done_count: number; total: number }
export interface TaskCreate { title: string; time: string; days: number[]; assignee: Assignee; notes?: string }

export interface Health {
  status: "ok";
  llm_mode: "azure" | "fake";
  store: "cosmos" | "sqlite";
  ai_spent_usd: number;
  ai_budget_usd: number;
  version: string;
}
export interface HouseholdUpdate { currency?: string; timezone?: string; city?: string; house_notes?: string; emergency_number?: string }
export interface InventoryCreate { name: string; quantity: number; unit: string; category?: string; location?: InventoryItem["location"]; expiry_date?: string | null }
export interface InventoryUpdate { quantity?: number; unit?: string; location?: InventoryItem["location"]; expiry_date?: string | null; name?: string }
export interface ChatReply { conversation_id: number; message: ChatMessage }
export interface Conversation { conversation_id: number; messages: ChatMessage[] }
export interface AttendanceDay { date: string; status: AttendanceStatus | null; note: string | null }
export interface AttendanceMonth { staff_id: number; month: string; days: AttendanceDay[] }
export interface PayRunRequest { month: string; adjustments_minor: number | null; adjustment_note: string | null }
export interface PayRunSummary { id: number; period: string; status: "awaiting_approval" | "approved" | "rejected"; net_minor: number; currency: string; approved_at: string | null }
export interface SathiReply { conversation_id: number; reply: string }

export const ATTENDANCE_STATUSES: AttendanceStatus[] = ["present", "absent", "paid_leave", "unpaid_leave", "half_day", "day_off"];

export function isMealPlanDetails(card: ApprovalCard): card is ApprovalCard & { details: MealPlanDetails } {
  return card.kind === "meal_plan";
}

export function isMemoryDetails(card: ApprovalCard): card is ApprovalCard & { details: MemoryDetails } {
  return card.kind === "memory";
}

// Household memory: what the family wants HomeChef to remember.
export interface Memory { id: number; text: string; category: MemoryCategory; source: "manual" | "chat"; created_at: string; updated_at: string }
export const MEMORY_CATEGORIES: MemoryCategory[] = ["food", "routine", "shopping", "home", "other"];

// Family calendar: events, their prep tasks and the approved prep plan.
export type EventKind = "guests" | "birthday" | "school" | "outing" | "other";
export const EVENT_KINDS: EventKind[] = ["guests", "birthday", "school", "outing", "other"];
export type Allergen = "peanut" | "tree_nut" | "milk" | "egg" | "wheat" | "soy" | "fish" | "shellfish" | "sesame";
export const ALLERGENS: Allergen[] = ["peanut", "tree_nut", "milk", "egg", "wheat", "soy", "fish", "shellfish", "sesame"];
export interface EventDish { recipe_id: number; recipe_name: string; servings: number; minutes: number }
export interface EventTask { id: number; event_id: number; title: string; due_date: string; time: string; assignee: Assignee; assignee_label: string; source: "plan" | "manual"; done: boolean }
export interface EventPlan { menu: EventDish[]; extras: string[]; notes: string | null; approved_at: string | null; warnings: string[] }
export interface CalendarEvent { id: number; title: string; date: string; time: string; kind: EventKind; guests: number; guest_allergies: string[]; notes: string; days_until: number; plan: EventPlan | null; tasks: EventTask[]; done_count: number; total: number }
export interface EventCreate { title: string; date: string; time: string; kind: EventKind; guests: number; guest_allergies: string[]; notes: string }
export interface EventTaskCreate { title: string; due_date: string; time: string; assignee: Assignee }
export interface PlanTask { title: string; due_date: string; time: string; assignee: Assignee; assignee_label: string }
export interface EventPlanDetails { event_id: number; event_title: string; event_date: string; event_time: string; guests: number; guest_allergies: string[]; checklist: PlanTask[]; menu: EventDish[]; extras: string[]; grocery: GroceryLine[]; grocery_total_minor: number; currency: string; allergy_check: { ok: boolean; notes: string[] }; notes: string | null }

export function isEventPlanDetails(card: ApprovalCard): card is ApprovalCard & { details: EventPlanDetails } {
  return card.kind === "event_plan";
}

// Household budget (feature 4). Amounts are integer minor units; every total is computed by the server.
export type ExpenseSource = "manual" | "chat" | "pay_run";
export interface Expense { id: number; date: string; amount_minor: number; category: string; category_label: string; description: string; source: ExpenseSource; locked: boolean }
export interface ExpenseCreate { date: string | null; amount_minor: number; category: string; description: string }
export interface ExpenseUpdate { date?: string; amount_minor?: number; category?: string; description?: string }
export type BudgetStatus = "over" | "near" | "pace" | "ok" | "no_limit";
export interface BudgetCategory { category: string; label: string; spent_minor: number; limit_minor: number | null; used_pct: number | null; projected_minor: number | null; previous_minor: number; average_minor: number | null; status: BudgetStatus; unusual: boolean }
export interface BudgetInsight { level: "bad" | "warn" | "info"; category: string | null; text: string; tip: string | null }
export interface MonthTotal { month: string; total_spent_minor: number }
export interface CategoryOption { key: string; label: string }
export interface BudgetSummary {
  month: string; label: string; currency: string; current: boolean; days_in_month: number; days_elapsed: number;
  total_spent_minor: number; total_limit_minor: number | null; total_status: BudgetStatus; projected_total_minor: number | null;
  previous_total_minor: number; trend: MonthTotal[]; categories: BudgetCategory[]; insights: BudgetInsight[];
  expense_count: number; category_options: CategoryOption[]; limits: Record<string, number>;
}
