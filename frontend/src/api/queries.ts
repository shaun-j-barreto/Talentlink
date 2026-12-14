import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import { api } from './client'
import type {
  AppSettings,
  JobQuery,
  JobStatus,
  SearchParams,
  SortOrder,
} from './types'

export const queryKeys = {
  platforms: ['platforms'] as const,
  sessions: ['sessions'] as const,
  settings: ['settings'] as const,
  searches: ['searches'] as const,
  search: (id: string) => ['search', id] as const,
  jobs: (id: string, sort: SortOrder, platform: string, status: string) =>
    ['jobs', id, sort, platform, status] as const,
  job: (id: number, searchId?: string | null) =>
    ['job', id, searchId ?? null] as const,
}

export function usePlatforms() {
  return useQuery({
    queryKey: queryKeys.platforms,
    queryFn: api.platforms,
    staleTime: 60_000,
  })
}

export function useSessions() {
  return useQuery({
    queryKey: queryKeys.sessions,
    queryFn: api.sessions,
    staleTime: 30_000,
  })
}

export function useAppSettings() {
  return useQuery({
    queryKey: queryKeys.settings,
    queryFn: api.getSettings,
    staleTime: 60_000,
  })
}

export function useSearches() {
  return useQuery({
    queryKey: queryKeys.searches,
    queryFn: () => api.listSearches(20),
    staleTime: 5_000,
  })
}

export function useSearch(searchId: string | null) {
  return useQuery({
    queryKey: queryKeys.search(searchId ?? ''),
    queryFn: () => api.getSearch(searchId as string),
    enabled: Boolean(searchId),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status === 'queued' || status === 'running' ? 1500 : false
    },
  })
}

export function useSearchJobs(
  searchId: string | null,
  sort: SortOrder,
  platform: string,
  status: JobStatus | '',
) {
  return useInfiniteQuery({
    queryKey: queryKeys.jobs(searchId ?? '', sort, platform, status),
    enabled: Boolean(searchId),
    initialPageParam: 0,
    queryFn: ({ pageParam }) =>
      api.getJobs(searchId as string, {
        sort,
        platform: platform || undefined,
        status: status || undefined,
        limit: 50,
        offset: pageParam,
      }),
    getNextPageParam: (lastPage, allPages) => {
      const loaded = allPages.reduce((total, page) => total + page.items.length, 0)
      return loaded < lastPage.total ? loaded : undefined
    },
  })
}

export function useJob(jobId: number | null, searchId: string | null) {
  return useQuery({
    queryKey: queryKeys.job(jobId ?? 0, searchId),
    queryFn: () => api.getJob(jobId as number, searchId),
    enabled: jobId !== null,
    staleTime: 30_000,
  })
}

export function useCreateSearch() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (params: SearchParams) => api.createSearch(params),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.searches })
    },
  })
}

export function useCancelSearch() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (searchId: string) => api.cancelSearch(searchId),
    onSuccess: (_data, searchId) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.search(searchId) })
    },
  })
}

export function usePatchJob() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      jobId,
      patch,
    }: {
      jobId: number
      patch: { status?: JobStatus; notes?: string }
    }) => api.patchJob(jobId, patch),
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: ['job', variables.jobId] })
      queryClient.invalidateQueries({ queryKey: ['jobs'] })
    },
  })
}

export function useFetchJd() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      jobId,
      searchId,
    }: {
      jobId: number
      searchId: string | null
    }) => api.fetchJd(jobId, searchId),
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.job(data.id, null), data)
      queryClient.invalidateQueries({ queryKey: ['job', data.id] })
    },
  })
}

export function useSaveSettings() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (settings: AppSettings) => api.saveSettings(settings),
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.settings, data)
    },
  })
}

export function useResetSettings() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.resetSettings,
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.settings, data)
    },
  })
}

export type { JobQuery }
