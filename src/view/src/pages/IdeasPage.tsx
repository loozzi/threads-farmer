import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import TextField from '@mui/material/TextField'
import MenuItem from '@mui/material/MenuItem'
import Pagination from '@mui/material/Pagination'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Checkbox from '@mui/material/Checkbox'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined'
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutlined'
import { api, buildQuery, ApiError } from '../api/client'
import type { IdeaResponse, Pagination as Paged } from '../api/types'
import ResizableTable from '../components/ResizableTable'
import type { ColumnDef } from '../components/ResizableTable'
import PageHeader from '../components/PageHeader'
import ConfirmDialog from '../components/ConfirmDialog'
import IdeaDetailDialog, { SCORE_LABELS, avgScore, formatDate } from '../components/IdeaDetailDialog'
import { useToast } from '../components/ToastProvider'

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
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [bulkConfirmOpen, setBulkConfirmOpen] = useState(false)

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
      setSelected((prev) => {
        const next = new Set(prev)
        next.delete(deleteTarget.id)
        return next
      })
      setDeleteTarget(null)
      setDetail(null)
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  const toggle = (id: number) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const pageIds = data?.items.map((r) => r.id) ?? []
  const allPageSelected = pageIds.length > 0 && pageIds.every((id) => selected.has(id))
  const somePageSelected = pageIds.some((id) => selected.has(id))

  const togglePage = () => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (allPageSelected) pageIds.forEach((id) => next.delete(id))
      else pageIds.forEach((id) => next.add(id))
      return next
    })
  }

  const bulkDelete = async () => {
    try {
      const res = await api.post<{ deleted: number }>('/ideas/bulk-delete', { ids: [...selected] })
      toast(`Đã xoá ${res.deleted} ý tưởng`)
      setSelected(new Set())
      setBulkConfirmOpen(false)
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  const columns: ColumnDef<IdeaResponse>[] = [
    {
      key: 'select',
      label: (
        <Checkbox
          size="small"
          checked={allPageSelected}
          indeterminate={somePageSelected && !allPageSelected}
          onChange={togglePage}
          onClick={(e) => e.stopPropagation()}
          sx={{ p: 0 }}
        />
      ),
      width: 50,
      render: (r) => (
        <Checkbox
          size="small"
          checked={selected.has(r.id)}
          onChange={() => toggle(r.id)}
          onClick={(e) => e.stopPropagation()}
          sx={{ p: 0 }}
        />
      ),
    },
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
        actions={
          selected.size > 0 ? (
            <Stack direction="row" spacing={1}>
              <Button color="inherit" onClick={() => setSelected(new Set())}>
                Bỏ chọn
              </Button>
              <Button
                variant="contained"
                startIcon={<DeleteOutlineIcon />}
                onClick={() => setBulkConfirmOpen(true)}
              >
                Xoá đã chọn ({selected.size})
              </Button>
            </Stack>
          ) : undefined
        }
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

      <IdeaDetailDialog
        idea={detail}
        onClose={() => setDetail(null)}
        actions={(idea) => (
          <>
            <Button color="inherit" startIcon={<DeleteOutlineIcon />} onClick={() => setDeleteTarget(idea)}>
              Xoá
            </Button>
            {!idea.is_executed && (
              <Button
                variant="contained"
                startIcon={<CheckCircleOutlineIcon />}
                onClick={() => markExecuted(idea)}
              >
                Đánh dấu đã đăng
              </Button>
            )}
          </>
        )}
      />

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Xoá ý tưởng"
        message={`Bạn chắc chắn muốn xoá ý tưởng #${deleteTarget?.id} — "${deleteTarget?.title}"? Hành động này không hoàn tác được.`}
        onConfirm={deleteIdea}
        onClose={() => setDeleteTarget(null)}
      />

      <ConfirmDialog
        open={bulkConfirmOpen}
        title="Xoá hàng loạt"
        message={`Bạn chắc chắn muốn xoá ${selected.size} ý tưởng đã chọn? Hành động này không hoàn tác được.`}
        onConfirm={bulkDelete}
        onClose={() => setBulkConfirmOpen(false)}
      />
    </Box>
  )
}
