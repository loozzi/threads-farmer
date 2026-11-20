import type { ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import Box from '@mui/material/Box'
import Drawer from '@mui/material/Drawer'
import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import Typography from '@mui/material/Typography'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import DashboardOutlinedIcon from '@mui/icons-material/DashboardOutlined'
import LightbulbOutlinedIcon from '@mui/icons-material/LightbulbOutlined'
import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined'
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined'
import ArticleOutlinedIcon from '@mui/icons-material/ArticleOutlined'
import ManageAccountsOutlinedIcon from '@mui/icons-material/ManageAccountsOutlined'
import TravelExploreOutlinedIcon from '@mui/icons-material/TravelExploreOutlined'
import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined'
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined'
import DarkModeOutlinedIcon from '@mui/icons-material/DarkModeOutlined'
import LightModeOutlinedIcon from '@mui/icons-material/LightModeOutlined'

const DRAWER_WIDTH = 232

const NAV_ITEMS = [
  { to: '/', label: 'Tổng quan', icon: <DashboardOutlinedIcon /> },
  { to: '/ideas', label: 'Ý tưởng', icon: <LightbulbOutlinedIcon /> },
  { to: '/generate', label: 'Tạo ý tưởng', icon: <AutoAwesomeOutlinedIcon /> },
  { to: '/products', label: 'Sản phẩm', icon: <Inventory2OutlinedIcon /> },
  { to: '/posts', label: 'Bài viết', icon: <ArticleOutlinedIcon /> },
  { to: '/personas', label: 'Personas', icon: <SmartToyOutlinedIcon /> },
  { to: '/approvals', label: 'Duyệt bản nháp', icon: <FactCheckOutlinedIcon /> },
  { to: '/accounts', label: 'Tài khoản', icon: <ManageAccountsOutlinedIcon /> },
  { to: '/crawler', label: 'Crawler', icon: <TravelExploreOutlinedIcon /> },
]

interface LayoutProps {
  mode: 'light' | 'dark'
  onToggleMode: () => void
  children: ReactNode
}

export default function Layout({ mode, onToggleMode, children }: LayoutProps) {
  const location = useLocation()

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <Drawer
        variant="permanent"
        sx={{
          width: DRAWER_WIDTH,
          flexShrink: 0,
          '& .MuiDrawer-paper': {
            width: DRAWER_WIDTH,
            boxSizing: 'border-box',
            border: 'none',
            borderRight: 1,
            borderColor: 'divider',
            borderRadius: 0,
          },
        }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', px: 2.5, py: 2 }}>
          <Typography variant="h6" noWrap>
            Threads Farmer
          </Typography>
          <Tooltip title={mode === 'light' ? 'Chế độ tối' : 'Chế độ sáng'}>
            <IconButton onClick={onToggleMode} size="small" color="inherit">
              {mode === 'light' ? <DarkModeOutlinedIcon fontSize="small" /> : <LightModeOutlinedIcon fontSize="small" />}
            </IconButton>
          </Tooltip>
        </Box>
        <List sx={{ px: 1.5 }}>
          {NAV_ITEMS.map((item) => {
            const selected =
              item.to === '/' ? location.pathname === '/' : location.pathname.startsWith(item.to)
            return (
              <ListItemButton
                key={item.to}
                component={NavLink}
                to={item.to}
                selected={selected}
                sx={{
                  borderRadius: 999,
                  mb: 0.5,
                  '&.Mui-selected': {
                    backgroundColor: 'primary.main',
                    color: 'primary.contrastText',
                    '& .MuiListItemIcon-root': { color: 'primary.contrastText' },
                    '&:hover': { backgroundColor: 'primary.main' },
                  },
                }}
              >
                <ListItemIcon sx={{ minWidth: 40, color: 'inherit' }}>{item.icon}</ListItemIcon>
                <ListItemText primary={item.label} />
              </ListItemButton>
            )
          })}
        </List>
      </Drawer>
      <Box component="main" sx={{ flexGrow: 1, p: 3, minWidth: 0 }}>
        {children}
      </Box>
    </Box>
  )
}
