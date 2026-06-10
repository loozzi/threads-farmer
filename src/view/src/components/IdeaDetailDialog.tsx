import type { ReactNode } from 'react'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import Button from '@mui/material/Button'
import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import Stack from '@mui/material/Stack'
import Divider from '@mui/material/Divider'
import Link from '@mui/material/Link'
import Typography from '@mui/material/Typography'
import type { IdeaResponse } from '../api/types'

export const SCORE_LABELS: Record<string, string> = {
  relevance_score: 'Liên quan',
  tone_score: 'Giọng điệu',
  creativity_score: 'Sáng tạo',
  affiliate_naturalness_score: 'Tự nhiên (affiliate)',
  virality_hook_score: 'Hook viral',
  cta_clarity_score: 'CTA rõ ràng',
}

export function avgScore(scores: Record<string, number> | null): number | null {
  if (!scores) return null
  const values = Object.values(scores).filter((v) => typeof v === 'number')
  if (values.length === 0) return null
  return values.reduce((a, b) => a + b, 0) / values.length
}

export function formatDate(value: string | null): string {
  if (!value) return '—'
  return new Date(value).toLocaleString('vi-VN')
}

interface IdeaDetailDialogProps {
  idea: IdeaResponse | null
  onClose: () => void
  // Nút thao tác bổ sung (xoá, đánh dấu đã đăng...) — render trước nút Đóng
  actions?: (idea: IdeaResponse) => ReactNode
}

export default function IdeaDetailDialog({ idea, onClose, actions }: IdeaDetailDialogProps) {
  return (
    <Dialog open={idea !== null} onClose={onClose} maxWidth="md" fullWidth>
      {idea && (
        <>
          <DialogTitle>
            #{idea.id} — {idea.title}
          </DialogTitle>
          <DialogContent dividers>
            <Stack direction="row" spacing={1} sx={{ mb: 2, flexWrap: 'wrap', rowGap: 1 }}>
              <Chip label={idea.category} size="small" variant="outlined" />
              <Chip label={`Profile: ${idea.profile_id}`} size="small" variant="outlined" />
              {idea.is_executed ? (
                <Chip label={`Đã đăng lúc ${formatDate(idea.executed_at)}`} size="small" color="primary" />
              ) : (
                <Chip label="Chưa đăng" size="small" variant="outlined" />
              )}
              {idea.scheduled_at && (
                <Chip label={`Lịch: ${formatDate(idea.scheduled_at)}`} size="small" variant="outlined" />
              )}
            </Stack>
            <Typography variant="subtitle2" gutterBottom>
              Nội dung
            </Typography>
            <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', mb: 2 }}>
              {idea.content}
            </Typography>
            {idea.product_url && (
              <Typography variant="body2" sx={{ mb: 2 }}>
                Sản phẩm:{' '}
                <Link href={idea.product_url} target="_blank" rel="noreferrer">
                  {idea.product_url}
                </Link>
              </Typography>
            )}
            {idea.image_candidates && idea.image_candidates.length > 0 && (
              <>
                <Typography variant="subtitle2" gutterBottom>
                  Gợi ý hình ảnh
                </Typography>
                <Box component="ul" sx={{ mt: 0, mb: 2, pl: 3 }}>
                  {idea.image_candidates.map((img, i) => (
                    <li key={i}>
                      <Typography variant="body2">{img}</Typography>
                    </li>
                  ))}
                </Box>
              </>
            )}
            {idea.scores && (
              <>
                <Divider sx={{ my: 2 }} />
                <Typography variant="subtitle2" gutterBottom>
                  Điểm đánh giá
                </Typography>
                <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', rowGap: 1 }}>
                  {Object.entries(idea.scores).map(([key, value]) => (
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
            {actions?.(idea)}
            <Button onClick={onClose}>Đóng</Button>
          </DialogActions>
        </>
      )}
    </Dialog>
  )
}
