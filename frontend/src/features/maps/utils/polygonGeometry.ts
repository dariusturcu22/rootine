import type { LatLng, Polygon as LeafletPolygon } from 'leaflet'
import type { Position } from '../../../lib/apiClient'

const MAX_LONGITUDE = 180
const MAX_LATITUDE = 90

function orientation(first: Position, second: Position, third: Position): number {
  return (
    (second[0] - first[0]) * (third[1] - first[1]) - (second[1] - first[1]) * (third[0] - first[0])
  )
}

function isPointOnSegment(point: Position, start: Position, end: Position): boolean {
  return (
    Math.min(start[0], end[0]) <= point[0] &&
    point[0] <= Math.max(start[0], end[0]) &&
    Math.min(start[1], end[1]) <= point[1] &&
    point[1] <= Math.max(start[1], end[1]) &&
    orientation(start, end, point) === 0
  )
}

function segmentsIntersect(
  firstStart: Position,
  firstEnd: Position,
  secondStart: Position,
  secondEnd: Position,
): boolean {
  const firstOrientation = orientation(firstStart, firstEnd, secondStart)
  const secondOrientation = orientation(firstStart, firstEnd, secondEnd)
  const thirdOrientation = orientation(secondStart, secondEnd, firstStart)
  const fourthOrientation = orientation(secondStart, secondEnd, firstEnd)

  if (
    ((firstOrientation > 0 && secondOrientation < 0) ||
      (firstOrientation < 0 && secondOrientation > 0)) &&
    ((thirdOrientation > 0 && fourthOrientation < 0) ||
      (thirdOrientation < 0 && fourthOrientation > 0))
  ) {
    return true
  }

  return (
    (firstOrientation === 0 && isPointOnSegment(secondStart, firstStart, firstEnd)) ||
    (secondOrientation === 0 && isPointOnSegment(secondEnd, firstStart, firstEnd)) ||
    (thirdOrientation === 0 && isPointOnSegment(firstStart, secondStart, secondEnd)) ||
    (fourthOrientation === 0 && isPointOnSegment(firstEnd, secondStart, secondEnd))
  )
}

function isPointInsidePolygon(point: Position, ring: Position[]): boolean {
  let inside = false

  for (let index = 0, previous = ring.length - 1; index < ring.length; previous = index++) {
    const currentPoint = ring[index]
    const previousPoint = ring[previous]

    if (!currentPoint || !previousPoint) {
      continue
    }

    const crossesEdge = currentPoint[1] > point[1] !== previousPoint[1] > point[1]
    if (
      crossesEdge &&
      point[0] <
        ((previousPoint[0] - currentPoint[0]) * (point[1] - currentPoint[1])) /
          (previousPoint[1] - currentPoint[1]) +
          currentPoint[0]
    ) {
      inside = !inside
    }
  }

  return inside
}

export function isValidPolygonRing(ring: Position[]): boolean {
  if (ring.length < 4) {
    return false
  }

  const first = ring[0]
  const last = ring.at(-1)
  if (
    !first ||
    !last ||
    first[0] !== last[0] ||
    first[1] !== last[1] ||
    ring.some(
      ([longitude, latitude]) =>
        !Number.isFinite(longitude) ||
        !Number.isFinite(latitude) ||
        Math.abs(longitude) > MAX_LONGITUDE ||
        Math.abs(latitude) > MAX_LATITUDE,
    )
  ) {
    return false
  }

  let area = 0
  for (let index = 0; index < ring.length - 1; index += 1) {
    const current = ring[index]
    const next = ring[index + 1]
    if (!current || !next) {
      return false
    }
    area += current[0] * next[1] - next[0] * current[1]
  }
  if (Math.abs(area) <= Number.EPSILON) {
    return false
  }

  const segmentCount = ring.length - 1
  for (let firstIndex = 0; firstIndex < segmentCount; firstIndex += 1) {
    const firstStart = ring[firstIndex]
    const firstEnd = ring[firstIndex + 1]
    if (!firstStart || !firstEnd) {
      return false
    }

    for (let secondIndex = firstIndex + 1; secondIndex < segmentCount; secondIndex += 1) {
      if (
        secondIndex === firstIndex + 1 ||
        (firstIndex === 0 && secondIndex === segmentCount - 1)
      ) {
        continue
      }
      const secondStart = ring[secondIndex]
      const secondEnd = ring[secondIndex + 1]
      if (
        secondStart &&
        secondEnd &&
        segmentsIntersect(firstStart, firstEnd, secondStart, secondEnd)
      ) {
        return false
      }
    }
  }

  return true
}

export function polygonsOverlap(firstRing: Position[], secondRing: Position[]): boolean {
  for (let firstIndex = 0; firstIndex < firstRing.length - 1; firstIndex += 1) {
    const firstStart = firstRing[firstIndex]
    const firstEnd = firstRing[firstIndex + 1]

    if (!firstStart || !firstEnd) {
      continue
    }

    for (let secondIndex = 0; secondIndex < secondRing.length - 1; secondIndex += 1) {
      const secondStart = secondRing[secondIndex]
      const secondEnd = secondRing[secondIndex + 1]

      if (
        secondStart &&
        secondEnd &&
        segmentsIntersect(firstStart, firstEnd, secondStart, secondEnd)
      ) {
        return true
      }
    }
  }

  const firstPoint = firstRing[0]
  const secondPoint = secondRing[0]

  return Boolean(
    (firstPoint && isPointInsidePolygon(firstPoint, secondRing)) ||
    (secondPoint && isPointInsidePolygon(secondPoint, firstRing)),
  )
}

export function extractClosedRing(parcelLayer: LeafletPolygon): Position[] {
  const rawLatLngs = parcelLayer.getLatLngs()
  const firstLevel = Array.isArray(rawLatLngs[0]) ? rawLatLngs[0] : rawLatLngs
  const ringLatLngs = (Array.isArray(firstLevel[0]) ? firstLevel[0] : firstLevel) as LatLng[]
  const ring = ringLatLngs.map(({ lng, lat }): Position => [lng, lat])
  const first = ring[0]
  const last = ring.at(-1)

  if (first && last && (first[0] !== last[0] || first[1] !== last[1])) {
    ring.push([...first])
  }

  return ring
}
