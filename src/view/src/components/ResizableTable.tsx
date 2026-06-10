import { useRef, useState, useCallback } from 'react'
import type { ReactNode } from 'react'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TableSortLabel from '@mui/material/TableSortLabel'
import Paper from '@mui/material/Paper'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import CircularProgress from '@mui/material/CircularProgress'

export interface ColumnDef<T> {
  key: string
  label: ReactNode
  width: number
  sortable?: boolean
  render: (row: T) => ReactNode
}

interface ResizableTableProps<T> {
  columns: ColumnDef<T>[]
  rows: T[]
  rowKey: (row: T) => string | number
  loading?: boolean
  emptyMessage?: string
  sortBy?: string
  order?: 'asc' | 'desc'
  onSort?: (key: string) => void
  onRowClick?: (row: T) => void
}

// Bảng MUI với cột kéo giãn được: kéo mép phải của ô header để đổi độ rộng.
export default function ResizableTable<T>({
  columns,
  rows,
  rowKey,
  loading,
  emptyMessage = 'Không có dữ liệu',
  sortBy,
  order,
  onSort,
  onRowClick,
}: ResizableTableProps<T>) {
  const [widths, setWidths] = useState<Record<string, number>>(() =>
    Object.fromEntries(columns.map((c) => [c.key, c.width])),
  )
  const dragState = useRef<{ key: string; startX: number; startWidth: number } | null>(null)

  const onMouseDown = useCallback(
    (key: string, e: React.MouseEvent) => {
      e.preventDefault()
      e.stopPropagation()
      dragState.current = { key, startX: e.clientX, startWidth: widths[key] }
      const onMove = (ev: MouseEvent) => {
        if (!dragState.current) return
        const delta = ev.clientX - dragState.current.startX
        const next = Math.max(60, dragState.current.startWidth + delta)
        setWidths((w) => ({ ...w, [dragState.current!.key]: next }))
      }
      const onUp = () => {
        dragState.current = null
        document.removeEventListener('mousemove', onMove)
        document.removeEventListener('mouseup', onUp)
      }
      document.addEventListener('mousemove', onMove)
      document.addEventListener('mouseup', onUp)
    },
    [widths],
  )

  return (
    <TableContainer component={Paper}>
      <Table size="small" sx={{ tableLayout: 'fixed', minWidth: 600 }}>
        <TableHead>
          <TableRow>
            {columns.map((col) => (
              <TableCell
                key={col.key}
                sx={{ width: widths[col.key], position: 'relative', userSelect: 'none' }}
              >
                {col.sortable && onSort ? (
                  <TableSortLabel
                    active={sortBy === col.key}
                    direction={sortBy === col.key ? order : 'desc'}
                    onClick={() => onSort(col.key)}
                  >
                    {col.label}
                  </TableSortLabel>
                ) : (
                  col.label
                )}
                <Box
                  onMouseDown={(e) => onMouseDown(col.key, e)}
                  sx={{
                    position: 'absolute',
                    right: 0,
                    top: 0,
                    bottom: 0,
                    width: 8,
                    cursor: 'col-resize',
                    '&:hover': { backgroundColor: 'divider' },
                  }}
                />
              </TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {loading ? (
            <TableRow>
              <TableCell colSpan={columns.length} align="center" sx={{ py: 6 }}>
                <CircularProgress size={28} color="inherit" />
              </TableCell>
            </TableRow>
          ) : rows.length === 0 ? (
            <TableRow>
              <TableCell colSpan={columns.length} align="center" sx={{ py: 6 }}>
                <Typography color="text.secondary">{emptyMessage}</Typography>
              </TableCell>
            </TableRow>
          ) : (
            rows.map((row) => (
              <TableRow
                key={rowKey(row)}
                hover
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                sx={onRowClick ? { cursor: 'pointer' } : undefined}
              >
                {columns.map((col) => (
                  <TableCell
                    key={col.key}
                    sx={{
                      width: widths[col.key],
                      whiteSpace: 'nowrap',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                    }}
                  >
                    {col.render(row)}
                  </TableCell>
                ))}
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </TableContainer>
  )
}
