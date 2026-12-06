import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './app/App.jsx'
import { DemoProvider } from './demo/store.jsx'
import './ui/theme.css'
import './ui/ui.css'
import './ui/kit.css'
import { config } from './api/config.js'

async function enableMocks() {
  if (!config.mock) return
  const { worker } = await import('./mocks/browser.js')
  await worker.start({ onUnhandledRequest: 'bypass' })
}

enableMocks().then(() => {
  ReactDOM.createRoot(document.getElementById('root')).render(
    <React.StrictMode>
      <BrowserRouter>
        <DemoProvider>
          <App />
        </DemoProvider>
      </BrowserRouter>
    </React.StrictMode>,
  )
})
