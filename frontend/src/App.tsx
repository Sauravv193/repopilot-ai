import { useMemo, useState } from 'react'
import {
  Activity,
  Bot,
  CheckCircle2,
  Code2,
  FlaskConical,
  FileCode2,
  FolderGit2,
  GitBranch,
  LayoutDashboard,
  Loader2,
  MessageSquare,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react'

import {
  askRepository,
  connectRepository,
  getRepositoryFile,
  indexRepository,
  type RepositoryFile,
  type RepositoryFileContent,
  type RepositoryAnswer,
} from './services/api'
import PatchAssistantPage from './pages/PatchAssistantPage'
import CodeReviewPage from './pages/CodeReviewPage'
import TestingPage from './pages/TestingPage'
type Page = 'overview' | 'repositories' | 'ask' | 'reviews' | 'testing'| 'patches'

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function getErrorMessage(error: unknown) {
  if (
    typeof error === 'object' &&
    error !== null &&
    'response' in error
  ) {
    const response = (error as {
      response?: { data?: { detail?: string } }
    }).response

    if (response?.data?.detail) return response.data.detail
  }

  if (error instanceof Error) return error.message

  return 'Something went wrong. Please try again.'
}

export default function App() {
  const [page, setPage] = useState<Page>('overview')

  const [repositoryPath, setRepositoryPath] = useState(
    'C:\\Users\\KIIT\\Desktop\\repopilot-ai',
  )

  const [connectedPath, setConnectedPath] = useState('')
  const [files, setFiles] = useState<RepositoryFile[]>([])

  const [selectedFile, setSelectedFile] =
    useState<RepositoryFileContent | null>(null)

  const [search, setSearch] = useState('')
  const [connecting, setConnecting] = useState(false)
  const [openingFile, setOpeningFile] = useState(false)

  const [error, setError] = useState('')
  const [fileError, setFileError] = useState('')

  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [answer, setAnswer] = useState<RepositoryAnswer | null>(null)
  const [askError, setAskError] = useState('')

  const [indexing, setIndexing] = useState(false)
  const [indexingError, setIndexingError] = useState('')
  const [indexingProgress, setIndexingProgress] = useState(0)
  const [indexedChunks, setIndexedChunks] = useState(0)

  const filteredFiles = useMemo(() => {
    const query = search.trim().toLowerCase()

    if (!query) return files

    return files.filter((file) =>
      file.path.toLowerCase().includes(query),
    )
  }, [files, search])

  async function handleConnect() {
    const path = repositoryPath.trim()

    if (!path) {
      setError('Enter a valid repository folder path.')
      return
    }

    setConnecting(true)
    setError('')
    setFileError('')
    setAskError('')
    setIndexingError('')
    setSelectedFile(null)
    setAnswer(null)
    setIndexedChunks(0)
    setIndexingProgress(0)

    try {
      const result = await connectRepository(path)

      setFiles(result.files)
      setConnectedPath(path)
      setPage('repositories')
    } catch (err) {
      setError(getErrorMessage(err))
      setFiles([])
      setConnectedPath('')
    } finally {
      setConnecting(false)
    }
  }

  async function handleOpenFile(file: RepositoryFile) {
    if (!connectedPath) return

    setOpeningFile(true)
    setFileError('')
    setSelectedFile(null)

    try {
      const result = await getRepositoryFile(
        connectedPath,
        file.path,
      )

      setSelectedFile(result)
    } catch (err) {
      setFileError(getErrorMessage(err))
    } finally {
      setOpeningFile(false)
    }
  }

  async function handleAsk() {
    if (!connectedPath) {
      setAskError('Please connect a repository first.')
      return
    }

    const trimmedQuestion = question.trim()

    if (!trimmedQuestion) {
      setAskError('Please enter a question.')
      return
    }

    setAsking(true)
    setAskError('')
    setAnswer(null)

    try {
      const response = await askRepository(
        connectedPath,
        trimmedQuestion,
      )

      setAnswer(response)
    } catch (err) {
      setAskError(getErrorMessage(err))
    } finally {
      setAsking(false)
    }
  }

  async function handleIndexRepository() {
    if (!connectedPath) {
      setIndexingError('Please connect a repository first.')
      return
    }

    setIndexing(true)
    setIndexingError('')
    setIndexingProgress(0)
    setIndexedChunks(0)
    setAnswer(null)
    setAskError('')

    try {
      const result = await indexRepository(
        connectedPath,
        (chunksSaved) => {
          setIndexingProgress(chunksSaved)
        },
      )

      setIndexedChunks(result.chunksSaved)
    } catch (err) {
      setIndexingError(getErrorMessage(err))
    } finally {
      setIndexing(false)
    }
  }

  const navigation = [
    {
      id: 'overview' as Page,
      label: 'Overview',
      icon: LayoutDashboard,
    },
    {
      id: 'repositories' as Page,
      label: 'Repositories',
      icon: FolderGit2,
    },
    {
      id: 'ask' as Page,
      label: 'Ask Repository',
      icon: MessageSquare,
    },   
    {
      id: 'testing' as Page,
      label: 'Test Generation',
      icon: FlaskConical,
    },
    {
      id: 'reviews' as Page,
      label: 'Code Reviews',
      icon: ShieldCheck,
    },
    {
      id: 'patches' as Page,
      label: 'AI Patch Assistant',
      icon: GitBranch,
    },
  ]

    const pageTitle =
    page === 'overview'
      ? 'Overview'
      : page === 'repositories'
        ? 'Repositories'
        : page === 'ask'
          ? 'Ask Repository'
          : page === 'reviews'
            ? 'Code Reviews'
            : page === 'testing'
              ? 'Test Generation'
              : page === 'patches'
                ? 'AI Patch Assistant'
                : 'Overview'
              

  return (
    <div className="flex min-h-screen bg-[var(--canvas)] text-[var(--text-primary)]">

      {/* Sidebar */}
      <aside className="flex w-64 shrink-0 flex-col border-r border-[var(--border)] bg-[var(--sidebar)] px-5 py-6">

        <div className="mb-10 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent)] text-white">
            <Bot size={22} />
          </div>

          <div>
            <h1 className="text-lg font-semibold tracking-tight">
              RepoPilot
            </h1>
            <p className="text-xs text-[var(--text-secondary)]">
              Software engineering assistant
            </p>
          </div>
        </div>

        <p className="mb-3 px-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--text-secondary)]">
          Workspace
        </p>

        <nav className="space-y-1">
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setPage(id)}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition ${
                page === id
                  ? 'bg-white font-medium text-[var(--accent)] shadow-sm'
                  : 'text-[var(--text-secondary)] hover:bg-white/60 hover:text-[var(--text-primary)]'
              }`}
            >
              <Icon size={18} />
              {label}
            </button>
          ))}
        </nav>

        <div className="mt-auto rounded-xl border border-[var(--border)] bg-white/70 p-4">
          <div className="mb-2 flex items-center gap-2 text-sm font-medium">
            <Activity size={16} className="text-[var(--accent)]" />
            Local environment
          </div>

          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
            <span className="h-2 w-2 rounded-full bg-green-600" />
            Backend connection configured
          </div>

          <p className="mt-2 break-all text-[11px] text-[var(--text-secondary)]">
            {connectedPath || 'No repository connected'}
          </p>
        </div>
      </aside>

      {/* Main content */}
      <main className="min-w-0 flex-1 px-8 py-8">

        <header className="mb-8 flex items-center justify-between">
          <div>
            <p className="mb-1 text-xs text-[var(--text-secondary)]">
              Workspace / {pageTitle}
            </p>

            <h2 className="text-2xl font-semibold tracking-tight">
              {pageTitle}
            </h2>
          </div>

          <div className="flex items-center gap-2 rounded-full border border-[var(--border)] bg-white px-3 py-2 text-xs text-[var(--text-secondary)]">
            <span className="h-2 w-2 rounded-full bg-green-600" />
            Development mode
          </div>
        </header>

        {/* Overview */}
        {page === 'overview' && (
          <section className="space-y-6">

            <div className="rounded-2xl bg-[var(--accent)] p-8 text-white">
              <div className="max-w-2xl">

                <div className="mb-4 flex items-center gap-2 text-sm text-white/75">
                  <Sparkles size={16} />
                  Your development workspace
                </div>

                <h3 className="mb-3 text-3xl font-semibold tracking-tight">
                  Understand your codebase.
                  <br />
                  Work with more clarity.
                </h3>

                <p className="mb-6 max-w-xl text-sm leading-6 text-white/80">
                  Connect a repository to explore source files,
                  understand code, and run AI-assisted reviews.
                </p>

                <button
                  onClick={() => setPage('repositories')}
                  className="rounded-lg bg-white px-4 py-2.5 text-sm font-medium text-[var(--accent)] transition hover:bg-white/90"
                >
                  Open repositories
                </button>
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-3">
              {[
                {
                  label: 'Connected repositories',
                  value: connectedPath ? '1' : '0',
                  note: connectedPath
                    ? 'Local repository connected'
                    : 'No repository connected',
                  icon: GitBranch,
                },
                {
                  label: 'Discovered files',
                  value: String(files.length),
                  note: 'Supported source files',
                  icon: FileCode2,
                },
                {
                  label: 'AI reviews',
                  value: '—',
                  note: 'No frontend reviews yet',
                  icon: ShieldCheck,
                },
              ].map(({ label, value, note, icon: Icon }) => (
                <div
                  key={label}
                  className="rounded-xl border border-[var(--border)] bg-white p-5"
                >
                  <div className="mb-4 flex items-center justify-between">
                    <p className="text-sm text-[var(--text-secondary)]">
                      {label}
                    </p>

                    <Icon
                      size={18}
                      className="text-[var(--accent)]"
                    />
                  </div>

                  <p className="text-2xl font-semibold">{value}</p>

                  <p className="mt-1 text-xs text-[var(--text-secondary)]">
                    {note}
                  </p>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Repositories */}
        {page === 'repositories' && (
          <section className="space-y-5">

            <div className="rounded-xl border border-[var(--border)] bg-white p-5">
              <div className="mb-4">
                <h3 className="font-semibold">
                  Connect a local repository
                </h3>

                <p className="mt-1 text-sm text-[var(--text-secondary)]">
                  Enter the absolute path of a folder on this computer.
                </p>
              </div>

              <div className="flex flex-col gap-3 sm:flex-row">
                <input
                  value={repositoryPath}
                  onChange={(event) =>
                    setRepositoryPath(event.target.value)
                  }
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') {
                      void handleConnect()
                    }
                  }}
                  placeholder="C:\Users\YourName\Projects\my-repository"
                  className="min-w-0 flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface-hover)] px-4 py-3 text-sm outline-none transition focus:border-[var(--accent)]"
                />

                <button
                  onClick={() => void handleConnect()}
                  disabled={connecting}
                  className="flex items-center justify-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-3 text-sm font-medium text-white transition hover:bg-[var(--accent-hover)] disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {connecting ? (
                    <>
                      <Loader2 size={16} className="animate-spin" />
                      Connecting
                    </>
                  ) : (
                    <>
                      <FolderGit2 size={16} />
                      Connect repository
                    </>
                  )}
                </button>
              </div>

              {error && (
                <p className="mt-3 text-sm text-red-700">
                  {error}
                </p>
              )}
            </div>

            {connectedPath && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-white px-5 py-4">

                <div className="flex min-w-0 items-center gap-3">
                  <div className="rounded-lg bg-[var(--accent-soft)] p-2 text-[var(--accent)]">
                    <CheckCircle2 size={20} />
                  </div>

                  <div className="min-w-0">
                    <p className="text-sm font-medium">
                      Repository connected
                    </p>

                    <p className="truncate text-xs text-[var(--text-secondary)]">
                      {connectedPath}
                    </p>
                  </div>
                </div>

                <span className="whitespace-nowrap rounded-full bg-[var(--accent-soft)] px-3 py-1.5 text-xs font-medium text-[var(--accent)]">
                  {files.length} files discovered
                </span>
              </div>
            )}

            {connectedPath && (
              <div className="grid min-h-[520px] gap-5 xl:grid-cols-[minmax(260px,0.8fr)_minmax(0,1.7fr)]">

                {/* File list */}
                <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-white">

                  <div className="border-b border-[var(--border)] p-4">
                    <div className="mb-3 flex items-center justify-between">
                      <h3 className="text-sm font-semibold">
                        Source files
                      </h3>

                      <span className="text-xs text-[var(--text-secondary)]">
                        {filteredFiles.length} shown
                      </span>
                    </div>

                    <div className="flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-hover)] px-3">
                      <Search
                        size={15}
                        className="text-[var(--text-secondary)]"
                      />

                      <input
                        value={search}
                        onChange={(event) =>
                          setSearch(event.target.value)
                        }
                        placeholder="Search files..."
                        className="w-full bg-transparent py-2.5 text-xs outline-none"
                      />

                      {search && (
                        <button
                          onClick={() => setSearch('')}
                          aria-label="Clear search"
                        >
                          <X size={14} />
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="max-h-[620px] overflow-y-auto p-2">
                    {filteredFiles.map((file) => (
                      <button
                        key={file.path}
                        onClick={() => void handleOpenFile(file)}
                        className={`mb-1 flex w-full items-center gap-3 rounded-lg px-3 py-3 text-left transition ${
                          selectedFile?.filename === file.path
                            ? 'bg-[var(--accent-soft)]'
                            : 'hover:bg-[var(--surface-hover)]'
                        }`}
                      >
                        <FileCode2
                          size={17}
                          className="shrink-0 text-[var(--accent)]"
                        />

                        <span className="min-w-0 flex-1">
                          <span className="block break-all text-xs font-medium">
                            {file.path}
                          </span>

                          <span className="mt-1 block text-[10px] text-[var(--text-secondary)]">
                            {formatSize(file.size_bytes)}
                          </span>
                        </span>
                      </button>
                    ))}

                    {filteredFiles.length === 0 && (
                      <p className="p-5 text-center text-xs text-[var(--text-secondary)]">
                        No matching source files.
                      </p>
                    )}
                  </div>
                </div>

                {/* Code viewer */}
                <div className="min-w-0 overflow-hidden rounded-xl border border-[var(--border)] bg-white">

                  <div className="flex items-center justify-between gap-3 border-b border-[var(--border)] px-5 py-4">
                    <div className="flex min-w-0 items-center gap-2">
                      <Code2
                        size={17}
                        className="shrink-0 text-[var(--accent)]"
                      />

                      <h3 className="truncate text-sm font-semibold">
                        {selectedFile?.filename || 'Code viewer'}
                      </h3>
                    </div>

                    {selectedFile && (
                      <span className="shrink-0 text-xs text-[var(--text-secondary)]">
                        {formatSize(selectedFile.size_bytes)}
                      </span>
                    )}
                  </div>

                  {openingFile ? (
                    <div className="flex min-h-[420px] items-center justify-center gap-3 text-sm text-[var(--text-secondary)]">
                      <Loader2 size={18} className="animate-spin" />
                      Reading file...
                    </div>
                  ) : fileError ? (
                    <div className="p-6 text-sm text-red-700">
                      {fileError}
                    </div>
                  ) : selectedFile ? (
                    <pre className="max-h-[620px] overflow-auto bg-[#202820] p-5 text-xs leading-6 text-[#e2e8df]">
                      <code>{selectedFile.content}</code>
                    </pre>
                  ) : (
                    <div className="flex min-h-[420px] flex-col items-center justify-center px-6 text-center">
                      <div className="mb-4 rounded-xl bg-[var(--accent-soft)] p-4 text-[var(--accent)]">
                        <FileCode2 size={26} />
                      </div>

                      <p className="text-sm font-medium">
                        Select a source file
                      </p>

                      <p className="mt-2 max-w-xs text-xs leading-5 text-[var(--text-secondary)]">
                        Choose a file from the list to load and inspect
                        its contents here.
                      </p>
                    </div>
                  )}
                </div>
              </div>
            )}
          </section>
        )}

        {/* Ask Repository */}
        {page === 'ask' && (
          <section className="space-y-5">

            <div className="rounded-xl border border-[var(--border)] bg-white p-6">

              <h3 className="font-semibold">
                Ask questions about your codebase
              </h3>

              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Ask RepoPilot to explain code, locate features, and
                understand application workflows.
              </p>

              {!connectedPath ? (
                <div className="mt-5">
                  <p className="text-sm text-[var(--text-secondary)]">
                    Connect a repository before asking questions.
                  </p>

                  <button
                    onClick={() => setPage('repositories')}
                    className="mt-3 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm text-white"
                  >
                    Connect repository
                  </button>
                </div>
              ) : (
                <>
                  <div className="my-4 rounded-lg bg-[var(--accent-soft)] p-3 text-xs text-[var(--accent)]">
                    Connected: {connectedPath}
                  </div>

                  {/* Repository indexing */}
                  <div className="mb-5 rounded-xl border border-[var(--border)] bg-[var(--surface-hover)] p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <p className="text-sm font-medium">
                          Repository knowledge index
                        </p>

                        <p className="mt-1 text-xs text-[var(--text-secondary)]">
                          Index your source code before asking questions.
                        </p>
                      </div>

                      <button
                        onClick={() => void handleIndexRepository()}
                        disabled={indexing}
                        className="flex items-center gap-2 rounded-lg bg-[var(--accent)] px-4 py-2.5 text-sm font-medium text-white hover:bg-[var(--accent-hover)] disabled:cursor-not-allowed disabled:opacity-60"
                      >
                        {indexing ? (
                          <>
                            <Loader2 size={15} className="animate-spin" />
                            Indexing...
                          </>
                        ) : (
                          <>
                            <Sparkles size={15} />
                            {indexedChunks > 0
                              ? 'Re-index repository'
                              : 'Index repository'}
                          </>
                        )}
                      </button>
                    </div>

                    {indexing && (
                      <p className="mt-3 text-xs text-[var(--text-secondary)]">
                        {indexingProgress} chunks stored so far. Processing in small batches.
                      </p>
                    )}

                    {!indexing && indexedChunks > 0 && !indexingError && (
                      <p className="mt-3 text-xs text-[var(--accent)]">
                        Indexing completed. {indexedChunks} chunks stored.
                      </p>
                    )}

                    {indexingError && (
                      <p className="mt-3 text-sm text-red-700">
                        {indexingError}
                      </p>
                    )}
                  </div>

                  <textarea
                    value={question}
                    onChange={(event) =>
                      setQuestion(event.target.value)
                    }
                    onKeyDown={(event) => {
                      if (
                        event.key === 'Enter' &&
                        !event.shiftKey
                      ) {
                        event.preventDefault()
                        void handleAsk()
                      }
                    }}
                    placeholder="How does authentication work in this project?"
                    rows={4}
                    className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-hover)] p-4 text-sm outline-none focus:border-[var(--accent)]"
                  />

                  <div className="mt-3 flex justify-end">
                    <button
                      onClick={() => void handleAsk()}
                      disabled={asking || indexing || !question.trim()}
                      className="flex items-center gap-2 rounded-lg bg-[var(--accent)] px-5 py-2.5 text-sm text-white hover:bg-[var(--accent-hover)] disabled:opacity-50"
                    >
                      {asking ? (
                        <>
                          <Loader2
                            size={16}
                            className="animate-spin"
                          />
                          Thinking...
                        </>
                      ) : (
                        <>
                          <Send size={15} />
                          Ask RepoPilot
                        </>
                      )}
                    </button>
                  </div>

                  {askError && (
                    <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">
                      {askError}
                    </p>
                  )}
                </>
              )}
            </div>

            {asking && (
              <div className="rounded-xl border border-[var(--border)] bg-white p-5 text-sm text-[var(--text-secondary)]">
                <Loader2
                  size={17}
                  className="mr-2 inline animate-spin"
                />
                Searching repository code...
              </div>
            )}

            {answer && (
              <div className="space-y-4">

                <div className="rounded-xl border border-[var(--border)] bg-white p-6">
                  <div className="mb-4 flex items-center justify-between gap-3">
                    <h3 className="font-semibold">Answer</h3>

                    <span className="rounded-full bg-[var(--accent-soft)] px-3 py-1 text-xs text-[var(--accent)]">
                      {answer.chunks_retrieved} chunks retrieved
                    </span>
                  </div>

                  <div className="whitespace-pre-wrap text-sm leading-7">
                    {answer.answer}
                  </div>
                </div>

                {answer.sources.length > 0 && (
                  <div className="rounded-xl border border-[var(--border)] bg-white p-6">
                    <h3 className="mb-4 font-semibold">
                      Source references
                    </h3>

                    <div className="space-y-3">
                      {answer.sources.map((source, index) => (
                        <div
                          key={`${source.file_path}-${source.start_line}-${index}`}
                          className="rounded-lg border border-[var(--border)] p-4"
                        >
                          <div className="flex items-center gap-3">
                            <FileCode2
                              size={17}
                              className="text-[var(--accent)]"
                            />

                            <div>
                              <p className="break-all text-sm font-medium">
                                {source.file_path}
                              </p>

                              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                                Lines {source.start_line}–{source.end_line}
                              </p>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </section>
        )}

        {/* Code Reviews */}
{page === 'reviews' && (
  <CodeReviewPage
    selectedFile={selectedFile}
    onOpenRepositories={() => setPage('repositories')}
  />
)}
{page === 'patches' && (
  <PatchAssistantPage
    selectedFile={selectedFile}
    repositoryPath={connectedPath}
    onOpenRepositories={() => setPage('repositories')}
    onPatchApplied={async () => {
      if (!selectedFile || !connectedPath) return

      const updatedFile = await getRepositoryFile(
        connectedPath,
        selectedFile.filename,
      )

      setSelectedFile(updatedFile)
    }}
  />
)}
{/* Test Generation */}
{page === 'testing' && (
  <TestingPage
  selectedFile={selectedFile}
  repositoryPath={connectedPath}
  onOpenRepositories={() => setPage('repositories')}
  />
)}
{page === 'patches' && (
  <PatchAssistantPage
    selectedFile={selectedFile}
    repositoryPath={connectedPath}
    onOpenRepositories={() => setPage('repositories')}
    onPatchApplied={async () => {
      if (!selectedFile || !connectedPath) return

      const updatedFile = await getRepositoryFile(
        connectedPath,
        selectedFile.filename,
      )

      setSelectedFile(updatedFile)
    }}
  />
)}
      </main>
    </div>
  )
}