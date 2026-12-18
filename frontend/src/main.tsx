import { createRoot } from 'react-dom/client'
import { LucideProvider } from 'lucide-react'
import '@fontsource-variable/golos-text'
import '@fontsource-variable/jetbrains-mono'
import { App } from './App'
import './style.css'

createRoot(document.getElementById('root')!).render(
  <LucideProvider size={16} strokeWidth={1.5}>
    <App />
  </LucideProvider>,
)
