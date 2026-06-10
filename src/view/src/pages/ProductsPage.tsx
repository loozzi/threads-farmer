import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import TextField from '@mui/material/TextField'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Pagination from '@mui/material/Pagination'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Link from '@mui/material/Link'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import AddIcon from '@mui/icons-material/Add'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined'
import { api, buildQuery, ApiError } from '../api/client'
import type { ProductResponse, Pagination as Paged } from '../api/types'
import ResizableTable from '../components/ResizableTable'
import type { ColumnDef } from '../components/ResizableTable'
import PageHeader from '../components/PageHeader'
import ConfirmDialog from '../components/ConfirmDialog'
import { useToast } from '../components/ToastProvider'

const EMPTY_FORM = { name: '', price: '', commission_rate: '', sold_count: '', product_url: '' }

export default function ProductsPage() {
  const toast = useToast()
  const [data, setData] = useState<Paged<ProductResponse> | null>(null)
  const [loading, setLoading] = useState(true)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [form, setForm] = useState(EMPTY_FORM)
  const [saving, setSaving] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<ProductResponse | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const query = buildQuery({ page, size: 20, search })
      setData(await api.get<Paged<ProductResponse>>(`/products${query}`))
    } catch (e) {
      toast(e instanceof ApiError ? `Lỗi tải sản phẩm: ${e.message}` : 'Không kết nối được API', 'error')
    } finally {
      setLoading(false)
    }
  }, [page, search, toast])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    const t = setTimeout(() => {
      setSearch(searchInput)
      setPage(1)
    }, 400)
    return () => clearTimeout(t)
  }, [searchInput])

  const createProduct = async () => {
    if (!form.name.trim() || !form.product_url.trim()) {
      toast('Tên và URL sản phẩm là bắt buộc', 'warning')
      return
    }
    setSaving(true)
    try {
      await api.post<ProductResponse>('/products', {
        name: form.name.trim(),
        price: Number(form.price) || 0,
        commission_rate: Number(form.commission_rate) || 0,
        sold_count: Number(form.sold_count) || 0,
        product_url: form.product_url.trim(),
      })
      toast('Đã thêm sản phẩm')
      setCreateOpen(false)
      setForm(EMPTY_FORM)
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    } finally {
      setSaving(false)
    }
  }

  const deleteProduct = async () => {
    if (!deleteTarget) return
    try {
      await api.delete(`/products/${deleteTarget.id}`)
      toast(`Đã xoá sản phẩm "${deleteTarget.name}"`)
      setDeleteTarget(null)
      load()
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Lỗi không xác định', 'error')
    }
  }

  const columns: ColumnDef<ProductResponse>[] = [
    { key: 'id', label: 'ID', width: 70, render: (r) => r.id },
    { key: 'name', label: 'Tên sản phẩm', width: 300, render: (r) => r.name },
    {
      key: 'price',
      label: 'Giá',
      width: 120,
      render: (r) => r.price.toLocaleString('vi-VN') + ' ₫',
    },
    {
      key: 'commission_rate',
      label: 'Hoa hồng',
      width: 100,
      render: (r) => `${(r.commission_rate * 100).toFixed(1)}%`,
    },
    {
      key: 'sold_count',
      label: 'Đã bán',
      width: 100,
      render: (r) => r.sold_count.toLocaleString('vi-VN'),
    },
    {
      key: 'product_url',
      label: 'Link',
      width: 240,
      render: (r) => (
        <Link href={r.product_url} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>
          {r.product_url}
        </Link>
      ),
    },
    {
      key: 'actions',
      label: '',
      width: 70,
      render: (r) => (
        <Tooltip title="Xoá">
          <IconButton size="small" onClick={() => setDeleteTarget(r)}>
            <DeleteOutlineIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      ),
    },
  ]

  return (
    <Box>
      <PageHeader
        title="Sản phẩm"
        subtitle={data ? `${data.total} sản phẩm affiliate` : undefined}
        actions={
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => setCreateOpen(true)}>
            Thêm sản phẩm
          </Button>
        }
      />
      <Stack direction="row" spacing={1.5} sx={{ mb: 2 }}>
        <TextField
          label="Tìm kiếm theo tên"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          sx={{ width: 260 }}
        />
      </Stack>

      <ResizableTable
        columns={columns}
        rows={data?.items ?? []}
        rowKey={(r) => r.id}
        loading={loading}
        emptyMessage="Chưa có sản phẩm nào"
      />

      {data && data.pages > 1 && (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 2 }}>
          <Pagination count={data.pages} page={page} onChange={(_, p) => setPage(p)} />
        </Box>
      )}

      <Dialog open={createOpen} onClose={() => setCreateOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Thêm sản phẩm</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField
              label="Tên sản phẩm"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
              fullWidth
            />
            <Stack direction="row" spacing={2}>
              <TextField
                label="Giá (VNĐ)"
                type="number"
                value={form.price}
                onChange={(e) => setForm({ ...form, price: e.target.value })}
                fullWidth
              />
              <TextField
                label="Tỷ lệ hoa hồng (0–1)"
                type="number"
                value={form.commission_rate}
                onChange={(e) => setForm({ ...form, commission_rate: e.target.value })}
                slotProps={{ htmlInput: { step: 0.01, min: 0, max: 1 } }}
                fullWidth
              />
            </Stack>
            <TextField
              label="Số lượng đã bán"
              type="number"
              value={form.sold_count}
              onChange={(e) => setForm({ ...form, sold_count: e.target.value })}
              fullWidth
            />
            <TextField
              label="URL sản phẩm"
              value={form.product_url}
              onChange={(e) => setForm({ ...form, product_url: e.target.value })}
              required
              fullWidth
            />
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={() => setCreateOpen(false)}>Huỷ</Button>
          <Button variant="contained" onClick={createProduct} disabled={saving}>
            {saving ? 'Đang lưu...' : 'Lưu'}
          </Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Xoá sản phẩm"
        message={`Bạn chắc chắn muốn xoá "${deleteTarget?.name}"? Hành động này không hoàn tác được.`}
        onConfirm={deleteProduct}
        onClose={() => setDeleteTarget(null)}
      />
    </Box>
  )
}
