import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import TextField from '@mui/material/TextField'
import MenuItem from '@mui/material/MenuItem'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Pagination from '@mui/material/Pagination'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Chip from '@mui/material/Chip'
import Typography from '@mui/material/Typography'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import AddIcon from '@mui/icons-material/Add'
import EditOutlinedIcon from '@mui/icons-material/EditOutlined'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined'
import LinkIcon from '@mui/icons-material/Link'
import Alert from '@mui/material/Alert'
import FormControlLabel from '@mui/material/FormControlLabel'
import Switch from '@mui/material/Switch'
import { api, buildQuery, ApiError } from '../api/client'
import type { AccountResponse, AccountStatus, Pagination as Paged } from '../api/types'
import ResizableTable from '../components/ResizableTable'
import type { ColumnDef } from '../components/ResizableTable'
import PageHeader from '../components/PageHeader'
import ConfirmDialog from '../components/ConfirmDialog'
import { useToast } from '../components/ToastProvider'

export const STATUS_LABELS: Record<string, string> = {
  active: 'Hoạt động',
  inactive: 'Tạm dừng',
  banned: 'Bị khoá',
}

interface FormState {
  username: string
  display_name: string
  cookie: string
  post_count: string
  style: string
  status: AccountStatus
}

const EMPTY_FORM: FormState = {
  username: '',
  display_name: '',
  cookie: '',
  post_count: '0',
  style: '',
  status: 'active',
}

function daysUntil(date: Date): number {
  return Math.floor((date.getTime() - Date.now()) / 86400000)
}

function ThreadsApiChip({ account }: { account: AccountResponse }) {
  if (!account.has_token) return <Chip label="Chưa kết nối" size="small" variant="outlined" sx={{ opacity: 0.5 }} />
  const expires = account.token_expires_at ? new Date(account.token_expires_at) : null
  const daysLeft = expires ? daysUntil(expires) : null
  if (daysLeft !== null && daysLeft < 0) return <Chip label="Token hết hạn" size="small" color="error" />
  const label = daysLeft === null ? 'Đã kết nối' : `Còn ${daysLeft} ngày`
  return (
    <Tooltip title={expires ? `Hết hạn ${expires.toLocaleString('vi-VN')}` : ''}>
      <Chip label={label} size="small" color={daysLeft !== null && daysLeft < 7 ? 'warning' : 'primary'} />
    </Tooltip>
  )
}

function StatusChip({ status }: { status: string }) {
  if (status === 'active') return <Chip label={STATUS_LABELS.active} size="small" color="primary" />
  if (status === 'banned')
    return <Chip label={STATUS_LABELS.banned} size="small" variant="outlined" sx={{ textDecoration: 'line-through' }} />
  return <Chip label={STATUS_LABELS[status] ?? status} size="small" variant="outlined" />
}

export default function AccountsPage() {
  const toast = useToast()
  const [data, setData] = useState<Paged<AccountResponse> | null>(null)
  const [loading, setLoading] = useState(true)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [status, setStatus] = useState('')
  // editTarget = null: dialog đóng; id = 0: thêm mới; id > 0: sửa
  const [editTarget, setEditTarget] = useState<AccountResponse | null>(null)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [form, setForm] = useState<FormState>(EMPTY_FORM)
  const [saving, setSaving] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<AccountResponse | null>(null)
  const [connectTarget, setConnectTarget] = useState<AccountResponse | null>(null)
  const [token, setToken] = useState('')
  const [longLived, setLongLived] = useState(false)
  const [connecting, setConnecting] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const query = buildQuery({ page, size: 20, search, status })
      setData(await api.get<Paged<AccountResponse>>(`/accounts${query}`))
    } catch (e) {
      toast(e instanceof ApiError ? `Lỗi tải tài khoản: ${e.message}` : 'Không kết nối được API', 'error')
    } finally {
      setLoading(false)
    }
  }, [page, search, status, toast])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    const t = setTimeout(() => {
      setSearch(searchInput)
      setPage(1)
    }, 400)
    return () => clearTimeout(t)
  }, [searchInput])

  const openCreate = () => {
    setEditTarget(null)
    setForm(EMPTY_FORM)
    setDialogOpen(true)
  }

  const openEdit = (acc: AccountResponse) => {
    setEditTarget(acc)
    setForm({
      username: acc.username,
      display_name: acc.display_name ?? '',
      cookie: acc.cookie ?? '',
      post_count: String(acc.post_count),
      style: acc.style ?? '',
      status: (acc.status as AccountStatus) || 'active',
    })
    setDialogOpen(true)
  }

  const save = async () => {
    if (!form.username.trim()) {
      toast('Username là bắt buộc', 'warning')
      return
    }
    setSaving(true)
    const body = {
      username: form.username.trim(),
      display_name: form.display_name.trim() || null,
      cookie: form.cookie.trim() || null,
      post_count: Number(form.post_count) || 0,
      style: form.style.trim() || null,
      status: form.status,
    }
    try {
      if (editTarget) {
        await api.put<AccountResponse>(`/accounts/${editTarget.id}`, body)
        toast(`Đã cập nhật tài khoản @${body.username}`)
      } else {
        await api.post<AccountResponse>('/accounts', body)
        toast(`Đã thêm tài khoản @${body.username}`)
      }
      setDialogOpen(false)
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    } finally {
      setSaving(false)
    }
  }

  const deleteAccount = async () => {
    if (!deleteTarget) return
    try {
      await api.delete(`/accounts/${deleteTarget.id}`)
      toast(`Đã xoá tài khoản @${deleteTarget.username}`)
      setDeleteTarget(null)
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  const openConnect = (acc: AccountResponse) => {
    setConnectTarget(acc)
    setToken('')
    setLongLived(false)
  }

  const connect = async () => {
    if (!connectTarget) return
    if (!token.trim()) {
      toast('Dán access token vào trước', 'warning')
      return
    }
    setConnecting(true)
    try {
      await api.post<AccountResponse>(`/threads/auth/${connectTarget.id}/token`, {
        access_token: token.trim(),
        long_lived: longLived,
      })
      toast(`Đã kết nối Threads API cho @${connectTarget.username}`)
      setConnectTarget(null)
      setToken('')
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    } finally {
      setConnecting(false)
    }
  }

  const columns: ColumnDef<AccountResponse>[] = [
    { key: 'id', label: 'ID', width: 60, render: (r) => r.id },
    { key: 'username', label: 'Username', width: 160, render: (r) => `@${r.username}` },
    { key: 'display_name', label: 'Tên', width: 160, render: (r) => r.display_name || '—' },
    {
      key: 'cookie',
      label: 'Cookie',
      width: 110,
      render: (r) =>
        r.cookie ? (
          <Chip label="Đã có" size="small" variant="outlined" />
        ) : (
          <Chip label="Chưa có" size="small" variant="outlined" sx={{ opacity: 0.5 }} />
        ),
    },
    { key: 'threads_api', label: 'Threads API', width: 130, render: (r) => <ThreadsApiChip account={r} /> },
    {
      key: 'added_at',
      label: 'Ngày thêm',
      width: 140,
      render: (r) => new Date(r.added_at).toLocaleDateString('vi-VN'),
    },
    { key: 'post_count', label: 'Số bài đăng', width: 110, render: (r) => r.post_count.toLocaleString('vi-VN') },
    { key: 'style', label: 'Phong cách', width: 220, render: (r) => r.style || '—' },
    { key: 'status', label: 'Trạng thái', width: 120, render: (r) => <StatusChip status={r.status} /> },
    {
      key: 'actions',
      label: '',
      width: 130,
      render: (r) => (
        <Box onClick={(e) => e.stopPropagation()}>
          <Tooltip title={r.has_token ? 'Kết nối lại Threads API' : 'Kết nối Threads API'}>
            <IconButton size="small" onClick={() => openConnect(r)}>
              <LinkIcon fontSize="small" />
            </IconButton>
          </Tooltip>
          <Tooltip title="Sửa">
            <IconButton size="small" onClick={() => openEdit(r)}>
              <EditOutlinedIcon fontSize="small" />
            </IconButton>
          </Tooltip>
          <Tooltip title="Xoá">
            <IconButton size="small" onClick={() => setDeleteTarget(r)}>
              <DeleteOutlineIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        </Box>
      ),
    },
  ]

  return (
    <Box>
      <PageHeader
        title="Tài khoản"
        subtitle={data ? `${data.total} tài khoản Threads` : undefined}
        actions={
          <Button variant="contained" startIcon={<AddIcon />} onClick={openCreate}>
            Thêm tài khoản
          </Button>
        }
      />
      <Stack direction="row" spacing={1.5} sx={{ mb: 2, flexWrap: 'wrap', rowGap: 1.5 }}>
        <TextField
          label="Tìm theo username / tên"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          sx={{ width: 240 }}
        />
        <TextField
          select
          label="Trạng thái"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value)
            setPage(1)
          }}
          sx={{ width: 160 }}
        >
          <MenuItem value="">Tất cả</MenuItem>
          {Object.entries(STATUS_LABELS).map(([value, label]) => (
            <MenuItem key={value} value={value}>
              {label}
            </MenuItem>
          ))}
        </TextField>
      </Stack>

      <ResizableTable
        columns={columns}
        rows={data?.items ?? []}
        rowKey={(r) => r.id}
        loading={loading}
        onRowClick={openEdit}
        emptyMessage="Chưa có tài khoản nào"
      />

      {data && data.pages > 1 && (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 2 }}>
          <Pagination count={data.pages} page={page} onChange={(_, p) => setPage(p)} />
        </Box>
      )}

      <Dialog open={dialogOpen} onClose={() => setDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>{editTarget ? `Sửa tài khoản @${editTarget.username}` : 'Thêm tài khoản'}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <Stack direction="row" spacing={2}>
              <TextField
                label="Username"
                value={form.username}
                onChange={(e) => setForm({ ...form, username: e.target.value })}
                required
                fullWidth
              />
              <TextField
                label="Tên hiển thị"
                value={form.display_name}
                onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                fullWidth
              />
            </Stack>
            <TextField
              label="Cookie"
              value={form.cookie}
              onChange={(e) => setForm({ ...form, cookie: e.target.value })}
              placeholder="Dán cookie thủ công (csrftoken=...; sessionid=...)"
              multiline
              minRows={3}
              fullWidth
            />
            <TextField
              label="Phong cách tài khoản"
              value={form.style}
              onChange={(e) => setForm({ ...form, style: e.target.value })}
              placeholder="Ví dụ: hài hước, review chân thật, kể chuyện đời thường..."
              multiline
              minRows={2}
              fullWidth
            />
            <Stack direction="row" spacing={2}>
              <TextField
                label="Số bài đăng"
                type="number"
                value={form.post_count}
                onChange={(e) => setForm({ ...form, post_count: e.target.value })}
                slotProps={{ htmlInput: { min: 0 } }}
                fullWidth
              />
              <TextField
                select
                label="Trạng thái"
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value as AccountStatus })}
                fullWidth
              >
                {Object.entries(STATUS_LABELS).map(([value, label]) => (
                  <MenuItem key={value} value={value}>
                    {label}
                  </MenuItem>
                ))}
              </TextField>
            </Stack>
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={() => setDialogOpen(false)}>Huỷ</Button>
          <Button variant="contained" onClick={save} disabled={saving}>
            {saving ? 'Đang lưu...' : 'Lưu'}
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={connectTarget !== null} onClose={() => setConnectTarget(null)} maxWidth="sm" fullWidth>
        <DialogTitle>Kết nối Threads API cho @{connectTarget?.username}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <Alert severity="info">
              Lấy token ở Meta app dashboard: <b>Use cases → Access the Threads API → Settings → User Token
              Generator</b>. Tài khoản phải được thêm làm Threads Tester và đã chấp nhận lời mời. Server kiểm tra token
              có đúng username @{connectTarget?.username} không và không bao giờ trả token về.
            </Alert>
            <TextField
              label="Access token"
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              autoComplete="off"
              fullWidth
            />
            <FormControlLabel
              control={<Switch checked={longLived} onChange={(e) => setLongLived(e.target.checked)} />}
              label="Token đã là loại dài hạn (60 ngày)"
            />
            <Typography variant="caption" color="text.secondary">
              Để tắt nếu token lấy từ User Token Generator: server sẽ tự đổi sang token 60 ngày.
            </Typography>
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={() => setConnectTarget(null)}>Huỷ</Button>
          <Button variant="contained" onClick={connect} disabled={connecting}>
            {connecting ? 'Đang kết nối...' : 'Kết nối'}
          </Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Xoá tài khoản"
        message={`Bạn chắc chắn muốn xoá tài khoản @${deleteTarget?.username}? Hành động này không hoàn tác được.`}
        onConfirm={deleteAccount}
        onClose={() => setDeleteTarget(null)}
      />
    </Box>
  )
}
