import type { ReactNode } from 'react'
import { CRS, latLng, polygon, type DrawEvents } from 'leaflet'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  deleteParcel,
  type Crop,
  type Parcel,
  type ParcelInput,
  type ParcelRisk,
} from '../../../lib/apiClient'
import { server } from '../../../test/msw/server'
import { MapNotices } from './MapNotices'
import { MapView } from './MapView'

vi.mock('../../../lib/apiClient', async () => {
  const actual =
    await vi.importActual<typeof import('../../../lib/apiClient')>('../../../lib/apiClient')

  return {
    ...actual,
    deleteParcel: vi.fn(),
  }
})

type MapContainerMockProps = {
  center: [number, number]
  zoom: number
  children?: ReactNode
}

type EditControlMockProps = {
  position: string
  onCreated: (event: DrawEvents.Created) => void
  draw: {
    polygon: boolean
    rectangle: boolean
    circle: boolean
    marker: boolean
    polyline: boolean
    circlemarker: boolean
  }
}

type PolygonMockProps = {
  positions: [number, number][]
  pathOptions: { fillColor: string }
  children?: ReactNode
  eventHandlers?: {
    click: (event: { latlng: { lat: number; lng: number } }) => void
  }
}

type CircleMarkerMockProps = {
  center: [number, number]
  radius: number
  pathOptions: { color: string; fillColor: string }
  eventHandlers?: { click: () => void }
}

const editControlProps = vi.fn<(props: EditControlMockProps) => void>()
const invalidateMapSize = vi.hoisted(() => vi.fn())
const registeredMapEvents: Array<{
  zoomend: (event: { target: { getZoom: () => number } }) => void
}> = []
const registeredDrawEvents = new Map<string, () => void>()
const mapProjection = {
  project: ([latitude, longitude]: [number, number], zoom: number) =>
    CRS.EPSG3857.latLngToPoint(latLng(latitude, longitude), zoom),
}
const highRisk: ParcelRisk = {
  parcelId: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
  crop: 'tomato',
  level: 'high',
  riskIndex: 100,
  reason: 'Conditions are favourable for disease.',
  diseases: [],
  generatedAt: '2026-11-01T06:00:00Z',
}

function renderMapView() {
  registeredMapEvents.length = 0
  registeredDrawEvents.clear()
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })

  return {
    queryClient,
    ...render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <MapView />
        </MemoryRouter>
      </QueryClientProvider>,
    ),
  }
}

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children, center, zoom }: MapContainerMockProps) => (
    <div data-testid="map-container" data-center={center.join(',')} data-zoom={zoom}>
      {children}
    </div>
  ),
  TileLayer: () => <div data-testid="tile-layer" />,
  CircleMarker: ({ center, radius, pathOptions, eventHandlers }: CircleMarkerMockProps) => (
    <button
      data-testid="risk-marker"
      data-position={center.join(',')}
      data-color={pathOptions.fillColor}
      data-stroke={pathOptions.color}
      data-radius={radius}
      onClick={() => eventHandlers?.click()}
    />
  ),
  FeatureGroup: ({ children }: { children?: ReactNode }) => (
    <div data-testid="feature-group">{children}</div>
  ),
  Polygon: ({ positions, children, eventHandlers, pathOptions }: PolygonMockProps) => (
    <div
      data-testid="parcel-polygon"
      data-positions={JSON.stringify(positions)}
      data-color={pathOptions.fillColor}
      onClick={() => eventHandlers?.click({ latlng: { lat: 46.7, lng: 24.1 } })}
    >
      {children}
    </div>
  ),
  Tooltip: ({ children }: { children?: ReactNode }) => (
    <span data-testid="parcel-label">{children}</span>
  ),
  useMap: () => mapProjection,
  useMapEvents: (handlers: (typeof registeredMapEvents)[number]) => {
    registeredMapEvents.push(handlers)
    return {
      getContainer: () => document.createElement('div'),
      invalidateSize: invalidateMapSize,
      on: (name: string, handler: () => void) => registeredDrawEvents.set(name, handler),
      off: (name: string, handler: () => void) => {
        if (registeredDrawEvents.get(name) === handler) registeredDrawEvents.delete(name)
      },
    }
  },
}))

vi.mock('react-leaflet-draw', () => ({
  EditControl: (props: EditControlMockProps) => {
    editControlProps(props)
    return <div data-testid="edit-control" />
  },
}))

describe('MapView', () => {
  beforeEach(() => {
    registeredMapEvents.length = 0
  })

  it('renders the Romania map with its configured initial view', () => {
    renderMapView()

    expect(screen.getByLabelText('Map of Romania')).toBeInTheDocument()
    expect(screen.getByTestId('map-container')).toHaveAttribute('data-center', '45.9432,24.9668')
    expect(screen.getByTestId('map-container')).toHaveAttribute('data-zoom', '6')
  })

  it('updates the Leaflet size when its container changes', () => {
    let resize: (() => void) | undefined
    const disconnect = vi.fn()
    class ResizeObserverMock implements ResizeObserver {
      constructor(callback: ResizeObserverCallback) {
        resize = () => callback([], this)
      }

      observe() {}
      unobserve() {}
      disconnect = disconnect
    }

    vi.stubGlobal('ResizeObserver', ResizeObserverMock)
    const { unmount } = renderMapView()
    try {
      expect(resize).toBeDefined()
      resize?.()
      expect(invalidateMapSize).toHaveBeenCalled()
    } finally {
      unmount()
      vi.unstubAllGlobals()
    }
    expect(disconnect).toHaveBeenCalled()
  })

  it('renders imagery, boundary, and polygon drawing controls', () => {
    renderMapView()

    expect(screen.getAllByTestId('tile-layer')).toHaveLength(2)
    expect(screen.getByTestId('feature-group')).toBeInTheDocument()
    expect(screen.getByTestId('edit-control')).toBeInTheDocument()

    expect(editControlProps).toHaveBeenLastCalledWith(
      expect.objectContaining({
        position: 'topright',
        draw: {
          polygon: true,
          rectangle: false,
          circle: false,
          marker: false,
          polyline: false,
          circlemarker: false,
        },
      }),
    )
  })

  it('opens the parcel form after converting polygon coordinates', async () => {
    renderMapView()

    const onCreated = editControlProps.mock.lastCall?.[0].onCreated
    if (!onCreated) {
      throw new Error('Expected EditControl to receive an onCreated handler')
    }

    onCreated({
      layer: {
        getLatLngs: () => [
          [
            { lat: 45, lng: 25 },
            { lat: 45, lng: 25.1 },
            { lat: 45.1, lng: 25 },
          ],
        ],
      },
    } as DrawEvents.Created)

    await waitFor(() => {
      expect(screen.getByText('Parcel name')).toBeInTheDocument()
    })
  })
})

describe('MapView parcel interactions', () => {
  it('rejects a drawn parcel outside the WGS 84 coordinate limits', async () => {
    renderMapView()
    await screen.findAllByTestId('parcel-polygon')
    const onCreated = editControlProps.mock.lastCall?.[0].onCreated
    if (!onCreated) throw new Error('Expected EditControl to receive an onCreated handler')
    const layer = polygon([
      [45, 181],
      [45, 182],
      [46, 181],
    ])
    const remove = vi.spyOn(layer, 'remove')

    act(() => {
      onCreated({
        type: 'draw:created',
        layerType: 'polygon',
        layer,
        target: layer,
        sourceTarget: layer,
        propagatedFrom: layer,
        popup: null,
      })
    })

    expect(screen.getByRole('alert')).toHaveTextContent(
      'The parcel geometry must be a valid polygon.',
    )
    expect(remove).toHaveBeenCalledOnce()
    expect(screen.queryByLabelText('Parcel name')).not.toBeInTheDocument()
  })

  it('rejects a drawn parcel that overlaps a loaded field', async () => {
    renderMapView()
    await screen.findAllByTestId('parcel-polygon')
    const onCreated = editControlProps.mock.lastCall?.[0].onCreated
    if (!onCreated) throw new Error('Expected EditControl to receive an onCreated handler')
    const layer = polygon([
      [46.501, 24.101],
      [46.501, 24.102],
      [46.502, 24.101],
    ])
    const remove = vi.spyOn(layer, 'remove')

    act(() => {
      onCreated({
        type: 'draw:created',
        layerType: 'polygon',
        layer,
        target: layer,
        sourceTarget: layer,
        propagatedFrom: layer,
        popup: null,
      })
    })

    expect(screen.getByRole('alert')).toHaveTextContent(
      'This parcel overlaps an existing parcel. Draw a different area.',
    )
    expect(remove).toHaveBeenCalledOnce()
    expect(screen.queryByLabelText('Parcel name')).not.toBeInTheDocument()
  })

  it('saves a drawn parcel and removes its temporary layer', async () => {
    let saved: ParcelInput | undefined
    server.use(
      http.post<Record<string, string>, ParcelInput>('*/api/parcels', async ({ request }) => {
        saved = await request.json()
        return HttpResponse.json({ ...saved, id: 'new-parcel', createdAt: '2026-11-02T06:00:00Z' })
      }),
    )
    const user = userEvent.setup()
    renderMapView()
    await screen.findAllByTestId('parcel-polygon')
    const onCreated = editControlProps.mock.lastCall?.[0].onCreated
    if (!onCreated) throw new Error('Expected EditControl to receive an onCreated handler')
    const layer = polygon([
      [45, 25],
      [45, 25.1],
      [45.1, 25],
    ])
    const remove = vi.spyOn(layer, 'remove')

    act(() => {
      onCreated({
        type: 'draw:created',
        layerType: 'polygon',
        layer,
        target: layer,
        sourceTarget: layer,
        propagatedFrom: layer,
        popup: null,
      })
    })
    await user.type(screen.getByLabelText('Parcel name'), 'New field')
    await user.selectOptions(await screen.findByLabelText('Crop'), 'potato')
    await user.click(screen.getByRole('button', { name: 'Save parcel' }))

    await waitFor(() => expect(remove).toHaveBeenCalledOnce())
    expect(saved).toEqual({
      name: 'New field',
      crop: 'potato',
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [25, 45],
            [25.1, 45],
            [25, 45.1],
            [25, 45],
          ],
        ],
      },
    })
    expect(screen.queryByLabelText('Parcel name')).not.toBeInTheDocument()
  })
})

describe('MapView parcel selection', () => {
  it('loads and renders parcels returned by MSW', async () => {
    renderMapView()

    await waitFor(() => {
      expect(screen.getAllByTestId('parcel-polygon').length).toBeGreaterThanOrEqual(2)
    })

    expect(
      screen
        .getAllByTestId('parcel-polygon')
        .some((polygon) => polygon.getAttribute('data-positions')?.includes('[46.5,24.1]')),
    ).toBe(true)
  })

  it('shows parcel labels and opens its details with a diagnosis link when clicked', async () => {
    renderMapView()

    await waitFor(() => {
      expect(screen.getAllByTestId('parcel-polygon')).toHaveLength(2)
    })

    expect(screen.queryByTestId('parcel-label')).not.toBeInTheDocument()

    registeredMapEvents.at(-1)?.zoomend({ target: { getZoom: () => 9 } })

    await waitFor(() => {
      expect(screen.getAllByTestId('parcel-label')).toHaveLength(2)
    })

    expect(screen.getAllByTestId('parcel-label').map((label) => label.textContent)).toEqual([
      'South field',
      'North field',
    ])

    await userEvent.click(screen.getAllByTestId('parcel-polygon')[0]!)

    const panel = screen.getByRole('complementary', { name: 'Field details' })
    expect(panel).toHaveTextContent('South field')
    expect(panel).toHaveTextContent('tomato')
    expect(within(panel).getByRole('region', { name: 'Field information' })).toHaveAttribute(
      'tabindex',
      '0',
    )
    expect(screen.getByRole('link', { name: 'Diagnose a leaf' })).toHaveAttribute(
      'href',
      '/diagnosis?parcelId=7c9e6679-7425-40de-944b-e07fc1f90ae7',
    )
    expect(screen.getByTestId('map-container')).not.toContainElement(panel)
    await userEvent.click(within(panel).getByRole('button', { name: 'Close field details' }))
    expect(screen.queryByRole('complementary', { name: 'Field details' })).not.toBeInTheDocument()
  })

  it('closes the field panel during editing and permits selection again afterwards', async () => {
    const user = userEvent.setup()
    renderMapView()
    const markers = await screen.findAllByTestId('risk-marker')
    await user.click(markers[0]!)
    expect(screen.getByRole('complementary', { name: 'Field details' })).toBeInTheDocument()

    const onCreated = editControlProps.mock.lastCall?.[0].onCreated
    act(() => registeredDrawEvents.get('draw:editstart')?.())
    expect(screen.queryByRole('complementary', { name: 'Field details' })).not.toBeInTheDocument()
    expect(editControlProps.mock.lastCall?.[0].onCreated).toBe(onCreated)
    expect(screen.queryAllByTestId('risk-marker')).toHaveLength(0)
    await user.click(screen.getAllByTestId('parcel-polygon')[0]!)
    expect(screen.queryByRole('complementary', { name: 'Field details' })).not.toBeInTheDocument()

    act(() => registeredDrawEvents.get('draw:editstop')?.())
    await user.click(screen.getAllByTestId('risk-marker')[1]!)
    expect(screen.getByRole('complementary', { name: 'Field details' })).toHaveTextContent(
      'North field',
    )
  })

  it('asks for confirmation before deleting a parcel instead of showing its details', async () => {
    const user = userEvent.setup()
    vi.mocked(deleteParcel).mockResolvedValue()
    renderMapView()

    await waitFor(() => {
      expect(screen.getAllByTestId('parcel-polygon')).toHaveLength(2)
    })

    await user.click(screen.getByRole('button', { name: 'Delete parcel mode' }))
    await user.click(screen.getAllByTestId('parcel-polygon')[0]!)

    expect(screen.getByText('Are you sure you want to delete this parcel?')).toBeInTheDocument()
    expect(screen.queryByText('Crop')).not.toBeInTheDocument()
    expect(deleteParcel).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: /^Delete parcel$/ }))

    await waitFor(() => {
      expect(vi.mocked(deleteParcel).mock.calls[0]?.[0]).toBe(
        '7c9e6679-7425-40de-944b-e07fc1f90ae7',
      )
    })
  })

  it('shows a friendly message when deleting a parcel fails', async () => {
    vi.mocked(deleteParcel).mockRejectedValueOnce(new Error('Request failed with status 502'))
    const user = userEvent.setup()
    renderMapView()

    await user.click(await screen.findByRole('button', { name: 'Delete parcel mode' }))
    await user.click((await screen.findAllByTestId('parcel-polygon'))[0]!)
    await user.click(screen.getByRole('button', { name: /^Delete parcel$/ }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Unable to delete parcel. Please try again.',
    )
  })
})

describe('MapNotices', () => {
  it('does not expose technical API error messages', () => {
    const error = new Error('Request failed with status 502')
    render(
      <MapNotices
        drawError={null}
        parcelError={error}
        riskError={false}
        cropsError={error}
        createError={error}
      />,
    )

    expect(screen.getAllByRole('alert').map((notice) => notice.textContent)).toEqual([
      'Unable to load parcels. Please try again.',
      'Unable to load crops. Please try again.',
      'Unable to save parcel. Please try again.',
    ])
  })
})

describe('MapView risk markers', () => {
  it('uses the live assessment for markers, polygons and details when stored risk is missing', async () => {
    server.use(
      http.get('*/api/risk/heatmap', () => HttpResponse.json([])),
      http.get('*/api/parcels/:id/risk', ({ params }) =>
        params.id === highRisk.parcelId
          ? HttpResponse.json(highRisk)
          : new HttpResponse(null, { status: 502 }),
      ),
    )

    renderMapView()

    const markers = await screen.findAllByTestId('risk-marker')
    await waitFor(() => {
      expect(markers[0]).toHaveAttribute('data-color', 'var(--color-risk-high)')
      expect(markers[1]).toHaveAttribute('data-color', 'var(--color-muted)')
    })
    const legend = screen.getByLabelText('Risk level legend')
    expect(within(legend).getByText('Pending or unavailable')).toBeInTheDocument()
    expect(within(legend).queryByText('Not modelled')).not.toBeInTheDocument()
    expect(screen.getAllByTestId('parcel-polygon')[0]).toHaveAttribute(
      'data-color',
      'var(--color-risk-high)',
    )
    await userEvent.click(markers[0]!)
    const panel = screen.getByRole('complementary', { name: 'Field details' })
    expect(within(panel).getByText('High risk')).toHaveClass('status-chip-high')
    expect(within(panel).getByText(highRisk.reason)).toBeInTheDocument()
  })

  it('shows an error and hides stale risk when a live assessment cannot be refreshed', async () => {
    const { queryClient } = renderMapView()
    const markers = await screen.findAllByTestId('risk-marker')
    await waitFor(() =>
      expect(markers[1]).toHaveAttribute('data-color', 'var(--color-risk-medium)'),
    )

    server.use(
      http.get(
        '*/api/parcels/3b241101-e2bb-4255-8caf-4136c566a962/risk',
        () => new HttpResponse(null, { status: 502 }),
      ),
    )
    await act(() =>
      queryClient.invalidateQueries({
        queryKey: ['parcels', '3b241101-e2bb-4255-8caf-4136c566a962', 'risk'],
      }),
    )

    await waitFor(() => expect(markers[1]).toHaveAttribute('data-color', 'var(--color-muted)'))
    expect(screen.getByRole('alert')).toHaveTextContent('Some field risks could not be loaded.')
    await userEvent.click(markers[1]!)
    expect(
      screen.getByText('Unable to load risk for this field. Please try again.'),
    ).toBeInTheDocument()
    expect(
      within(screen.getByRole('complementary', { name: 'Field details' })).queryByText(
        'Moderate risk',
      ),
    ).not.toBeInTheDocument()
  })

  it('opens parcel and detailed risk information from a low-zoom marker', async () => {
    renderMapView()

    const markers = await screen.findAllByTestId('risk-marker')
    await userEvent.click(markers[1]!)

    expect(screen.getByRole('complementary', { name: 'Field details' })).toHaveTextContent(
      'North field',
    )
    expect(await screen.findByText('Disease risks')).toBeInTheDocument()
    expect(screen.getByText('late blight')).toBeInTheDocument()
  })

  it('highlights a selected marker and restores its size when the panel closes', async () => {
    const user = userEvent.setup()
    renderMapView()
    const markers = await screen.findAllByTestId('risk-marker')
    expect(markers[0]).toHaveAttribute('data-stroke', 'var(--color-surface)')
    expect(markers[0]).toHaveAttribute('data-radius', '10')

    await user.click(markers[0]!)
    expect(markers[0]).toHaveAttribute('data-radius', '14')
    expect(markers[1]).toHaveAttribute('data-radius', '10')
    await user.click(screen.getByRole('button', { name: 'Close field details' }))
    expect(markers[0]).toHaveAttribute('data-radius', '10')
  })

  it('explains when a selected parcel is unavailable', async () => {
    server.use(http.get('*/api/parcels/:id/risk', () => new HttpResponse(null, { status: 404 })))
    renderMapView()

    await userEvent.click((await screen.findAllByTestId('risk-marker'))[0]!)
    expect(
      await screen.findByText('This field is unavailable. It may have been removed.'),
    ).toBeInTheDocument()
  })
})

describe('MapView legend and zoom', () => {
  it('toggles parcel risk colours and the legend without hiding parcels', async () => {
    const user = userEvent.setup()
    renderMapView()

    await waitFor(() => expect(screen.getAllByTestId('risk-marker')).toHaveLength(2))
    const legend = screen.getByLabelText('Risk level legend')
    expect(legend).toBeInTheDocument()
    expect(legend.closest('.map-frame')).toBeNull()
    await user.click(screen.getByRole('switch', { name: 'Risk map' }))
    expect(screen.queryByLabelText('Risk level legend')).not.toBeInTheDocument()
    expect(screen.getAllByTestId('risk-marker')).toHaveLength(2)
    expect(screen.getAllByTestId('risk-marker')[0]).toHaveAttribute(
      'data-color',
      'var(--color-green)',
    )
    expect(screen.getAllByTestId('parcel-polygon')[0]).toHaveAttribute(
      'data-color',
      'var(--color-light-green)',
    )
    await user.click(screen.getByRole('switch', { name: 'Risk map' }))
    expect(screen.getByLabelText('Risk level legend')).toBeInTheDocument()
  })

  it('shows grey legend entries only when they are present on the map', async () => {
    renderMapView()

    const legend = screen.getByLabelText('Risk level legend')
    for (const label of ['High', 'Moderate', 'Low']) {
      expect(within(legend).getByText(label)).toBeInTheDocument()
    }
    expect(await within(legend).findByText('Not modelled')).toBeInTheDocument()
    await waitFor(() => {
      expect(within(legend).queryByText('Pending or unavailable')).not.toBeInTheDocument()
    })
  })

  it('keeps only the three risk levels when all fields have modelled results', async () => {
    server.use(http.get('*/api/parcels/:id/risk', () => HttpResponse.json(highRisk)))
    renderMapView()

    await waitFor(() => {
      expect(screen.getAllByTestId('risk-marker')[0]).toHaveAttribute(
        'data-color',
        'var(--color-risk-high)',
      )
    })
    const legend = screen.getByLabelText('Risk level legend')
    await waitFor(() =>
      expect(within(legend).queryByText('Pending or unavailable')).not.toBeInTheDocument(),
    )
    expect(within(legend).queryByText('Not modelled')).not.toBeInTheDocument()
  })

  it('switches from markers to labelled polygons once the parcels are visible', async () => {
    renderMapView()
    await screen.findAllByTestId('risk-marker')
    registeredMapEvents.at(-1)?.zoomend({ target: { getZoom: () => 12 } })
    await waitFor(() => expect(screen.queryAllByTestId('risk-marker')).toHaveLength(0))
    expect(screen.getAllByTestId('parcel-label')).toHaveLength(2)
  })

  it('shows circles only for parcels too small at the current zoom', async () => {
    const parcels: Parcel[] = [
      {
        id: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
        name: 'Large field',
        crop: 'tomato',
        createdAt: '2026-11-02T06:00:00Z',
        geometry: {
          type: 'Polygon',
          coordinates: [
            [
              [20, 45],
              [26, 45],
              [26, 48],
              [20, 48],
              [20, 45],
            ],
          ],
        },
      },
      {
        id: '3b241101-e2bb-4255-8caf-4136c566a962',
        name: 'Small field',
        crop: 'potato',
        createdAt: '2026-11-01T08:00:00Z',
        geometry: {
          type: 'Polygon',
          coordinates: [
            [
              [23.59, 46.77],
              [23.6, 46.77],
              [23.6, 46.78],
              [23.59, 46.78],
              [23.59, 46.77],
            ],
          ],
        },
      },
    ]
    server.use(http.get('*/api/parcels', () => HttpResponse.json(parcels)))
    renderMapView()

    await waitFor(() => expect(screen.getAllByTestId('parcel-polygon')).toHaveLength(2))
    expect(screen.getAllByTestId('risk-marker')).toHaveLength(1)
    expect(screen.getByTestId('risk-marker')).toHaveAttribute(
      'data-position',
      '46.775000000000006,23.595',
    )

    act(() => registeredMapEvents.at(-1)?.zoomend({ target: { getZoom: () => 9 } }))
    expect(screen.getAllByTestId('risk-marker')).toHaveLength(1)
    act(() => registeredMapEvents.at(-1)?.zoomend({ target: { getZoom: () => 12 } }))
    expect(screen.queryAllByTestId('risk-marker')).toHaveLength(0)
    act(() => registeredMapEvents.at(-1)?.zoomend({ target: { getZoom: () => 1 } }))
    expect(screen.getAllByTestId('risk-marker')).toHaveLength(2)
  })
})

describe('Map crop options', () => {
  it('renders all crops from the crops endpoint response', async () => {
    const availableCrops = Array.from({ length: 14 }, (_, cropIndex): Crop => ({
      crop: `crop-${cropIndex + 1}`,
      diagnosisSupported: true,
      weatherSupported: false,
      supportLevel: 'lab_only',
      weatherRules: [],
      classes: [`class-${cropIndex + 1}`],
    }))
    server.use(http.get('*/api/crops', () => HttpResponse.json(availableCrops)))

    renderMapView()

    const onCreated = editControlProps.mock.lastCall?.[0].onCreated
    if (!onCreated) {
      throw new Error('Expected EditControl to receive an onCreated handler')
    }

    onCreated({
      layer: {
        getLatLngs: () => [
          [
            { lat: 45, lng: 25 },
            { lat: 45, lng: 25.1 },
            { lat: 45.1, lng: 25 },
          ],
        ],
      },
    } as DrawEvents.Created)

    await screen.findByRole('option', { name: 'crop-14' })
    const cropOptions = screen.getAllByRole('option')

    expect(cropOptions).toHaveLength(availableCrops.length + 1)
  })
})
