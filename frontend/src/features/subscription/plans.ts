export type PlanId = 'free' | 'plus' | 'pro'
export type BillingPeriod = 'monthly' | 'annual'
export type SubscriptionState = 'trial' | 'active' | 'cancelled' | 'expired' | 'failed'

export interface ExamplePlan {
  id: PlanId
  name: string
  monthlyPrice: number
  parcelLimit: number | null
  monthlyLeafCheckLimit: number | null
  features: string[]
}

const plansById: Record<PlanId, ExamplePlan> = {
  free: {
    id: 'free',
    name: 'Free',
    monthlyPrice: 0,
    parcelLimit: 6,
    monthlyLeafCheckLimit: 10,
    features: ['Weather risk'],
  },
  plus: {
    id: 'plus',
    name: 'Plus',
    monthlyPrice: 25,
    parcelLimit: 20,
    monthlyLeafCheckLimit: 200,
    features: ['Email alerts', 'Risk history'],
  },
  pro: {
    id: 'pro',
    name: 'Pro',
    monthlyPrice: 60,
    parcelLimit: null,
    monthlyLeafCheckLimit: null,
    features: ['History export'],
  },
}

export const EXAMPLE_PLANS: readonly ExamplePlan[] = Object.values(plansById)

export function getExamplePlan(planId: PlanId): ExamplePlan {
  return plansById[planId]
}

export function getAnnualPrice(plan: ExamplePlan): number {
  return plan.monthlyPrice * 12 * 0.75
}

export function formatRons(amount: number): string {
  return `${new Intl.NumberFormat('en-GB', { maximumFractionDigits: 2 }).format(amount)} RON`
}

export function getLimitLabel(limit: number | null, unit: string): string {
  return limit === null ? `Unlimited ${unit}` : `${limit} ${unit}`
}
