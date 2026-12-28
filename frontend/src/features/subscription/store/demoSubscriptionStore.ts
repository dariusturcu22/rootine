import { create } from 'zustand'
import type { BillingPeriod, PlanId } from '../plans'

type PaidPlanId = Exclude<PlanId, 'free'>

export type DemoSubscription =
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

interface DemoSubscriptionStore {
  subscription: DemoSubscription
  reset: () => void
  setSubscription: (
    subscription: DemoSubscription | ((current: DemoSubscription) => DemoSubscription),
  ) => void
}

const initialSubscription: DemoSubscription = {
  nextBillingAt: null,
  period: 'none',
  planId: 'free',
  state: 'active',
}

export function getCurrentPlanId(subscription: DemoSubscription): PlanId {
  return subscription.state === 'expired' ? 'free' : subscription.planId
}

export const useDemoSubscriptionStore = create<DemoSubscriptionStore>((set) => ({
  subscription: initialSubscription,
  reset: () => set({ subscription: initialSubscription }),
  setSubscription: (subscription) =>
    set((current) => ({
      subscription:
        typeof subscription === 'function' ? subscription(current.subscription) : subscription,
    })),
}))
