import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Button, Modal, SegmentedSwitch } from '../../../components'
import { useParcels } from '../../maps/api/hooks'
import {
  EXAMPLE_PLANS,
  formatRons,
  getAnnualPrice,
  getExamplePlan,
  getLimitLabel,
  type BillingPeriod,
  type ExamplePlan,
  type PlanId,
  type SubscriptionState,
} from '../plans'
import './PlansPage.css'

type PaidPlanId = Exclude<PlanId, 'free'>

type DemoSubscription =
  | {
      nextBillingAt: null
      period: 'none'
      planId: 'free'
      state: 'active'
    }
  | {
      nextBillingAt: string
      period: BillingPeriod
      planId: PaidPlanId
      state: 'trial' | 'active' | 'cancelled' | 'expired'
    }
  | {
      failedPlanId: PlanId
      nextBillingAt: string | null
      period: BillingPeriod | 'none'
      planId: PlanId
      state: 'failed'
    }

const initialSubscription: DemoSubscription = {
  nextBillingAt: null,
  period: 'none',
  planId: 'free',
  state: 'active',
}

const HAS_USED_TRIAL_STORAGE_KEY = 'rootine-has-used-free-trial'

export function PlansPage() {
  const [billingPeriod, setBillingPeriod] = useState<BillingPeriod>('monthly')
  const [subscription, setSubscription] = useState(initialSubscription)
  const [hasUsedTrial, setHasUsedTrial] = useState(
    () => window.localStorage.getItem(HAS_USED_TRIAL_STORAGE_KEY) === 'true',
  )
  const [checkoutPlanId, setCheckoutPlanId] = useState<PlanId | null>(null)
  const [billingChangePlanId, setBillingChangePlanId] = useState<PlanId | null>(null)
  const [isCancelDialogOpen, setCancelDialogOpen] = useState(false)
  const [searchParams] = useSearchParams()
  const parcelsQuery = useParcels()
  const checkoutPlan = checkoutPlanId ? getExamplePlan(checkoutPlanId) : null
  const billingChangePlan = billingChangePlanId ? getExamplePlan(billingChangePlanId) : null
  const usagePlanId = subscription.state === 'expired' ? 'free' : subscription.planId
  const usagePlan = getExamplePlan(usagePlanId)

  function finishCheckout(success: boolean) {
    if (!checkoutPlan || checkoutPlan.id === 'free') return

    if (success) {
      if (hasUsedTrial) {
        setSubscription({
          nextBillingAt: getNextBillingDate(new Date().toISOString(), billingPeriod),
          planId: checkoutPlan.id,
          period: billingPeriod,
          state: 'active',
        })
      } else {
        window.localStorage.setItem(HAS_USED_TRIAL_STORAGE_KEY, 'true')
        setHasUsedTrial(true)
        setSubscription({
          nextBillingAt: getTrialEndDate(),
          planId: checkoutPlan.id,
          period: billingPeriod,
          state: 'trial',
        })
      }
    } else {
      setSubscription((current) => ({
        failedPlanId: checkoutPlan.id,
        nextBillingAt: current.nextBillingAt,
        period: current.period,
        planId: current.planId,
        state: 'failed',
      }))
    }
    setCheckoutPlanId(null)
  }

  function finishTrial() {
    setSubscription((current) => {
      if (current.state !== 'trial') return current
      return {
        ...current,
        nextBillingAt: getNextBillingDate(current.nextBillingAt, current.period),
        state: 'active',
      }
    })
  }

  function expirePlan() {
    setSubscription((current) =>
      (current.state === 'active' && current.planId !== 'free') || current.state === 'cancelled'
        ? { ...current, state: 'expired' }
        : current,
    )
  }

  function confirmCancellation() {
    setSubscription((current) => {
      if (current.state === 'trial') return { ...current, state: 'cancelled' }
      if (current.state === 'active' && current.planId !== 'free') {
        return { ...current, state: 'cancelled' }
      }
      return current
    })
    setCancelDialogOpen(false)
  }

  function confirmBillingChange() {
    if (!billingChangePlan) return

    setSubscription((current) => {
      if (current.state === 'trial' && current.planId === billingChangePlan.id) {
        return { ...current, period: billingPeriod }
      }
      if (
        current.state === 'active' &&
        current.planId !== 'free' &&
        current.planId === billingChangePlan.id
      ) {
        return { ...current, period: billingPeriod }
      }
      return current
    })
    setBillingChangePlanId(null)
  }

  return (
    <section className="plans-page">
      <header className="page-heading plans-heading">
        <div>
          <h1>Grow with your farm</h1>
          <ParcelUsage
            count={parcelsQuery.data?.length}
            isError={parcelsQuery.isError}
            isPending={parcelsQuery.isPending}
            onRetry={() => void parcelsQuery.refetch()}
            plan={usagePlan}
          />
        </div>
      </header>
      <BillingOptions period={billingPeriod} onChange={setBillingPeriod} />
      <PlanCatalog
        billingPeriod={billingPeriod}
        onChangePeriod={() => setBillingChangePlanId(subscription.planId)}
        onChoose={setCheckoutPlanId}
        subscription={subscription}
      />
      <SubscriptionStateSummary
        onCancel={() => setCancelDialogOpen(true)}
        subscription={subscription}
        onExpire={expirePlan}
        onTrialEnd={finishTrial}
      />
      <LimitPromptPreview limit={searchParams.get('limit')} />
      <PrototypeNotice hasUsedTrial={hasUsedTrial} />
      <p className="plans-preview-help">
        <Link to="/plans?limit=parcels">Preview a parcel-limit upgrade prompt</Link>
      </p>
      <PaymentDialog
        onClose={() => setCheckoutPlanId(null)}
        onPaymentResult={finishCheckout}
        hasUsedTrial={hasUsedTrial}
        period={billingPeriod}
        plan={checkoutPlan}
      />
      <BillingChangeDialog
        onClose={() => setBillingChangePlanId(null)}
        onConfirm={confirmBillingChange}
        period={billingPeriod}
        plan={billingChangePlan}
        nextBillingAt={subscription.nextBillingAt}
      />
      <CancelSubscriptionDialog
        onClose={() => setCancelDialogOpen(false)}
        onConfirm={confirmCancellation}
        open={isCancelDialogOpen}
        plan={subscription.planId === 'free' ? null : getExamplePlan(subscription.planId)}
        nextBillingAt={subscription.nextBillingAt}
      />
    </section>
  )
}

function ParcelUsage({
  count,
  isError,
  isPending,
  onRetry,
  plan,
}: {
  count?: number
  isError: boolean
  isPending: boolean
  onRetry: () => void
  plan: ExamplePlan
}) {
  if (isPending) return <p className="plans-usage">Loading parcel usage...</p>
  if (isError || count === undefined) {
    return (
      <div className="plans-usage-error" role="alert">
        <p>Your parcel usage is unavailable right now.</p>
        <Button onClick={onRetry} variant="secondary">
          Try again
        </Button>
      </div>
    )
  }

  const usageLabel =
    plan.parcelLimit === null
      ? `You use ${count} parcels on ${plan.name}.`
      : `You use ${count} of ${plan.parcelLimit} parcels on ${plan.name}.`

  return <p className="plans-usage">{usageLabel}</p>
}

function getTrialEndDate(): string {
  const trialEndDate = new Date()
  trialEndDate.setDate(trialEndDate.getDate() + 30)
  return trialEndDate.toISOString()
}

function getNextBillingDate(periodStartDate: string, period: BillingPeriod): string {
  const nextBillingDate = new Date(periodStartDate)
  const originalDay = nextBillingDate.getDate()
  const monthsToAdd = period === 'annual' ? 12 : 1

  nextBillingDate.setDate(1)
  nextBillingDate.setMonth(nextBillingDate.getMonth() + monthsToAdd)
  const lastDayOfMonth = new Date(
    nextBillingDate.getFullYear(),
    nextBillingDate.getMonth() + 1,
    0,
  ).getDate()
  nextBillingDate.setDate(Math.min(originalDay, lastDayOfMonth))

  return nextBillingDate.toISOString()
}

function formatBillingDate(date: string): string {
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(new Date(date))
}

function PrototypeNotice({ hasUsedTrial }: { hasUsedTrial: boolean }) {
  return (
    <section aria-labelledby="plans-prototype-notice-title" className="plans-prototype-notice">
      <div>
        <h2 id="plans-prototype-notice-title">Plan preview: payments are always simulated</h2>
        <p>
          {hasUsedTrial
            ? 'Your free trial has already been used in this browser. New demo subscriptions start immediately.'
            : 'The free trial is simulated and remembered only in this browser.'}
        </p>
      </div>
      <div className="plans-prototype-notice-grid">
        <section aria-labelledby="plans-prototype-simulated-title">
          <h3 id="plans-prototype-simulated-title">Simulated on this page</h3>
          <ul>
            <li>Checkout, trial conversion, cancellation, payment failure, and expiry.</li>
            <li>Example plan prices, limits, and billing dates; no real payment is processed.</li>
          </ul>
        </section>
        <section aria-labelledby="plans-prototype-backend-title">
          <h3 id="plans-prototype-backend-title">Backend work still needed</h3>
          <ul>
            <li>Expose subscription APIs and the agreed plan catalog, prices, and limits.</li>
            <li>Store subscriptions per account; enforce trial eligibility and plan limits.</li>
          </ul>
        </section>
      </div>
    </section>
  )
}

function SubscriptionStateSummary({
  subscription,
  onCancel,
  onExpire,
  onTrialEnd,
}: {
  subscription: DemoSubscription
  onCancel: () => void
  onExpire: () => void
  onTrialEnd: () => void
}) {
  const failedPlan =
    subscription.state === 'failed' ? getExamplePlan(subscription.failedPlanId) : undefined

  if (subscription.state === 'active' && subscription.planId === 'free') return null

  return (
    <section
      aria-label="Demo subscription"
      className={`plans-subscription plans-subscription-${subscription.state}`}
    >
      <div className="plans-subscription-copy">
        <h2 className="plans-subscription-heading">Your subscription</h2>
        <div className="plans-subscription-title">
          <StateBadge state={subscription.state} />
          <SubscriptionMessage failedPlan={failedPlan} subscription={subscription} />
        </div>
      </div>
      {subscription.state === 'trial' && (
        <>
          <Button onClick={onCancel} variant="secondary">
            Cancel subscription
          </Button>
          <Button onClick={onTrialEnd} variant="secondary">
            Simulate trial end
          </Button>
        </>
      )}
      {subscription.state === 'active' && (
        <>
          <Button onClick={onCancel} variant="secondary">
            Cancel subscription
          </Button>
          <Button onClick={onExpire} variant="secondary">
            Simulate expiry
          </Button>
        </>
      )}
      {subscription.state === 'cancelled' && (
        <Button onClick={onExpire} variant="secondary">
          Simulate period end
        </Button>
      )}
    </section>
  )
}

function StateBadge({ state }: { state: SubscriptionState }) {
  const labels: Record<SubscriptionState, string> = {
    trial: 'Free month',
    active: 'Active',
    cancelled: 'Cancelled',
    expired: 'Expired',
    failed: 'Payment failed',
  }

  return (
    <span className={`plans-state plans-state-${state}`}>
      {state === 'trial' && (
        <svg aria-hidden="true" className="plans-state-icon" fill="none" viewBox="0 0 24 24">
          <rect height="17" rx="2.5" width="18" x="3" y="4.5" />
          <path d="M8 2.5v4M16 2.5v4M3 9.5h18" />
        </svg>
      )}
      {labels[state]}
    </span>
  )
}

function SubscriptionMessage({
  failedPlan,
  subscription,
}: {
  failedPlan?: ExamplePlan
  subscription: DemoSubscription
}) {
  const plan = getExamplePlan(subscription.planId)

  if (subscription.state === 'failed') {
    const retainedBilling =
      subscription.period === 'none'
        ? ''
        : ` It remains billed ${subscription.period === 'annual' ? 'yearly' : 'monthly'}${
            subscription.nextBillingAt
              ? `, with the next billing date on ${formatBillingDate(subscription.nextBillingAt)}`
              : ''
          }.`

    return (
      <p className="plans-state-message plans-state-message-error" role="alert">
        The simulated payment for {failedPlan?.name ?? 'the selected plan'} failed. Your {plan.name}{' '}
        plan has not changed.{retainedBilling}
      </p>
    )
  }
  if (subscription.state === 'expired') {
    return (
      <p className="plans-state-message plans-state-message-error" role="status">
        Your example {plan.name} plan has expired. Choose a plan to start again.
      </p>
    )
  }
  if (subscription.state === 'cancelled') {
    return (
      <p className="plans-state-message">
        Your {plan.name} plan won't renew. You can keep using it until{' '}
        {formatBillingDate(subscription.nextBillingAt)}.
      </p>
    )
  }
  if (subscription.state === 'trial') {
    return (
      <p className="plans-state-message">
        You won't be charged until {formatBillingDate(subscription.nextBillingAt)}. After that,{' '}
        {formatRecurringPrice(plan, subscription.period)}.
      </p>
    )
  }
  if (subscription.period === 'none' || subscription.nextBillingAt === null) return null

  return (
    <p className="plans-state-message">
      Billed {subscription.period === 'annual' ? 'yearly' : 'monthly'}. Next billing date:{' '}
      {formatBillingDate(subscription.nextBillingAt)}.
    </p>
  )
}

function formatRecurringPrice(plan: ExamplePlan, period: BillingPeriod): string {
  return period === 'annual'
    ? `${formatRons(getAnnualPrice(plan))} per year`
    : `${formatRons(plan.monthlyPrice)} per month`
}

function BillingOptions({
  period,
  onChange,
}: {
  period: BillingPeriod
  onChange: (period: BillingPeriod) => void
}) {
  return (
    <div className={`plans-billing${period === 'annual' ? ' plans-billing-annual' : ''}`}>
      <SegmentedSwitch
        label="Billing period"
        onChange={(value) => {
          if (value === 'monthly' || value === 'annual') onChange(value)
        }}
        options={[
          { label: 'Monthly', value: 'monthly' },
          { label: 'Yearly, 25% off', value: 'annual' },
        ]}
        value={period}
      />
    </div>
  )
}

function PlanCatalog({
  billingPeriod,
  onChangePeriod,
  onChoose,
  subscription,
}: {
  billingPeriod: BillingPeriod
  onChangePeriod: () => void
  onChoose: (planId: PlanId) => void
  subscription: DemoSubscription
}) {
  const [expandedPlanId, setExpandedPlanId] = useState<PlanId | null>('plus')
  const canChangePeriod =
    subscription.state === 'trial' ||
    (subscription.state === 'active' && subscription.planId !== 'free')

  function togglePlanDetails(planId: PlanId) {
    const isClosingPlan = expandedPlanId === planId
    setExpandedPlanId(isClosingPlan ? null : planId)
    if (!isClosingPlan) scrollPlanIntoView(planId)
  }

  return (
    <section aria-label="Example plans" className="plans-grid" id="plan-options">
      {EXAMPLE_PLANS.map((plan) => (
        <PlanCard
          billingPeriod={billingPeriod}
          canChangePeriod={canChangePeriod}
          currentPeriod={subscription.period}
          isCurrent={plan.id === subscription.planId && subscription.state !== 'expired'}
          key={plan.id}
          onChangePeriod={onChangePeriod}
          onChoose={onChoose}
          isExpanded={expandedPlanId === plan.id}
          onToggleExpand={() => togglePlanDetails(plan.id)}
          plan={plan}
        />
      ))}
    </section>
  )
}

function scrollPlanIntoView(planId: PlanId) {
  if (typeof window.matchMedia !== 'function' || !window.matchMedia('(max-width: 767px)').matches) {
    return
  }

  const planCard = document.getElementById(`plan-card-${planId}`)
  if (!planCard || typeof planCard.scrollIntoView !== 'function') return

  const behavior = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ? 'instant'
    : 'smooth'
  window.requestAnimationFrame(() => {
    planCard.scrollIntoView({ behavior, block: 'center' })
  })
}

function PlanCard({
  billingPeriod,
  canChangePeriod,
  currentPeriod,
  isCurrent,
  isExpanded,
  onChangePeriod,
  onChoose,
  onToggleExpand,
  plan,
}: {
  billingPeriod: BillingPeriod
  canChangePeriod: boolean
  currentPeriod: BillingPeriod | 'none'
  isCurrent: boolean
  isExpanded: boolean
  onChangePeriod: () => void
  onChoose: (planId: PlanId) => void
  onToggleExpand: () => void
  plan: ExamplePlan
}) {
  const isAnnual = billingPeriod === 'annual' && plan.id !== 'free'
  const price = isAnnual ? getAnnualPrice(plan) : plan.monthlyPrice
  const interval = isAnnual ? 'year' : 'month'
  const isFeatured = plan.id === 'plus'
  const isChangingPeriod =
    isCurrent && canChangePeriod && currentPeriod !== 'none' && currentPeriod !== billingPeriod

  function handlePlanAction() {
    if (isChangingPeriod) {
      onChangePeriod()
    } else {
      onChoose(plan.id)
    }
  }

  return (
    <article
      className={`plans-card plans-card-${plan.id}${isFeatured ? ' plans-card-featured' : ''}${
        isCurrent ? ' plans-card-current' : ''
      }${isExpanded ? ' plans-card-expanded' : ''}`}
      id={`plan-card-${plan.id}`}
    >
      <button
        aria-controls={`plan-details-${plan.id}`}
        aria-label={`${isExpanded ? 'Hide' : 'Show'} ${plan.name} details`}
        aria-expanded={isExpanded}
        className="plans-mobile-summary"
        onClick={onToggleExpand}
        type="button"
      >
        <span className="plans-mobile-summary-copy">
          <strong>{plan.name}</strong>
          <span className={isCurrent ? 'plans-mobile-current' : ''}>
            {getMobileSummaryLabel(plan, isCurrent)}
          </span>
        </span>
        <strong className="plans-mobile-price">{formatRons(price)}</strong>
        <span aria-hidden="true" className="plans-mobile-chevron" />
      </button>
      <div className="plans-card-content" id={`plan-details-${plan.id}`}>
        <h2>{plan.name}</h2>
        <div className="plans-price">
          <strong>{formatRons(price)}</strong>
          <span>/ {interval}</span>
        </div>
        {isAnnual && (
          <p className="plans-price-equivalent">
            {formatRons(price / 12)} per month, billed yearly
          </p>
        )}
        <PlanFeatures plan={plan} />
        <Button
          aria-current={isCurrent ? 'true' : undefined}
          disabled={plan.id === 'free' || (isCurrent && !isChangingPeriod)}
          onClick={handlePlanAction}
          variant={isFeatured ? 'primary' : 'secondary'}
        >
          {getPlanActionLabel(plan, isCurrent, isChangingPeriod, billingPeriod)}
        </Button>
      </div>
    </article>
  )
}

function getPlanActionLabel(
  plan: ExamplePlan,
  isCurrent: boolean,
  isChangingPeriod: boolean,
  period: BillingPeriod,
): string {
  if (plan.id === 'free') return isCurrent ? 'Your plan now' : 'Free plan'
  if (isChangingPeriod) return `Switch to ${period === 'annual' ? 'yearly' : 'monthly'} billing`
  if (isCurrent) return 'Your plan now'
  return `Choose ${plan.name}`
}

function getMobileSummaryLabel(plan: ExamplePlan, isCurrent: boolean): string {
  if (isCurrent) return 'Your plan now'
  return plan.id === 'free' ? 'Free plan' : getLimitLabel(plan.parcelLimit, 'parcels')
}

function PlanFeatures({ plan }: { plan: ExamplePlan }) {
  return (
    <ul className="plans-features">
      <li>{getLimitLabel(plan.parcelLimit, 'parcels')}</li>
      <li>{getLimitLabel(plan.monthlyLeafCheckLimit, 'leaf checks a month')}</li>
      {plan.features.map((feature) => (
        <li key={feature}>{feature}</li>
      ))}
    </ul>
  )
}

function LimitPromptPreview({ limit }: { limit: string | null }) {
  if (limit !== 'parcels') return null

  return (
    <aside className="plans-limit-prompt" role="alert">
      <div>
        <strong>Parcel limit reached</strong>
        <p>Upgrade your plan to add more parcels.</p>
      </div>
    </aside>
  )
}

function PaymentDialog({
  hasUsedTrial,
  onClose,
  onPaymentResult,
  period,
  plan,
}: {
  hasUsedTrial: boolean
  onClose: () => void
  onPaymentResult: (success: boolean) => void
  period: BillingPeriod
  plan: ExamplePlan | null
}) {
  if (!plan || plan.id === 'free') return null

  const price = period === 'annual' ? getAnnualPrice(plan) : plan.monthlyPrice
  const interval = period === 'annual' ? 'year' : 'month'

  return (
    <Modal
      className="plans-payment-dialog"
      onClose={onClose}
      open
      title={hasUsedTrial ? `Subscribe to ${plan.name}` : plan.name}
    >
      <div className="plans-payment">
        <div className="plans-payment-intro">
          <span className="plans-payment-kicker">
            {hasUsedTrial ? 'Subscription preview' : 'Your first month'}
          </span>
          <p className="plans-payment-summary">
            <strong>{hasUsedTrial ? 'Free trial already used' : 'Free for 30 days'}</strong>
            <span>
              {hasUsedTrial
                ? `Your subscription starts today at ${formatRons(price)} a ${interval}.`
                : `Then ${formatRons(price)} a ${interval}. Cancel any time.`}
            </span>
          </p>
        </div>
        <p className="plans-payment-notice" role="note">
          <span aria-hidden="true" className="plans-payment-notice-icon">
            i
          </span>
          <span>
            <strong>Simulation only</strong>
            <span>No money moves. This is a preview.</span>
          </span>
        </p>
        <div aria-label="Test card ending in 4242" className="plans-payment-test-card">
          <span className="plans-payment-test-card-copy">
            <span className="plans-payment-test-card-label">Demo payment method</span>
            <strong>Test card •••• 4242</strong>
          </span>
          <span aria-hidden="true" className="plans-payment-check">
            ✓
          </span>
        </div>
        <div className="plans-payment-total">
          <strong>Due today</strong>
          <strong className="plans-payment-total-amount">
            {formatRons(hasUsedTrial ? price : 0)}
          </strong>
        </div>
        <Button onClick={() => onPaymentResult(true)}>
          {hasUsedTrial ? 'Subscribe now' : 'Start free month'}
        </Button>
        <Button onClick={() => onPaymentResult(false)} variant="secondary">
          Preview failed payment
        </Button>
      </div>
    </Modal>
  )
}

function BillingChangeDialog({
  nextBillingAt,
  onClose,
  onConfirm,
  period,
  plan,
}: {
  nextBillingAt: string | null
  onClose: () => void
  onConfirm: () => void
  period: BillingPeriod
  plan: ExamplePlan | null
}) {
  if (!plan || plan.id === 'free' || !nextBillingAt) return null

  const periodLabel = period === 'annual' ? 'yearly' : 'monthly'

  return (
    <Modal
      className="plans-billing-change-dialog"
      onClose={onClose}
      open
      title="Change billing period"
    >
      <div className="plans-billing-change">
        <p>
          Switch {plan.name} to {periodLabel} billing at {formatRecurringPrice(plan, period)}?
        </p>
        <p>
          This is a prototype change only. The example next billing date remains{' '}
          {formatBillingDate(nextBillingAt)}; no payment or backend update occurs.
        </p>
        <Button onClick={onConfirm}>Confirm {periodLabel} billing</Button>
        <Button onClick={onClose} variant="secondary">
          Cancel
        </Button>
      </div>
    </Modal>
  )
}

function CancelSubscriptionDialog({
  nextBillingAt,
  onClose,
  onConfirm,
  open,
  plan,
}: {
  nextBillingAt: string | null
  onClose: () => void
  onConfirm: () => void
  open: boolean
  plan: ExamplePlan | null
}) {
  if (!open || !plan || plan.id === 'free' || !nextBillingAt) return null

  return (
    <Modal className="plans-cancel-dialog" onClose={onClose} open title="Cancel subscription">
      <div className="plans-cancel-confirmation">
        <p>Cancel your {plan.name} subscription?</p>
        <p>
          You can keep using {plan.name} until {formatBillingDate(nextBillingAt)}. It won&apos;t
          renew after that.
        </p>
        <Button onClick={onConfirm} variant="danger">
          Confirm cancellation
        </Button>
        <Button onClick={onClose} variant="secondary">
          Keep subscription
        </Button>
      </div>
    </Modal>
  )
}
