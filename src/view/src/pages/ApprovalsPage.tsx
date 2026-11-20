import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import Link from '@mui/material/Link'
import MenuItem from '@mui/material/MenuItem'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import CheckIcon from '@mui/icons-material/Check'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined'
import RefreshIcon from '@mui/icons-material/Refresh'
import { api, ApiError, buildQuery } from '../api/client'
import type { ApprovalResponse, ApprovalStatus, PersonaResponse } from '../api/types'
import PageHeader from '../components/PageHeader'
import { useToast } from '../components/ToastProvider'

const STATUS_LABELS: Record<ApprovalStatus, string> = {
  pending: 'Chờ duyệt',
  approved: 'Đã đăng',
  failed: 'Đăng lỗi',
  rejected: 'Đã bỏ',
  expired: 'Hết hạn',
}

const KIND_LABELS: Record<string, string> = { post: 'Bài mới', reply: 'Trả lời' }
const REASON_LABELS: Record<string, string> = { affiliate: 'Có link / sản phẩm', sensitive: 'Chủ đề nhạy cảm' }

const POLL_MS = 15000
const fmt = (iso: string) => new Date(iso).toLocaleString('vi-VN')

function timeLeft(iso: string): string {
  const ms = new Date(iso).getTime() - Date.now()
  if (ms <= 0) return 'đã quá hạn'
  const h = Math.floor(ms / 3600000)
  const m = Math.floor((ms % 3600000) / 60000)
  return h > 0 ? `còn ${h} giờ ${m} phút` : `còn ${m} phút`
}

function ApprovalCard({ item, username, onDone }: {
  item: ApprovalResponse
  username: string
  onDone: () => void
}) {
  const toast = useToast()
  const [text, setText] = useState(item.edited_text ?? item.text)
  const [busy, setBusy] = useState(false)
  const pending = item.status === 'pending'
  const edited = text.trim() !== item.text.trim()

  const approve = async () => {
    if (!text.trim()) {
      toast('Nội dung không được để trống', 'warning')
      return
    }
    setBusy(true)
    try {
      const res = await api.post<ApprovalResponse>(
        `/approvals/${item.id}/approve`,
        edited ? { edited_text: text.trim() } : {},
      )
      if (res.status === 'approved') toast(`Đã đăng (${res.result_post_id})`)
      else toast(`Đăng lỗi: ${res.error ?? res.status}`, 'error')
      onDone()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
      onDone()
    } finally {
      setBusy(false)
    }
  }

  const reject = async () => {
    setBusy(true)
    try {
      await api.post<ApprovalResponse>(`/approvals/${item.id}/reject`, {})
      toast('Đã bỏ bản nháp')
      onDone()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
      onDone()
    } finally {
      setBusy(false)
    }
  }

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1.5, flexWrap: 'wrap', rowGap: 1 }}>
        <Link component={RouterLink} to={`/personas/${item.persona_id}`} variant="subtitle2">
          @{username}
        </Link>
        <Chip label={KIND_LABELS[item.kind] ?? item.kind} size="small" />
        <Chip label={REASON_LABELS[item.reason] ?? item.reason} size="small" variant="outlined" color="warning" />
        {item.product_id !== null && <Chip label={`Sản phẩm #${item.product_id}`} size="small" variant="outlined" />}
        {!pending && <Chip label={STATUS_LABELS[item.status]} size="small" variant="outlined" />}
        <Box sx={{ flexGrow: 1 }} />
        <Typography variant="caption" color="text.secondary">
          {fmt(item.created_at)}
          {pending && ` · ${timeLeft(item.expires_at)}`}
        </Typography>
      </Stack>

      {item.target_post_id && (
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
          Trả lời bài: {item.target_post_id}
        </Typography>
      )}
      {item.agent_note && (
        <Alert severity="info" sx={{ mb: 1.5 }}>
          Ghi chú của agent: {item.agent_note}
        </Alert>
      )}

      {pending ? (
        <TextField
          value={text}
          onChange={(e) => setText(e.target.value)}
          helperText={`${text.length}/500 ký tự${edited ? ' · đã sửa, sẽ đăng bản đã sửa' : ''}`}
          error={text.length > 500}
          multiline
          minRows={3}
          fullWidth
        />
      ) : (
        <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>
          {item.edited_text ?? item.text}
        </Typography>
      )}

      {item.error && (
        <Alert severity="error" sx={{ mt: 1.5 }}>
          {item.error}
        </Alert>
      )}
      {item.result_post_id && (
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
          ID bài đã đăng: {item.result_post_id}
        </Typography>
      )}

      {pending && (
        <Stack direction="row" spacing={1} sx={{ mt: 1.5, justifyContent: 'flex-end' }}>
          {edited && (
            <Button onClick={() => setText(item.text)} disabled={busy}>
              Về bản gốc
            </Button>
          )}
          <Button color="error" startIcon={<DeleteOutlineIcon />} onClick={reject} disabled={busy}>
            Bỏ
          </Button>
          <Button
            variant="contained"
            startIcon={busy ? <CircularProgress size={16} color="inherit" /> : <CheckIcon />}
            onClick={approve}
            disabled={busy || text.length > 500}
          >
            {edited ? 'Duyệt bản đã sửa' : 'Duyệt và đăng'}
          </Button>
        </Stack>
      )}
    </Paper>
  )
}

export default function ApprovalsPage() {
  const toast = useToast()
  const [status, setStatus] = useState<ApprovalStatus>('pending')
  const [personaId, setPersonaId] = useState<number | ''>('')
  const [items, setItems] = useState<ApprovalResponse[] | null>(null)
  const [personas, setPersonas] = useState<PersonaResponse[]>([])

  const load = useCallback(async () => {
    try {
      const res = await api.get<ApprovalResponse[]>(`/approvals${buildQuery({ status, persona_id: personaId })}`)
      // Chờ duyệt: cũ nhất trước (sắp hết hạn); còn lại: mới nhất trước.
      setItems(status === 'pending' ? res : [...res].reverse())
    } catch (e) {
      toast(e instanceof ApiError ? `Lỗi tải hàng chờ: ${e.message}` : 'Không kết nối được API', 'error')
    }
  }, [status, personaId, toast])

  useEffect(() => {
    setItems(null)
    load()
    const t = setInterval(load, POLL_MS)
    return () => clearInterval(t)
  }, [load])

  useEffect(() => {
    api.get<PersonaResponse[]>('/personas').then(setPersonas).catch(() => {})
  }, [])

  const usernames = useMemo(() => new Map(personas.map((p) => [p.id, p.username])), [personas])

  return (
    <Box>
      <PageHeader
        title="Duyệt bản nháp"
        subtitle="Bài và trả lời có link, sản phẩm hoặc chủ đề nhạy cảm phải được duyệt trước khi đăng. Telegram và trang này dùng chung một hàng chờ."
        actions={
          <Button startIcon={<RefreshIcon />} onClick={load}>
            Tải lại
          </Button>
        }
      />
      <Stack direction="row" spacing={1.5} sx={{ mb: 2 }}>
        <TextField
          select
          label="Trạng thái"
          value={status}
          onChange={(e) => setStatus(e.target.value as ApprovalStatus)}
          sx={{ width: 180 }}
        >
          {Object.entries(STATUS_LABELS).map(([v, l]) => (
            <MenuItem key={v} value={v}>
              {l}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          select
          label="Persona"
          value={personaId}
          onChange={(e) => setPersonaId(e.target.value === '' ? '' : Number(e.target.value))}
          sx={{ width: 200 }}
        >
          <MenuItem value="">Tất cả</MenuItem>
          {personas.map((p) => (
            <MenuItem key={p.id} value={p.id}>
              @{p.username}
            </MenuItem>
          ))}
        </TextField>
      </Stack>

      {items === null && <CircularProgress />}
      {items?.length === 0 && (
        <Typography color="text.secondary">
          {status === 'pending' ? 'Không có bản nháp nào đang chờ duyệt.' : 'Không có mục nào.'}
        </Typography>
      )}
      <Stack spacing={2}>
        {items?.map((item) => (
          <ApprovalCard
            key={`${item.id}-${item.status}`}
            item={item}
            username={usernames.get(item.persona_id) ?? `persona #${item.persona_id}`}
            onDone={load}
          />
        ))}
      </Stack>
    </Box>
  )
}
