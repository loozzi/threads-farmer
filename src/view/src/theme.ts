import { createTheme } from '@mui/material/styles'

// Theme monochrome theo phong cách Material 3: bo góc lớn, không đổ bóng nặng,
// chỉ dùng thang xám giữa trắng và đen.
export function buildTheme(mode: 'light' | 'dark') {
  const isDark = mode === 'dark'
  return createTheme({
    palette: {
      mode,
      primary: { main: isDark ? '#ffffff' : '#000000', contrastText: isDark ? '#000000' : '#ffffff' },
      secondary: { main: isDark ? '#cccccc' : '#333333' },
      background: {
        default: isDark ? '#0f0f0f' : '#fafafa',
        paper: isDark ? '#1a1a1a' : '#ffffff',
      },
      divider: isDark ? 'rgba(255,255,255,0.12)' : 'rgba(0,0,0,0.12)',
      text: {
        primary: isDark ? '#f5f5f5' : '#111111',
        secondary: isDark ? '#aaaaaa' : '#555555',
      },
    },
    shape: { borderRadius: 16 },
    typography: {
      fontFamily: '"Roboto", "Segoe UI", system-ui, sans-serif',
      h5: { fontWeight: 600 },
      h6: { fontWeight: 600 },
      button: { textTransform: 'none', fontWeight: 500 },
    },
    components: {
      MuiPaper: {
        defaultProps: { elevation: 0 },
        styleOverrides: {
          root: {
            border: `1px solid ${isDark ? 'rgba(255,255,255,0.12)' : 'rgba(0,0,0,0.12)'}`,
          },
        },
      },
      MuiButton: {
        styleOverrides: {
          root: { borderRadius: 999 },
        },
      },
      MuiChip: {
        styleOverrides: {
          root: { borderRadius: 8 },
        },
      },
      MuiTextField: {
        defaultProps: { size: 'small' },
      },
      MuiTableCell: {
        styleOverrides: {
          head: {
            fontWeight: 600,
            backgroundColor: isDark ? '#1a1a1a' : '#f0f0f0',
          },
        },
      },
      MuiDialog: {
        styleOverrides: {
          paper: { borderRadius: 28 },
        },
      },
    },
  })
}
