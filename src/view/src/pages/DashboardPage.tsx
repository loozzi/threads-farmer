import { useEffect, useState } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import Box from '@mui/material/Box'
import Grid from '@mui/material/Grid'
import Paper from '@mui/material/Paper'
import Typography from '@mui/material/Typography'
import Stack from '@mui/material/Stack'
import Chip from '@mui/material/Chip'
import Link from '@mui/material/Link'
import Divider from '@mui/material/Divider'
import CircularProgress from '@mui/material/CircularProgress'
import LightbulbOutlinedIcon from '@mui/icons-material/LightbulbOutlined'
import PendingActionsOutlinedIcon from '@mui/icons-material/PendingActionsOutlined'
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined'
import ArticleOutlinedIcon from '@mui/icons-material/ArticleOutlined'
import { api, buildQuery } from '../api/client'
import type { IdeaResponse, PostResponse, ProductResponse, Pagination as Paged } from '../api/types'
import PageHeader from '../components/PageHeader'

interface Stats {
  ideasTotal: number
  ideasPending: number
  productsTotal: number
  postsTotal: number
  topPosts: PostResponse[]
  latestIdeas: IdeaResponse[]
}

function StatCard({ icon, label, value, to }: { icon: React.ReactNode; label: string; value: number; to: string }) {
  return (
    <Paper sx={{ p: 2.5, height: '100%' }}>
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
        <Box
          sx={{
            width: 48,
            height: 48,
            borderRadius: 3,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            bgcolor: 'primary.main',
            color: 'primary.contrastText',
          }}
        >
          {icon}
        </Box>
        <Box>
          <Typography variant="h5">{value.toLocaleString('vi-VN')}</Typography>
          <Link component={RouterLink} to={to} variant="body2" color="text.secondary" underline="hover">
            {label}
          </Link>
        </Box>
      </Stack>
    </Paper>
  )
}

export default function DashboardPage() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    Promise.all([
      api.get<Paged<IdeaResponse>>(`/ideas${buildQuery({ page: 1, size: 5, sort_by: 'id', order: 'desc' })}`),
      api.get<Paged<IdeaResponse>>(`/ideas${buildQuery({ page: 1, size: 1, is_executed: 'false' })}`),
      api.get<Paged<ProductResponse>>(`/products${buildQuery({ page: 1, size: 1 })}`),
      api.get<Paged<PostResponse>>(`/posts${buildQuery({ page: 1, size: 5, sort_by: 'likes', order: 'desc' })}`),
    ])
      .then(([ideas, pending, products, posts]) => {
        setStats({
          ideasTotal: ideas.total,
          ideasPending: pending.total,
          productsTotal: products.total,
          postsTotal: posts.total,
          topPosts: posts.items,
          latestIdeas: ideas.items,
        })
      })
      .catch(() => setError(true))
  }, [])

  if (error) {
    return (
      <Box>
        <PageHeader title="Tổng quan" />
        <Typography color="text.secondary">
          Không kết nối được API. Hãy chắc chắn server đang chạy tại cổng 8001.
        </Typography>
      </Box>
    )
  }

  if (!stats) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 10 }}>
        <CircularProgress color="inherit" />
      </Box>
    )
  }

  return (
    <Box>
      <PageHeader title="Tổng quan" subtitle="Tình hình hệ thống Threads Farmer" />
      <Grid container spacing={2} sx={{ mb: 3 }}>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <StatCard icon={<LightbulbOutlinedIcon />} label="Tổng ý tưởng" value={stats.ideasTotal} to="/ideas" />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <StatCard
            icon={<PendingActionsOutlinedIcon />}
            label="Ý tưởng chưa đăng"
            value={stats.ideasPending}
            to="/ideas"
          />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <StatCard icon={<Inventory2OutlinedIcon />} label="Sản phẩm" value={stats.productsTotal} to="/products" />
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <StatCard icon={<ArticleOutlinedIcon />} label="Bài viết đã crawl" value={stats.postsTotal} to="/posts" />
        </Grid>
      </Grid>

      <Grid container spacing={2}>
        <Grid size={{ xs: 12, md: 6 }}>
          <Paper sx={{ p: 2.5, height: '100%' }}>
            <Typography variant="h6" gutterBottom>
              Ý tưởng mới nhất
            </Typography>
            {stats.latestIdeas.length === 0 && (
              <Typography variant="body2" color="text.secondary">
                Chưa có ý tưởng nào.
              </Typography>
            )}
            <Stack divider={<Divider />} spacing={1.5}>
              {stats.latestIdeas.map((idea) => (
                <Box key={idea.id}>
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 0.5 }}>
                    <Chip label={idea.category} size="small" variant="outlined" />
                    {idea.is_executed ? (
                      <Chip label="Đã đăng" size="small" color="primary" />
                    ) : (
                      <Chip label="Chưa đăng" size="small" variant="outlined" />
                    )}
                  </Stack>
                  <Typography variant="body2" noWrap>
                    #{idea.id} — {idea.title}
                  </Typography>
                </Box>
              ))}
            </Stack>
          </Paper>
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <Paper sx={{ p: 2.5, height: '100%' }}>
            <Typography variant="h6" gutterBottom>
              Top bài viết theo lượt thích
            </Typography>
            {stats.topPosts.length === 0 && (
              <Typography variant="body2" color="text.secondary">
                Chưa có bài viết nào — hãy chạy crawler.
              </Typography>
            )}
            <Stack divider={<Divider />} spacing={1.5}>
              {stats.topPosts.map((post) => (
                <Box key={post.id}>
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 0.5 }}>
                    <Typography variant="caption" color="text.secondary">
                      @{post.username}
                    </Typography>
                    <Chip label={`❤ ${post.likes.toLocaleString('vi-VN')}`} size="small" variant="outlined" />
                    <Chip label={`💬 ${post.replies.toLocaleString('vi-VN')}`} size="small" variant="outlined" />
                  </Stack>
                  <Typography variant="body2" noWrap>
                    {post.caption || '(không có nội dung text)'}
                  </Typography>
                </Box>
              ))}
            </Stack>
          </Paper>
        </Grid>
      </Grid>
    </Box>
  )
}
