import React, { useState } from 'react'
import WasteDetection from './pages/WasteDetection.jsx'
import BusinessSetup from './pages/BusinessSetup.jsx'
import Overview from './pages/Overview.jsx'
import OptimizationLab from './pages/OptimizationLab.jsx'
import BillDetective from './pages/BillDetective.jsx'
import './App.css'

export default function App() {
  const [activePage, setActivePage] = useState('overview')

  return (
    <>
      <nav className="module-nav" aria-label="WattWise modules">
        <button
          type="button"
          className={activePage === 'overview' ? 'active' : 'secondary'}
          aria-current={activePage === 'overview' ? 'page' : undefined}
          onClick={() => setActivePage('overview')}
        >
          Overview
        </button>
        <button
          type="button"
          className={activePage === 'business' ? 'active' : 'secondary'}
          aria-current={activePage === 'business' ? 'page' : undefined}
          onClick={() => setActivePage('business')}
        >
          Business Setup & Energy Calculation
        </button>
        <button
          type="button"
          className={activePage === 'bill-detective' ? 'active' : 'secondary'}
          aria-current={activePage === 'bill-detective' ? 'page' : undefined}
          onClick={() => setActivePage('bill-detective')}
        >
          Bill Detective & Tariff Management
        </button>
        <button
          type="button"
          className={activePage === 'meter' ? 'active' : 'secondary'}
          aria-current={activePage === 'meter' ? 'page' : undefined}
          onClick={() => setActivePage('meter')}
        >
          Meter Data & Waste Detection
        </button>
        <button
          type="button"
          className={activePage === 'optimization' ? 'active' : 'secondary'}
          aria-current={activePage === 'optimization' ? 'page' : undefined}
          onClick={() => setActivePage('optimization')}
        >
          Optimization Lab & AI Advisor
        </button>
      </nav>
      <div hidden={activePage !== 'overview'}>
        <Overview />
      </div>
      <div hidden={activePage !== 'meter'}>
        <WasteDetection />
      </div>
      <div hidden={activePage !== 'business'}>
        <BusinessSetup />
      </div>
      <div hidden={activePage !== 'bill-detective'}>
        <BillDetective />
      </div>
      <div hidden={activePage !== 'optimization'}>
        <OptimizationLab />
      </div>
    </>
  )
}
