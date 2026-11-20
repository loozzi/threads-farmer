import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import MenuItem from '@mui/material/MenuItem'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined'
import PauseCircleOutlineIcon from '@mui/icons-material/PauseCircleOutlined'
import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutlined'
import RefreshIcon from '@mui/icons-material/Refresh'
import { api, ApiError, buildQuery } from '../api/client'
import type {
  AgentActionResponse, NotesHistoryEntry, Pagination, PersonaResponse, ProductResponse,
} from '../api/types'
import ConfirmDialog from '../components/ConfirmDialog'
import PageHeader from '../components/PageHeader'
import PersonaForm from '../components/PersonaForm'
import PersonaStatusChip from '../components/PersonaStatusChip'
import { formToSettings, personaToForm, validatePersonaForm } from '../components/personaFormState'
import type { PersonaFormState } from '../components/personaFormState'
import ResizableTable from '../components/ResizableTable'
import type { ColumnDef } from '../components/ResizableTable'
import { useToast } from '../components/ToastProvider'

const ACTION_LABELS: Record<string, string> = {
  post: 'Đăng bài',
  reply: 'Trả lời',
  comment: 'Comment',
  queued: 'Chờ duyệt',
  refused: 'Bị chặn',
  wake: 'Thức dậy',
  notes: 'Sửa ghi chú',
  error: 'Lỗi',
}

const NOTE_SOURCES: Record<string, string> = {
  agent: 'Agent',
  user: 'Bạn',
  reflect: 'Tổng kết ngày',
  revert: 'Khôi phục',
}

const fmt = (iso: string) => new Date(iso).toLocaleString('vi-VN')

function describeAction(a: AgentActionResponse): string {
  if (a.kind === 'refused') return `${a.detail.tool ?? ''}: ${a.detail.reason ?? ''}`
  if (a.kind === 'wake') return a.detail.reflect ? 'Lần thức có tổng kết ngày' : ''
  if (a.kind === 'error') return String(a.detail.error ?? a.detail.message ?? JSON.stringify(a.detail))
  return a.text ?? ''
}

async function loadAllProducts(): Promise<ProductResponse[]> {
  const all: ProductResponse[] = []
  for (let page = 1; ; page++) {
    const res = await api.get<Pagination<ProductResponse>>(`/products?page=${page}&size=100`)
    all.push(...res.items)
    if (page >= res.pages) return all
  }
}

// ── Tab: cấu hình ─────────────────────────────────────────────────────────────

function SettingsTab({ persona, onSaved }: { persona: PersonaResponse; onSaved: (p: PersonaResponse) => void }) {
  const toast = useToast()
  const [form, setForm] = useState<PersonaFormState>(() => personaToForm(persona))
  const [saving, setSaving] = useState(false)

  const save = async () => {
    const err = validatePersonaForm(form)
    if (err) {
      toast(err, 'warning')
      return
    }
    setSaving(true)
    try {
      const p = await api.patch<PersonaResponse>(`/personas/${persona.id}`, formToSettings(form))
      toast('Đã lưu cấu hình')
      onSaved(p)
      setForm(personaToForm(p))
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Paper variant="outlined" sx={{ p: 3 }}>
      <PersonaForm value={form} onChange={setForm} />
      <Stack direction="row" spacing={1} sx={{ mt: 3, justifyContent: 'flex-end' }}>
        <Button onClick={() => setForm(personaToForm(persona))}>Hoàn tác thay đổi</Button>
        <Button variant="contained" onClick={save} disabled={saving}>
          {saving ? 'Đang lưu...' : 'Lưu'}
        </Button>
      </Stack>
    </Paper>
  )
}

// ── Tab: sản phẩm ─────────────────────────────────────────────────────────────

function ProductsTab({ persona, onSaved }: { persona: PersonaResponse; onSaved: (p: PersonaResponse) => void }) {
  const toast = useToast()
  const [products, setProducts] = useState<ProductResponse[] | null>(null)
  const [selected, setSelected] = useState<Set<number>>(() => new Set(persona.product_ids))
  const [filter, setFilter] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    loadAllProducts()
      .then(setProducts)
      .catch((e) => toast(e instanceof ApiError ? e.message : 'Không tải được sản phẩm', 'error'))
  }, [toast])

  const toggle = (id: number) => {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelected(next)
  }

  const save = async () => {
    setSaving(true)
    try {
      const p = await api.put<PersonaResponse>(`/personas/${persona.id}/products`, { product_ids: [...selected] })
      toast(`Đã gán ${p.product_ids.length} sản phẩm`)
      onSaved(p)
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    } finally {
      setSaving(false)
    }
  }

  const rows = (products ?? []).filter((p) => p.name.toLowerCase().includes(filter.toLowerCase()))
  const columns: ColumnDef<ProductResponse>[] = [
    {
      key: 'pick',
      label: '',
      width: 50,
      render: (r) => <Checkbox size="small" checked={selected.has(r.id)} sx={{ p: 0 }} />,
    },
    { key: 'name', label: 'Sản phẩm', width: 360, render: (r) => r.name },
    { key: 'price', label: 'Giá', width: 120, render: (r) => r.price.toLocaleString('vi-VN') + 'đ' },
    { key: 'commission', label: 'Hoa hồng', width: 100, render: (r) => `${r.commission_rate}%` },
    { key: 'sold', label: 'Đã bán', width: 100, render: (r) => r.sold_count.toLocaleString('vi-VN') },
  ]

  return (
    <Box>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        Persona chỉ được giới thiệu các sản phẩm được chọn. Mọi bài có sản phẩm đều phải qua duyệt.
      </Typography>
      <Stack direction="row" spacing={1.5} sx={{ mb: 2, alignItems: 'center' }}>
        <TextField label="Lọc theo tên" value={filter} onChange={(e) => setFilter(e.target.value)} sx={{ width: 260 }} />
        <Typography variant="body2" sx={{ flexGrow: 1 }}>
          Đã chọn {selected.size}
        </Typography>
        <Button variant="contained" onClick={save} disabled={saving || products === null}>
          {saving ? 'Đang lưu...' : 'Lưu danh sách'}
        </Button>
      </Stack>
      <ResizableTable
        columns={columns}
        rows={rows}
        rowKey={(r) => r.id}
        loading={products === null}
        onRowClick={(r) => toggle(r.id)}
        emptyMessage="Chưa có sản phẩm nào. Thêm ở trang Sản phẩm."
      />
    </Box>
  )
}

// ── Tab: hoạt động ────────────────────────────────────────────────────────────

function ActionsTab({ persona }: { persona: PersonaResponse }) {
  const toast = useToast()
  const [kind, setKind] = useState('')
  const [actions, setActions] = useState<AgentActionResponse[]>([])
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      setActions(await api.get<AgentActionResponse[]>(
        `/personas/${persona.id}/actions${buildQuery({ kind, limit: 200 })}`,
      ))
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Không tải được lịch sử', 'error')
    } finally {
      setLoading(false)
    }
  }, [persona.id, kind, toast])

  useEffect(() => {
    load()
  }, [load])

  const columns: ColumnDef<AgentActionResponse>[] = [
    { key: 'time', label: 'Thời gian', width: 170, render: (r) => fmt(r.created_at) },
    {
      key: 'kind',
      label: 'Loại',
      width: 120,
      render: (r) => (
        <Chip
          label={ACTION_LABELS[r.kind] ?? r.kind}
          size="small"
          variant={['post', 'reply', 'comment'].includes(r.kind) ? 'filled' : 'outlined'}
          color={r.kind === 'error' ? 'error' : r.kind === 'refused' ? 'warning' : 'default'}
        />
      ),
    },
    {
      key: 'target',
      label: 'Với',
      width: 140,
      render: (r) => (r.counterpart_username ? `@${r.counterpart_username}` : r.target_post_id ?? '—'),
    },
    {
      key: 'text',
      label: 'Nội dung',
      width: 480,
      render: (r) => <Box sx={{ whiteSpace: 'pre-wrap' }}>{describeAction(r) || '—'}</Box>,
    },
    { key: 'result', label: 'ID bài', width: 140, render: (r) => r.result_post_id ?? '—' },
  ]

  return (
    <Box>
      <Stack direction="row" spacing={1.5} sx={{ mb: 2 }}>
        <TextField select label="Loại" value={kind} onChange={(e) => setKind(e.target.value)} sx={{ width: 180 }}>
          <MenuItem value="">Tất cả</MenuItem>
          {Object.entries(ACTION_LABELS).map(([v, l]) => (
            <MenuItem key={v} value={v}>
              {l}
            </MenuItem>
          ))}
        </TextField>
        <Button startIcon={<RefreshIcon />} onClick={load}>
          Tải lại
        </Button>
      </Stack>
      <ResizableTable
        columns={columns}
        rows={actions}
        rowKey={(r) => r.id}
        loading={loading}
        emptyMessage="Chưa có hoạt động nào"
      />
    </Box>
  )
}

// ── Tab: lịch sử self-notes ───────────────────────────────────────────────────

function NotesTab({ persona, onSaved }: { persona: PersonaResponse; onSaved: (p: PersonaResponse) => void }) {
  const toast = useToast()
  const [history, setHistory] = useState<NotesHistoryEntry[] | null>(null)
  const [revertTarget, setRevertTarget] = useState<NotesHistoryEntry | null>(null)

  const load = useCallback(async () => {
    try {
      setHistory(await api.get<NotesHistoryEntry[]>(`/personas/${persona.id}/notes-history`))
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Không tải được lịch sử', 'error')
    }
  }, [persona.id, toast])

  useEffect(() => {
    load()
  }, [load, persona.self_notes])

  const revert = async () => {
    if (!revertTarget) return
    try {
      const p = await api.post<PersonaResponse>(
        `/personas/${persona.id}/notes-history/${revertTarget.id}/revert`, {},
      )
      toast('Đã khôi phục self-notes')
      setRevertTarget(null)
      onSaved(p)
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  return (
    <Stack spacing={2}>
      <Paper variant="outlined" sx={{ p: 2 }}>
        <Typography variant="subtitle2" gutterBottom>
          Self-notes hiện tại
        </Typography>
        <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }} color={persona.self_notes ? 'text.primary' : 'text.secondary'}>
          {persona.self_notes || '(trống)'}
        </Typography>
      </Paper>
      <Typography variant="body2" color="text.secondary">
        Mỗi dòng dưới đây là nội dung self-notes <b>trước</b> một lần thay đổi. Khôi phục sẽ đưa nội dung đó trở lại.
      </Typography>
      {history === null && <CircularProgress size={24} />}
      {history?.length === 0 && <Typography color="text.secondary">Chưa có thay đổi nào.</Typography>}
      {history?.map((h) => (
        <Paper key={h.id} variant="outlined" sx={{ p: 2 }}>
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1 }}>
            <Typography variant="caption" color="text.secondary">
              {fmt(h.created_at)}
            </Typography>
            <Chip label={`Đổi bởi: ${NOTE_SOURCES[h.source] ?? h.source}`} size="small" variant="outlined" />
            <Box sx={{ flexGrow: 1 }} />
            <Button size="small" onClick={() => setRevertTarget(h)}>
              Khôi phục bản này
            </Button>
          </Stack>
          <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }} color={h.notes ? 'text.primary' : 'text.secondary'}>
            {h.notes || '(trống)'}
          </Typography>
        </Paper>
      ))}
      <ConfirmDialog
        open={revertTarget !== null}
        title="Khôi phục self-notes"
        message="Self-notes hiện tại sẽ được thay bằng bản này (bản hiện tại vẫn được lưu vào lịch sử)."
        onConfirm={revert}
        onClose={() => setRevertTarget(null)}
      />
    </Stack>
  )
}

// ── Trang ─────────────────────────────────────────────────────────────────────

export default function PersonaDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const [persona, setPersona] = useState<PersonaResponse | null>(null)
  const [notFound, setNotFound] = useState(false)
  const [tab, setTab] = useState(0)
  const [confirmDelete, setConfirmDelete] = useState(false)

  useEffect(() => {
    api
      .get<PersonaResponse>(`/personas/${id}`)
      .then(setPersona)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) setNotFound(true)
        else toast(e instanceof ApiError ? e.message : 'Không kết nối được API', 'error')
      })
  }, [id, toast])

  const togglePause = async () => {
    if (!persona) return
    try {
      const p = await api.patch<PersonaResponse>(`/personas/${persona.id}`, { paused: !persona.paused })
      setPersona(p)
      toast(p.paused ? 'Đã tạm dừng' : 'Đã bật lại')
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  const remove = async () => {
    if (!persona) return
    try {
      await api.delete(`/personas/${persona.id}`)
      toast(`Đã xoá persona @${persona.username}`)
      navigate('/personas')
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  if (notFound) return <Alert severity="error">Persona không tồn tại.</Alert>
  if (!persona) return <CircularProgress />

  return (
    <Box>
      <Button startIcon={<ArrowBackIcon />} onClick={() => navigate('/personas')} sx={{ mb: 1 }}>
        Personas
      </Button>
      <PageHeader
        title={`@${persona.username}`}
        subtitle={`Persona #${persona.id} · tạo ${fmt(persona.created_at)}`}
        actions={
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <PersonaStatusChip persona={persona} />
            <Button
              variant="outlined"
              startIcon={persona.paused ? <PlayCircleOutlineIcon /> : <PauseCircleOutlineIcon />}
              onClick={togglePause}
            >
              {persona.paused ? 'Bật lại' : 'Tạm dừng'}
            </Button>
            <Button color="error" startIcon={<DeleteOutlineIcon />} onClick={() => setConfirmDelete(true)}>
              Xoá
            </Button>
          </Stack>
        }
      />
      {persona.paused && persona.pause_reason && (
        <Alert severity="warning" sx={{ mb: 2 }}>
          Đang tạm dừng: {persona.pause_reason}. Sửa nguyên nhân rồi bấm "Bật lại".
        </Alert>
      )}
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2 }}>
        <Tab label="Cấu hình" />
        <Tab label={`Sản phẩm (${persona.product_ids.length})`} />
        <Tab label="Hoạt động" />
        <Tab label="Lịch sử self-notes" />
      </Tabs>
      {tab === 0 && <SettingsTab key={persona.self_notes} persona={persona} onSaved={setPersona} />}
      {tab === 1 && <ProductsTab persona={persona} onSaved={setPersona} />}
      {tab === 2 && <ActionsTab persona={persona} />}
      {tab === 3 && <NotesTab persona={persona} onSaved={setPersona} />}

      <ConfirmDialog
        open={confirmDelete}
        title="Xoá persona"
        message={`Xoá persona @${persona.username}? Lịch sử hành động và bản nháp của persona cũng bị xoá. Tài khoản Threads vẫn giữ nguyên.`}
        onConfirm={remove}
        onClose={() => setConfirmDelete(false)}
      />
    </Box>
  )
}
