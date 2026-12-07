
import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 60000,
})

// Repository types

export interface RepositoryFile {
  path: string
  size_bytes: number
}

export interface RepositoryFilesResponse {
  file_count: number
  files: RepositoryFile[]
}

export interface RepositoryFileContent {
  filename: string
  size_bytes: number
  content: string
}

// Repository Q&A types

export interface RepositorySource {
  file_path: string
  start_line: number
  end_line: number
  score?: number | null
}

export interface RepositoryAnswer {
  question: string
  chunks_retrieved: number
  characters_sent_to_ai?: number
  sources: RepositorySource[]
  answer: string
}

// Indexing types

interface RepositoryIndexCursor {
  start_after: string | null
  resume_file_path: string | null
  start_chunk_index: number
}

interface RepositoryIndexBatchResponse {
  repository_id: string
  chunks_saved: number
  chunks_truncated: boolean
  embedding_dimensions: number
  last_processed_path: string | null
  next_cursor: RepositoryIndexCursor | null
}

export interface RepositoryIndexResult {
  repositoryId: string
  chunksSaved: number
}

// Code review types

export interface ReviewFinding {
  severity: 'High' | 'Medium' | 'Low'
  category: string
  location: string
  issue: string
  evidence: string
  explanation: string
  suggested_fix: string
}

export interface StructuredReview {
  summary: string
  findings: ReviewFinding[]
}

export interface CodeReviewResponse {
  filename: string
  review: StructuredReview
}

// Test generation types

export interface GeneratedTestsResponse {
  filename: string
  framework: string
  generated_tests: string
  executed: boolean
}

// Test execution types

export interface TestExecutionResponse {
  filename: string
  passed: boolean
  exit_code: number | null
  timed_out: boolean
  output: string
}
// AI patch generation types

export interface GeneratedPatchResponse {
  filename: string
  replacement_code: string
  diff: string
  original_sha256: string
}

// AI patch application types

export interface ApplyPatchResponse {
  success: boolean
  filename: string
  message: string
  new_sha256: string
}

// Backend health

export async function checkBackend(): Promise<{ status: string }> {
  const response = await api.get('/health')
  return response.data
}

// Repository connection

export async function connectRepository(
  path: string,
): Promise<RepositoryFilesResponse> {
  const response = await api.get<RepositoryFilesResponse>(
    '/repository/files',
    { params: { path } },
  )

  return response.data
}

// Read a source file

export async function getRepositoryFile(
  path: string,
  filename: string,
): Promise<RepositoryFileContent> {
  const response = await api.get<RepositoryFileContent>(
    '/repository/file',
    { params: { path, filename } },
  )

  return response.data
}

// Ask questions about a repository

export async function askRepository(
  path: string,
  question: string,
): Promise<RepositoryAnswer> {
  const response = await api.post<RepositoryAnswer>(
    '/repository/ask',
    { path, question },
  )

  return response.data
}

// Index repository in resumable batches

export async function indexRepository(
  path: string,
  onProgress?: (chunksSaved: number) => void,
): Promise<RepositoryIndexResult> {
  let cursor: RepositoryIndexCursor | null = null
  let totalChunksSaved = 0
  let repositoryId: string | undefined

  const visitedCursors = new Set<string>()

  while (true) {
    const requestBody: {
      path: string
      max_chunks: number
      start_after?: string | null
      resume_file_path?: string | null
      start_chunk_index?: number
    } = {
      path,
      max_chunks: 10,
    }

    if (cursor !== null) {
      requestBody.start_after = cursor.start_after
      requestBody.resume_file_path = cursor.resume_file_path
      requestBody.start_chunk_index = cursor.start_chunk_index
    }

    const response = await api.post<RepositoryIndexBatchResponse>(
      '/repository/store-embeddings',
      requestBody,
    )

    const batch = response.data

    if (!batch.repository_id) {
      throw new Error('Backend did not return a repository ID.')
    }

    repositoryId = batch.repository_id
    totalChunksSaved += batch.chunks_saved

    onProgress?.(totalChunksSaved)

    if (batch.next_cursor === null) {
      break
    }

    if (batch.chunks_saved === 0) {
      throw new Error(
        'Indexing stopped because the backend returned an empty batch with more work remaining.',
      )
    }

    const nextCursor = batch.next_cursor
    const cursorKey = JSON.stringify(nextCursor)

    if (visitedCursors.has(cursorKey)) {
      throw new Error(
        'Indexing stopped because the backend returned a repeated cursor.',
      )
    }

    visitedCursors.add(cursorKey)
    cursor = nextCursor
  }

  if (!repositoryId) {
    throw new Error('Indexing did not return a repository ID.')
  }

  return {
    repositoryId,
    chunksSaved: totalChunksSaved,
  }
}

// Structured AI code review

export async function reviewCode(
  filename: string,
  code: string,
): Promise<CodeReviewResponse> {
  const response = await api.post<CodeReviewResponse>(
    '/ai/review-structured',
    { filename, code },
  )

  return response.data
}

// Generate unit tests

export async function generateUnitTests(
  filename: string,
  code: string,
): Promise<GeneratedTestsResponse> {
  const response = await api.post<GeneratedTestsResponse>(
    '/ai/generate-tests',
    { filename, code },
  )

  return response.data
}

// Execute generated Python tests

export async function runGeneratedTests(
  path: string,
  filename: string,
  code: string,
  generatedTests: string,
) {
  const response = await api.post<TestExecutionResponse>(
    '/ai/run-tests',
    {
      path,
      filename,
      code,
      generated_tests: generatedTests,
    },
  )

  return response.data
}
// Generate a proposed code patch

export async function generateCodePatch(
  path: string,
  filename: string,
  instruction: string,
): Promise<GeneratedPatchResponse> {
  const response = await api.post<GeneratedPatchResponse>(
    '/ai/generate-patch',
    {
      path,
      filename,
      instruction,
    },
  )

  return response.data
}

// Apply a patch after explicit user approval

export async function applyCodePatch(
  path: string,
  filename: string,
  replacementCode: string,
  originalSha256: string,
): Promise<ApplyPatchResponse> {
  const response = await api.post<ApplyPatchResponse>(
    '/ai/apply-patch',
    {
      path,
      filename,
      replacement_code: replacementCode,
      original_sha256: originalSha256,
      approved: true,
    },
  )

  return response.data
}

export default api
