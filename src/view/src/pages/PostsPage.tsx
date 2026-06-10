import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import TextField from '@mui/material/TextField'
import Stack from '@mui/material/Stack'
import Pagination from '@mui/material/Pagination'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import Chip from '@mui/material/Chip'
import { api, buildQuery, ApiError } from '../api/client'
import type { PostResponse, Pagination as Paged } from '../api/types'
import ResizableTable from '../components/ResizableTable'
import type { ColumnDef } from '../components/ResizableTable'
import PageHeader from '../components/PageHeader'
import { useToast } from '../components/ToastProvider'

function formatTakenAt(ts: number): string {
  if (!ts) return '—'
  return new Date(ts * 1000).toLocaleString('vi-VN')
}

export default function PostsPage() {
  const toast = useToast()
  const [data, setData] = useState<Paged<PostResponse> | null>(null)
  const [loading, setLoading] = useState(true)
  const [page, setPage] = useState(1)
  const [username, setUsername] = useState('')
  const [usernameInput, setUsernameInput] = useState('')
  const [sortBy, setSortBy] = useState('taken_at')
  const [order, setOrder] = useState<'asc' | 'desc'>('desc')
  const [detail, setDetail] = useState<PostResponse | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const query = buildQuery({ page, size: 20, username, sort_by: sortBy, order })
      setData(await api.get<Paged<PostResponse>>(`/posts${query}`))
    } catch (e) {
      toast(e instanceof ApiError ? `Lỗi tải bài viết: ${e.message}` : 'Không kết nối được API', 'error')
    } finally {
      setLoading(false)
    }
  }, [page, username, sortBy, order, toast])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    const t = setTimeout(() => {
      setUsername(usernameInput)
      setPage(1)
    }, 400)
    return () => clearTimeout(t)
  }, [usernameInput])

  const handleSort = (key: string) => {
    if (sortBy === key) {
      setOrder(order === 'asc' ? 'desc' : 'asc')
    } else {
      setSortBy(key)
      setOrder('desc')
    }
    setPage(1)
  }

  const columns: ColumnDef<PostResponse>[] = [
    { key: 'id', label: 'ID', width: 70, sortable: true, render: (r) => r.id },
    { key: 'username', label: 'Người đăng', width: 150, render: (r) => r.username },
    { key: 'caption', label: 'Nội dung', width: 360, render: (r) => r.caption },
    { key: 'likes', label: 'Likes', width: 90, sortable: true, render: (r) => r.likes.toLocaleString('vi-VN') },
    { key: 'replies', label: 'Replies', width: 90, sortable: true, render: (r) => r.replies.toLocaleString('vi-VN') },
    { key: 'reposts', label: 'Reposts', width: 90, sortable: true, render: (r) => r.reposts.toLocaleString('vi-VN') },
    { key: 'quotes', label: 'Quotes', width: 90, sortable: true, render: (r) => r.quotes.toLocaleString('vi-VN') },
    { key: 'taken_at', label: 'Thời gian đăng', width: 160, sortable: true, render: (r) => formatTakenAt(r.taken_at) },
  ]

  return (
    <Box>
      <PageHeader title="Bài viết" subtitle={data ? `${data.total} bài viết đã crawl từ Threads` : undefined} />
      <Stack direction="row" spacing={1.5} sx={{ mb: 2 }}>
        <TextField
          label="Lọc theo username"
          value={usernameInput}
          onChange={(e) => setUsernameInput(e.target.value)}
          sx={{ width: 260 }}
        />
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
        emptyMessage="Chưa có bài viết nào — hãy chạy crawler"
      />

      {data && data.pages > 1 && (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 2 }}>
          <Pagination count={data.pages} page={page} onChange={(_, p) => setPage(p)} />
        </Box>
      )}

      <Dialog open={detail !== null} onClose={() => setDetail(null)} maxWidth="sm" fullWidth>
        {detail && (
          <>
            <DialogTitle>@{detail.username}</DialogTitle>
            <DialogContent dividers>
              <Stack direction="row" spacing={1} sx={{ mb: 2, flexWrap: 'wrap', rowGap: 1 }}>
                <Chip label={`❤ ${detail.likes.toLocaleString('vi-VN')}`} size="small" variant="outlined" />
                <Chip label={`💬 ${detail.replies.toLocaleString('vi-VN')}`} size="small" variant="outlined" />
                <Chip label={`🔁 ${detail.reposts.toLocaleString('vi-VN')}`} size="small" variant="outlined" />
                <Chip label={`❝ ${detail.quotes.toLocaleString('vi-VN')}`} size="small" variant="outlined" />
                <Chip label={formatTakenAt(detail.taken_at)} size="small" variant="outlined" />
              </Stack>
              <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>
                {detail.caption || '(không có nội dung text)'}
              </Typography>
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 2 }}>
                Post ID: {detail.post_id}
              </Typography>
            </DialogContent>
            <DialogActions sx={{ px: 3, pb: 2 }}>
              <Button onClick={() => setDetail(null)}>Đóng</Button>
            </DialogActions>
          </>
        )}
      </Dialog>
    </Box>
  )
}
