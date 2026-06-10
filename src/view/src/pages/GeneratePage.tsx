import { useState } from 'react'
import Box from '@mui/material/Box'
import Paper from '@mui/material/Paper'
import TextField from '@mui/material/TextField'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import CircularProgress from '@mui/material/CircularProgress'
import Chip from '@mui/material/Chip'
import Accordion from '@mui/material/Accordion'
import AccordionSummary from '@mui/material/AccordionSummary'
import AccordionDetails from '@mui/material/AccordionDetails'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined'
import { api, ApiError } from '../api/client'
import type { GenerateResponse } from '../api/types'
import PageHeader from '../components/PageHeader'
import { useToast } from '../components/ToastProvider'

export default function GeneratePage() {
  const toast = useToast()
  const [profileId, setProfileId] = useState('')
  const [ideaLimit, setIdeaLimit] = useState(5)
  const [ideaStyle, setIdeaStyle] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<GenerateResponse | null>(null)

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
        subtitle="Chạy planning agent để sinh ý tưởng nội dung mới cho một profile"
      />
      <Paper sx={{ p: 3, mb: 3, maxWidth: 560 }}>
        <Stack spacing={2}>
          <TextField
            label="Profile ID"
            value={profileId}
            onChange={(e) => setProfileId(e.target.value)}
            required
            fullWidth
          />
          <TextField
            label="Số lượng ý tưởng"
            type="number"
            value={ideaLimit}
            onChange={(e) => setIdeaLimit(Math.max(1, Number(e.target.value)))}
            slotProps={{ htmlInput: { min: 1, max: 50 } }}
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

      {result && (
        <Box>
          <Typography variant="h6" sx={{ mb: 2 }}>
            Kết quả: {result.generated} ý tưởng
          </Typography>
          <Stack spacing={1.5} sx={{ mb: 3 }}>
            {result.ideas.map((idea) => (
              <Accordion key={idea.id} disableGutters>
                <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center', minWidth: 0 }}>
                    <Chip label={idea.category} size="small" variant="outlined" />
                    <Typography noWrap>
                      #{idea.id} — {idea.title}
                    </Typography>
                  </Stack>
                </AccordionSummary>
                <AccordionDetails>
                  <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap' }}>
                    {idea.content}
                  </Typography>
                  {idea.scores && (
                    <Stack direction="row" spacing={1} sx={{ mt: 2, flexWrap: 'wrap', rowGap: 1 }}>
                      {Object.entries(idea.scores).map(([key, value]) => (
                        <Chip key={key} label={`${key.replace('_score', '')}: ${value}`} size="small" variant="outlined" />
                      ))}
                    </Stack>
                  )}
                </AccordionDetails>
              </Accordion>
            ))}
          </Stack>
          {result.token_summary && (
            <Paper sx={{ p: 2.5 }}>
              <Typography variant="subtitle2" gutterBottom>
                Thống kê token
              </Typography>
              <Box
                component="pre"
                sx={{ m: 0, fontSize: 13, overflowX: 'auto', fontFamily: 'monospace' }}
              >
                {result.token_summary}
              </Box>
            </Paper>
          )}
        </Box>
      )}
    </Box>
  )
}
