// @vitest-environment node
import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '../../auth/store/authStore'
import { server } from '../../../test/msw/server'
import { createDiagnosis } from './diagnosisApi'

afterEach(() => {
  useAuthStore.getState().clear()
  vi.unstubAllGlobals()
})

describe('diagnosis API', () => {
  it('sends the authenticated multipart request expected by the backend', async () => {
    vi.stubGlobal('window', { location: { href: 'http://localhost/' } })
    useAuthStore.getState().setToken('test-token')
    let authorization: string | null = null
    let contentType: string | null = null
    let parcelId: FormDataEntryValue | null = null
    let imageName = ''
    let imageType = ''
    let imageContent = ''

    server.use(
      http.post('*/api/diagnoses', async ({ request }) => {
        authorization = request.headers.get('Authorization')
        contentType = request.headers.get('Content-Type')
        const formData = await request.formData()
        parcelId = formData.get('parcelId')
        const image = formData.get('image')
        if (!(image instanceof File)) throw new Error('Expected an image file')
        imageName = image.name
        imageType = image.type
        imageContent = await image.text()
        return HttpResponse.json(
          {
            id: 'diagnosis-1',
            parcelId,
            status: 'confident',
            crop: 'potato',
            cropCheck: 'ok',
            topPredictions: [],
            supportLevel: 'lab_only',
            modelVersion: 'plant-v1',
            createdAt: '2026-11-02T17:00:00Z',
          },
          { status: 201 },
        )
      }),
    )

    const file = new File(['leaf image'], 'leaf.png', { type: 'image/png' })
    const diagnosis = await createDiagnosis(file, '3b241101-e2bb-4255-8caf-4136c566a962')

    expect(authorization).toBe('Bearer test-token')
    expect(contentType).toMatch(/^multipart\/form-data; boundary=/)
    expect(parcelId).toBe('3b241101-e2bb-4255-8caf-4136c566a962')
    expect(imageName).toBe('leaf.png')
    expect(imageType).toBe('image/png')
    expect(imageContent).toBe('leaf image')
    expect(diagnosis.status).toBe('confident')
  })
})
