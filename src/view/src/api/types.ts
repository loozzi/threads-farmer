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
