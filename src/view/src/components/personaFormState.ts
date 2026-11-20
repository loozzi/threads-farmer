import type { PersonaSettings, Range } from '../api/types'

// Form dùng chuỗi cho mọi ô số để người dùng gõ tự do; chỉ chuyển sang số khi gửi.
export interface PersonaFormState {
  core_prompt: string
  self_notes: string
  self_notes_max_chars: string
  timezone: string
  active_from: string
  active_to: string
  wake_min: string
  wake_max: string
  gap_min: string
  gap_max: string
  daily_posts: [string, string]
  daily_replies: [string, string]
  daily_comments: [string, string]
  affiliate_window: string
  affiliate_max_in_window: string
  product_cooldown_days: string
  sensitive_topics: string[]
  niche_keywords: string[]
  max_steps: string
  reflect_hour: string
  llm_model: string
}

export const DEFAULT_PERSONA_FORM: PersonaFormState = {
  core_prompt: '',
  self_notes: '',
  self_notes_max_chars: '2000',
  timezone: 'Asia/Ho_Chi_Minh',
  active_from: '07:00',
  active_to: '23:00',
  wake_min: '20',
  wake_max: '90',
  gap_min: '10',
  gap_max: '45',
  daily_posts: ['1', '3'],
  daily_replies: ['5', '20'],
  daily_comments: ['5', '15'],
  affiliate_window: '5',
  affiliate_max_in_window: '1',
  product_cooldown_days: '7',
  sensitive_topics: [],
  niche_keywords: [],
  max_steps: '15',
  reflect_hour: '22',
  llm_model: '',
}

const hhmm = (t: string) => t.slice(0, 5)
const pair = (r: Range): [string, string] => [String(r[0]), String(r[1])]

export function personaToForm(p: PersonaSettings): PersonaFormState {
  return {
    core_prompt: p.core_prompt,
    self_notes: p.self_notes ?? '',
    self_notes_max_chars: String(p.self_notes_max_chars),
    timezone: p.timezone,
    active_from: hhmm(p.active_from),
    active_to: hhmm(p.active_to),
    wake_min: String(p.wake_min),
    wake_max: String(p.wake_max),
    gap_min: String(p.gap_min),
    gap_max: String(p.gap_max),
    daily_posts: pair(p.daily_posts),
    daily_replies: pair(p.daily_replies),
    daily_comments: pair(p.daily_comments),
    affiliate_window: String(p.affiliate_window),
    affiliate_max_in_window: String(p.affiliate_max_in_window),
    product_cooldown_days: String(p.product_cooldown_days),
    sensitive_topics: p.sensitive_topics,
    niche_keywords: p.niche_keywords,
    max_steps: String(p.max_steps),
    reflect_hour: String(p.reflect_hour),
    llm_model: p.llm_model ?? '',
  }
}

const num = (s: string) => Number(s)
const range = (r: [string, string]): Range => [num(r[0]), num(r[1])]

export function formToSettings(f: PersonaFormState): PersonaSettings {
  return {
    core_prompt: f.core_prompt.trim(),
    self_notes: f.self_notes,
    self_notes_max_chars: num(f.self_notes_max_chars),
    timezone: f.timezone.trim(),
    active_from: f.active_from,
    active_to: f.active_to,
    wake_min: num(f.wake_min),
    wake_max: num(f.wake_max),
    gap_min: num(f.gap_min),
    gap_max: num(f.gap_max),
    daily_posts: range(f.daily_posts),
    daily_replies: range(f.daily_replies),
    daily_comments: range(f.daily_comments),
    affiliate_window: num(f.affiliate_window),
    affiliate_max_in_window: num(f.affiliate_max_in_window),
    product_cooldown_days: num(f.product_cooldown_days),
    sensitive_topics: f.sensitive_topics,
    niche_keywords: f.niche_keywords,
    max_steps: num(f.max_steps),
    reflect_hour: num(f.reflect_hour),
    llm_model: f.llm_model.trim() || null,
  }
}

/** Kiểm tra nhanh phía client; server vẫn kiểm tra lại đầy đủ. */
export function validatePersonaForm(f: PersonaFormState): string | null {
  if (!f.core_prompt.trim()) return 'Core prompt là bắt buộc'
  const numeric: [string, string][] = [
    ['Số ký tự self-notes', f.self_notes_max_chars], ['Wake min', f.wake_min], ['Wake max', f.wake_max],
    ['Gap min', f.gap_min], ['Gap max', f.gap_max], ['Cửa sổ affiliate', f.affiliate_window],
    ['Affiliate tối đa', f.affiliate_max_in_window], ['Cooldown sản phẩm', f.product_cooldown_days],
    ['Số bước tối đa', f.max_steps], ['Giờ tổng kết', f.reflect_hour],
    ...(['daily_posts', 'daily_replies', 'daily_comments'] as const).flatMap(
      (k) => f[k].map((v) => [k, v] as [string, string]),
    ),
  ]
  for (const [label, v] of numeric) {
    if (v.trim() === '' || !Number.isInteger(Number(v)) || Number(v) < 0) return `${label} phải là số nguyên >= 0`
  }
  if (num(f.wake_min) > num(f.wake_max)) return 'Wake min phải <= wake max'
  if (num(f.gap_min) > num(f.gap_max)) return 'Gap min phải <= gap max'
  for (const k of ['daily_posts', 'daily_replies', 'daily_comments'] as const) {
    if (num(f[k][0]) > num(f[k][1])) return `${k}: min phải <= max`
  }
  if (f.self_notes.length > num(f.self_notes_max_chars)) return 'Self-notes dài hơn giới hạn ký tự'
  return null
}
