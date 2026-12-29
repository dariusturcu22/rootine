import { render } from '@testing-library/react'
import type { DrawEvents, LeafletEvent } from 'leaflet'
import { StrictMode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { MapDrawEventsListener } from './MapDrawEventsListener'

const map = vi.hoisted(() => {
  const listeners = new Map<string, Set<(event: LeafletEvent) => void>>()
  return {
    listeners,
    getContainer: () => document.createElement('div'),
    invalidateSize: vi.fn(),
    on: (name: string, handler: (event: LeafletEvent) => void) => {
      if (!listeners.has(name)) listeners.set(name, new Set())
      listeners.get(name)?.add(handler)
    },
    off: (name: string, handler: (event: LeafletEvent) => void) => {
      listeners.get(name)?.delete(handler)
    },
  }
})

vi.mock('react-leaflet', () => ({ useMapEvents: () => map }))

describe('MapDrawEventsListener', () => {
  it('handles each edit event once after remounting and removes its listeners', () => {
    const onEdited = vi.fn()
    const onEditStop = vi.fn()
    const onInteractionEnd = vi.fn()
    const listener = (key: string) => (
      <StrictMode>
        <MapDrawEventsListener
          key={key}
          onZoomChange={vi.fn()}
          onEditStart={vi.fn()}
          onEdited={onEdited}
          onEditStop={onEditStop}
          onDrawStart={vi.fn()}
          onInteractionEnd={onInteractionEnd}
        />
      </StrictMode>
    )
    const { rerender, unmount } = render(listener('first'))
    rerender(listener('second'))

    const event = { type: 'draw:edited' } as DrawEvents.Edited
    map.listeners.get('draw:edited')?.forEach((handler) => handler(event))
    map.listeners.get('draw:editstop')?.forEach((handler) => handler(event))

    expect(onEdited).toHaveBeenCalledOnce()
    expect(onEdited).toHaveBeenCalledWith(event)
    expect(onEditStop).toHaveBeenCalledOnce()
    expect(onInteractionEnd).toHaveBeenCalledOnce()
    unmount()
    expect(map.listeners.get('draw:edited')?.size).toBe(0)
    expect(map.listeners.get('draw:editstop')?.size).toBe(0)
  })
})
