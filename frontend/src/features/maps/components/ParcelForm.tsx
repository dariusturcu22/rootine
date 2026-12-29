import { PARCEL_NAME_MAX_LENGTH } from '../../../config/env'
import type { Crop, ParcelGeometry, ParcelInput } from '../../../lib/apiClient'

export function ParcelForm({
  geometry,
  crops,
  isPending,
  onSave,
}: {
  geometry: ParcelGeometry
  crops: Crop[]
  isPending: boolean
  onSave: (parcel: ParcelInput) => void
}) {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        const formData = new FormData(event.currentTarget)
        onSave({
          name: String(formData.get('name') ?? '').trim(),
          crop: String(formData.get('crop') ?? ''),
          geometry,
        })
      }}
      className="parcel-form"
    >
      <div className="form-heading">
        <span className="eyebrow">NEW FIELD</span>
        <h2>Add a parcel</h2>
        <p>Give your field a name and choose what you grow.</p>
      </div>
      <label>
        Parcel name
        <input name="name" required maxLength={PARCEL_NAME_MAX_LENGTH} />
      </label>
      <label>
        Crop
        <select name="crop" required>
          <option value="">Select a crop</option>
          {crops.map((crop) => (
            <option key={crop.crop} value={crop.crop}>
              {crop.crop}
            </option>
          ))}
        </select>
      </label>
      <div className="form-actions">
        <button type="submit" disabled={isPending}>
          {isPending ? 'Saving...' : 'Save parcel'}
        </button>
      </div>
    </form>
  )
}
