import { useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import type { Diagnosis } from '../api/diagnosisApi'
import { useCreateDiagnosis } from '../api/hooks'
import './ImageUpload.css'

type ViewTransitionDocument = Document & {
  startViewTransition?: (update: () => void) => { finished: Promise<void> }
}

interface ImageUploadProps {
  parcelId: string
  parcelName: string
  onResultChange: (hasResult: boolean) => void
}

const diagnosisStatusDetails: Record<
  Diagnosis['status'],
  { label: string; message: string | null; emptyMessage: string }
> = {
  confident: {
    label: 'Confident',
    message: null,
    emptyMessage: 'No disease predictions were returned for this photo.',
  },
  unsure: {
    label: 'Uncertain result',
    message: 'The model is unsure. Try a clear, well-lit close-up of a single leaf.',
    emptyMessage: 'No likely disease could be identified from this photo.',
  },
  invalid_image: {
    label: 'Photo could not be analyzed',
    message: 'Upload a clear JPEG or PNG photo showing a single leaf.',
    emptyMessage: 'There are no predictions because this photo could not be analyzed.',
  },
  crop_not_supported: {
    label: 'Crop not supported',
    message: 'Diagnosis is not available for this crop.',
    emptyMessage: 'There are no predictions because diagnosis is not available for this crop.',
  },
}

export function ImageUpload({ parcelId, parcelName, onResultChange }: ImageUploadProps) {
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [diagnosis, setDiagnosis] = useState<Diagnosis | null>(null)
  const [error, setError] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const diagnosisMutation = useCreateDiagnosis()
  const hasCropMismatch = diagnosis?.cropCheck === 'mismatch'

  function showDiagnosis(result: Diagnosis) {
    const update = () =>
      flushSync(() => {
        setDiagnosis(result)
        onResultChange(true)
      })
    const transitionDocument = document as ViewTransitionDocument

    if (
      transitionDocument.startViewTransition &&
      !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      transitionDocument.startViewTransition(update)
      return
    }

    setDiagnosis(result)
    onResultChange(true)
  }

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl)
      }
    }
  }, [previewUrl])

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const selectedFile = event.target.files?.[0] ?? null

    setDiagnosis(null)
    onResultChange(false)
    setError(null)

    if (!selectedFile) {
      setFile(null)
      setPreviewUrl(null)
      return
    }

    if (!['image/jpeg', 'image/png'].includes(selectedFile.type)) {
      setFile(null)
      setPreviewUrl(null)
      setError('Please select a JPEG or PNG image.')
      return
    }

    if (selectedFile.size > 10 * 1024 * 1024) {
      setFile(null)
      setPreviewUrl(null)
      setError('The image must be 10 MB or smaller.')
      return
    }

    setFile(selectedFile)
    setPreviewUrl(URL.createObjectURL(selectedFile))
  }

  function handleNewReview() {
    setDiagnosis(null)
    setFile(null)
    setPreviewUrl(null)
    setError(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
    onResultChange(false)
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!file) {
      setError('Please select an image first.')
      return
    }

    setError(null)

    try {
      const result = await diagnosisMutation.mutateAsync({ image: file, parcelId })
      showDiagnosis(result)
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : 'Unable to submit the image.')
    }
  }

  return (
    <section className={`upload-card${diagnosis ? ' has-result' : ''}`}>
      {!diagnosis && (
        <div className="upload-controls">
          <div className="upload-heading">
            <span className="diagnosis-step">02</span>
            <div>
              <h2 id="upload-title">Add a leaf photo</h2>
              <p className="upload-intro">Use a well-lit JPEG or PNG image, up to 10 MB.</p>
            </div>
          </div>

          <aside className="photo-tips" aria-labelledby="photo-tips-title">
            <h3 id="photo-tips-title">Photo tips</h3>
            <ul>
              <li>Photograph one leaf at a time.</li>
              <li>Use good, even light.</li>
              <li>Move close enough to show the leaf clearly.</li>
            </ul>
          </aside>

          <form className="upload-form" onSubmit={handleSubmit}>
            <label className="upload-dropzone" htmlFor="leaf-image">
              <span className="upload-icon" aria-hidden="true">
                ↑
              </span>
              <span className="upload-prompt">
                <strong>{file ? file.name : 'Choose a photo'}</strong>
                <span>{file ? 'Select another image' : 'Browse files or take a photo'}</span>
              </span>
              <input
                ref={fileInputRef}
                id="leaf-image"
                type="file"
                accept="image/jpeg,image/png"
                capture="environment"
                onChange={handleFileChange}
              />
            </label>

            {previewUrl && (
              <div className="preview-frame">
                <img src={previewUrl} alt="Selected leaf preview" />
              </div>
            )}

            <button
              className="diagnosis-submit"
              type="submit"
              disabled={!file || diagnosisMutation.isPending}
            >
              {diagnosisMutation.isPending ? 'Checking your photo...' : 'Submit for diagnosis'}
            </button>
          </form>

          {error && (
            <p className="feedback-message feedback-error" role="alert">
              {error}
            </p>
          )}
        </div>
      )}

      {diagnosis && (
        <section className="diagnosis-result" aria-label="Diagnosis result" aria-live="polite">
          <div className="diagnosis-result-top">
            {previewUrl && (
              <div className="diagnosis-result-image">
                <img src={previewUrl} alt="Leaf submitted for diagnosis" />
              </div>
            )}
            <div className="diagnosis-result-summary">
              <span className="result-label">DIAGNOSIS RESULT</span>
              <p className="result-parcel">
                Analyzed leaf from <strong>{parcelName}</strong>
              </p>
              <span className="result-crop">{diagnosis.crop ?? 'Crop not identified'}</span>
              <span
                className={`result-status result-status-${hasCropMismatch ? 'mismatch' : diagnosis.status}`}
              >
                {hasCropMismatch ? 'Crop mismatch' : diagnosisStatusDetails[diagnosis.status].label}
              </span>
              {hasCropMismatch ? (
                <p className="diagnosis-guidance diagnosis-guidance-mismatch" role="alert">
                  This photo does not look like the crop selected for this parcel. Check the
                  selected crop or upload a clear photo of that crop. Disease predictions are hidden
                  because a crop mismatch can make them unreliable.
                </p>
              ) : diagnosisStatusDetails[diagnosis.status].message ? (
                <p className={`diagnosis-guidance diagnosis-guidance-${diagnosis.status}`}>
                  {diagnosisStatusDetails[diagnosis.status].message}
                </p>
              ) : null}
            </div>
          </div>

          {!hasCropMismatch && (
            <div className="prediction-list">
              <h3 id="diagnosis-result-title">Most likely diseases</h3>
              {diagnosis.topPredictions.length > 0 ? (
                diagnosis.topPredictions.map((prediction, index) => {
                  const confidence = Math.round(prediction.probability * 100)
                  const barWidth = Math.min(100, Math.max(0, prediction.probability * 100))

                  return (
                    <div
                      className={`prediction-row${index === 0 ? ' prediction-row-top' : ''}`}
                      key={prediction.label}
                    >
                      <span className="prediction-name">
                        {prediction.disease.replaceAll('_', ' ')}
                      </span>
                      <span
                        className="prediction-bar"
                        role="progressbar"
                        aria-label={`${prediction.disease.replaceAll('_', ' ')} confidence`}
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-valuenow={confidence}
                      >
                        <span style={{ width: `${barWidth}%` }} />
                      </span>
                      <span className="prediction-percent">{confidence}%</span>
                    </div>
                  )
                })
              ) : (
                <p className="prediction-empty">
                  {diagnosisStatusDetails[diagnosis.status].emptyMessage}
                </p>
              )}
            </div>
          )}
          <button className="new-review-button" type="button" onClick={handleNewReview}>
            New review
          </button>
        </section>
      )}
    </section>
  )
}
