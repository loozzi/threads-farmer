import { useMemo, useState } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { ThemeProvider } from '@mui/material/styles'
import CssBaseline from '@mui/material/CssBaseline'
import { buildTheme } from './theme'
import Layout from './components/Layout'
import ToastProvider from './components/ToastProvider'
import DashboardPage from './pages/DashboardPage'
import IdeasPage from './pages/IdeasPage'
import GeneratePage from './pages/GeneratePage'
import ProductsPage from './pages/ProductsPage'
import PostsPage from './pages/PostsPage'
import AccountsPage from './pages/AccountsPage'
import CrawlerPage from './pages/CrawlerPage'
import PersonasPage from './pages/PersonasPage'
import PersonaDetailPage from './pages/PersonaDetailPage'
import ApprovalsPage from './pages/ApprovalsPage'

export default function App() {
  const [mode, setMode] = useState<'light' | 'dark'>(
    () => (localStorage.getItem('theme-mode') as 'light' | 'dark') || 'light',
  )
  const theme = useMemo(() => buildTheme(mode), [mode])

  const toggleMode = () => {
    const next = mode === 'light' ? 'dark' : 'light'
    setMode(next)
    localStorage.setItem('theme-mode', next)
  }

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <ToastProvider>
        <BrowserRouter>
          <Layout mode={mode} onToggleMode={toggleMode}>
            <Routes>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/ideas" element={<IdeasPage />} />
              <Route path="/generate" element={<GeneratePage />} />
              <Route path="/products" element={<ProductsPage />} />
              <Route path="/posts" element={<PostsPage />} />
              <Route path="/accounts" element={<AccountsPage />} />
              <Route path="/crawler" element={<CrawlerPage />} />
              <Route path="/personas" element={<PersonasPage />} />
              <Route path="/personas/:id" element={<PersonaDetailPage />} />
              <Route path="/approvals" element={<ApprovalsPage />} />
            </Routes>
          </Layout>
        </BrowserRouter>
      </ToastProvider>
    </ThemeProvider>
  )
}
