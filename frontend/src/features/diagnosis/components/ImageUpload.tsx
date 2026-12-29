import { useEffect, useState } from 'react'
import { flushSync } from 'react-dom'
import { Button } from '../../../components'
import { ApiError } from '../../../lib/apiClient'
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
  onSubmittingChange: (isSubmitting: boolean) => void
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

function CameraIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M4 7h3l1.5-2h7L17 7h3v12H4z" strokeLinejoin="round" />
      <circle cx="12" cy="13" r="3" />
    </svg>
  )
}

function UploadForm({
  file,
  previewUrl,
  isPending,
  onSelectFile,
  onSubmit,
}: {
  file: File | null
  previewUrl: string | null
  isPending: boolean
  onSelectFile: (file: File | null) => void
  onSubmit: (event: React.FormEvent<HTMLFormElement>) => void
}) {
  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    onSelectFile(event.target.files?.[0] ?? null)
    event.target.value = ''
  }

  function handleDrop(event: React.DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    if (!isPending) onSelectFile(event.dataTransfer.files[0] ?? null)
  }

  return (
    <form className="upload-form" onSubmit={onSubmit}>
      <label
        className="upload-dropzone"
        onDragOver={(event) => event.preventDefault()}
        onDrop={handleDrop}
      >
        <span className="upload-icon">
          <CameraIcon />
        </span>
        <span className="upload-prompt">
          <strong>{file ? file.name : 'Drop a leaf photo here'}</strong>
          <span>or choose a file · JPEG or PNG, up to 10 MB</span>
        </span>
        <input
          aria-label="Choose a photo"
          type="file"
          accept="image/jpeg,image/png"
          disabled={isPending}
          onChange={handleFileChange}
        />
      </label>

      <div className="upload-mobile-actions">
        <label className="upload-camera">
          <span className="upload-icon">
            <CameraIcon />
          </span>
          <strong>{file ? file.name : 'Take a photo'}</strong>
          <input
            aria-label="Take a photo"
            type="file"
            accept="image/jpeg,image/png"
            capture="environment"
            disabled={isPending}
            onChange={handleFileChange}
          />
        </label>
        <label className="upload-gallery">
          Choose from gallery
          <input
            aria-label="Choose from gallery"
            type="file"
            accept="image/jpeg,image/png"
            disabled={isPending}
            onChange={handleFileChange}
          />
        </label>
      </div>

      {previewUrl && (
        <div className="preview-frame">
          <img src={previewUrl} alt="Selected leaf preview" />
        </div>
      )}
      <p className="upload-format">JPEG or PNG, up to 10 MB.</p>
      <p className="upload-tip">
        For a clear result, photograph one leaf, close up, in even light.
      </p>
      <Button className="diagnosis-submit" type="submit" disabled={!file || isPending}>
        {isPending ? 'Checking your photo...' : 'Check this leaf'}
      </Button>
    </form>
  )
}

function DiagnosisResult({
  diagnosis,
  parcelName,
  previewUrl,
  onNewReview,
}: {
  diagnosis: Diagnosis
  parcelName: string
  previewUrl: string | null
  onNewReview: () => void
}) {
  const hasCropMismatch = diagnosis?.cropCheck === 'mismatch'

  return (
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
              This photo does not look like the crop selected for this parcel. Check the selected
              crop or upload a clear photo of that crop. Disease predictions are hidden because a
              crop mismatch can make them unreliable.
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
                  <span className="prediction-name">{prediction.disease.replaceAll('_', ' ')}</span>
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
      <Button className="new-review-button" variant="secondary" onClick={onNewReview}>
        New review
      </Button>
    </section>
  )
}

function getUploadErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 400) return 'Please choose a valid JPEG or PNG image and try again.'
    if (error.status === 404) return 'This parcel is no longer available. Choose another parcel.'
    if (error.status === 413) return 'The image must be 10 MB or smaller.'
  }
  return 'Unable to submit the image. Please try again.'
}

export function ImageUpload({
  parcelId,
  parcelName,
  onResultChange,
  onSubmittingChange,
}: ImageUploadProps) {
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [diagnosis, setDiagnosis] = useState<{ result: Diagnosis; parcelName: string } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const diagnosisMutation = useCreateDiagnosis()

  function updateSubmitting(value: boolean) {
    setIsSubmitting(value)
    onSubmittingChange(value)
  }

  function showDiagnosis(result: Diagnosis, submittedParcelName: string) {
    const update = () => {
      setDiagnosis({ result, parcelName: submittedParcelName })
      onResultChange(true)
      updateSubmitting(false)
    }
    const transitionDocument = document as ViewTransitionDocument

    if (
      transitionDocument.startViewTransition &&
      !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      transitionDocument.startViewTransition(() => flushSync(update))
      return
    }

    update()
  }

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl)
      }
    }
  }, [previewUrl])

  function handleFileChange(selectedFile: File | null) {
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
    onResultChange(false)
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (isSubmitting) return
    if (!file) {
      setError('Please select an image first.')
      return
    }

    setError(null)
    updateSubmitting(true)

    try {
      const result = await diagnosisMutation.mutateAsync({ image: file, parcelId })
      showDiagnosis(result, parcelName)
    } catch (submitError) {
      setError(getUploadErrorMessage(submitError))
      updateSubmitting(false)
    }
  }

  return (
    <section className={`upload-card${diagnosis ? ' has-result' : ''}`}>
      {!diagnosis && (
        <div className="upload-controls">
          <UploadForm
            file={file}
            previewUrl={previewUrl}
            isPending={isSubmitting}
            onSelectFile={handleFileChange}
            onSubmit={handleSubmit}
          />

          {error && (
            <p className="feedback-message feedback-error" role="alert">
              {error}
            </p>
          )}
        </div>
      )}

      {diagnosis && (
        <DiagnosisResult
          diagnosis={diagnosis.result}
          parcelName={diagnosis.parcelName}
          previewUrl={previewUrl}
          onNewReview={handleNewReview}
        />
      )}
    </section>
  )
}
