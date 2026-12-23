import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '../features/auth/store/authStore'
import { server } from '../test/msw/server'
import {
  ApiError,
  apiFetch,
  createParcel,
  getParcels,
  login,
  openAlertStream,
  requestPasswordReset,
  confirmPasswordReset,
  register,
  SESSION_EXPIRED_EVENT,
} from './apiClient'

afterEach(() => useAuthStore.getState().clear())

describe('apiFetch authorization', () => {
  it('adds the JWT and parses the JSON response', async () => {
    let authorization: string | null = null
    server.use(
      http.get('*/api/ping', ({ request }) => {
        authorization = request.headers.get('Authorization')
        return HttpResponse.json({ ok: true })
      }),
    )
    useAuthStore.getState().setToken('abc123')

    const body = await apiFetch<{ ok: boolean }>('/ping')

    expect(body).toEqual({ ok: true })
    expect(authorization).toBe('Bearer abc123')
  })

  it('sends no Authorization header when logged out', async () => {
    let authorization: string | null = 'unset'
    server.use(
      http.get('*/api/ping', ({ request }) => {
        authorization = request.headers.get('Authorization')
        return HttpResponse.json({})
      }),
    )

    await apiFetch('/ping')

    expect(authorization).toBeNull()
  })

  it('registers without sending an existing token and uses the contract request body', async () => {
    let authorization: string | null = 'unset'
    let requestBody: unknown
    server.use(
      http.post('*/api/auth/register', async ({ request }) => {
        authorization = request.headers.get('Authorization')
        requestBody = await request.json()
        return HttpResponse.json(
          { id: '7c9e6679-7425-40de-944b-e07fc1f90ae7', email: 'farmer@example.com' },
          { status: 201 },
        )
      }),
    )
    useAuthStore.getState().setToken('existing-token')

    const user = await register({ email: 'farmer@example.com', password: 'strong-password' })

    expect(user.email).toBe('farmer@example.com')
    expect(requestBody).toEqual({ email: 'farmer@example.com', password: 'strong-password' })
    expect(authorization).toBeNull()
  })
})

describe('apiFetch errors', () => {
  it('throws ApiError with the status for non-2xx responses', async () => {
    server.use(http.get('*/api/ping', () => new HttpResponse(null, { status: 401 })))
    useAuthStore.getState().setToken('expired-token')
    const dispatchEvent = vi.spyOn(window, 'dispatchEvent')

    await expect(apiFetch('/ping')).rejects.toMatchObject({ name: 'ApiError', status: 401 })
    await expect(apiFetch('/ping')).rejects.toBeInstanceOf(ApiError)
    expect(useAuthStore.getState().token).toBeNull()
    expect(dispatchEvent).toHaveBeenCalledWith(
      expect.objectContaining({ type: SESSION_EXPIRED_EVENT }),
    )
  })
})

describe('API authentication', () => {
  it('requests a password reset with the contract body and no auth token', async () => {
    let authorization: string | null = 'unset'
    let requestBody: unknown
    server.use(
      http.post('*/api/auth/password-reset/request', async ({ request }) => {
        authorization = request.headers.get('Authorization')
        requestBody = await request.json()
        return new HttpResponse(null, { status: 202 })
      }),
    )
    useAuthStore.getState().setToken('existing-token')

    await expect(requestPasswordReset('farmer@example.com')).resolves.toBeUndefined()

    expect(requestBody).toEqual({ email: 'farmer@example.com' })
    expect(authorization).toBeNull()
  })

  it('confirms a password reset with the contract body and no auth token', async () => {
    let authorization: string | null = 'unset'
    let requestBody: unknown
    server.use(
      http.post('*/api/auth/password-reset/confirm', async ({ request }) => {
        authorization = request.headers.get('Authorization')
        requestBody = await request.json()
        return new HttpResponse(null, { status: 204 })
      }),
    )
    useAuthStore.getState().setToken('existing-token')

    await confirmPasswordReset('single-use-token', 'new-password-123')

    expect(requestBody).toEqual({ token: 'single-use-token', newPassword: 'new-password-123' })
    expect(authorization).toBeNull()
  })

  it('uses the exact detail from a Problem Details response', async () => {
    const detail = 'Parcel name must be unique.'
    server.use(
      http.post('*/api/parcels', () =>
        HttpResponse.json(
          { type: 'about:blank', title: 'Unprocessable Entity', status: 422, detail },
          { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
        ),
      ),
    )

    await expect(
      apiFetch('/parcels', { method: 'POST', body: JSON.stringify({}) }),
    ).rejects.toMatchObject({
      name: 'ApiError',
      status: 422,
      message: detail,
    })
  })

  it('falls back to the status message for a non-JSON error response', async () => {
    server.use(
      http.get('*/api/ping', () => new HttpResponse('Service unavailable', { status: 503 })),
    )

    await expect(apiFetch('/ping')).rejects.toMatchObject({
      name: 'ApiError',
      status: 503,
      message: 'Request failed with status 503',
    })
  })

  it('clears the token and raises the session-expired event for a 401 alert stream response', async () => {
    server.use(http.get('*/api/alerts/stream', () => new HttpResponse(null, { status: 401 })))
    useAuthStore.getState().setToken('expired-token')
    const dispatchEvent = vi.spyOn(window, 'dispatchEvent')

    await expect(openAlertStream()).rejects.toMatchObject({ name: 'ApiError', status: 401 })

    expect(useAuthStore.getState().token).toBeNull()
    expect(dispatchEvent).toHaveBeenCalledWith(
      expect.objectContaining({ type: SESSION_EXPIRED_EVENT }),
    )
  })

  it('uses the Problem Details message for an alert stream error', async () => {
    const detail = 'Alert stream is temporarily unavailable.'
    server.use(
      http.get('*/api/alerts/stream', () =>
        HttpResponse.json(
          { type: 'about:blank', title: 'Service Unavailable', status: 503, detail },
          { status: 503, headers: { 'Content-Type': 'application/problem+json' } },
        ),
      ),
    )

    await expect(openAlertStream()).rejects.toMatchObject({
      name: 'ApiError',
      status: 503,
      message: detail,
    })
  })

  it('does not expire an existing session for invalid login credentials', async () => {
    server.use(http.post('*/api/auth/login', () => new HttpResponse(null, { status: 401 })))
    useAuthStore.getState().setToken('current-token')
    const dispatchEvent = vi.spyOn(window, 'dispatchEvent')

    await expect(
      login({ email: 'farmer@example.com', password: 'wrong-password' }),
    ).rejects.toMatchObject({
      status: 401,
    })

    expect(useAuthStore.getState().token).toBe('current-token')
    expect(dispatchEvent).not.toHaveBeenCalledWith(
      expect.objectContaining({ type: SESSION_EXPIRED_EVENT }),
    )
  })
})

describe('Parcel API', () => {
  it('fetches parcels in the backend contract shape from the MSW handler', async () => {
    const parcels = await getParcels()

    expect(parcels.length).toBeGreaterThan(0)
    expect(parcels[0]).toMatchObject({
      id: expect.stringMatching(
        /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
      ),
      name: expect.any(String),
      crop: expect.any(String),
      geometry: {
        type: 'Polygon',
        coordinates: expect.arrayContaining([
          expect.arrayContaining([
            expect.arrayContaining([expect.any(Number), expect.any(Number)]),
          ]),
        ]),
      },
      createdAt: expect.stringMatching(/Z$/),
    })
  })

  it('creates a parcel through the MSW handler', async () => {
    const parcel = await createParcel({
      name: 'Test field',
      crop: 'potato',
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [23.7, 46.7],
            [23.71, 46.7],
            [23.71, 46.71],
            [23.7, 46.71],
            [23.7, 46.7],
          ],
        ],
      },
    })

    expect(parcel).toMatchObject({
      id: expect.any(String),
      name: 'Test field',
      crop: 'potato',
      createdAt: expect.stringMatching(/Z$/),
    })
    expect(parcel.geometry.coordinates[0][0]).toEqual([23.7, 46.7])
  })
})
