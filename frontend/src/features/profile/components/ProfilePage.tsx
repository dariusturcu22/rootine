import { Link } from 'react-router'
import { Button, Toggle } from '../../../components'
import { useSignOut } from '../../auth/hooks'
import { useParcels } from '../../maps/api/hooks'
import { useCurrentUser, useDiagnoses } from '../api/hooks'
import './ProfilePage.css'

function getAvatarInitials(email: string): string {
  const localPart = email.split('@')[0] ?? ''
  const nameParts = localPart.split(/[._-]+/).filter(Boolean)
  const initials = nameParts
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')

  return initials || 'U'
}

function ProfileCover() {
  return (
    <div aria-hidden="true" className="profile-cover">
      <svg
        className="profile-cover-art"
        preserveAspectRatio="xMidYMid slice"
        viewBox="0 0 1000 220"
      >
        <path
          className="profile-cover-leaf"
          d="M-22 205C25 110 120 54 240 61C205 146 110 220-22 205Z"
        />
        <path className="profile-cover-vein" d="M-22 205C80 170 163 107 240 61" />
        <path
          className="profile-cover-leaf"
          d="M820 207C839 72 899 -4 1004 8C1020 104 970 192 820 207Z"
        />
        <path className="profile-cover-vein" d="M820 207C889 148 952 68 1004 8" />
      </svg>
    </div>
  )
}

export function ProfilePage() {
  const userQuery = useCurrentUser()
  const parcelsQuery = useParcels()
  const diagnosesQuery = useDiagnoses()
  const signOut = useSignOut()

  const hasError = userQuery.isError || parcelsQuery.isError || diagnosesQuery.isError
  const isPending = userQuery.isPending || parcelsQuery.isPending || diagnosesQuery.isPending

  if (hasError) {
    return (
      <section className="profile-page">
        <ProfileCover />
        <div className="profile-message profile-message-error" role="alert">
          <p>We could not load your profile right now. Please try again.</p>
          <Button
            onClick={() => {
              void userQuery.refetch()
              void parcelsQuery.refetch()
              void diagnosesQuery.refetch()
            }}
            variant="secondary"
          >
            Try again
          </Button>
        </div>
      </section>
    )
  }

  if (isPending || !userQuery.data || !parcelsQuery.data || !diagnosesQuery.data) {
    return (
      <section className="profile-page">
        <ProfileCover />
        <p className="profile-message" role="status">
          Loading your profile...
        </p>
      </section>
    )
  }

  const { email } = userQuery.data
  const parcels = parcelsQuery.data
  const diagnoses = diagnosesQuery.data

  return (
    <section className="profile-page">
      <ProfileCover />
      <div aria-hidden="true" className="profile-avatar">
        {getAvatarInitials(email)}
      </div>
      <header className="profile-identity">
        <h1>{email}</h1>
        <p>Account profile</p>
      </header>

      <section aria-label="Quick stats" className="profile-stats">
        <div className="profile-stat">
          <strong>{parcels.length}</strong>
          <span>Parcels</span>
        </div>
        <div className="profile-stat">
          <strong>{diagnoses.length}</strong>
          <span>Leaf checks</span>
        </div>
      </section>

      <dl className="profile-details">
        <div>
          <dt>Name and email</dt>
          <dd>Name editing unavailable · {email}</dd>
        </div>
      </dl>

      <UnavailableSettings />

      {parcels.length === 0 && diagnoses.length === 0 && (
        <p className="profile-empty">
          Your account is ready. <Link to="/">Add your first field</Link> to get started.
        </p>
      )}

      <button className="profile-sign-out" onClick={signOut} type="button">
        <span className="profile-sign-out-copy">
          <strong>Sign out</strong>
          <span>On this device</span>
        </span>
        <span aria-hidden="true" className="profile-row-arrow" />
      </button>

      <div className="profile-delete-account">
        <button aria-describedby="profile-delete-unavailable" disabled type="button">
          Delete account
        </button>
        <p id="profile-delete-unavailable">Account deletion is not available yet.</p>
      </div>
    </section>
  )
}

function UnavailableSettings() {
  return (
    <section aria-label="Account settings" className="profile-settings">
      <button
        aria-describedby="profile-password-unavailable"
        className="profile-setting-row"
        disabled
        type="button"
      >
        <span className="profile-setting-copy">
          <strong>Password</strong>
          <span id="profile-password-unavailable">Password changes are not available yet.</span>
        </span>
        <span aria-hidden="true" className="profile-row-arrow" />
      </button>

      <div className="profile-setting-row">
        <span className="profile-setting-copy">
          <strong>Plan</strong>
          <span id="profile-plan-unavailable">Plan details are not available yet.</span>
        </span>
        <Button aria-describedby="profile-plan-unavailable" className="profile-upgrade" disabled>
          Upgrade
        </Button>
      </div>

      <div className="profile-setting-row">
        <span className="profile-setting-copy">
          <strong>Email alerts</strong>
          <span>Email alert preferences are not available yet.</span>
        </span>
        <Toggle checked={false} disabled label="Not available yet" onChange={() => undefined} />
      </div>
    </section>
  )
}
