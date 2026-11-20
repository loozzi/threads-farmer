import Chip from '@mui/material/Chip'
import Tooltip from '@mui/material/Tooltip'
import type { PersonaResponse } from '../api/types'

export default function PersonaStatusChip({ persona }: { persona: PersonaResponse }) {
  if (!persona.paused) return <Chip label="Đang chạy" size="small" color="primary" />
  return (
    <Tooltip title={persona.pause_reason ?? ''}>
      <Chip label="Tạm dừng" size="small" variant="outlined" color="warning" />
    </Tooltip>
  )
}
