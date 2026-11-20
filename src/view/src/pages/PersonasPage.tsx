import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import IconButton from '@mui/material/IconButton'
import MenuItem from '@mui/material/MenuItem'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Alert from '@mui/material/Alert'
import AddIcon from '@mui/icons-material/Add'
import PauseCircleOutlineIcon from '@mui/icons-material/PauseCircleOutlined'
import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutlined'
import { api, ApiError } from '../api/client'
import type { AccountResponse, Pagination, PersonaResponse } from '../api/types'
import PageHeader from '../components/PageHeader'
import ResizableTable from '../components/ResizableTable'
import type { ColumnDef } from '../components/ResizableTable'
import PersonaForm from '../components/PersonaForm'
import PersonaStatusChip from '../components/PersonaStatusChip'
import { DEFAULT_PERSONA_FORM, formToSettings, validatePersonaForm } from '../components/personaFormState'
import type { PersonaFormState } from '../components/personaFormState'
import { useToast } from '../components/ToastProvider'

const rangeText = (r: [number, number]) => (r[0] === r[1] ? `${r[0]}` : `${r[0]}–${r[1]}`)

export default function PersonasPage() {
  const toast = useToast()
  const navigate = useNavigate()
  const [personas, setPersonas] = useState<PersonaResponse[]>([])
  const [loading, setLoading] = useState(true)
  const [accounts, setAccounts] = useState<AccountResponse[]>([])
  const [dialogOpen, setDialogOpen] = useState(false)
  const [accountId, setAccountId] = useState<number | ''>('')
  const [form, setForm] = useState<PersonaFormState>(DEFAULT_PERSONA_FORM)
  const [saving, setSaving] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      setPersonas(await api.get<PersonaResponse[]>('/personas'))
    } catch (e) {
      toast(e instanceof ApiError ? `Lỗi tải persona: ${e.message}` : 'Không kết nối được API', 'error')
    } finally {
      setLoading(false)
    }
  }, [toast])

  useEffect(() => {
    load()
  }, [load])

  const openCreate = async () => {
    setForm(DEFAULT_PERSONA_FORM)
    setAccountId('')
    setDialogOpen(true)
    try {
      setAccounts((await api.get<Pagination<AccountResponse>>('/accounts?size=100')).items)
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Không tải được danh sách tài khoản', 'error')
    }
  }

  const usedAccountIds = new Set(personas.map((p) => p.account_id))
  const freeAccounts = accounts.filter((a) => !usedAccountIds.has(a.id))
  const selectedAccount = accounts.find((a) => a.id === accountId)

  const create = async () => {
    if (accountId === '') {
      toast('Chọn tài khoản Threads cho persona', 'warning')
      return
    }
    const err = validatePersonaForm(form)
    if (err) {
      toast(err, 'warning')
      return
    }
    setSaving(true)
    try {
      const p = await api.post<PersonaResponse>('/personas', { account_id: accountId, ...formToSettings(form) })
      toast(`Đã tạo persona cho @${p.username}`)
      setDialogOpen(false)
      navigate(`/personas/${p.id}`)
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    } finally {
      setSaving(false)
    }
  }

  const togglePause = async (p: PersonaResponse) => {
    try {
      await api.patch<PersonaResponse>(`/personas/${p.id}`, { paused: !p.paused })
      toast(p.paused ? `Đã bật lại @${p.username}` : `Đã tạm dừng @${p.username}`)
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  const columns: ColumnDef<PersonaResponse>[] = [
    { key: 'id', label: 'ID', width: 60, render: (r) => r.id },
    { key: 'username', label: 'Tài khoản', width: 160, render: (r) => `@${r.username}` },
    { key: 'status', label: 'Trạng thái', width: 120, render: (r) => <PersonaStatusChip persona={r} /> },
    {
      key: 'core_prompt',
      label: 'Core prompt',
      width: 320,
      render: (r) => (
        <Box sx={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{r.core_prompt}</Box>
      ),
    },
    {
      key: 'hours',
      label: 'Giờ hoạt động',
      width: 130,
      render: (r) => `${r.active_from.slice(0, 5)}–${r.active_to.slice(0, 5)}`,
    },
    {
      key: 'budget',
      label: 'Bài / reply / comment',
      width: 170,
      render: (r) => `${rangeText(r.daily_posts)} / ${rangeText(r.daily_replies)} / ${rangeText(r.daily_comments)}`,
    },
    { key: 'products', label: 'Sản phẩm', width: 90, render: (r) => r.product_ids.length },
    {
      key: 'actions',
      label: '',
      width: 70,
      render: (r) => (
        <Box onClick={(e) => e.stopPropagation()}>
          <Tooltip title={r.paused ? 'Bật lại' : 'Tạm dừng'}>
            <IconButton size="small" onClick={() => togglePause(r)}>
              {r.paused ? <PlayCircleOutlineIcon fontSize="small" /> : <PauseCircleOutlineIcon fontSize="small" />}
            </IconButton>
          </Tooltip>
        </Box>
      ),
    },
  ]

  return (
    <Box>
      <PageHeader
        title="Personas"
        subtitle={`${personas.length} persona. Runner phải đang chạy thì persona mới hoạt động.`}
        actions={
          <Button variant="contained" startIcon={<AddIcon />} onClick={openCreate}>
            Tạo persona
          </Button>
        }
      />

      <ResizableTable
        columns={columns}
        rows={personas}
        rowKey={(r) => r.id}
        loading={loading}
        onRowClick={(r) => navigate(`/personas/${r.id}`)}
        emptyMessage="Chưa có persona nào"
      />

      <Dialog open={dialogOpen} onClose={() => setDialogOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>Tạo persona</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField
              select
              label="Tài khoản Threads"
              value={accountId}
              onChange={(e) => setAccountId(Number(e.target.value))}
              helperText="Mỗi tài khoản chỉ có một persona"
              required
              fullWidth
            >
              {freeAccounts.length === 0 && (
                <MenuItem disabled value="">
                  Không còn tài khoản trống. Hãy thêm tài khoản ở trang Tài khoản.
                </MenuItem>
              )}
              {freeAccounts.map((a) => (
                <MenuItem key={a.id} value={a.id}>
                  @{a.username} {a.has_token ? '' : '(chưa kết nối Threads API)'}
                </MenuItem>
              ))}
            </TextField>
            {selectedAccount && !selectedAccount.has_token && (
              <Alert severity="warning">
                Tài khoản này chưa có token Threads API. Persona vẫn tạo được nhưng sẽ không đăng được bài. Kết nối ở
                trang Tài khoản.
              </Alert>
            )}
            <PersonaForm value={form} onChange={setForm} />
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={() => setDialogOpen(false)}>Huỷ</Button>
          <Button variant="contained" onClick={create} disabled={saving}>
            {saving ? 'Đang tạo...' : 'Tạo'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
