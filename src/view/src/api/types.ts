export interface Pagination<T> {
  items: T[]
  total: number
  page: number
  size: number
  pages: number
}

export interface IdeaResponse {
  id: number
  profile_id: string
  title: string
  category: string
  content: string
  image_candidates: string[] | null
  product_url: string | null
  scheduled_at: string | null
  scores: Record<string, number> | null
  is_executed: boolean
  executed_at: string | null
  product_id: string | null
}

export interface ProductResponse {
  id: number
  name: string
  price: number
  commission_rate: number
  sold_count: number
  product_url: string
}

export interface PostResponse {
  id: number
  post_id: string
  username: string
  caption: string
  media_type: number
  likes: number
  replies: number
  reposts: number
  quotes: number
  taken_at: number
}

export interface GenerateRequest {
  profile_id: string
  idea_limit: number
  idea_style: string
  post_ids: number[]
}

export interface GenerateResponse {
  generated: number
  ideas: IdeaResponse[]
  token_summary: string
}

export interface CreateProductRequest {
  name: string
  price: number
  commission_rate: number
  sold_count: number
  product_url: string
}

export type AccountStatus = 'active' | 'inactive' | 'banned'

export interface AccountResponse {
  id: number
  username: string
  display_name: string | null
  cookie: string | null
  added_at: string
  post_count: number
  style: string | null
  status: string
  backend: string
  threads_user_id: string | null
  token_expires_at: string | null
  has_token: boolean
}

export interface AccountFormData {
  username: string
  display_name: string | null
  cookie: string | null
  post_count: number
  style: string | null
  status: AccountStatus
}

export interface CrawlerRunRequest {
  num_posts: number
  csrftoken: string
  sessionid: string
}

export type Range = [number, number]

export interface PersonaSettings {
  core_prompt: string
  self_notes: string
  self_notes_max_chars: number
  timezone: string
  active_from: string
  active_to: string
  wake_min: number
  wake_max: number
  gap_min: number
  gap_max: number
  daily_posts: Range
  daily_replies: Range
  daily_comments: Range
  affiliate_window: number
  affiliate_max_in_window: number
  product_cooldown_days: number
  sensitive_topics: string[]
  niche_keywords: string[]
  max_steps: number
  reflect_hour: number
  llm_model: string | null
}

export interface PersonaResponse extends PersonaSettings {
  id: number
  account_id: number
  username: string
  paused: boolean
  pause_reason: string | null
  product_ids: number[]
  created_at: string
}

export interface NotesHistoryEntry {
  id: number
  notes: string
  source: string
  created_at: string
}

export interface AgentActionResponse {
  id: number
  kind: string
  target_post_id: string | null
  counterpart_username: string | null
  text: string | null
  product_id: number | null
  result_post_id: string | null
  detail: Record<string, unknown>
  created_at: string
}

export type ApprovalStatus = 'pending' | 'approved' | 'rejected' | 'expired' | 'failed'

export interface ApprovalResponse {
  id: number
  persona_id: number
  kind: string
  target_post_id: string | null
  text: string
  edited_text: string | null
  product_id: number | null
  reason: string
  agent_note: string | null
  status: ApprovalStatus
  result_post_id: string | null
  error: string | null
  decided_at: string | null
  expires_at: string
  created_at: string
}
