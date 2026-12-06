
import { useState } from 'react'
import { Loader2, ShieldCheck, AlertTriangle, FileCode2 } from 'lucide-react'
import { reviewCode, type ReviewFinding } from '../services/api'
import type { RepositoryFileContent } from '../services/api'

interface Props {
  selectedFile: RepositoryFileContent | null
  onOpenRepositories: () => void
}

function getErrorMessage(error: unknown): string {
  if (typeof error === 'object' && error !== null && 'response' in error) {
    const response = (error as {
      response?: { data?: { detail?: string } }
    }).response

    if (response?.data?.detail) return response.data.detail
  }

  return error instanceof Error
    ? error.message
    : 'Code review failed. Please try again.'
}

function severityClass(severity: string) {
  if (severity === 'High') return 'bg-red-100 text-red-700'
  if (severity === 'Medium') return 'bg-amber-100 text-amber-800'
  return 'bg-blue-100 text-blue-700'
}

export default function CodeReviewPage({
  selectedFile,
  onOpenRepositories,
}: Props) {
  const [reviewing, setReviewing] = useState(false)
  const [error, setError] = useState('')
  const [summary, setSummary] = useState('')
  const [findings, setFindings] = useState<ReviewFinding[]>([])
  const [reviewedFilename, setReviewedFilename] = useState('')

  async function handleReview() {
    if (!selectedFile) return

    setReviewing(true)
    setError('')
    setSummary('')
    setFindings([])
    setReviewedFilename('')

    try {
      const result = await reviewCode(
        selectedFile.filename,
        selectedFile.content,
      )

      setSummary(result.review.summary)
      setFindings(result.review.findings)
      setReviewedFilename(result.filename)
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setReviewing(false)
    }
  }

  return (
    <section className="space-y-5">
      <div className="rounded-xl border border-[var(--border)] bg-white p-6">
        <div className="mb-4 flex items-center gap-3">
          <div className="rounded-lg bg-[var(--accent-soft)] p-3 text-[var(--accent)]">
            <ShieldCheck size={22} />
          </div>

          <div>
            <h3 className="font-semibold">AI code review</h3>
            <p className="text-sm text-[var(--text-secondary)]">
              Identify potential bugs, security concerns and maintainability issues.
            </p>
          </div>
        </div>

        {selectedFile ? (
          <>
            <div className="mb-4 flex items-center gap-2 rounded-lg bg-[var(--surface-hover)] p-3 text-sm">
              <FileCode2 size={17} className="text-[var(--accent)]" />
              <span className="break-all font-medium">
                {selectedFile.filename}
              </span>
              <span className="ml-auto shrink-0 text-xs text-[var(--text-secondary)]">
                {selectedFile.content.length.toLocaleString()} characters
              </span>
            </div>

            <p className="mb-4 text-xs text-[var(--text-secondary)]">
              The review uses the currently selected file from your connected repository.
              Select another file from Repositories to review it instead.
            </p>

            <button
              onClick={() => void handleReview()}
              disabled={reviewing}
              className="flex items-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-3 text-sm font-medium text-white hover:bg-[var(--accent-hover)] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {reviewing ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  Reviewing code...
                </>
              ) : (
                <>
                  <ShieldCheck size={16} />
                  Review selected file
                </>
              )}
            </button>
          </>
        ) : (
          <div className="rounded-lg border border-dashed border-[var(--border)] p-6 text-center">
            <FileCode2 size={28} className="mx-auto mb-3 text-[var(--text-secondary)]" />
            <p className="text-sm font-medium">No source file selected</p>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Connect a repository and select a source file first.
            </p>
            <button
              onClick={onOpenRepositories}
              className="mt-4 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm text-white"
            >
              Open repositories
            </button>
          </div>
        )}

        {error && (
          <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}
      </div>

      {reviewedFilename && (
        <div className="space-y-4">
          <div className="rounded-xl border border-[var(--border)] bg-white p-6">
            <p className="mb-2 text-xs text-[var(--text-secondary)]">
              Review completed for {reviewedFilename}
            </p>
            <h3 className="mb-3 font-semibold">Review summary</h3>
            <p className="whitespace-pre-wrap text-sm leading-7">
              {summary || 'No summary was returned.'}
            </p>
            <p className="mt-4 text-xs text-[var(--text-secondary)]">
              Findings: {findings.length}
            </p>
          </div>

          {findings.length === 0 ? (
            <div className="rounded-xl border border-[var(--border)] bg-white p-6">
              <p className="text-sm font-medium">No actionable findings returned.</p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                This does not prove the file is bug-free. It means the review did not identify an actionable issue.
              </p>
            </div>
          ) : (
            findings.map((finding, index) => (
              <FindingCard key={`${finding.location}-${index}`} finding={finding} />
            ))
          )}
        </div>
      )}
    </section>
  )
}

function FindingCard({ finding }: { finding: ReviewFinding }) {
  return (
    <article className="rounded-xl border border-[var(--border)] bg-white p-5">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className={`rounded-full px-3 py-1 text-xs font-semibold ${severityClass(finding.severity)}`}>
          {finding.severity}
        </span>
        <span className="text-xs text-[var(--text-secondary)]">
          {finding.category}
        </span>
      </div>

      <h4 className="font-semibold">{finding.issue}</h4>

      <p className="mt-2 text-xs text-[var(--text-secondary)]">
        Location: {finding.location}
      </p>

      <div className="mt-4 space-y-3 text-sm leading-6">
        <div>
          <p className="mb-1 text-xs font-semibold uppercase text-[var(--text-secondary)]">
            Evidence
          </p>
          <p className="whitespace-pre-wrap">{finding.evidence}</p>
        </div>

        <div>
          <p className="mb-1 text-xs font-semibold uppercase text-[var(--text-secondary)]">
            Explanation
          </p>
          <p className="whitespace-pre-wrap">{finding.explanation}</p>
        </div>

        <div className="rounded-lg bg-[var(--surface-hover)] p-4">
          <p className="mb-1 flex items-center gap-2 text-xs font-semibold uppercase text-[var(--accent)]">
            <AlertTriangle size={14} />
            Suggested fix
          </p>
          <p className="whitespace-pre-wrap">{finding.suggested_fix}</p>
        </div>
      </div>
    </article>
  )
}
