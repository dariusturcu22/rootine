import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { featureGroup, polygon, type DrawEvents } from 'leaflet'
import { http, HttpResponse } from 'msw'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import type { Parcel, ParcelInput } from '../../../lib/apiClient'
import { server } from '../../../test/msw/server'
import { useParcelEditing } from './useParcelEditing'

const parcel: Parcel = {
  id: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
  name: 'South field',
  crop: 'tomato',
  createdAt: '2026-11-02T06:00:00Z',
  geometry: {
    type: 'Polygon',
    coordinates: [
      [
        [24, 46],
        [24.1, 46],
        [24.1, 46.1],
        [24, 46.1],
        [24, 46],
      ],
    ],
  },
}

function renderEditor(initialParcels: Parcel[] = [parcel]) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  queryClient.setQueryData(['parcels'], initialParcels)
  const onInteractionStart = vi.fn()
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  )
  return {
    ...renderHook(() => useParcelEditing(initialParcels, onInteractionStart), { wrapper }),
    onInteractionStart,
    queryClient,
  }
}

function editedEvent(...editedLayers: ReturnType<typeof polygon>[]): DrawEvents.Edited {
  const layers = featureGroup(editedLayers)
  return {
    type: 'draw:edited',
    layers,
    layer: layers,
    target: layers,
    sourceTarget: layers,
    propagatedFrom: layers,
    popup: null,
  }
}

describe('useParcelEditing', () => {
  it('saves a valid edit with the existing parcel details', async () => {
    let saved: ParcelInput | undefined
    server.use(
      http.put<{ id: string }, ParcelInput>('*/api/parcels/:id', async ({ request }) => {
        saved = await request.json()
        return HttpResponse.json({ ...parcel, ...saved })
      }),
    )
    const { result, onInteractionStart, queryClient } = renderEditor()
    const layer = polygon([
      [46, 24],
      [46, 24.2],
      [46.1, 24.2],
      [46.1, 24],
    ])

    act(() => {
      result.current.registerParcelLayer(parcel.id, layer)
      result.current.startInteraction()
      result.current.handleParcelsEdited(editedEvent(layer))
    })

    expect(onInteractionStart).toHaveBeenCalledOnce()
    expect(result.current.interactionActive).toBe(true)
    await waitFor(() => expect(saved).toBeDefined())
    expect(saved).toEqual({
      name: parcel.name,
      crop: parcel.crop,
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [24, 46],
            [24.2, 46],
            [24.2, 46.1],
            [24, 46.1],
            [24, 46],
          ],
        ],
      },
    })
    expect(queryClient.getQueryData<Parcel[]>(['parcels'])?.[0]?.geometry).toEqual(saved?.geometry)
  })

  it('restores invalid geometry without sending an update', () => {
    const update = vi.fn()
    server.use(
      http.put('*/api/parcels/:id', () => {
        update()
        return HttpResponse.json(parcel)
      }),
    )
    const { result } = renderEditor()
    const layer = polygon([
      [46, 24],
      [46.1, 24.1],
      [46, 24.1],
      [46.1, 24],
    ])

    act(() => {
      result.current.registerParcelLayer(parcel.id, layer)
      result.current.startInteraction()
      result.current.handleParcelsEdited(editedEvent(layer))
    })

    expect(result.current.drawError).toBe('The parcel geometry must be a valid polygon.')
    expect(layer.getLatLngs()).toEqual([
      [
        expect.objectContaining({ lat: 46, lng: 24 }),
        expect.objectContaining({ lat: 46, lng: 24.1 }),
        expect.objectContaining({ lat: 46.1, lng: 24.1 }),
        expect.objectContaining({ lat: 46.1, lng: 24 }),
      ],
    ])
    expect(update).not.toHaveBeenCalled()
  })

  it('shows the update error if saving an edit fails', async () => {
    server.use(
      http.put('*/api/parcels/:id', () =>
        HttpResponse.json({ detail: 'Request failed with status 502' }, { status: 502 }),
      ),
    )
    const { result } = renderEditor()
    const layer = polygon([
      [46, 24],
      [46, 24.2],
      [46.1, 24.2],
      [46.1, 24],
    ])

    act(() => {
      result.current.registerParcelLayer(parcel.id, layer)
      result.current.startInteraction()
      result.current.handleParcelsEdited(editedEvent(layer))
    })

    await waitFor(() => {
      expect(result.current.drawError).toBe('Unable to update parcel. Please try again.')
    })
  })

  it('does not validate or report an error when editing is cancelled', () => {
    const overlappingParcel: Parcel = { ...parcel, id: 'overlapping-parcel' }
    const { result } = renderEditor([parcel, overlappingParcel])
    const layer = polygon([
      [46, 24],
      [46, 24.1],
      [46.1, 24.1],
      [46.1, 24],
    ])
    const overlappingLayer = polygon([
      [46, 24],
      [46, 24.1],
      [46.1, 24.1],
      [46.1, 24],
    ])

    act(() => {
      result.current.registerParcelLayer(parcel.id, layer)
      result.current.registerParcelLayer(overlappingParcel.id, overlappingLayer)
      result.current.startInteraction()
      result.current.handleParcelEditStop()
      result.current.endInteraction()
    })

    expect(result.current.drawError).toBeNull()
    expect(result.current.interactionActive).toBe(false)
  })
})

describe('useParcelEditing with multiple parcels', () => {
  it('restores all edited layers when their final geometries overlap', () => {
    const otherParcel: Parcel = {
      ...parcel,
      id: 'other-parcel',
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [25, 46],
            [25.1, 46],
            [25.1, 46.1],
            [25, 46.1],
            [25, 46],
          ],
        ],
      },
    }
    const { result } = renderEditor([parcel, otherParcel])
    const firstLayer = polygon([
      [46, 24.5],
      [46, 24.6],
      [46.1, 24.6],
      [46.1, 24.5],
    ])
    const secondLayer = polygon([
      [46, 24.55],
      [46, 24.65],
      [46.1, 24.65],
      [46.1, 24.55],
    ])

    act(() => {
      result.current.registerParcelLayer(parcel.id, firstLayer)
      result.current.registerParcelLayer(otherParcel.id, secondLayer)
      result.current.startInteraction()
      result.current.handleParcelsEdited(editedEvent(firstLayer, secondLayer))
    })

    expect(result.current.drawError).toContain('overlaps')
    expect(firstLayer.getLatLngs()).toEqual([
      expect.arrayContaining([expect.objectContaining({ lat: 46, lng: 24 })]),
    ])
    expect(secondLayer.getLatLngs()).toEqual([
      expect.arrayContaining([expect.objectContaining({ lat: 46, lng: 25 })]),
    ])
  })

  it('validates simultaneous edits against their final geometries', async () => {
    const otherParcel: Parcel = {
      ...parcel,
      id: 'other-parcel',
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [25, 46],
            [25.1, 46],
            [25.1, 46.1],
            [25, 46.1],
            [25, 46],
          ],
        ],
      },
    }
    const savedIds: string[] = []
    server.use(
      http.put('*/api/parcels/:id', ({ params }) => {
        savedIds.push(String(params.id))
        return HttpResponse.json(parcel)
      }),
    )
    const { result } = renderEditor([parcel, otherParcel])
    const firstLayer = polygon([
      [46, 25],
      [46, 25.1],
      [46.1, 25.1],
      [46.1, 25],
    ])
    const secondLayer = polygon([
      [46, 26],
      [46, 26.1],
      [46.1, 26.1],
      [46.1, 26],
    ])

    act(() => {
      result.current.registerParcelLayer(parcel.id, firstLayer)
      result.current.registerParcelLayer(otherParcel.id, secondLayer)
      result.current.startInteraction()
      result.current.handleParcelsEdited(editedEvent(firstLayer, secondLayer))
    })

    expect(result.current.drawError).toBeNull()
    await waitFor(() => expect(savedIds).toHaveLength(2))
    expect(savedIds).toEqual(expect.arrayContaining([parcel.id, otherParcel.id]))
  })
})
