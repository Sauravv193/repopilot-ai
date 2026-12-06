
import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 60000,
})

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

export async function checkBackend() {
  const response = await api.get('/health')
  return response.data
}

export async function connectRepository(path: string) {
  const response = await api.get<RepositoryFilesResponse>(
    '/repository/files',
    { params: { path } },
  )

  return response.data
}

export async function getRepositoryFile(
  path: string,
  filename: string,
) {
  const response = await api.get<RepositoryFileContent>(
    '/repository/file',
    { params: { path, filename } },
  )

  return response.data
}

export async function askRepository(
  path: string,
  question: string,
) {
  const response = await api.post<RepositoryAnswer>(
    '/repository/ask',
    { path, question },
  )

  return response.data
}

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
    throw new Error('Backend did not return a valid repository ID.')
  }

  return {
    repositoryId,
    chunksSaved: totalChunksSaved,
  }
}

export default api
