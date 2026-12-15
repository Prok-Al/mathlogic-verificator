import { createRoot } from 'react-dom/client'
import { LucideProvider } from 'lucide-react'
import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import { App } from './App'
import './style.css'

createRoot(document.getElementById('root')!).render(
  <LucideProvider size={18} strokeWidth={1.85}>
    <App />
  </LucideProvider>,
)
