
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

export default api
