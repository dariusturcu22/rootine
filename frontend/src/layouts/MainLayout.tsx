import { useState, type ReactNode } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'
import { Button } from '../components'
import { AlertStreamProvider, useAlertStream } from '../features/alerts/hooks/useAlertStream'
import { useSignOut } from '../features/auth/hooks'
import { useCurrentUser } from '../features/profile/api/hooks'
import { getAvatarInitials } from '../features/profile/utils'
import { getExamplePlan } from '../features/subscription/plans'
import {
  getCurrentPlanId,
  useDemoSubscriptionStore,
} from '../features/subscription/store/demoSubscriptionStore'
import './MainLayout.css'

type NavigationIconName = 'map' | 'diagnosis' | 'alerts' | 'profile'

interface NavigationItem {
  activePaths?: string[]
  badgeSlot?: boolean
  end?: boolean
  icon: NavigationIconName
  label: string
  path: string
}

const desktopItems: NavigationItem[] = [
  { end: true, icon: 'map', label: 'Map', path: '/' },
  { icon: 'diagnosis', label: 'Diagnose', path: '/diagnosis' },
  { badgeSlot: true, icon: 'alerts', label: 'Alerts', path: '/alerts' },
]

const mobileItems: NavigationItem[] = [
  { end: true, icon: 'map', label: 'Map', path: '/' },
  { icon: 'diagnosis', label: 'Diagnose', path: '/diagnosis' },
  { badgeSlot: true, icon: 'alerts', label: 'Alerts', path: '/alerts' },
  { activePaths: ['/plans'], icon: 'profile', label: 'Profile', path: '/profile' },
]

const navigationIconPaths: Record<NavigationIconName, ReactNode> = {
  map: (
    <>
      <path d="m9 18-6 3V6l6-3m0 15 6 3 6-3V3l-6 3-6-3m6 18V6M9 18V3m6 3 6-3" />
    </>
  ),
  diagnosis: (
    <>
      <path d="M20.5 3.5c-9 0-15 3.8-15 10.2a6.8 6.8 0 0 0 6.8 6.8c6.4 0 8.2-8 8.2-17Z" />
      <path d="M5.8 19.3 16 9" />
    </>
  ),
  alerts: (
    <>
      <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" />
      <path d="M10 21h4" />
    </>
  ),
  profile: (
    <>
      <circle cx="12" cy="8" r="3.5" />
      <path d="M5 21a7 7 0 0 1 14 0" />
    </>
  ),
}

function RootineBrand() {
  return (
    <NavLink className="brand" to="/" aria-label="Rootine home">
      <span className="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 108 108" role="presentation">
          <path className="brand-leaf-primary" d="M16 86C15 45 42 12 102 0L17 86Z" />
          <path className="brand-leaf-secondary" d="M22 87C62 86 91 61 103 2L22 87Z" />
          <path className="brand-leaf-stem" d="M18 84 0 105" />
        </svg>
      </span>
      <span>Rootine</span>
    </NavLink>
  )
}

function NavigationIcon({ name }: { name: NavigationIconName }) {
  return (
    <svg
      aria-hidden="true"
      className="nav-icon"
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.8"
      viewBox="0 0 24 24"
    >
      {navigationIconPaths[name]}
    </svg>
  )
}

function NavigationMenu({
  items,
  label,
  className,
  linkClassName,
  alertCount,
  isAlertsPage,
  markAlertsRead,
}: {
  items: NavigationItem[]
  label: string
  className: string
  linkClassName: string
  alertCount: number
  isAlertsPage: boolean
  markAlertsRead: () => void
}) {
  const location = useLocation()

  return (
    <nav aria-label={label} className={className}>
      {items.map((item) => (
        <NavLink
          aria-label={
            item.badgeSlot && alertCount > 0
              ? `${item.label}, ${alertCount} unread notifications`
              : undefined
          }
          end={item.end}
          key={item.path}
          className={({ isActive }) =>
            `${linkClassName}${
              isActive || item.activePaths?.includes(location.pathname) ? ' nav-link-active' : ''
            }`
          }
          onClick={() => {
            if (item.badgeSlot || isAlertsPage) {
              markAlertsRead()
            }
          }}
          to={item.path}
        >
          <NavigationIcon name={item.icon} />
          <span className="nav-link-label">{item.label}</span>
          {item.badgeSlot && (
            <span
              aria-hidden="true"
              className={`nav-badge-slot${alertCount > 0 ? ' nav-badge-visible' : ''}${
                alertCount > 99 ? ' nav-badge-wide' : ''
              }`}
            >
              {alertCount > 99 ? '99+' : alertCount || ''}
            </span>
          )}
        </NavLink>
      ))}
    </nav>
  )
}

function SidebarProfileChip({
  email,
  isPlansPage,
  planName,
}: {
  email?: string
  isPlansPage: boolean
  planName: string
}) {
  return (
    <NavLink
      aria-label={`Profile: ${email ?? 'account'}. Current plan: ${planName}`}
      className={({ isActive }) =>
        `sidebar-profile-chip${isActive || isPlansPage ? ' sidebar-profile-chip-active' : ''}`
      }
      to="/profile"
    >
      <span aria-hidden="true" className="sidebar-profile-icon">
        {email ? getAvatarInitials(email) : <NavigationIcon name="profile" />}
      </span>
      <span className="sidebar-profile-copy">
        <span className="sidebar-profile-label" title={email}>
          {email ?? 'Profile'}
        </span>
        <span className="sidebar-plan-label">{planName} plan</span>
      </span>
    </NavLink>
  )
}

function MobileAccountChip({ email }: { email?: string }) {
  return (
    <NavLink
      aria-label={`Open profile for ${email ?? 'your account'}`}
      className="mobile-account-chip"
      title={email}
      to="/profile"
    >
      <span aria-hidden="true">
        {email ? getAvatarInitials(email) : <NavigationIcon name="profile" />}
      </span>
    </NavLink>
  )
}

function MainLayoutContent() {
  const signOut = useSignOut()
  const userQuery = useCurrentUser()
  const subscription = useDemoSubscriptionStore((state) => state.subscription)
  const planName = getExamplePlan(getCurrentPlanId(subscription)).name
  const location = useLocation()
  const { receivedCount } = useAlertStream()
  const [lastReadCount, setLastReadCount] = useState(0)
  const isAlertsPage = location.pathname === '/alerts'
  const unreadCount = isAlertsPage ? 0 : Math.max(0, receivedCount - lastReadCount)
  const markAlertsRead = () => setLastReadCount(receivedCount)

  return (
    <div className="app-shell">
      <aside className="app-sidebar">
        <RootineBrand />
        <NavigationMenu
          className="primary-nav"
          items={desktopItems}
          label="Main navigation"
          linkClassName="nav-link"
          alertCount={unreadCount}
          isAlertsPage={isAlertsPage}
          markAlertsRead={markAlertsRead}
        />
        <div className="sidebar-footer">
          <SidebarProfileChip
            email={userQuery.data?.email}
            isPlansPage={location.pathname === '/plans'}
            planName={planName}
          />
          <Button className="sidebar-logout" onClick={signOut} variant="secondary">
            Sign out
          </Button>
        </div>
      </aside>
      <header className="mobile-header">
        <RootineBrand />
        <MobileAccountChip email={userQuery.data?.email} />
      </header>
      <main className={`app-main${location.pathname === '/' ? ' app-main-map' : ''}`}>
        <Outlet />
      </main>
      <NavigationMenu
        className="mobile-bottom-nav"
        items={mobileItems}
        label="Mobile navigation"
        linkClassName="mobile-nav-link"
        alertCount={unreadCount}
        isAlertsPage={isAlertsPage}
        markAlertsRead={markAlertsRead}
      />
    </div>
  )
}

export function MainLayout() {
  return (
    <AlertStreamProvider>
      <MainLayoutContent />
    </AlertStreamProvider>
  )
}
