import { useState } from 'react'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import Autocomplete from '@mui/material/Autocomplete'
import Chip from '@mui/material/Chip'
import Divider from '@mui/material/Divider'
import type { PersonaFormState } from './personaFormState'

function TagsField({ label, value, onChange, helper }: {
  label: string
  value: string[]
  onChange: (v: string[]) => void
  helper?: string
}) {
  const [input, setInput] = useState('')
  const normalize = (v: string[]) => v.map((s) => s.trim()).filter((s, i, arr) => s && arr.indexOf(s) === i)
  return (
    <Autocomplete
      multiple
      freeSolo
      options={[]}
      value={value}
      inputValue={input}
      onInputChange={(_, v) => setInput(v)}
      onChange={(_, v) => onChange(normalize(v as string[]))}
      renderValue={(tags, getItemProps) =>
        tags.map((tag, index) => {
          const { key, ...itemProps } = getItemProps({ index })
          return <Chip key={key} label={tag} size="small" {...itemProps} />
        })
      }
      renderInput={(params) => (
        <TextField
          {...params}
          label={label}
          helperText={helper ?? 'Gõ rồi nhấn Enter để thêm'}
          onBlur={() => {
            const v = input.trim()
            if (v && !value.includes(v)) onChange([...value, v])
            setInput('')
          }}
        />
      )}
    />
  )
}

function NumField({ label, value, onChange, helper }: {
  label: string
  value: string
  onChange: (v: string) => void
  helper?: string
}) {
  return (
    <TextField
      label={label}
      type="number"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      helperText={helper}
      slotProps={{ htmlInput: { min: 0 } }}
      fullWidth
    />
  )
}

function RangeField({ label, value, onChange }: {
  label: string
  value: [string, string]
  onChange: (v: [string, string]) => void
}) {
  return (
    <Stack direction="row" spacing={1} sx={{ flex: 1 }}>
      <NumField label={`${label} (min)`} value={value[0]} onChange={(v) => onChange([v, value[1]])} />
      <NumField label={`${label} (max)`} value={value[1]} onChange={(v) => onChange([value[0], v])} />
    </Stack>
  )
}

function Section({ title }: { title: string }) {
  return (
    <>
      <Divider />
      <Typography variant="subtitle2" color="text.secondary">
        {title}
      </Typography>
    </>
  )
}

interface PersonaFormProps {
  value: PersonaFormState
  onChange: (v: PersonaFormState) => void
}

export default function PersonaForm({ value: f, onChange }: PersonaFormProps) {
  const set = <K extends keyof PersonaFormState>(key: K, v: PersonaFormState[K]) => onChange({ ...f, [key]: v })

  return (
    <Stack spacing={2}>
      <TextField
        label="Core prompt"
        value={f.core_prompt}
        onChange={(e) => set('core_prompt', e.target.value)}
        helperText="Giọng văn, tính cách, giới hạn của persona. Do bạn viết; agent không sửa được và phần này luôn được ưu tiên."
        required
        multiline
        minRows={5}
        fullWidth
      />
      <TextField
        label="Self-notes"
        value={f.self_notes}
        onChange={(e) => set('self_notes', e.target.value)}
        helperText={`Ghi chú agent tự viết (${f.self_notes.length}/${f.self_notes_max_chars} ký tự). Sửa ở đây sẽ được lưu vào lịch sử.`}
        multiline
        minRows={3}
        fullWidth
      />
      <Stack direction="row" spacing={2}>
        <TagsField label="Từ khoá ngách" value={f.niche_keywords} onChange={(v) => set('niche_keywords', v)}
          helper="Dùng để tìm bài liên quan mà comment. Gõ rồi nhấn Enter." />
        <TagsField label="Chủ đề nhạy cảm" value={f.sensitive_topics} onChange={(v) => set('sensitive_topics', v)}
          helper="Bài/reply chạm chủ đề này phải chờ duyệt; comment bị chặn." />
      </Stack>

      <Section title="Giờ hoạt động" />
      <Stack direction="row" spacing={2}>
        <TextField label="Múi giờ" value={f.timezone} onChange={(e) => set('timezone', e.target.value)} fullWidth />
        <TextField label="Từ" type="time" value={f.active_from} onChange={(e) => set('active_from', e.target.value)}
          slotProps={{ inputLabel: { shrink: true } }} fullWidth />
        <TextField label="Đến" type="time" value={f.active_to} onChange={(e) => set('active_to', e.target.value)}
          slotProps={{ inputLabel: { shrink: true } }} fullWidth />
        <NumField label="Giờ tổng kết ngày" value={f.reflect_hour} onChange={(v) => set('reflect_hour', v)} helper="0–23" />
      </Stack>

      <Section title="Nhịp độ (phút)" />
      <Stack direction="row" spacing={2}>
        <NumField label="Thức dậy sau (min)" value={f.wake_min} onChange={(v) => set('wake_min', v)} />
        <NumField label="Thức dậy sau (max)" value={f.wake_max} onChange={(v) => set('wake_max', v)} />
        <NumField label="Giãn cách (min)" value={f.gap_min} onChange={(v) => set('gap_min', v)} />
        <NumField label="Giãn cách (max)" value={f.gap_max} onChange={(v) => set('gap_max', v)} />
      </Stack>

      <Section title="Giới hạn mỗi ngày (bốc ngẫu nhiên trong khoảng)" />
      <Stack direction="row" spacing={2}>
        <RangeField label="Bài" value={f.daily_posts} onChange={(v) => set('daily_posts', v)} />
        <RangeField label="Reply" value={f.daily_replies} onChange={(v) => set('daily_replies', v)} />
        <RangeField label="Comment" value={f.daily_comments} onChange={(v) => set('daily_comments', v)} />
      </Stack>

      <Section title="Affiliate" />
      <Stack direction="row" spacing={2}>
        <NumField label="Tối đa bài affiliate" value={f.affiliate_max_in_window}
          onChange={(v) => set('affiliate_max_in_window', v)} />
        <NumField label="trong N bài gần nhất" value={f.affiliate_window} onChange={(v) => set('affiliate_window', v)} />
        <NumField label="Cooldown sản phẩm (ngày)" value={f.product_cooldown_days}
          onChange={(v) => set('product_cooldown_days', v)} />
      </Stack>

      <Section title="Nâng cao" />
      <Stack direction="row" spacing={2}>
        <NumField label="Số bước tối đa mỗi lần" value={f.max_steps} onChange={(v) => set('max_steps', v)} helper="1–50" />
        <NumField label="Giới hạn ký tự self-notes" value={f.self_notes_max_chars}
          onChange={(v) => set('self_notes_max_chars', v)} />
        <TextField label="Model LLM riêng" value={f.llm_model} onChange={(e) => set('llm_model', e.target.value)}
          helperText="Để trống để dùng PERSONA_LLM_MODEL" fullWidth />
      </Stack>
    </Stack>
  )
}
