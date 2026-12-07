
import { useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  FileCode2,
  GitPullRequest,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react'

import {
  applyCodePatch,
  generateCodePatch,
  type GeneratedPatchResponse,
  type RepositoryFileContent,
} from '../services/api'

interface PatchAssistantPageProps {
  selectedFile: RepositoryFileContent | null
  repositoryPath: string
  onOpenRepositories: () => void
  onPatchApplied: () => Promise<void>
}

export default function PatchAssistantPage({
  selectedFile,
  repositoryPath,
  onOpenRepositories,
  onPatchApplied,
}: PatchAssistantPageProps) {
  const [instruction, setInstruction] = useState('')
  const [proposal, setProposal] = useState<GeneratedPatchResponse | null>(null)
  const [generating, setGenerating] = useState(false)
  const [applying, setApplying] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showReplacement, setShowReplacement] = useState(false)

  const canGenerate =
    Boolean(selectedFile) &&
    Boolean(repositoryPath) &&
    Boolean(instruction.trim()) &&
    !generating &&
    !applying

  function resetMessages() {
    setError('')
    setSuccess('')
  }

  async function handleGeneratePatch() {
    if (!selectedFile || !repositoryPath || !instruction.trim()) {
      return
    }

    resetMessages()
    setProposal(null)
    setShowReplacement(false)
    setGenerating(true)

    try {
      const result = await generateCodePatch(
        repositoryPath,
        selectedFile.filename,
        instruction.trim(),
      )

      if (!result.replacement_code.trim()) {
        throw new Error('The AI returned an empty replacement file.')
      }

      setProposal(result)
    } catch (err) {
      const message =
        err instanceof Error ? err.message : 'Could not generate the patch.'

      setError(message)
    } finally {
      setGenerating(false)
    }
  }

  async function handleApplyPatch() {
    if (!selectedFile || !repositoryPath || !proposal || applying) {
      return
    }

    const confirmed = window.confirm(
      `Apply the proposed changes to ${proposal.filename}?\n\n` +
        'This will replace the current file contents. Make sure you have reviewed the diff.',
    )

    if (!confirmed) {
      return
    }

    resetMessages()
    setApplying(true)

    try {
      const result = await applyCodePatch(
        repositoryPath,
        proposal.filename,
        proposal.replacement_code,
        proposal.original_sha256,
      )

      if (!result.success) {
        throw new Error('The backend did not confirm patch application.')
      }

      setSuccess(result.message)
      setProposal(null)
      setInstruction('')
      setShowReplacement(false)

      await onPatchApplied()
    } catch (err) {
      const message =
        err instanceof Error ? err.message : 'Could not apply the patch.'

      setError(message)
    } finally {
      setApplying(false)
    }
  }

  function handleRejectPatch() {
    setProposal(null)
    setShowReplacement(false)
    resetMessages()
  }

  function handleInstructionChange(value: string) {
    setInstruction(value)

    // A changed request must not leave an old proposal available for approval.
    if (proposal) {
      setProposal(null)
      setShowReplacement(false)
    }

    resetMessages()
  }

  if (!selectedFile) {
    return (
      <div className="mx-auto max-w-4xl">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-violet-50 text-violet-600 dark:bg-violet-500/10 dark:text-violet-400">
            <FileCode2 size={26} />
          </div>

          <h2 className="text-xl font-semibold text-slate-900 dark:text-white">
            Select a source file first
          </h2>

          <p className="mx-auto mt-2 max-w-md text-sm text-slate-500 dark:text-slate-400">
            Connect a repository and open a source file before generating an AI
            patch.
          </p>

          <button
            onClick={onOpenRepositories}
            className="mt-6 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-violet-700"
          >
            Open repositories
          </button>
        </div>
      </div>
    )
  }

  if (!repositoryPath) {
    return (
      <div className="rounded-2xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-300">
        Connect a repository before generating or applying patches.
        <button
          onClick={onOpenRepositories}
          className="ml-2 font-semibold underline"
        >
          Open repositories
        </button>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-50 text-violet-600 dark:bg-violet-500/10 dark:text-violet-400">
            <GitPullRequest size={21} />
          </div>

          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">
              AI Patch Assistant
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Generate, review, and explicitly approve code changes.
            </p>
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
              Selected source file
            </p>
            <div className="mt-1 flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-200">
              <FileCode2 size={16} className="text-violet-500" />
              <span className="break-all">{selectedFile.filename}</span>
            </div>
          </div>

          <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            {selectedFile.size_bytes.toLocaleString()} bytes
          </span>
        </div>

        <label
          htmlFor="patch-instruction"
          className="mb-2 block text-sm font-medium text-slate-700 dark:text-slate-300"
        >
          Describe the code change
        </label>

        <textarea
          id="patch-instruction"
          value={instruction}
          onChange={(event) => handleInstructionChange(event.target.value)}
          placeholder="Example: Add input validation to this function and handle invalid values without changing its existing successful behavior."
          rows={5}
          maxLength={2000}
          disabled={generating || applying}
          className="w-full resize-y rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-800 outline-none transition placeholder:text-slate-400 focus:border-violet-400 focus:ring-2 focus:ring-violet-100 disabled:cursor-not-allowed disabled:opacity-60 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:focus:border-violet-500 dark:focus:ring-violet-500/10"
        />

        <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-slate-400">
            {instruction.length}/2000 characters
          </p>

          <button
            onClick={handleGeneratePatch}
            disabled={!canGenerate}
            className="inline-flex items-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {generating ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                Generating patch...
              </>
            ) : (
              <>
                <Sparkles size={16} />
                Generate patch
              </>
            )}
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-300">
          <AlertCircle size={18} className="mt-0.5 shrink-0" />
          <div>
            <p className="font-semibold">Operation failed</p>
            <p className="mt-1 break-words">{error}</p>
            {error.includes('changed since this patch was generated') && (
              <p className="mt-2">
                Generate a fresh patch against the latest file contents.
              </p>
            )}
          </div>
        </div>
      )}

      {success && (
        <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/30 dark:text-emerald-300">
          <CheckCircle2 size={18} className="mt-0.5 shrink-0" />
          <div>
            <p className="font-semibold">Patch applied</p>
            <p className="mt-1">{success}</p>
          </div>
        </div>
      )}

      {proposal && (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 p-5 dark:border-slate-800">
            <div>
              <h2 className="font-semibold text-slate-900 dark:text-white">
                Review proposed patch
              </h2>
              <p className="mt-1 break-all text-xs text-slate-500 dark:text-slate-400">
                {proposal.filename}
              </p>
            </div>

            <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-700 dark:bg-amber-500/10 dark:text-amber-300">
              <ShieldCheck size={14} />
              Awaiting approval
            </span>
          </div>

          <div className="p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-300">
                Unified diff
              </h3>

              <button
                onClick={() => setShowReplacement((value) => !value)}
                className="text-xs font-medium text-violet-600 hover:text-violet-700 dark:text-violet-400"
              >
                {showReplacement
                  ? 'Show unified diff'
                  : 'Show complete replacement'}
              </button>
            </div>

            <pre className="max-h-[520px] overflow-auto rounded-xl bg-slate-950 p-4 text-xs leading-6 text-slate-200">
              <code>
                {showReplacement
                  ? proposal.replacement_code
                  : proposal.diff || 'No differences were generated.'}
              </code>
            </pre>

            <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs leading-5 text-amber-800 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-300">
              <strong>Review before applying.</strong> AI-generated code may
              contain mistakes. Review the complete replacement and test the
              result after applying. The original file has not been changed yet.
            </div>

            <div className="mt-5 flex flex-wrap justify-end gap-3">
              <button
                onClick={handleRejectPatch}
                disabled={applying}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <X size={16} />
                Reject patch
              </button>

              <button
                onClick={handleApplyPatch}
                disabled={applying || generating}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {applying ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    Applying...
                  </>
                ) : (
                  <>
                    <CheckCircle2 size={16} />
                    Approve & Apply
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {!proposal && !generating && !success && (
        <div className="rounded-xl border border-dashed border-slate-300 p-6 text-center dark:border-slate-700">
          <RefreshCw
            size={22}
            className="mx-auto mb-2 text-slate-400"
          />
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Your proposed code changes will appear here for review.
          </p>
        </div>
      )}
    </div>
  )
}
