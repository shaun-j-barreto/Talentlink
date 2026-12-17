import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import { api } from './client'
import type {
  AppSettings,
  ApplicationFilters,
  ApplicationInput,
  JobQuery,
  JobStatus,
  SearchParams,
} from './types'

export const queryKeys = {
  platforms: ['platforms'] as const,
  sessions: ['sessions'] as const,
  settings: ['settings'] as const,
  searches: ['searches'] as const,
  search: (id: string) => ['search', id] as const,
  jobs: (id: string, query: JobQuery) => ['jobs', id, query] as const,
  job: (id: number, searchId?: string | null) =>
    ['job', id, searchId ?? null] as const,
  company: (id: number) => ['company', id] as const,
  applications: (query: ApplicationFilters) =>
    ['applications', query] as const,
  applicationSummary: ['applications', 'summary'] as const,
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
    staleTime: 5_000,
    refetchInterval: (query) =>
      (query.state.data ?? []).some(
        (item) => item.login_state === 'running',
      )
        ? 2_000
        : false,
  })
}

export function useStartLogin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      platform,
      force = false,
    }: {
      platform: string
      force?: boolean
    }) => api.startLogin(platform, force),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.sessions })
    },
  })
}

export function useSaveSession() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (platform: string) => api.saveSession(platform),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.sessions })
    },
  })
}

export function useImportSession() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      platform,
      raw,
      browser,
    }: {
      platform: string
      raw: string
      browser?: string
    }) => api.importSession(platform, raw, browser),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.sessions })
    },
  })
}

export function useClearSession() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (platform: string) => api.clearSession(platform),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.sessions })
    },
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
  query: JobQuery,
) {
  return useInfiniteQuery({
    queryKey: queryKeys.jobs(searchId ?? '', query),
    enabled: Boolean(searchId),
    initialPageParam: 0,
    queryFn: ({ pageParam }) =>
      api.getJobs(searchId as string, {
        ...query,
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

export function useCompany(companyId: number | null) {
  return useQuery({
    queryKey: queryKeys.company(companyId ?? 0),
    queryFn: () => api.getCompany(companyId as number),
    enabled: companyId !== null,
    staleTime: 60_000,
  })
}

export function useRefreshCompany() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      companyId,
      checks = ['domain'],
    }: {
      companyId: number
      checks?: string[]
    }) => api.refreshCompany(companyId, checks),
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.company(data.id), data)
      queryClient.invalidateQueries({ queryKey: ['jobs'] })
    },
  })
}

export function usePatchCompany() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      companyId,
      patch,
    }: {
      companyId: number
      patch: Parameters<typeof api.patchCompany>[1]
    }) => api.patchCompany(companyId, patch),
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.company(data.id), data)
      queryClient.invalidateQueries({ queryKey: ['jobs'] })
    },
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
      queryClient.invalidateQueries({ queryKey: ['applications'] })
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

export function useCheckLiveness() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      jobId,
      searchId,
    }: {
      jobId: number
      searchId: string | null
    }) => api.checkLiveness(jobId, searchId),
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.job(data.id, null), data)
      queryClient.invalidateQueries({ queryKey: ['job', data.id] })
      queryClient.invalidateQueries({ queryKey: ['jobs'] })
    },
  })
}

export function useApplications(filters: ApplicationFilters) {
  return useQuery({
    queryKey: queryKeys.applications(filters),
    queryFn: () => api.listApplications(filters),
    staleTime: 5_000,
  })
}

export function useApplicationSummary() {
  return useQuery({
    queryKey: queryKeys.applicationSummary,
    queryFn: api.applicationSummary,
    staleTime: 5_000,
  })
}

function useInvalidateApplications() {
  const queryClient = useQueryClient()
  return () => {
    queryClient.invalidateQueries({ queryKey: ['applications'] })
    queryClient.invalidateQueries({ queryKey: ['jobs'] })
    queryClient.invalidateQueries({ queryKey: ['job'] })
  }
}

export function useCreateApplication() {
  const invalidate = useInvalidateApplications()
  return useMutation({
    mutationFn: (payload: ApplicationInput) => api.createApplication(payload),
    onSuccess: invalidate,
  })
}

export function useUpdateApplication() {
  const invalidate = useInvalidateApplications()
  return useMutation({
    mutationFn: ({
      id,
      patch,
    }: {
      id: number
      patch: Partial<ApplicationInput>
    }) => api.updateApplication(id, patch),
    onSuccess: invalidate,
  })
}

export function useDeleteApplication() {
  const invalidate = useInvalidateApplications()
  return useMutation({
    mutationFn: (id: number) => api.deleteApplication(id),
    onSuccess: invalidate,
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
