import * as React from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowUpCircle, X } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { platformApiClient } from '@/lib/platform-api-client'

interface UpdateStatus {
  enabled: boolean
  current_version: string
  latest_version: string | null
  update_available: boolean
  checked_at: string | null
  error: string | null
  repo_url: string
  changes_url: string
}

const DISMISS_KEY = 'obevolve.update_banner_dismissed'

/**
 * Tells a platform admin that a newer OBEvolve version is on GitHub. The
 * backend does the checking (app/services/update_check.py); this only reads
 * the result. Dismissing hides it until the next new version.
 */
export function UpdateBanner() {
  const { data } = useQuery<UpdateStatus>({
    queryKey: ['platform', 'update-status'],
    queryFn: async () =>
      (await platformApiClient.get<UpdateStatus>('/system/update-status')).data,
    staleTime: 60 * 60 * 1000,
    retry: false,
  })
  const [dismissed, setDismissed] = React.useState(() => localStorage.getItem(DISMISS_KEY))

  if (!data?.update_available || !data.latest_version) return null
  if (dismissed === data.latest_version) return null

  const latest = data.latest_version
  return (
    <div
      role="status"
      className="flex items-start gap-3 border-b bg-card px-4 py-3 text-sm md:items-center md:px-6"
    >
      <ArrowUpCircle className="mt-0.5 size-4 shrink-0 text-primary md:mt-0" aria-hidden />
      <p className="flex-1">
        <span className="font-medium">OBEvolve {latest} is available.</span>{' '}
        <span className="text-muted-foreground">
          This installation runs {data.current_version}. To update, run{' '}
          <code className="rounded bg-muted px-1 py-0.5 font-mono text-xs">git pull</code>, install
          any new dependencies, run the migrations and restart.
        </span>
      </p>
      <Button variant="outline" size="sm" asChild>
        <a href={data.changes_url} target="_blank" rel="noreferrer">
          What changed
        </a>
      </Button>
      <Button
        variant="ghost"
        size="icon"
        className="size-8"
        aria-label="Dismiss until the next version"
        onClick={() => {
          localStorage.setItem(DISMISS_KEY, latest)
          setDismissed(latest)
        }}
      >
        <X className="size-4" />
      </Button>
    </div>
  )
}
