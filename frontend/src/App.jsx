import React, { useState } from 'react'
import WasteDetection from './pages/WasteDetection.jsx'
import BusinessSetup from './pages/BusinessSetup.jsx'
import './App.css'

export default function App() {
  const [activePage, setActivePage] = useState('meter')

  return (
    <>
      <nav className="module-nav" aria-label="WattWise modules">
        <button
          type="button"
          className={activePage === 'meter' ? 'active' : 'secondary'}
          aria-current={activePage === 'meter' ? 'page' : undefined}
          onClick={() => setActivePage('meter')}
        >
          Meter Analysis & Waste
        </button>
        <button
          type="button"
          className={activePage === 'business' ? 'active' : 'secondary'}
          aria-current={activePage === 'business' ? 'page' : undefined}
          onClick={() => setActivePage('business')}
        >
          Business Setup
        </button>
      </nav>
      <div hidden={activePage !== 'meter'}>
        <WasteDetection />
      </div>
      <div hidden={activePage !== 'business'}>
        <BusinessSetup />
      </div>
    </>
  )
}
