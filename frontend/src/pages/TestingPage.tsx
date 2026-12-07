
import { useState } from 'react'
import { FlaskConical, Loader2, Play, WandSparkles } from 'lucide-react'
import {
  generateUnitTests,
  runGeneratedTests,
  type GeneratedTestsResponse,
  type TestExecutionResponse,
} from '../services/api'
import type { RepositoryFileContent } from '../services/api'

interface Props {
  selectedFile: RepositoryFileContent | null
  repositoryPath: string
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
    : 'Test operation failed. Please try again.'
}

export default function TestingPage({
  selectedFile,
  repositoryPath,
  onOpenRepositories,
}: Props) {
  const [generating, setGenerating] = useState(false)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const [generated, setGenerated] = useState<GeneratedTestsResponse | null>(null)
  const [testCode, setTestCode] = useState('')
  const [execution, setExecution] = useState<TestExecutionResponse | null>(null)

  const filename = selectedFile?.filename.toLowerCase() ?? ''
  const isPython = filename.endsWith('.py')
  const isJava = filename.endsWith('.java')
  const isSupported = isPython || isJava

  const framework = isPython
    ? 'pytest'
    : isJava
      ? 'JUnit 5'
      : 'Unsupported file type'

  async function handleGenerate() {
    if (!selectedFile || !isSupported) return

    setGenerating(true)
    setError('')
    setGenerated(null)
    setTestCode('')
    setExecution(null)

    try {
      const result = await generateUnitTests(
        selectedFile.filename,
        selectedFile.content,
      )

      setGenerated(result)
      setTestCode(result.generated_tests)
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setGenerating(false)
    }
  }

  async function handleRun() {
    if (!selectedFile || !testCode.trim()) return

    if (!repositoryPath) {
      setError('Connect a repository before running tests.')
      return
    }

    if (!isSupported) {
      setError('Execution currently supports Python and Java files only.')
      return
    }

    setRunning(true)
    setError('')
    setExecution(null)

    try {
      const result = await runGeneratedTests(
        repositoryPath,
        selectedFile.filename,
        selectedFile.content,
        testCode,
      )

      setExecution(result)
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setRunning(false)
    }
  }

  return (
    <section className="space-y-5">
      <div className="rounded-xl border border-[var(--border)] bg-white p-6">
        <div className="mb-4 flex items-center gap-3">
          <div className="rounded-lg bg-[var(--accent-soft)] p-3 text-[var(--accent)]">
            <FlaskConical size={22} />
          </div>

          <div>
            <h3 className="font-semibold">Unit test generation</h3>
            <p className="text-sm text-[var(--text-secondary)]">
              Generate and execute tests for selected Python or Java source files.
            </p>
          </div>
        </div>

        {selectedFile ? (
          <>
            <div className="mb-4 rounded-lg bg-[var(--surface-hover)] p-3">
              <p className="break-all text-sm font-medium">
                {selectedFile.filename}
              </p>

              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Framework: {framework}
              </p>
            </div>

            <div className="flex flex-wrap gap-3">
              <button
                onClick={() => void handleGenerate()}
                disabled={generating || running || !isSupported}
                className="flex items-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-3 text-sm font-medium text-white hover:bg-[var(--accent-hover)] disabled:opacity-60"
              >
                {generating ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    Generating...
                  </>
                ) : (
                  <>
                    <WandSparkles size={16} />
                    Generate tests
                  </>
                )}
              </button>

              <button
                onClick={() => void handleRun()}
                disabled={
                  !generated ||
                  !isSupported ||
                  running ||
                  generating ||
                  !testCode.trim()
                }
                className="flex items-center gap-2 rounded-lg border border-[var(--border)] px-5 py-3 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50"
              >
                {running ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    Running...
                  </>
                ) : (
                  <>
                    <Play size={16} />
                    Run {isPython ? 'Python' : 'Java'} tests
                  </>
                )}
              </button>
            </div>

            {isJava && (
              <p className="mt-3 text-xs text-amber-700">
                Java execution currently supports standalone Java 17 source files
                and JUnit 5 tests. Maven, Gradle and Spring Boot project
                dependencies are not yet supported.
              </p>
            )}

            {!isSupported && (
              <p className="mt-3 text-xs text-amber-700">
                Test generation and execution currently support Python (.py)
                and Java (.java) files only.
              </p>
            )}
          </>
        ) : (
          <div className="rounded-lg border border-dashed border-[var(--border)] p-6 text-center">
            <p className="text-sm font-medium">No source file selected</p>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Connect a repository and select a Python or Java file first.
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

      {generated && (
        <div className="rounded-xl border border-[var(--border)] bg-white p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-semibold">Generated test code</h3>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                {generated.framework} · Not automatically executed
              </p>
            </div>

            <span className="rounded-full bg-[var(--accent-soft)] px-3 py-1 text-xs text-[var(--accent)]">
              Review before running
            </span>
          </div>

          <textarea
            value={testCode}
            onChange={(event) => setTestCode(event.target.value)}
            spellCheck={false}
            rows={18}
            className="w-full resize-y rounded-lg bg-[#202820] p-4 font-mono text-xs leading-6 text-[#e2e8df] outline-none"
          />

          <p className="mt-2 text-xs text-[var(--text-secondary)]">
            Review and edit the generated tests before execution. Tests run
            inside a restricted Docker container.
          </p>
        </div>
      )}

      {execution && (
        <div className="rounded-xl border border-[var(--border)] bg-white p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h3 className="font-semibold">Test execution result</h3>

            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                execution.passed
                  ? 'bg-green-100 text-green-800'
                  : 'bg-red-100 text-red-700'
              }`}
            >
              {execution.passed
                ? 'Passed'
                : execution.timed_out
                  ? 'Timed out'
                  : 'Failed'}
            </span>
          </div>

          <p className="mb-3 text-xs text-[var(--text-secondary)]">
            Exit code: {execution.exit_code ?? 'Unavailable'}
          </p>

          <pre className="max-h-[420px] overflow-auto rounded-lg bg-[#202820] p-4 text-xs leading-6 text-[#e2e8df]">
            {execution.output || 'No output returned.'}
          </pre>
        </div>
      )}
    </section>
  )
}
