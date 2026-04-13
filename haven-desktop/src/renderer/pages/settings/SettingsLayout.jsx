import { Outlet } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import SettingsNav from '../../components/layout/SettingsNav'

export default function SettingsLayout() {
  return (
    <>
      <PageHeader
        title="Settings"
        breadcrumbs={[
          { label: 'All Sites', to: '/sites' },
          { label: 'Settings' },
        ]}
      />
      <div className="flex gap-6 flex-1 min-h-0">
        <SettingsNav />
        <div className="flex-1 overflow-y-auto">
          <Outlet />
        </div>
      </div>
    </>
  )
}
