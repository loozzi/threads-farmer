import { useState } from 'react'
import Box from '@mui/material/Box'
import Paper from '@mui/material/Paper'
import TextField from '@mui/material/TextField'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import Alert from '@mui/material/Alert'
import CircularProgress from '@mui/material/CircularProgress'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import { api, ApiError } from '../api/client'
import PageHeader from '../components/PageHeader'
import { useToast } from '../components/ToastProvider'

export default function CrawlerPage() {
  const toast = useToast()
  const [numPosts, setNumPosts] = useState(500)
  const [csrftoken, setCsrftoken] = useState('')
  const [sessionid, setSessionid] = useState('')
  const [loading, setLoading] = useState(false)
  const [triggered, setTriggered] = useState(false)

  const run = async () => {
    setLoading(true)
    try {
      await api.post('/crawler/run', {
        num_posts: numPosts,
        csrftoken: csrftoken.trim(),
        sessionid: sessionid.trim(),
      })
      setTriggered(true)
      toast('Crawler đã được kích hoạt, chạy nền')
    } catch (e) {
      toast(e instanceof ApiError ? `Lỗi: ${e.message}` : 'Không kết nối được API', 'error')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Box>
      <PageHeader
        title="Crawler"
        subtitle="Thu thập bài viết từ news feed của Threads và lưu vào database"
      />
      <Paper sx={{ p: 3, maxWidth: 560 }}>
        <Stack spacing={2}>
          <Alert severity="info" variant="outlined" sx={{ borderRadius: 3 }}>
            Crawler chạy nền sau khi kích hoạt và yêu cầu PostgreSQL. Cookie (csrftoken, sessionid)
            là tuỳ chọn — để trống sẽ crawl feed công khai không đăng nhập.
          </Alert>
          <TextField
            label="Số bài viết cần crawl"
            type="number"
            value={numPosts}
            onChange={(e) => setNumPosts(Math.min(10000, Math.max(1, Number(e.target.value))))}
            slotProps={{ htmlInput: { min: 1, max: 10000 } }}
            fullWidth
          />
          <TextField
            label="csrftoken (tuỳ chọn)"
            value={csrftoken}
            onChange={(e) => setCsrftoken(e.target.value)}
            fullWidth
          />
          <TextField
            label="sessionid (tuỳ chọn)"
            value={sessionid}
            onChange={(e) => setSessionid(e.target.value)}
            type="password"
            fullWidth
          />
          <Button
            variant="contained"
            size="large"
            onClick={run}
            disabled={loading}
            startIcon={loading ? <CircularProgress size={18} color="inherit" /> : <PlayArrowIcon />}
          >
            {loading ? 'Đang kích hoạt...' : 'Chạy crawler'}
          </Button>
          {triggered && (
            <Typography variant="body2" color="text.secondary">
              Crawler đang chạy nền. Kiểm tra trang <strong>Bài viết</strong> sau ít phút để xem dữ liệu mới.
            </Typography>
          )}
        </Stack>
      </Paper>
    </Box>
  )
}
