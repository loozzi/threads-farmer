import Box from '@mui/material/Box'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'

interface ParsedTable {
  header: string[]
  rows: string[][]
}

// Backend trả token_summary dạng bảng Markdown (| Node | Input | ... |) —
// parse thành dữ liệu để render bằng bảng MUI thay vì hiện text thô.
function parseMarkdownTable(md: string): ParsedTable | null {
  const lines = md
    .trim()
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.startsWith('|'))
  if (lines.length < 2) return null
  const parseRow = (line: string) =>
    line
      .split('|')
      .slice(1, -1)
      .map((cell) => cell.trim().replace(/\*\*/g, ''))
  const header = parseRow(lines[0])
  const rows = lines
    .slice(1)
    .filter((l) => !/^\|[\s\-:|]+\|$/.test(l))
    .map(parseRow)
  if (rows.length === 0) return null
  return { header, rows }
}

export default function TokenSummaryTable({ summary }: { summary: string }) {
  const parsed = parseMarkdownTable(summary)

  if (!parsed) {
    return (
      <Box component="pre" sx={{ m: 0, fontSize: 13, overflowX: 'auto', fontFamily: 'monospace' }}>
        {summary}
      </Box>
    )
  }

  return (
    <Table size="small" sx={{ maxWidth: 560 }}>
      <TableHead>
        <TableRow>
          {parsed.header.map((cell, i) => (
            <TableCell key={i} align={i === 0 ? 'left' : 'right'}>
              {cell}
            </TableCell>
          ))}
        </TableRow>
      </TableHead>
      <TableBody>
        {parsed.rows.map((row, ri) => {
          const isTotal = row[0]?.toUpperCase() === 'TOTAL'
          return (
            <TableRow key={ri}>
              {row.map((cell, ci) => (
                <TableCell
                  key={ci}
                  align={ci === 0 ? 'left' : 'right'}
                  sx={isTotal ? { fontWeight: 700, borderBottom: 'none' } : undefined}
                >
                  {cell}
                </TableCell>
              ))}
            </TableRow>
          )
        })}
      </TableBody>
    </Table>
  )
}
