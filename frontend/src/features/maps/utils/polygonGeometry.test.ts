import type { Polygon } from 'leaflet'
import { describe, expect, it } from 'vitest'
import type { Position } from '../../../lib/apiClient'
import { extractClosedRing, isValidPolygonRing, polygonsOverlap } from './polygonGeometry'

const square: Position[] = [
  [0, 0],
  [4, 0],
  [4, 4],
  [0, 4],
  [0, 0],
]

describe('polygon geometry', () => {
  it('validates closed, non-degenerate and non-intersecting rings', () => {
    expect(isValidPolygonRing(square)).toBe(true)
    expect(isValidPolygonRing(square.slice(0, -1))).toBe(false)
    expect(
      isValidPolygonRing([
        [0, 0],
        [1, 0],
        [2, 0],
        [0, 0],
      ]),
    ).toBe(false)
    expect(
      isValidPolygonRing([
        [0, 0],
        [4, 4],
        [0, 3],
        [4, 0],
        [0, 0],
      ]),
    ).toBe(false)
    expect(
      isValidPolygonRing([
        [0, 0],
        [Infinity, 0],
        [0, 1],
        [0, 0],
      ]),
    ).toBe(false)
  })

  it('accepts WGS 84 boundaries and rejects coordinates outside them', () => {
    expect(
      isValidPolygonRing([
        [-180, -90],
        [180, -90],
        [180, 90],
        [-180, 90],
        [-180, -90],
      ]),
    ).toBe(true)

    for (const point of [
      [-180.001, 0],
      [180.001, 0],
      [0, -90.001],
      [0, 90.001],
    ]) {
      expect(isValidPolygonRing([[0, 0], point!, [1, 1], [0, 0]])).toBe(false)
    }
  })

  it('detects intersection, containment and touching, but not disjoint polygons', () => {
    expect(
      polygonsOverlap(square, [
        [3, 3],
        [5, 3],
        [5, 5],
        [3, 5],
        [3, 3],
      ]),
    ).toBe(true)
    expect(
      polygonsOverlap(square, [
        [1, 1],
        [2, 1],
        [2, 2],
        [1, 2],
        [1, 1],
      ]),
    ).toBe(true)
    expect(
      polygonsOverlap(square, [
        [4, 1],
        [5, 1],
        [5, 2],
        [4, 2],
        [4, 1],
      ]),
    ).toBe(true)
    expect(
      polygonsOverlap(square, [
        [5, 5],
        [6, 5],
        [6, 6],
        [5, 6],
        [5, 5],
      ]),
    ).toBe(false)
  })

  it('converts and closes a Leaflet ring without duplicating an existing closure', () => {
    const layer = {
      getLatLngs: () => [
        [
          { lat: 1, lng: 2 },
          { lat: 3, lng: 4 },
        ],
      ],
    } as Polygon
    expect(extractClosedRing(layer)).toEqual([
      [2, 1],
      [4, 3],
      [2, 1],
    ])
    const closed = {
      getLatLngs: () => [
        [
          { lat: 1, lng: 2 },
          { lat: 1, lng: 2 },
        ],
      ],
    } as Polygon
    expect(extractClosedRing(closed)).toEqual([
      [2, 1],
      [2, 1],
    ])
  })
})
