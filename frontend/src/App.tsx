import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { Toaster } from './components/ui'
import Profile from './pages/Profile'
import Dashboard from './pages/Dashboard'
import People from './pages/People'
import Messages from './pages/Messages'
import Pipeline from './pages/Pipeline'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="people" element={<People />} />
          <Route path="people/:id" element={<People />} />
          <Route path="messages" element={<Messages />} />
          <Route path="pipeline" element={<Pipeline />} />
          <Route path="profile" element={<Profile />} />
          <Route path="*" element={<Dashboard />} />
        </Route>
      </Routes>
      <Toaster />
    </BrowserRouter>
  )
}
