import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Grid from '@mui/material/Grid'
import Paper from '@mui/material/Paper'
import TextField from '@mui/material/TextField'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import CircularProgress from '@mui/material/CircularProgress'
import Chip from '@mui/material/Chip'
import Checkbox from '@mui/material/Checkbox'
import MenuItem from '@mui/material/MenuItem'
import Pagination from '@mui/material/Pagination'
import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined'
import { api, buildQuery, ApiError } from '../api/client'
import type {
  AccountResponse,
  GenerateResponse,
  IdeaResponse,
  PostResponse,
  Pagination as Paged,
} from '../api/types'
import ResizableTable from '../components/ResizableTable'
import type { ColumnDef } from '../components/ResizableTable'
import PageHeader from '../components/PageHeader'
import IdeaDetailDialog, { avgScore, formatDate } from '../components/IdeaDetailDialog'
import TokenSummaryTable from '../components/TokenSummaryTable'
import { useToast } from '../components/ToastProvider'

function formatTakenAt(ts: number): string {
  if (!ts) return '—'
  return new Date(ts * 1000).toLocaleDateString('vi-VN')
}

export default function GeneratePage() {
  const toast = useToast()
  const [profileId, setProfileId] = useState('')
  const [ideaLimit, setIdeaLimit] = useState(5)
  const [ideaStyle, setIdeaStyle] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<GenerateResponse | null>(null)
  const [resultDetail, setResultDetail] = useState<IdeaResponse | null>(null)

  // Combobox tài khoản Threads: '' = không chọn, nhập profile thủ công
  const [accounts, setAccounts] = useState<AccountResponse[]>([])
  const [selectedAccountId, setSelectedAccountId] = useState('')

  // Bảng chọn post để phân tích
  const [posts, setPosts] = useState<Paged<PostResponse> | null>(null)
  const [postsLoading, setPostsLoading] = useState(true)
  const [page, setPage] = useState(1)
  const [username, setUsername] = useState('')
  const [usernameInput, setUsernameInput] = useState('')
  const [sortBy, setSortBy] = useState('likes')
  const [order, setOrder] = useState<'asc' | 'desc'>('desc')
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [pageSize, setPageSize] = useState(10)

  const loadPosts = useCallback(async () => {
    setPostsLoading(true)
    try {
      const query = buildQuery({ page, size: pageSize, username, sort_by: sortBy, order })
      setPosts(await api.get<Paged<PostResponse>>(`/posts${query}`))
    } catch (e) {
      toast(e instanceof ApiError ? `Lỗi tải bài viết: ${e.message}` : 'Không kết nối được API', 'error')
    } finally {
      setPostsLoading(false)
    }
  }, [page, pageSize, username, sortBy, order, toast])

  useEffect(() => {
    loadPosts()
  }, [loadPosts])

  useEffect(() => {
    api
      .get<Paged<AccountResponse>>(`/accounts${buildQuery({ page: 1, size: 100 })}`)
      .then((res) => setAccounts(res.items))
      .catch(() => {
        // không có tài khoản cũng không sao — vẫn nhập profile thủ công được
      })
  }, [])

  const selectAccount = (value: string) => {
    setSelectedAccountId(value)
    if (!value) return
    const acc = accounts.find((a) => a.id === Number(value))
    if (acc) {
      setProfileId(acc.username)
      if (acc.style) setIdeaStyle(acc.style)
    }
  }

  useEffect(() => {
    const t = setTimeout(() => {
      setUsername(usernameInput)
      setPage(1)
    }, 400)
    return () => clearTimeout(t)
  }, [usernameInput])

  const toggle = (id: number) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const pageIds = posts?.items.map((p) => p.id) ?? []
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
    { key: 'username', label: 'Người đăng', width: 130, render: (r) => r.username },
    { key: 'caption', label: 'Nội dung', width: 300, render: (r) => r.caption },
    { key: 'likes', label: 'Likes', width: 80, sortable: true, render: (r) => r.likes.toLocaleString('vi-VN') },
    { key: 'replies', label: 'Replies', width: 85, sortable: true, render: (r) => r.replies.toLocaleString('vi-VN') },
    { key: 'taken_at', label: 'Ngày đăng', width: 110, sortable: true, render: (r) => formatTakenAt(r.taken_at) },
  ]

  const resultColumns: ColumnDef<IdeaResponse>[] = [
    { key: 'id', label: 'ID', width: 70, render: (r) => r.id },
    { key: 'title', label: 'Tiêu đề', width: 300, render: (r) => r.title },
    {
      key: 'category',
      label: 'Loại',
      width: 110,
      render: (r) => <Chip label={r.category} size="small" variant="outlined" />,
    },
    {
      key: 'avg',
      label: 'Điểm TB',
      width: 90,
      render: (r) => {
        const avg = avgScore(r.scores)
        return avg === null ? '—' : avg.toFixed(1)
      },
    },
    { key: 'scheduled_at', label: 'Lịch đăng', width: 170, render: (r) => formatDate(r.scheduled_at) },
  ]

  const generate = async () => {
    if (!profileId.trim()) {
      toast('Vui lòng nhập Profile ID', 'warning')
      return
    }
    setLoading(true)
    setResult(null)
    try {
      const res = await api.post<GenerateResponse>('/ideas/generate', {
        profile_id: profileId.trim(),
        idea_limit: ideaLimit,
        idea_style: ideaStyle.trim(),
        post_ids: [...selected],
      })
      setResult(res)
      toast(`Đã tạo ${res.generated} ý tưởng`)
    } catch (e) {
      toast(e instanceof ApiError ? `Lỗi tạo ý tưởng: ${e.message}` : 'Không kết nối được API', 'error')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Box>
      <PageHeader
        title="Tạo ý tưởng"
        subtitle="Chọn các bài viết muốn phân tích rồi chạy planning agent để sinh ý tưởng nội dung"
      />
      <Grid container spacing={2} sx={{ mb: 3 }}>
        <Grid size={{ xs: 12, md: 4 }}>
          <Paper sx={{ p: 3 }}>
            <Stack spacing={2}>
              <TextField
                select
                label="Tài khoản Threads"
                value={selectedAccountId}
                onChange={(e) => selectAccount(e.target.value)}
                helperText="Chọn tài khoản để tự điền profile và phong cách, hoặc nhập thủ công bên dưới"
                fullWidth
              >
                <MenuItem value="">Không chọn — nhập thủ công</MenuItem>
                {accounts.map((acc) => (
                  <MenuItem key={acc.id} value={String(acc.id)}>
                    @{acc.username}
                    {acc.display_name ? ` — ${acc.display_name}` : ''}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                label="Profile ID"
                value={profileId}
                onChange={(e) => {
                  setProfileId(e.target.value)
                  setSelectedAccountId('')
                }}
                required
                fullWidth
              />
              <TextField
                label="Số lượng ý tưởng"
                type="number"
                value={ideaLimit}
                onChange={(e) => setIdeaLimit(Math.max(1, Number(e.target.value)))}
                slotProps={{ htmlInput: { min: 1, max: 30 } }}
                fullWidth
              />
              <TextField
                label="Phong cách (idea_style)"
                value={ideaStyle}
                onChange={(e) => setIdeaStyle(e.target.value)}
                placeholder="Ví dụ: hài hước, kể chuyện, review chân thật..."
                multiline
                minRows={2}
                fullWidth
              />
              <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap', rowGap: 1 }}>
                {selected.size > 0 ? (
                  <>
                    <Chip label={`Đã chọn ${selected.size} bài viết`} color="primary" size="small" />
                    <Button size="small" color="inherit" onClick={() => setSelected(new Set())}>
                      Bỏ chọn tất cả
                    </Button>
                  </>
                ) : (
                  <Typography variant="caption" color="text.secondary">
                    Chưa chọn bài viết nào — hệ thống sẽ tự chọn theo engagement.
                  </Typography>
                )}
              </Stack>
              <Button
                variant="contained"
                size="large"
                onClick={generate}
                disabled={loading}
                startIcon={loading ? <CircularProgress size={18} color="inherit" /> : <AutoAwesomeOutlinedIcon />}
              >
                {loading ? 'Đang tạo... (có thể mất vài phút)' : 'Tạo ý tưởng'}
              </Button>
            </Stack>
          </Paper>
        </Grid>
        <Grid size={{ xs: 12, md: 8 }}>
          <Stack direction="row" spacing={1.5} sx={{ mb: 1.5, alignItems: 'center', flexWrap: 'wrap', rowGap: 1 }}>
            <TextField
              label="Lọc theo username"
              value={usernameInput}
              onChange={(e) => setUsernameInput(e.target.value)}
              sx={{ width: 220 }}
            />
            <TextField
              select
              label="Số bài/trang"
              value={pageSize}
              onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1) }}
              sx={{ width: 130 }}
            >
              {[10, 20, 50, 100].map((n) => (
                <MenuItem key={n} value={n}>{n} bài</MenuItem>
              ))}
            </TextField>
            <Typography variant="caption" color="text.secondary">
              Tick chọn bài viết để phân tích (giữ được lựa chọn khi chuyển trang)
            </Typography>
          </Stack>
          <ResizableTable
            columns={columns}
            rows={posts?.items ?? []}
            rowKey={(r) => r.id}
            loading={postsLoading}
            sortBy={sortBy}
            order={order}
            onSort={handleSort}
            onRowClick={(r) => toggle(r.id)}
            emptyMessage="Chưa có bài viết nào — hãy chạy crawler"
          />
          {posts && posts.pages > 1 && (
            <Box sx={{ display: 'flex', justifyContent: 'center', mt: 1.5 }}>
              <Pagination count={posts.pages} page={page} onChange={(_, p) => setPage(p)} size="small" />
            </Box>
          )}
        </Grid>
      </Grid>

      {result && (
        <Box>
          <Typography variant="h6" sx={{ mb: 2 }}>
            Kết quả: {result.generated} ý tưởng
          </Typography>
          <Box sx={{ mb: 3 }}>
            <ResizableTable
              columns={resultColumns}
              rows={result.ideas}
              rowKey={(r) => r.id}
              onRowClick={setResultDetail}
              emptyMessage="Không có ý tưởng nào được tạo"
            />
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
              Click vào dòng để xem nội dung đầy đủ và điểm từng tiêu chí.
            </Typography>
          </Box>
          {result.token_summary && (
            <Paper sx={{ p: 2.5 }}>
              <Typography variant="subtitle2" gutterBottom>
                Thống kê token
              </Typography>
              <TokenSummaryTable summary={result.token_summary} />
            </Paper>
          )}
        </Box>
      )}

      <IdeaDetailDialog idea={resultDetail} onClose={() => setResultDetail(null)} />
    </Box>
  )
}
