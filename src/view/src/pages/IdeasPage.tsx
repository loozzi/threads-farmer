import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import TextField from '@mui/material/TextField'
import MenuItem from '@mui/material/MenuItem'
import Pagination from '@mui/material/Pagination'
import Typography from '@mui/material/Typography'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Divider from '@mui/material/Divider'
import Link from '@mui/material/Link'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined'
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutlined'
import { api, buildQuery, ApiError } from '../api/client'
import type { IdeaResponse, Pagination as Paged } from '../api/types'
import ResizableTable from '../components/ResizableTable'
import type { ColumnDef } from '../components/ResizableTable'
import PageHeader from '../components/PageHeader'
import ConfirmDialog from '../components/ConfirmDialog'
import { useToast } from '../components/ToastProvider'

const SCORE_LABELS: Record<string, string> = {
  relevance_score: 'Liên quan',
  tone_score: 'Giọng điệu',
  creativity_score: 'Sáng tạo',
  affiliate_naturalness_score: 'Tự nhiên (affiliate)',
  virality_hook_score: 'Hook viral',
  cta_clarity_score: 'CTA rõ ràng',
}

function avgScore(scores: Record<string, number> | null): number | null {
  if (!scores) return null
  const values = Object.values(scores).filter((v) => typeof v === 'number')
  if (values.length === 0) return null
  return values.reduce((a, b) => a + b, 0) / values.length
}

function formatDate(value: string | null): string {
  if (!value) return '—'
  return new Date(value).toLocaleString('vi-VN')
}

export default function IdeasPage() {
  const toast = useToast()
  const [data, setData] = useState<Paged<IdeaResponse> | null>(null)
  const [loading, setLoading] = useState(true)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [profileId, setProfileId] = useState('')
  const [category, setCategory] = useState('')
  const [executed, setExecuted] = useState('')
  const [sortBy, setSortBy] = useState('id')
  const [order, setOrder] = useState<'asc' | 'desc'>('desc')
  const [detail, setDetail] = useState<IdeaResponse | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<IdeaResponse | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const query = buildQuery({
        page,
        size: 20,
        search,
        profile_id: profileId,
        category,
        is_executed: executed,
        sort_by: sortBy,
        order,
      })
      setData(await api.get<Paged<IdeaResponse>>(`/ideas${query}`))
    } catch (e) {
      toast(e instanceof ApiError ? `Lỗi tải ý tưởng: ${e.message}` : 'Không kết nối được API', 'error')
    } finally {
      setLoading(false)
    }
  }, [page, search, profileId, category, executed, sortBy, order, toast])

  useEffect(() => {
    load()
  }, [load])

  // debounce ô tìm kiếm để tránh gọi API mỗi phím
  useEffect(() => {
    const t = setTimeout(() => {
      setSearch(searchInput)
      setPage(1)
    }, 400)
    return () => clearTimeout(t)
  }, [searchInput])

  const handleSort = (key: string) => {
    if (sortBy === key) {
      setOrder(order === 'asc' ? 'desc' : 'asc')
    } else {
      setSortBy(key)
      setOrder('desc')
    }
    setPage(1)
  }

  const markExecuted = async (idea: IdeaResponse) => {
    try {
      await api.patch<IdeaResponse>(`/ideas/${idea.id}/execute`)
      toast(`Đã đánh dấu ý tưởng #${idea.id} là đã đăng`)
      setDetail(null)
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  const deleteIdea = async () => {
    if (!deleteTarget) return
    try {
      await api.delete(`/ideas/${deleteTarget.id}`)
      toast(`Đã xoá ý tưởng #${deleteTarget.id}`)
      setDeleteTarget(null)
      setDetail(null)
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  const columns: ColumnDef<IdeaResponse>[] = [
    { key: 'id', label: 'ID', width: 70, sortable: true, render: (r) => r.id },
    { key: 'title', label: 'Tiêu đề', width: 280, render: (r) => r.title },
    {
      key: 'category',
      label: 'Loại',
      width: 100,
      render: (r) => <Chip label={r.category} size="small" variant="outlined" />,
    },
    { key: 'profile_id', label: 'Profile', width: 130, render: (r) => r.profile_id },
    {
      key: 'avg',
      label: 'Điểm TB',
      width: 90,
      render: (r) => {
        const avg = avgScore(r.scores)
        return avg === null ? '—' : avg.toFixed(1)
      },
    },
    {
      key: 'scheduled_at',
      label: 'Lịch đăng',
      width: 160,
      sortable: true,
      render: (r) => formatDate(r.scheduled_at),
    },
    {
      key: 'is_executed',
      label: 'Trạng thái',
      width: 120,
      render: (r) =>
        r.is_executed ? (
          <Chip label="Đã đăng" size="small" color="primary" />
        ) : (
          <Chip label="Chưa đăng" size="small" variant="outlined" />
        ),
    },
    {
      key: 'actions',
      label: '',
      width: 100,
      render: (r) => (
        <Box onClick={(e) => e.stopPropagation()}>
          {!r.is_executed && (
            <Tooltip title="Đánh dấu đã đăng">
              <IconButton size="small" onClick={() => markExecuted(r)}>
                <CheckCircleOutlineIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          )}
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
        title="Ý tưởng"
        subtitle={data ? `${data.total} ý tưởng` : undefined}
      />
      <Stack direction="row" spacing={1.5} sx={{ mb: 2, flexWrap: 'wrap', rowGap: 1.5 }}>
        <TextField
          label="Tìm kiếm"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          sx={{ width: 220 }}
        />
        <TextField
          label="Profile ID"
          value={profileId}
          onChange={(e) => {
            setProfileId(e.target.value)
            setPage(1)
          }}
          sx={{ width: 160 }}
        />
        <TextField
          select
          label="Loại"
          value={category}
          onChange={(e) => {
            setCategory(e.target.value)
            setPage(1)
          }}
          sx={{ width: 140 }}
        >
          <MenuItem value="">Tất cả</MenuItem>
          <MenuItem value="Text">Text</MenuItem>
          <MenuItem value="Image">Image</MenuItem>
          <MenuItem value="Carousel">Carousel</MenuItem>
        </TextField>
        <TextField
          select
          label="Trạng thái"
          value={executed}
          onChange={(e) => {
            setExecuted(e.target.value)
            setPage(1)
          }}
          sx={{ width: 150 }}
        >
          <MenuItem value="">Tất cả</MenuItem>
          <MenuItem value="false">Chưa đăng</MenuItem>
          <MenuItem value="true">Đã đăng</MenuItem>
        </TextField>
        <TextField
          select
          label="Sắp xếp theo"
          value={sortBy}
          onChange={(e) => {
            setSortBy(e.target.value)
            setPage(1)
          }}
          sx={{ width: 220 }}
        >
          <MenuItem value="id">ID</MenuItem>
          <MenuItem value="scheduled_at">Lịch đăng</MenuItem>
          {Object.entries(SCORE_LABELS).map(([key, label]) => (
            <MenuItem key={key} value={key}>
              Điểm: {label}
            </MenuItem>
          ))}
        </TextField>
      </Stack>

      <ResizableTable
        columns={columns}
        rows={data?.items ?? []}
        rowKey={(r) => r.id}
        loading={loading}
        sortBy={sortBy}
        order={order}
        onSort={handleSort}
        onRowClick={setDetail}
        emptyMessage="Chưa có ý tưởng nào"
      />

      {data && data.pages > 1 && (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 2 }}>
          <Pagination count={data.pages} page={page} onChange={(_, p) => setPage(p)} />
        </Box>
      )}

      <Dialog open={detail !== null} onClose={() => setDetail(null)} maxWidth="md" fullWidth>
        {detail && (
          <>
            <DialogTitle>
              #{detail.id} — {detail.title}
            </DialogTitle>
            <DialogContent dividers>
              <Stack direction="row" spacing={1} sx={{ mb: 2, flexWrap: 'wrap', rowGap: 1 }}>
                <Chip label={detail.category} size="small" variant="outlined" />
                <Chip label={`Profile: ${detail.profile_id}`} size="small" variant="outlined" />
                {detail.is_executed ? (
                  <Chip label={`Đã đăng lúc ${formatDate(detail.executed_at)}`} size="small" color="primary" />
                ) : (
                  <Chip label="Chưa đăng" size="small" variant="outlined" />
                )}
                {detail.scheduled_at && (
                  <Chip label={`Lịch: ${formatDate(detail.scheduled_at)}`} size="small" variant="outlined" />
                )}
              </Stack>
              <Typography variant="subtitle2" gutterBottom>
                Nội dung
              </Typography>
              <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', mb: 2 }}>
                {detail.content}
              </Typography>
              {detail.product_url && (
                <Typography variant="body2" sx={{ mb: 2 }}>
                  Sản phẩm:{' '}
                  <Link href={detail.product_url} target="_blank" rel="noreferrer">
                    {detail.product_url}
                  </Link>
                </Typography>
              )}
              {detail.image_candidates && detail.image_candidates.length > 0 && (
                <>
                  <Typography variant="subtitle2" gutterBottom>
                    Gợi ý hình ảnh
                  </Typography>
                  <Box component="ul" sx={{ mt: 0, mb: 2, pl: 3 }}>
                    {detail.image_candidates.map((img, i) => (
                      <li key={i}>
                        <Typography variant="body2">{img}</Typography>
                      </li>
                    ))}
                  </Box>
                </>
              )}
              {detail.scores && (
                <>
                  <Divider sx={{ my: 2 }} />
                  <Typography variant="subtitle2" gutterBottom>
                    Điểm đánh giá
                  </Typography>
                  <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', rowGap: 1 }}>
                    {Object.entries(detail.scores).map(([key, value]) => (
                      <Chip
                        key={key}
                        label={`${SCORE_LABELS[key] ?? key}: ${value}`}
                        size="small"
                        variant="outlined"
                      />
                    ))}
                  </Stack>
                </>
              )}
            </DialogContent>
            <DialogActions sx={{ px: 3, py: 2 }}>
              <Button color="inherit" startIcon={<DeleteOutlineIcon />} onClick={() => setDeleteTarget(detail)}>
                Xoá
              </Button>
              {!detail.is_executed && (
                <Button
                  variant="contained"
                  startIcon={<CheckCircleOutlineIcon />}
                  onClick={() => markExecuted(detail)}
                >
                  Đánh dấu đã đăng
                </Button>
              )}
              <Button onClick={() => setDetail(null)}>Đóng</Button>
            </DialogActions>
          </>
        )}
      </Dialog>

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Xoá ý tưởng"
        message={`Bạn chắc chắn muốn xoá ý tưởng #${deleteTarget?.id} — "${deleteTarget?.title}"? Hành động này không hoàn tác được.`}
        onConfirm={deleteIdea}
        onClose={() => setDeleteTarget(null)}
      />
    </Box>
  )
}
