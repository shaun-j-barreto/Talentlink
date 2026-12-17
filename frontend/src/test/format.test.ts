import { describe, expect, it } from 'vitest'

import { defaultForm, formFromParams, toSearchParams, validateForm } from '@/components/SearchForm'
import {
  experienceLabel,
  formatPosted,
  formatScore,
  locationLabel,
  salaryLabel,
} from '@/lib/format'
import type { JobSummary, SearchParams } from '@/api/types'

describe('toSearchParams', () => {
  it('splits comma separated fields and normalises the recency', () => {
    const form = {
      ...defaultForm(),
      keywords: 'devops, sre , platform engineer',
      location: '  Bengaluru ',
      locations: 'Bangalore, Delhi, Mumbai',
      platforms: ['fake'],
      recencyType: 'days' as const,
      days: 14,
      titleExclude: 'intern, manager',
      skillsAny: 'aws, kubernetes',
    }
    const params = toSearchParams(form)
    expect(params.keywords).toEqual(['devops', 'sre', 'platform engineer'])
    expect(params.location).toBe('Bengaluru')
    expect(params.locations).toEqual(['Bangalore', 'Delhi', 'Mumbai'])
    expect(params.recency).toEqual({ type: 'days', value: 14 })
    expect(params.filters.title_exclude).toEqual(['intern', 'manager'])
    expect(params.filters.skills_any).toEqual(['aws', 'kubernetes'])
  })

  it('supports custom date ranges and work mode', () => {
    const form = {
      ...defaultForm(),
      keywords: 'backend',
      location: '',
      remote: 'remote' as const,
      recencyType: 'custom' as const,
      from: '2026-12-01',
      to: '2026-12-10',
    }
    const params = toSearchParams(form)
    expect(params.recency).toEqual({
      type: 'custom',
      from: '2026-12-01',
      to: '2026-12-10',
    })
    expect(params.remote).toBe(true)
    expect(params.location).toBeNull()
    expect(validateForm(form)).toBeNull()
  })

  it('round-trips an existing search', () => {
    const params: SearchParams = {
      keywords: ['devops'],
      location: 'India',
      locations: ['Bangalore', 'Delhi'],
      recency: { type: 'hours', value: 12 },
      platforms: ['fake'],
      experience_min: 5,
      experience_max: 8,
      remote: false,
      filters: {
        title_include: ['devops'],
        title_exclude: [],
        companies_include: [],
        companies_exclude: [],
        skills_any: [],
        skills_all: ['aws'],
        min_score: 0.25,
        include_unknown_dates: true,
      },
      jd: 'lazy',
      max_per_platform: 50,
    }
    const rebuilt = toSearchParams(formFromParams(params))
    expect(rebuilt).toEqual(params)
  })

  it('builds and validates an experience range', () => {
    const form = {
      ...defaultForm(),
      keywords: 'devops',
      experienceMin: '3',
      experienceMax: '8',
    }
    const params = toSearchParams(form)
    expect(params.experience_min).toBe(3)
    expect(params.experience_max).toBe(8)
    expect(validateForm(form)).toBeNull()

    expect(
      validateForm({ ...form, experienceMin: '9', experienceMax: '4' }),
    ).toMatch(/experience/i)
  })

  it('validates missing keywords and platforms', () => {
    const empty = { ...defaultForm(), keywords: '  ' }
    expect(validateForm(empty)).toMatch(/keyword/i)
    expect(
      validateForm({ ...defaultForm(), keywords: 'devops', platforms: [] }),
    ).toMatch(/portal/i)
  })
})

describe('format helpers', () => {
  it('formats relative posting dates', () => {
    const today = new Date()
    expect(formatPosted(today.toISOString(), 'Today')).toBe('today')
    expect(formatPosted(null, '3 days ago')).toBe('3 days ago')
    expect(formatPosted(null, null)).toBe('date unknown')
  })

  it('formats scores and remote locations', () => {
    expect(formatScore(0.734)).toBe('0.73')
    expect(formatScore(null)).toBe('—')
    expect(
      locationLabel({
        id: 1,
        platform: 'fake',
        title: 'x',
        company: 'y',
        location: 'Bengaluru',
        salary: null,
        employment_type: null,
        experience_text: null,
        experience_min: null,
        experience_max: null,
        experience_source: null,
        salary_min_lpa: null,
        salary_max_lpa: null,
        salary_source: null,
        remote: 1,
        posted_at: null,
        posted_text: null,
        posted_confidence: 'unknown',
        canonical_url: 'https://example.test',
        apply_type: null,
        jd_status: 'missing',
        liveness_status: 'unknown',
        risk_level: null,
        risk_flags: [],
        source_platforms: ['fake'],
        company_id: null,
        company_confidence: null,
        first_seen_at: todayIso(),
        match_score: null,
        matched_on: null,
        is_new: true,
        status: 'new',
      }),
    ).toBe('Bengaluru · Remote')
  })

  it('formats values extracted from a description', () => {
    expect(
      experienceLabel(
        jobSummary({
          experience_min: 3,
          experience_max: 5,
          experience_source: 'jd',
        }),
      ),
    ).toBe('3–5 yrs')
    expect(
      experienceLabel(
        jobSummary({ experience_min: 5, experience_source: 'jd' }),
      ),
    ).toBe('5+ yrs')
    expect(
      salaryLabel(
        jobSummary({
          salary_min_lpa: 12,
          salary_max_lpa: 18,
          salary_source: 'jd',
        }),
      ),
    ).toBe('₹12–18 LPA')
    expect(
      salaryLabel(jobSummary({ salary_min_lpa: 15, salary_source: 'jd' })),
    ).toBe('₹15 LPA+')
    expect(salaryLabel(jobSummary())).toBe('Salary not listed')
  })
})

function jobSummary(overrides: Partial<JobSummary> = {}): JobSummary {
  return {
    id: 1,
    platform: 'fake',
    title: 'x',
    company: 'y',
    location: 'Bengaluru',
    salary: null,
    employment_type: null,
    experience_text: null,
    experience_min: null,
    experience_max: null,
    experience_source: null,
    salary_min_lpa: null,
    salary_max_lpa: null,
    salary_source: null,
    remote: 0,
    posted_at: null,
    posted_text: null,
    posted_confidence: 'unknown',
    canonical_url: 'https://example.test',
    apply_type: null,
    jd_status: 'missing',
    liveness_status: 'unknown',
    risk_level: null,
    risk_flags: [],
    source_platforms: ['fake'],
    company_id: null,
    company_confidence: null,
    first_seen_at: todayIso(),
    match_score: null,
    matched_on: null,
    is_new: true,
    status: 'new',
    ...overrides,
  }
}

function todayIso() {
  return new Date().toISOString()
}
